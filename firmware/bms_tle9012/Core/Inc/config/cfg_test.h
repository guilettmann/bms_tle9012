/**
 * @file    cfg_test.h
 * @brief   Modos de teste: injecao de falhas, forcamento de saidas e o modelo da
 *          cadeia usado no modo SIMULATION.
 *
 * Injecao de falha (R-29, R-66): cada tipo cria a CONDICAO REAL que a protecao
 * detecta pelo caminho normal (limiar movido para o outro lado da medida, CI
 * mandado dormir, ...). Nada escreve direto em flag de falha: o que reage na
 * demonstracao e o mesmo que reagiria numa falha de verdade (D15).
 *
 * Pedido de injecao: botao azul (avanca o tipo), depurador
 * (bms.test.inject_req = N, bms.test.inject_node = no) ou CAN (BMS_CAN_CMD_INJECT).
 */

#ifndef CFG_TEST_H
#define CFG_TEST_H

#include "cfg_mode.h"

/* ==========================================================================
 * Injecao de falha
 * ========================================================================== */
#define CFG_TEST_INJECT_ENABLE        1u

/** Margem usada para mover limiares para o outro lado da medida. */
#define CFG_TEST_INJECT_MARGIN_MV     200u
#define CFG_TEST_INJECT_MARGIN_DC     50     /* 5,0 C */
#define CFG_TEST_INJECT_LINK_PCT      90u    /* pack bom fica em ~100 %          */

/* ==========================================================================
 * Forcamento de saidas (teste de hardware)
 * ==========================================================================
 * bms.test.force_out = 1 (falha) / 2 (OK) / 0 (automatico)
 * bms.test.force_bal_node / force_bal_mask: liga grupos de balanceamento a mao,
 *   ignorando o algoritmo -- serve para medir cada R_BAL e PMOS.
 * bms.test.force_csc_led: acende os LEDs de todas as CSCs.
 *
 * No modo VEHICLE fica fora do binario. Forcar a saida para "OK" com falha
 * ativa so e aceito se CFG_TEST_ALLOW_UNSAFE_FORCE = 1.
 */
#if BMS_IS_VEHICLE
  #define CFG_TEST_FORCE_ENABLE       0u
#else
  #define CFG_TEST_FORCE_ENABLE       1u
#endif
#define CFG_TEST_ALLOW_UNSAFE_FORCE   0u

/* ==========================================================================
 * Modelo da cadeia (so modo SIMULATION, port_sim.c)
 * ========================================================================== */

/** Tensao inicial das celulas e o espalhamento entre elas (determinístico,
 *  para o balanceamento ter o que fazer). */
#define CFG_SIM_CELL_MV               3700u
#define CFG_SIM_CELL_SPREAD_MV        40u

/** Quanto uma celula em balanceamento perde por segundo no modelo (acelerado,
 *  para ver o algoritmo agir em minutos e nao em horas). */
#define CFG_SIM_BAL_DROP_MV_PER_S     2u

/** Resistencia inicial dos NTCs no modelo (~25 C). */
#define CFG_SIM_NTC_OHM               10000u

#endif /* CFG_TEST_H */
