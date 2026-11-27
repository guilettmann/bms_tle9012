/**
 * @file    port_time.h
 * @brief   Base de tempo: milissegundos (SysTick da HAL) e microssegundos (DWT).
 */

#ifndef PORT_TIME_H
#define PORT_TIME_H

#include <stdint.h>

void     port_time_init(void);
uint32_t port_time_ms(void);
void     port_time_delay_us(uint32_t us);

/** Espera em milissegundos alimentando o watchdog do MCU: inicializacoes longas
 *  (cadeia subindo, espera dos NTCs) nao podem derrubar o MCU. */
void     port_time_delay_ms(uint32_t ms);

/** true quando ja passaram @p period_ms desde *last; atualiza *last. */
static inline int port_time_elapsed(uint32_t *last, uint32_t now, uint32_t period_ms)
{
  if ((uint32_t)(now - *last) >= period_ms)
  {
    *last = now;
    return 1;
  }
  return 0;
}

#endif /* PORT_TIME_H */
