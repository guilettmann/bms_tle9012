/**
 * @file    bms_chain.h
 * @brief   Cadeia de TLE9012: subida (enderecamento + configuracao), limiares em
 *          uso, saude de cada no e recuperacao automatica quando cai.
 */

#ifndef BMS_CHAIN_H
#define BMS_CHAIN_H

#include <stdbool.h>
#include <stdint.h>
#include "drivers/tle9012.h"

/** Passo em que a subida da cadeia parou (bms.chain.init_fail_step). */
typedef enum
{
  CHAIN_STEP_NONE = 0,
  CHAIN_STEP_ASSIGN,        /**< enderecar: o no nao respondeu ao ID 0            */
  CHAIN_STEP_WATCHDOG,
  CHAIN_STEP_THRESHOLDS,
  CHAIN_STEP_CHANNELS,
  CHAIN_STEP_TEMP,
  CHAIN_STEP_ROUND_ROBIN,
  CHAIN_STEP_FAULT_MASK,
  CHAIN_STEP_MULTIREAD,
  CHAIN_STEP_BALANCE_OFF,
  CHAIN_STEP_READBACK       /**< a configuracao relida nao confere               */
} chain_step_t;

/** NODE_ID do no de indice @p idx (0 = mais perto do master). */
uint8_t bms_node_id(uint8_t idx);

/** Recalcula bms.chain.thr a partir de bms.params (tira qualquer injecao). */
void bms_chain_refresh_thresholds(void);

/** Escreve os limiares em uso (UV/OV, fio aberto, OT do CI) em todos os nos. */
bool bms_chain_write_thresholds(void);

/** Sobe a cadeia inteira. Bloqueia por ~CFG_CHAIN_SETTLE_MS (alimentando o IWDG). */
bool bms_chain_init(void);

/** Chamar todo ciclo: refaz a subida quando a cadeia cai e reaplica limiares
 *  quando os parametros mudam. */
void bms_chain_service(uint32_t now_ms);

/** Registra o resultado de uma transacao com o no. Falhas seguidas derrubam a
 *  cadeia (CFG_CHAIN_MAX_CONSEC_FAIL). */
void bms_chain_node_result(uint8_t idx, tle9012_status_t st);

/** Kick do watchdog de todos os nos (broadcast ou um a um). Tambem agenda a
 *  temperatura (RR_SYNC). */
void bms_chain_kick_all(void);

#endif /* BMS_CHAIN_H */
