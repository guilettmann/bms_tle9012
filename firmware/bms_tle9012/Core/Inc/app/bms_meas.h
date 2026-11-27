/**
 * @file    bms_meas.h
 * @brief   Tensoes de celula de todos os nos, com validade e idade (D12, R-67):
 *          nenhuma protecao decide em cima de dado velho.
 */

#ifndef BMS_MEAS_H
#define BMS_MEAS_H

#include <stdint.h>

/** Kick do watchdog dos CIs, disparo da conversao (PBOFF = 1), espera e leitura
 *  de todos os nos. Atualiza minimo, maximo, soma e validade. */
void bms_meas_cycle(uint32_t now_ms);

/** Atualiza as idades. Chamar sempre, inclusive com a cadeia caida. */
void bms_meas_update_age(uint32_t now_ms);

#endif /* BMS_MEAS_H */
