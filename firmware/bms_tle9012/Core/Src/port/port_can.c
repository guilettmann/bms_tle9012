/**
 * @file    port_can.c
 * @brief   CAN classica sobre o FDCAN1 (e o FDCAN2, se CFG_CAN2_ENABLE) do CubeMX, por polling.
 *
 * Bit timing, pinos e clock ficam no .ioc (500 kbit/s: 17 / 4 / 15 / 4, kernel em
 * PCLK1 = 170 MHz). Aqui so se configura o filtro de recepcao e se liga o
 * controlador. O loopback interno (modo simulacao) troca o modo e reinicializa.
 */

#include "port/port_can.h"
#include "config/bms_config.h"
#include "stm32g4xx_hal.h"

#include <string.h>

/* Ate dois controladores: FDCAN1 (CAN1, carro) e FDCAN2 (CAN2, diagnostico e
 * bootloader). A telemetria sai nos dois; comandos sao aceitos dos dois. */
#ifdef HAL_FDCAN_MODULE_ENABLED
extern FDCAN_HandleTypeDef hfdcan1;   /* main.c (CubeMX) */
#if CFG_CAN2_ENABLE
extern FDCAN_HandleTypeDef hfdcan2;   /* main.c (CubeMX), PB5 RX / PB6 TX */
#define N_CAN 2u
#else
#define N_CAN 1u
#endif

static FDCAN_HandleTypeDef *const s_h[N_CAN] = {
  &hfdcan1,
#if CFG_CAN2_ENABLE
  &hfdcan2,
#endif
};
static bool s_up[N_CAN];

