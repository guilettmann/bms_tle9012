/**
 * @file    port_wdg.c
 * @brief   IWDG do STM32G4: LSI (~32 kHz) / 32 = ~1 kHz, entao o reload e o
 *          proprio timeout em ms (ate 4095).
 */

#include "port/port_wdg.h"
#include "config/bms_config.h"
#include "stm32g4xx_hal.h"

static IWDG_HandleTypeDef s_iwdg;
static bool               s_running;
static uint32_t           s_csr;

_Static_assert(CFG_IWDG_TIMEOUT_MS <= 4095u, "IWDG com prescaler 32 vai ate ~4 s");

void port_wdg_init(void)
{
  s_csr = RCC->CSR;
  __HAL_RCC_CLEAR_RESET_FLAGS();

#if CFG_IWDG_ENABLE
  /* Parado no breakpoint nao pode resetar a placa. */
  __HAL_DBGMCU_FREEZE_IWDG();

  s_iwdg.Instance       = IWDG;
  s_iwdg.Init.Prescaler = IWDG_PRESCALER_32;
  s_iwdg.Init.Window    = IWDG_WINDOW_DISABLE;
  s_iwdg.Init.Reload    = CFG_IWDG_TIMEOUT_MS;

  s_running = (HAL_IWDG_Init(&s_iwdg) == HAL_OK);
#endif
}

void port_wdg_refresh(void)
{
  if (s_running)
  {
    (void)HAL_IWDG_Refresh(&s_iwdg);
  }
}

bool port_wdg_was_reset_by_watchdog(void)
{
  return (s_csr & (RCC_CSR_IWDGRSTF | RCC_CSR_WWDGRSTF)) != 0u;
}

uint32_t port_wdg_reset_flags(void)
{
  return s_csr;
}
