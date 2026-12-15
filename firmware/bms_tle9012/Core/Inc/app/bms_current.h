/**
 * @file    bms_current.h
 * @brief   Corrente do pack pelo sensor LEM HO 150-S (cfg_current.h).
 *
 * Le o ADC a cada CFG_CURRENT_PERIOD_MS, desfaz o divisor, tira o zero, converte
 * para mA, filtra e acumula a carga. Resultado em bms.cur. As falhas (sensor e
 * sobrecorrente) sao avaliadas em bms_protect com estes valores.
 */

#ifndef BMS_CURRENT_H
#define BMS_CURRENT_H

#include <stdbool.h>
#include <stdint.h>

/** Liga o ADC e mede o zero (contatores abertos no boot = corrente zero). */
void bms_current_init(void);

/** Chamar no laco rapido. */
void bms_current_service(uint32_t now_ms);

/** Le a corrente agora, sem filtro. false = sensor invalido. */
bool bms_current_read_now(int32_t *ma);

/** Carga acumulada desde o boot, em mA x ms (+ = descarga). */
int64_t bms_current_charge_mams(void);

#endif /* BMS_CURRENT_H */