static bool init_one(FDCAN_HandleTypeDef *h, uint32_t rx_id, bool loopback)
{
  /* O filtro abaixo precisa de pelo menos 1 filtro padrao reservado no .ioc. */
  if (h->Init.StdFiltersNbr < 1u)
  {
    return false;
  }

  if (loopback && (h->Init.Mode != FDCAN_MODE_INTERNAL_LOOPBACK))
  {
    h->Init.Mode = FDCAN_MODE_INTERNAL_LOOPBACK;
    if (HAL_FDCAN_Init(h) != HAL_OK)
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

  return (HAL_FDCAN_ConfigFilter(h, &f) == HAL_OK) &&
         (HAL_FDCAN_ConfigGlobalFilter(h, FDCAN_REJECT, FDCAN_REJECT,
                                       FDCAN_REJECT_REMOTE, FDCAN_REJECT_REMOTE) == HAL_OK) &&
         (HAL_FDCAN_Start(h) == HAL_OK);
}
#endif

bool port_can_init(uint32_t rx_id, bool loopback)
{
  bool any = false;
#ifdef HAL_FDCAN_MODULE_ENABLED
  for (uint8_t i = 0u; i < N_CAN; i++)
  {
    s_up[i] = init_one(s_h[i], rx_id, loopback);
    any = any || s_up[i];
  }
#else
  (void)rx_id;
  (void)loopback;
#endif
  return any;
}

/* Fila em software. O FDCAN do G4 so tem 3 posicoes de transmissao, e o
 * firmware manda rajadas maiores (4 quadros multiplexados por vez, 1 quadro de
 * balanceamento por no): sem esta fila o excedente se perdia em silencio. */
#ifdef HAL_FDCAN_MODULE_ENABLED
typedef struct { uint16_t id; uint8_t len; uint8_t d[8]; } can_frame_t;

static can_frame_t s_q[N_CAN][CFG_CAN_TX_QUEUE];
static uint16_t    s_qh[N_CAN], s_qt[N_CAN];   /* cabeca (sai) e cauda (entra) */

static bool hw_send(FDCAN_HandleTypeDef *hc, const can_frame_t *f)
{
  FDCAN_TxHeaderTypeDef h = {0};
  h.Identifier          = f->id;
  h.IdType              = FDCAN_STANDARD_ID;
  h.TxFrameType         = FDCAN_DATA_FRAME;
  h.DataLength          = f->len;       /* CAN classica: codigo DLC = bytes (0..8) */
  h.ErrorStateIndicator = FDCAN_ESI_ACTIVE;
  h.BitRateSwitch       = FDCAN_BRS_OFF;
  h.FDFormat            = FDCAN_CLASSIC_CAN;
  h.TxEventFifoControl  = FDCAN_NO_TX_EVENTS;
  h.MessageMarker       = 0u;

  return (HAL_FDCAN_GetTxFifoFreeLevel(hc) != 0u) &&
         (HAL_FDCAN_AddMessageToTxFifoQ(hc, &h, (uint8_t *)f->d) == HAL_OK);
}
#endif

void port_can_poll(void)
{
#ifdef HAL_FDCAN_MODULE_ENABLED
  for (uint8_t i = 0u; i < N_CAN; i++)
  {
    while (s_up[i] && (s_qh[i] != s_qt[i]) && hw_send(s_h[i], &s_q[i][s_qh[i]]))
    {
      s_qh[i] = (uint16_t)((s_qh[i] + 1u) % CFG_CAN_TX_QUEUE);
    }
  }
#endif
}

bool port_can_send(uint32_t id, const uint8_t *data, uint8_t len)
{
  bool ok = false;
#ifdef HAL_FDCAN_MODULE_ENABLED
  if (len > 8u)
  {
    return false;
  }

  /* O resultado e o da CAN1 (o carro). A CAN2 muitas vezes fica sem ninguem
   * ligado: fila cheia nela nao pode virar falha de CAN. */
  for (uint8_t i = 0u; i < N_CAN; i++)
  {
    const uint16_t prox = (uint16_t)((s_qt[i] + 1u) % CFG_CAN_TX_QUEUE);

    if (s_up[i] && (prox != s_qh[i]))
    {
      can_frame_t *f = &s_q[i][s_qt[i]];
      f->id  = (uint16_t)(id & 0x7FFu);
      f->len = len;
      memset(f->d, 0, sizeof(f->d));
      memcpy(f->d, data, len);
      s_qt[i] = prox;
      ok = ok || (i == 0u);
    }
  }
  port_can_poll();
#else
  (void)id; (void)data; (void)len;
#endif
  return ok;
}

bool port_can_receive(uint32_t *id, uint8_t *data, uint8_t *len)
{
#ifdef HAL_FDCAN_MODULE_ENABLED
  for (uint8_t i = 0u; i < N_CAN; i++)
  {
    FDCAN_RxHeaderTypeDef h;

    if (s_up[i] && (HAL_FDCAN_GetRxFifoFillLevel(s_h[i], FDCAN_RX_FIFO0) != 0u) &&
        (HAL_FDCAN_GetRxMessage(s_h[i], FDCAN_RX_FIFO0, &h, data) == HAL_OK))
    {
      *id  = h.Identifier;
      *len = (uint8_t)((h.DataLength > 8u) ? 8u : h.DataLength);
      return true;
    }
  }
#else
  (void)id; (void)data; (void)len;
#endif
  return false;
}

bool port_can_bus_off(void)
{
  bool off = false;
#ifdef HAL_FDCAN_MODULE_ENABLED
  for (uint8_t i = 0u; i < N_CAN; i++)
  {
    FDCAN_ProtocolStatusTypeDef ps;

    if (s_up[i] && (HAL_FDCAN_GetProtocolStatus(s_h[i], &ps) == HAL_OK) && (ps.BusOff != 0u))
    {
      /* No FDCAN o bus-off liga o INIT; sair exige limpar o INIT por software
       * (o controlador ainda espera 128 x 11 bits recessivos antes de voltar). */
      CLEAR_BIT(s_h[i]->Instance->CCCR, FDCAN_CCCR_INIT);
      off = off || (i == 0u);    /* so a CAN1 (carro) gera a falha CAN_BUS */
    }
  }
#endif
  return off;
}
