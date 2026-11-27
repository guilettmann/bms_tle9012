/**
 * @file    port_can.c
 * @brief   FDCAN1 do STM32G4 em modo CAN classico, por polling (sem interrupcao):
 *          o laco principal roda a cada poucos ms, e a fila de RX tem 3 posicoes.
 */

#include "port/port_can.h"
#include "config/bms_config.h"
#include "stm32g4xx_hal.h"

#include <string.h>

static FDCAN_HandleTypeDef s_can;
static bool                s_up;

static void can_gpio_clock_init(void)
{
  RCC_PeriphCLKInitTypeDef clk = {0};
  GPIO_InitTypeDef         g   = {0};

  /* Kernel do FDCAN = PCLK1 (170 MHz): o bit timing de cfg_can.h assume isso. */
  clk.PeriphClockSelection = RCC_PERIPHCLK_FDCAN;
  clk.FdcanClockSelection  = RCC_FDCANCLKSOURCE_PCLK1;
  (void)HAL_RCCEx_PeriphCLKConfig(&clk);

  __HAL_RCC_FDCAN_CLK_ENABLE();
  CFG_CAN_GPIO_CLK_ENABLE();

  g.Pin       = CFG_CAN_RX_PIN | CFG_CAN_TX_PIN;
  g.Mode      = GPIO_MODE_AF_PP;
  g.Pull      = GPIO_NOPULL;
  g.Speed     = GPIO_SPEED_FREQ_HIGH;
  g.Alternate = CFG_CAN_GPIO_AF;
  HAL_GPIO_Init(CFG_CAN_GPIO_PORT, &g);
}

bool port_can_init(uint32_t rx_id, bool loopback)
{
  can_gpio_clock_init();

  s_can.Instance                  = CFG_CAN_INSTANCE;
  s_can.Init.ClockDivider         = FDCAN_CLOCK_DIV1;
  s_can.Init.FrameFormat          = FDCAN_FRAME_CLASSIC;
  s_can.Init.Mode                 = loopback ? FDCAN_MODE_INTERNAL_LOOPBACK : FDCAN_MODE_NORMAL;
  s_can.Init.AutoRetransmission   = ENABLE;
  s_can.Init.TransmitPause        = DISABLE;
  s_can.Init.ProtocolException    = DISABLE;
  s_can.Init.NominalPrescaler     = CFG_CAN_PRESCALER;
  s_can.Init.NominalSyncJumpWidth = CFG_CAN_SJW;
  s_can.Init.NominalTimeSeg1      = CFG_CAN_SEG1;
  s_can.Init.NominalTimeSeg2      = CFG_CAN_SEG2;
  s_can.Init.DataPrescaler        = 1u;
  s_can.Init.DataSyncJumpWidth    = 1u;
  s_can.Init.DataTimeSeg1         = 1u;
  s_can.Init.DataTimeSeg2         = 1u;
  s_can.Init.StdFiltersNbr        = 1u;
  s_can.Init.ExtFiltersNbr        = 0u;
  s_can.Init.TxFifoQueueMode      = FDCAN_TX_FIFO_OPERATION;

  if (HAL_FDCAN_Init(&s_can) != HAL_OK)
  {
    return false;
  }

  FDCAN_FilterTypeDef f = {0};
  f.IdType       = FDCAN_STANDARD_ID;
  f.FilterIndex  = 0u;
  f.FilterType   = FDCAN_FILTER_MASK;
  f.FilterConfig = FDCAN_FILTER_TO_RXFIFO0;
  f.FilterID1    = rx_id;
  f.FilterID2    = 0x7FFu;

  if ((HAL_FDCAN_ConfigFilter(&s_can, &f) != HAL_OK) ||
      (HAL_FDCAN_ConfigGlobalFilter(&s_can, FDCAN_REJECT, FDCAN_REJECT,
                                    FDCAN_REJECT_REMOTE, FDCAN_REJECT_REMOTE) != HAL_OK) ||
      (HAL_FDCAN_Start(&s_can) != HAL_OK))
  {
    return false;
  }

  s_up = true;
  return true;
}

bool port_can_send(uint32_t id, const uint8_t *data, uint8_t len)
{
  if (!s_up || (len > 8u) || (HAL_FDCAN_GetTxFifoFreeLevel(&s_can) == 0u))
  {
    return false;
  }

  FDCAN_TxHeaderTypeDef h = {0};
  h.Identifier          = id & 0x7FFu;
  h.IdType              = FDCAN_STANDARD_ID;
  h.TxFrameType         = FDCAN_DATA_FRAME;
  h.DataLength          = len;          /* CAN classica: codigo DLC = bytes (0..8) */
  h.ErrorStateIndicator = FDCAN_ESI_ACTIVE;
  h.BitRateSwitch       = FDCAN_BRS_OFF;
  h.FDFormat            = FDCAN_CLASSIC_CAN;
  h.TxEventFifoControl  = FDCAN_NO_TX_EVENTS;
  h.MessageMarker       = 0u;

  uint8_t buf[8] = {0};
  memcpy(buf, data, len);

  return HAL_FDCAN_AddMessageToTxFifoQ(&s_can, &h, buf) == HAL_OK;
}

bool port_can_receive(uint32_t *id, uint8_t *data, uint8_t *len)
{
  if (!s_up || (HAL_FDCAN_GetRxFifoFillLevel(&s_can, FDCAN_RX_FIFO0) == 0u))
  {
    return false;
  }

  FDCAN_RxHeaderTypeDef h;

  if (HAL_FDCAN_GetRxMessage(&s_can, FDCAN_RX_FIFO0, &h, data) != HAL_OK)
  {
    return false;
  }

  *id  = h.Identifier;
  *len = (uint8_t)((h.DataLength > 8u) ? 8u : h.DataLength);
  return true;
}

bool port_can_bus_off(void)
{
  if (!s_up)
  {
    return false;
  }

  FDCAN_ProtocolStatusTypeDef ps;

  if (HAL_FDCAN_GetProtocolStatus(&s_can, &ps) != HAL_OK)
  {
    return false;
  }

  if (ps.BusOff != 0u)
  {
    /* No FDCAN o bus-off liga o INIT; sair exige limpar o INIT por software
     * (o controlador ainda espera 128 x 11 bits recessivos antes de voltar). */
    CLEAR_BIT(s_can.Instance->CCCR, FDCAN_CCCR_INIT);
    return true;
  }

  return false;
}
