/**
 * @file    bms_ntc.h
 * @brief   Conversao resistencia <-> temperatura dos NTCs (equacao Beta).
 *
 * Protecoes comparam em decimos de grau. A conversao usa ponto flutuante (o
 * Cortex-M4F tem FPU), feita uma vez por leitura e por mudanca de limiar.
 */

#ifndef BMS_NTC_H
#define BMS_NTC_H

#include <stdint.h>

/** Resistencia do NTC isolado (ohms) para decimos de grau. INT16_MIN se invalido. */
int16_t  bms_ntc_ohm_to_dc(uint8_t type, uint32_t ohm);

/** Decimos de grau para a resistencia do NTC (ohms). 0 se o tipo nao tem curva. */
uint32_t bms_ntc_dc_to_ohm(uint8_t type, int16_t dc);

#endif /* BMS_NTC_H */
