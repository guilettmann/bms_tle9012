/**
 * @file    port_time.c
 * @brief   Base de tempo sobre a HAL (SysTick de 1 ms) e o contador de ciclos DWT.
 */

#include "port/port_time.h"
#include "port/port_wdg.h"
#include "stm32g4xx_hal.h"

void port_time_init(void)
{
  /* DWT->CYCCNT para atrasos em microssegundos. Precisa do TRCENA ligado. */
  CoreDebug->DEMCR |= CoreDebug_DEMCR_TRCENA_Msk;
  DWT->CYCCNT = 0u;
  DWT->CTRL  |= DWT_CTRL_CYCCNTENA_Msk;
}

uint32_t port_time_ms(void)
{
  return HAL_GetTick();
}

void port_time_delay_us(uint32_t us)
{
  const uint32_t start  = DWT->CYCCNT;
  const uint32_t cycles = us * (SystemCoreClock / 1000000u);

  while ((DWT->CYCCNT - start) < cycles)
  {
    /* espera ativa */
  }
}

void port_time_delay_ms(uint32_t ms)
{
  const uint32_t t0 = HAL_GetTick();

  while ((HAL_GetTick() - t0) < ms)
  {
    port_wdg_refresh();
  }
}
