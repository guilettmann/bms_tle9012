/**
 * @file    port_isouart.c
 * @brief   Transporte iso UART para STM32G4: USART com DMA (TX normal, RX circular).
 */

#include "port/port_isouart.h"
#include "port/port_time.h"
#include "config/bms_config.h"

#include <stddef.h>

#define RX_RING_MASK   (CFG_ISOUART_RX_RING_SIZE - 1u)

_Static_assert((CFG_ISOUART_RX_RING_SIZE & RX_RING_MASK) == 0u,
               "CFG_ISOUART_RX_RING_SIZE precisa ser potencia de 2");

static UART_HandleTypeDef *s_huart;
static volatile uint8_t    s_rx_ring[CFG_ISOUART_RX_RING_SIZE];
static uint16_t            s_rx_tail;

volatile port_isouart_debug_t port_isouart_dbg;

/** Onde o DMA vai escrever o proximo byte. */
static uint16_t rx_head(void)
{
  const uint16_t remaining = (uint16_t)__HAL_DMA_GET_COUNTER(s_huart->hdmarx);
  return (uint16_t)((CFG_ISOUART_RX_RING_SIZE - remaining) & RX_RING_MASK);
}

static uint16_t rx_available(void)
{
  return (uint16_t)((rx_head() - s_rx_tail) & RX_RING_MASK);
}

static void pop(uint8_t *buf, uint16_t n)
{
  for (uint16_t i = 0u; i < n; i++)
  {
    buf[i]    = s_rx_ring[s_rx_tail];
    s_rx_tail = (uint16_t)((s_rx_tail + 1u) & RX_RING_MASK);
  }
}

/* ------------------------------------------------------------------------- */

static void tp_flush(void)
{
  /* Descarta o eco da transacao anterior e qualquer resposta atrasada. */
  s_rx_tail = rx_head();
}

static bool tp_send(const uint8_t *buf, uint16_t len)
{
  if (HAL_UART_Transmit_DMA(s_huart, (uint8_t *)buf, len) != HAL_OK)
  {
    return false;
  }

  /* Bloqueia ate o DMA esvaziar: a origem e uma variavel local de quem chamou. */
  const uint32_t t0 = HAL_GetTick();

  while (s_huart->gState != HAL_UART_STATE_READY)
  {
    if ((HAL_GetTick() - t0) > CFG_ISOUART_TX_TIMEOUT_MS)
    {
      (void)HAL_UART_AbortTransmit(s_huart);
      return false;
    }
  }

  return true;
}

static bool tp_recv(uint8_t *buf, uint16_t len, uint32_t timeout_ms)
{
  if (len > RX_RING_MASK)
  {
    return false;   /* nao cabe sem ambiguidade entre head e tail */
  }

  const uint32_t t0 = HAL_GetTick();

  while (rx_available() < len)
  {
    if ((HAL_GetTick() - t0) > timeout_ms)
    {
      port_isouart_dbg.avail_on_timeout = rx_available();
      return false;
    }
  }

  pop(buf, len);
  return true;
}

static uint16_t tp_drain(uint8_t *buf, uint16_t max_len)
{
  uint16_t n = rx_available();

  if (n > max_len)
  {
    n = max_len;
  }

  pop(buf, n);
  return n;
}

static const tle9012_transport_t s_transport =
{
  .send       = tp_send,
  .recv       = tp_recv,
  .flush      = tp_flush,
  .delay_us   = port_time_delay_us,
  .drain      = tp_drain,
  .timeout_ms = CFG_ISOUART_TIMEOUT_MS
};

const tle9012_transport_t *port_isouart_transport(void)
{
  return &s_transport;
}

void port_isouart_recover(void)
{
  port_isouart_dbg.error_callbacks++;

  (void)HAL_UART_AbortReceive(s_huart);

  __HAL_UART_CLEAR_OREFLAG(s_huart);
  __HAL_UART_CLEAR_NEFLAG(s_huart);
  __HAL_UART_CLEAR_FEFLAG(s_huart);

  s_rx_tail = 0u;
  (void)HAL_UART_Receive_DMA(s_huart, (uint8_t *)s_rx_ring, CFG_ISOUART_RX_RING_SIZE);
}

void port_isouart_init(UART_HandleTypeDef *huart)
{
  s_huart   = huart;
  s_rx_tail = 0u;

  /* DMA circular: nao ha janela entre quadros em que um byte se perca. */
  (void)HAL_UART_Receive_DMA(s_huart, (uint8_t *)s_rx_ring, CFG_ISOUART_RX_RING_SIZE);
}

/** Erro de linha (overrun, framing, ruido) na iso UART: rearma o DMA. */
void HAL_UART_ErrorCallback(UART_HandleTypeDef *huart)
{
  if ((s_huart != NULL) && (huart->Instance == s_huart->Instance))
  {
    port_isouart_recover();
  }
}
