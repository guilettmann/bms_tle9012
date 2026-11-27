/**
 * @file    bms_balance.h
 * @brief   Balanceamento passivo com controle termico por CSC (D40).
 *
 * A cada ciclo, por CSC:
 *   - candidatas: celulas acima da menor do pack por mais que START (e as ja
 *     ligadas, ate cairem abaixo de STOP);
 *   - PWM termico pelo NTC de placa (100 % ate DERATE_START, cai linear ate
 *     DERATE_STOP, 0 % acima do corte);
 *   - orcamento: n x V^2 / R_BAL x PWM <= orcamento da CSC; as mais altas primeiro.
 *
 * Bloqueia tudo com: falha FA_TRIP/FA_BAL_OFF, SDC aberto (EV.8.3.3), dado
 * invalido, balanceamento desligado ou celula abaixo do minimo.
 */

#ifndef BMS_BALANCE_H
#define BMS_BALANCE_H

#include <stdbool.h>
#include <stdint.h>

/** Motivos de bloqueio (bms.bal.block, bits). */
#define BAL_BLOCK_DISABLED   0x01u
#define BAL_BLOCK_FAULT      0x02u
#define BAL_BLOCK_SDC_OPEN   0x04u
#define BAL_BLOCK_NO_DATA    0x08u
#define BAL_BLOCK_LOW_CELL   0x10u
#define BAL_BLOCK_FORCED     0x80u   /* teste: mascara forcada a mao */

void bms_balance_init(void);

/** Decide e escreve BAL_SETTINGS / BAL_PWM em cada no. */
void bms_balance_cycle(uint32_t now_ms);

/** Desliga tudo agora (escreve 0 em todos os nos). */
void bms_balance_stop_all(void);

void bms_balance_set_enable(bool on);

#endif /* BMS_BALANCE_H */
