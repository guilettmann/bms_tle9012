/**
 * @file    port_wdg.c
 * @brief   Watchdog do MCU (IWDG). Configurado e ligado pelo CubeMX (.ioc:
 *          Prescaler 32, Reload = timeout em ms, Window 4095); aqui so se le a
 *          causa do reset, congela no depurador e se alimenta.
 *
 * Sem o IWDG ativado no .ioc o modulo HAL nao existe: compila, mas sem watchdog.
 */

#include "port/port_wdg.h"
#include "config/bms_config.h"
#include "stm32g4xx_hal.h"

static uint32_t s_csr;

#ifdef HAL_IWDG_MODULE_ENABLED
extern IWDG_HandleTypeDef hiwdg;   /* main.c (CubeMX) */
#endif

void port_wdg_init(void)
{
  s_csr = RCC->CSR;
  __HAL_RCC_CLEAR_RESET_FLAGS();

#ifdef HAL_IWDG_MODULE_ENABLED
  /* Parado no breakpoint nao pode resetar a placa. */
  __HAL_DBGMCU_FREEZE_IWDG();
  (void)HAL_IWDG_Refresh(&hiwdg);
#endif
}

void port_wdg_refresh(void)
{
#ifdef HAL_IWDG_MODULE_ENABLED
  (void)HAL_IWDG_Refresh(&hiwdg);
#endif
}

bool port_wdg_was_reset_by_watchdog(void)
{
  return (s_csr & (RCC_CSR_IWDGRSTF | RCC_CSR_WWDGRSTF)) != 0u;
}

uint32_t port_wdg_reset_flags(void)
{
  return s_csr;
}
