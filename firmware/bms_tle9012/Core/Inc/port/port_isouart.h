/**
 * @file    port_isouart.h
 * @brief   Transporte iso UART real (STM32G4, USART + DMA) para o driver TLE9012.
 *
 * TX por DMA normal (bytes colados) e RX por DMA circular que nunca para, para
 * nao perder a resposta que chega logo depois do eco (D7). Trocar este arquivo
 * (e so ele) leva o driver para outro MCU.
 */

#ifndef PORT_ISOUART_H
#define PORT_ISOUART_H

#include "stm32g4xx_hal.h"
#include "drivers/tle9012.h"

/** Diagnostico para o depurador quando o link nao sobe:
 *  avail_on_timeout = 0 -> nada voltou nem o eco (fiacao/R_UART);
 *  parcial -> eco chega, escravo nao responde (alimentacao, VIO, ligacao cruzada). */
typedef struct
{
  uint16_t avail_on_timeout;
  uint32_t error_callbacks;
} port_isouart_debug_t;

extern volatile port_isouart_debug_t port_isouart_dbg;

/** Arma a recepcao circular. @p huart ja inicializado pelo CubeMX. */
void port_isouart_init(UART_HandleTypeDef *huart);

const tle9012_transport_t *port_isouart_transport(void);

/** Rearma a recepcao apos erro de linha. Chamar de HAL_UART_ErrorCallback:
 *  sem isso um unico overrun derruba o DMA circular em definitivo. */
void port_isouart_recover(void);

#endif /* PORT_ISOUART_H */
