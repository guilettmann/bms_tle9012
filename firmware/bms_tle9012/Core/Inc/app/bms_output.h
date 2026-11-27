/**
 * @file    bms_output.h
 * @brief   Saida de falha para a placa auxiliar do SDC, LED de vida e LEDs de
 *          comunicacao das CSCs.
 *
 * Linha de falha (cfg_board.h): 0 V = OK, ALTA = FALHA. Vai a alto com qualquer
 * falha FA_TRIP e, com CFG_FAULT_OUTPUT_LATCH, fica alta ate um reset feito sem
 * falha ativa (R-26, R-74). Reset: entrada fisica, CAN, ou bms.fault.reset_request.
 */

#ifndef BMS_OUTPUT_H
#define BMS_OUTPUT_H

#include <stdint.h>

void bms_output_init(void);

/** Atualiza a linha de falha e o LED. Chamar todo ciclo, depois de bms_fault_update. */
void bms_output_update(uint32_t now_ms);

/** LEDs de comunicacao das CSCs (pino PWM0 de cada TLE9012). */
void bms_output_csc_leds(uint32_t now_ms);

/** LED de vida: chamado no laco rapido para piscar em ritmo constante. */
void bms_output_led(uint32_t now_ms);

#endif /* BMS_OUTPUT_H */
