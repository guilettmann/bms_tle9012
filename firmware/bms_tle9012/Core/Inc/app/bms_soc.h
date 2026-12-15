/**
 * @file    bms_soc.h
 * @brief   SOC e resistencia interna do pack. A conta esta em soc_model.c e os
 *          dados da celula em cfg_soc.h; aqui so se liga isso as medicoes.
 *
 * Resultado em bms.soc. O SOC que interessa para o carro e o da MENOR celula: e ela
 * que chega primeiro em 2,5 V. Nenhuma protecao usa estes valores.
 */

#ifndef BMS_SOC_H
#define BMS_SOC_H

#include <stdint.h>

/** Chamar uma vez por ciclo, depois de bms_meas_cycle. */
void bms_soc_cycle(uint32_t now_ms);

#endif /* BMS_SOC_H */
