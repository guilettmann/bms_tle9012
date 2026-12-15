/**
 * @file    boot_can.c
 * @brief   FDCAN por polling, 500 kbit/s (17 / 4 / 15 / 4 a 170 MHz, igual ao firmware).
 */
#include "boot.h"

static FDCAN_HandleTypeDef s_h;

void HAL_FDCAN_MspInit(FDCAN_HandleTypeDef *h)
{
  (void)h;
  RCC_PeriphCLKInitTypeDef c = {0};
  c.PeriphClockSelection = RCC_PERIPHCLK_FDCAN;
  c.FdcanClockSelection  = RCC_FDCANCLKSOURCE_PCLK1;
  (void)HAL_RCCEx_PeriphCLKConfig(&c);
  __HAL_RCC_FDCAN_CLK_ENABLE();

  GPIO_InitTypeDef g = {0};
  g.Pin       = BOOT_CAN_PINS;
  g.Mode      = GPIO_MODE_AF_PP;
  g.Pull      = GPIO_NOPULL;
  g.Speed     = GPIO_SPEED_FREQ_LOW;
  g.Alternate = BOOT_CAN_AF;
  HAL_GPIO_Init(BOOT_CAN_PORT, &g);
}

bool can_init(void)
{
  s_h.Instance                  = BOOT_FDCAN;
  s_h.Init.ClockDivider         = FDCAN_CLOCK_DIV1;
  s_h.Init.FrameFormat          = FDCAN_FRAME_CLASSIC;
  s_h.Init.Mode                 = FDCAN_MODE_NORMAL;
  s_h.Init.AutoRetransmission   = ENABLE;
  s_h.Init.TransmitPause        = DISABLE;
  s_h.Init.ProtocolException    = DISABLE;
  s_h.Init.NominalPrescaler     = 17u;
  s_h.Init.NominalSyncJumpWidth = 4u;
  s_h.Init.NominalTimeSeg1      = 15u;
  s_h.Init.NominalTimeSeg2      = 4u;
  s_h.Init.DataPrescaler        = 1u;
  s_h.Init.DataSyncJumpWidth    = 1u;
  s_h.Init.DataTimeSeg1         = 1u;
  s_h.Init.DataTimeSeg2         = 1u;
  s_h.Init.StdFiltersNbr        = 1u;
  s_h.Init.ExtFiltersNbr        = 0u;
  s_h.Init.TxFifoQueueMode      = FDCAN_TX_FIFO_OPERATION;

  FDCAN_FilterTypeDef f = {0};
  f.IdType       = FDCAN_STANDARD_ID;
  f.FilterType   = FDCAN_FILTER_MASK;
  f.FilterConfig = FDCAN_FILTER_TO_RXFIFO0;
  f.FilterID1    = BOOT_CAN_ID_REQ;
  f.FilterID2    = 0x7FFu;

  return (HAL_FDCAN_Init(&s_h) == HAL_OK) &&
         (HAL_FDCAN_ConfigFilter(&s_h, &f) == HAL_OK) &&
         (HAL_FDCAN_ConfigGlobalFilter(&s_h, FDCAN_REJECT, FDCAN_REJECT,
                                       FDCAN_REJECT_REMOTE, FDCAN_REJECT_REMOTE) == HAL_OK) &&
         (HAL_FDCAN_Start(&s_h) == HAL_OK);
}

bool can_send(const uint8_t d[8])
{
  FDCAN_TxHeaderTypeDef h = {0};
  h.Identifier          = BOOT_CAN_ID_RESP;
  h.IdType              = FDCAN_STANDARD_ID;
  h.TxFrameType         = FDCAN_DATA_FRAME;
  h.DataLength          = FDCAN_DLC_BYTES_8;
  h.ErrorStateIndicator = FDCAN_ESI_ACTIVE;
  h.BitRateSwitch       = FDCAN_BRS_OFF;
  h.FDFormat            = FDCAN_CLASSIC_CAN;
  h.TxEventFifoControl  = FDCAN_NO_TX_EVENTS;

  const uint32_t t0 = HAL_GetTick();
  while (HAL_FDCAN_GetTxFifoFreeLevel(&s_h) == 0u)
  {
    if ((HAL_GetTick() - t0) > 50u) { return false; }
  }
  return HAL_FDCAN_AddMessageToTxFifoQ(&s_h, &h, (uint8_t *)d) == HAL_OK;
}

void can_flush(void)
{
  const uint32_t t0 = HAL_GetTick();
  while ((s_h.Instance->TXBRP != 0u) && ((HAL_GetTick() - t0) < 20u)) { }
}

bool can_recv(uint8_t d[8], uint8_t *len)
{
  FDCAN_RxHeaderTypeDef h;

  /* Bus-off: o FDCAN fica em INIT ate o software liberar. */
  if ((s_h.Instance->PSR & FDCAN_PSR_BO) != 0u)
  {
    CLEAR_BIT(s_h.Instance->CCCR, FDCAN_CCCR_INIT);
  }
  if ((HAL_FDCAN_GetRxFifoFillLevel(&s_h, FDCAN_RX_FIFO0) == 0u) ||
      (HAL_FDCAN_GetRxMessage(&s_h, FDCAN_RX_FIFO0, &h, d) != HAL_OK))
  {
    return false;
  }
  *len = (uint8_t)((h.DataLength > 8u) ? 8u : h.DataLength);
  return true;
}
