/**
 * @file    bms_protect.h
 * @brief   Deteccao: le o diagnostico dos CIs e transforma medidas e flags em
 *          CONDICOES de falha (bms_fault_set). Nao decide nada: debounce, trava e
 *          acao sao do bms_fault, pela tabela de cfg_fault.h.
 *
 * O que o proprio TLE9012 detecta continua valendo com o firmware travado (EMM,
 * D18); o firmware acrescenta histerese de retorno (D13), comparacao redundante
 * e o que o CI nao faz (subtemperatura, dado velho, comunicacao).
 */

#ifndef BMS_PROTECT_H
#define BMS_PROTECT_H

#include <stdint.h>

/** Le GEN_DIAG, CELL_UV/OV, EXT_TEMP_DIAG (e BAL_DIAG) de todos os nos. */
void bms_protect_read_diag(uint32_t now_ms);

/** Avalia todas as condicoes e as entrega ao gerenciador de falhas. */
void bms_protect_evaluate(uint32_t now_ms);

#endif /* BMS_PROTECT_H */
