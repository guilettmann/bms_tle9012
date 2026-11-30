/**
 * @file    port_can.c
 * @brief   CAN classica sobre o FDCAN1 do CubeMX (hfdcan1), por polling.
 *
 * Bit timing, pinos e clock ficam no .ioc (500 kbit/s: 17 / 4 / 15 / 4, kernel em
 * PCLK1 = 170 MHz). Aqui so se configura o filtro de recepcao e se liga o
 * controlador. O loopback interno (modo simulacao) troca o modo e reinicializa.
 */

#include "port/port_can.h"
#include "config/bms_config.h"
#include "stm32g4xx_hal.h"

#include <string.h>

static bool s_up;

#ifdef HAL_FDCAN_MODULE_ENABLED
extern FDCAN_HandleTypeDef hfdcan1;   /* main.c (CubeMX) */
#endif

bool port_can_init(uint32_t rx_id, bool loopback)
{
#ifdef HAL_FDCAN_MODULE_ENABLED
  /* O filtro abaixo precisa de pelo menos 1 filtro padrao reservado no .ioc. */
  if (hfdcan1.Init.StdFiltersNbr < 1u)
  {
    return false;
  }

  if (loopback && (hfdcan1.Init.Mode != FDCAN_MODE_INTERNAL_LOOPBACK))
  {
    hfdcan1.Init.Mode = FDCAN_MODE_INTERNAL_LOOPBACK;
    if (HAL_FDCAN_Init(&hfdcan1) != HAL_OK)
    {
      return false;
    }
  }

  FDCAN_FilterTypeDef f = {0};
  f.IdType       = FDCAN_STANDARD_ID;
  f.FilterIndex  = 0u;
  f.FilterType   = FDCAN_FILTER_MASK;
  f.FilterConfig = FDCAN_FILTER_TO_RXFIFO0;
  f.FilterID1    = rx_id;
  f.FilterID2    = 0x7FFu;

  if ((HAL_FDCAN_ConfigFilter(&hfdcan1, &f) != HAL_OK) ||
      (HAL_FDCAN_ConfigGlobalFilter(&hfdcan1, FDCAN_REJECT, FDCAN_REJECT,
                                    FDCAN_REJECT_REMOTE, FDCAN_REJECT_REMOTE) != HAL_OK) ||
      (HAL_FDCAN_Start(&hfdcan1) != HAL_OK))
  {
    return false;
  }

  s_up = true;
#else
  (void)rx_id;
  (void)loopback;
#endif
  return s_up;
}

bool port_can_send(uint32_t id, const uint8_t *data, uint8_t len)
{
#ifdef HAL_FDCAN_MODULE_ENABLED
  if (!s_up || (len > 8u) || (HAL_FDCAN_GetTxFifoFreeLevel(&hfdcan1) == 0u))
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

  return HAL_FDCAN_AddMessageToTxFifoQ(&hfdcan1, &h, buf) == HAL_OK;
#else
  (void)id; (void)data; (void)len;
  return false;
#endif
}

bool port_can_receive(uint32_t *id, uint8_t *data, uint8_t *len)
{
#ifdef HAL_FDCAN_MODULE_ENABLED
  if (!s_up || (HAL_FDCAN_GetRxFifoFillLevel(&hfdcan1, FDCAN_RX_FIFO0) == 0u))
  {
    return false;
  }

  FDCAN_RxHeaderTypeDef h;

  if (HAL_FDCAN_GetRxMessage(&hfdcan1, FDCAN_RX_FIFO0, &h, data) != HAL_OK)
  {
    return false;
  }

  *id  = h.Identifier;
  *len = (uint8_t)((h.DataLength > 8u) ? 8u : h.DataLength);
  return true;
#else
  (void)id; (void)data; (void)len;
  return false;
#endif
}

bool port_can_bus_off(void)
{
#ifdef HAL_FDCAN_MODULE_ENABLED
  FDCAN_ProtocolStatusTypeDef ps;

  if (!s_up || (HAL_FDCAN_GetProtocolStatus(&hfdcan1, &ps) != HAL_OK))
  {
    return false;
  }

  if (ps.BusOff != 0u)
  {
    /* No FDCAN o bus-off liga o INIT; sair exige limpar o INIT por software
     * (o controlador ainda espera 128 x 11 bits recessivos antes de voltar). */
    CLEAR_BIT(hfdcan1.Instance->CCCR, FDCAN_CCCR_INIT);
    return true;
  }
#endif
  return false;
}
