/**
 * @file    cfg_timing.h
 * @brief   Periodos, timeouts e watchdogs.
 */

#ifndef CFG_TIMING_H
#define CFG_TIMING_H

#include "cfg_mode.h"

/** Ciclo principal: mede tensao, le falhas, avalia protecoes e atualiza saidas.
 *  R-81: ciclo de leitura <= 100 ms. */
#define CFG_CYCLE_MS                  100u

/** Temperatura e lida a cada N ciclos. O round robin do TLE9012 mede ate 2 NTCs
 *  por volta (UM 3.2.4), entao os 5 canais levam ~3 voltas (~300 ms).
 *  R-84: temperatura a cada <= 1 s. */
#define CFG_TEMP_EVERY_N_CYCLES       5u

/** Idade maxima de uma medicao antes de ser tratada como velha (falha DATA_STALE).
 *  Tres ciclos perdidos seguidos. */
#define CFG_MEAS_MAX_AGE_MS           (3u * CFG_CYCLE_MS)

/** Idade maxima de uma temperatura antes de o canal virar invalido. */
#define CFG_TEMP_MAX_AGE_MS           2000u

/** Falhas seguidas de comunicacao com um no antes de derrubar a cadeia e
 *  reinicializar tudo. */
#define CFG_CHAIN_MAX_CONSEC_FAIL     3u

/** Intervalo entre tentativas de subir a cadeia quando ela esta caida. */
#define CFG_CHAIN_RETRY_MS            500u

/** Espera apos configurar a cadeia, antes de limpar as falhas de partida
 *  (fontes de corrente e filtros dos NTCs assentando: 5 voltas do round robin). */
#define CFG_CHAIN_SETTLE_MS           500u

/** Leituras do PCVM_START antes de declarar a conversao travada. */
#define CFG_CONV_MAX_POLLS            100u

/** Watchdog do MCU (IWDG, configurado no .ioc: Prescaler 32 -> ~1 kHz, entao o
 *  Reload e o proprio timeout em ms). Se o laco principal travar por mais que
 *  isto, o MCU reseta. Este valor so documenta e confere o ciclo: o que vale e o
 *  Reload do .ioc, que precisa ser igual. */
#define CFG_IWDG_TIMEOUT_MS           500u

/** Pisca do LED de vida e dos LEDs de comunicacao das CSCs. */
#define CFG_LED_BLINK_MS              250u
#define CFG_CSC_LED_BLINK_MS          500u

#endif /* CFG_TIMING_H */
