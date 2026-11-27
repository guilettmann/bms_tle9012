/**
 * @file    port_wdg.h
 * @brief   Watchdog independente do MCU (IWDG) e causa do ultimo reset.
 */

#ifndef PORT_WDG_H
#define PORT_WDG_H

#include <stdbool.h>
#include <stdint.h>

/** Le e limpa a causa do reset, depois liga o IWDG (se CFG_IWDG_ENABLE).
 *  O IWDG fica congelado com o nucleo parado no depurador. */
void port_wdg_init(void);

/** Alimenta o IWDG. */
void port_wdg_refresh(void);

/** true se o ultimo reset foi causado pelo IWDG (firmware travou). */
bool port_wdg_was_reset_by_watchdog(void);

/** Registrador de causas de reset (RCC_CSR) lido no boot, para o depurador. */
uint32_t port_wdg_reset_flags(void);

#endif /* PORT_WDG_H */
