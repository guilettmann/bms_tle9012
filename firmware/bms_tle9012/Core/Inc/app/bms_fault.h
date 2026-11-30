/**
 * @file    bms_fault.h
 * @brief   Gerenciador de falhas dirigido pela tabela de cfg_fault.h.
 *
 * Quem detecta (bms_protect) so informa a CONDICAO de cada falha a cada ciclo.
 * Aqui se aplica o debounce, a trava, a prioridade e a acao (TRIP / BAL_OFF /
 * WARN). Assim a politica inteira de falhas fica numa tabela so.
 */

#ifndef BMS_FAULT_H
#define BMS_FAULT_H

#include <stdbool.h>
#include <stdint.h>
#include "app/bms_state.h"

/** Informa a condicao de uma falha neste ciclo. @p node e @p index dao o
 *  contexto (no e celula/canal; 0xFF = nao se aplica). */
void bms_fault_set(fault_id_t id, bool cond, uint8_t node, uint8_t index);

/** Aplica debounce, trava e prioridade; calcula trip e bal_inhibit. */
void bms_fault_update(uint32_t now_ms);

/** Pede reset das falhas travadas (e da saida). Ignorado para o que ainda esta
 *  com a condicao presente (R-74). */
void bms_fault_request_reset(void);

/** Texto da falha (descricao da tabela), nome curto ("CELL_OV") e acao. */
const char *bms_fault_text(fault_id_t id);
const char *bms_fault_name(fault_id_t id);
uint8_t     bms_fault_action(fault_id_t id);

#endif /* BMS_FAULT_H */
