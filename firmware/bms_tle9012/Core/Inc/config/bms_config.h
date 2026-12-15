/**
 * @file    bms_config.h
 * @brief   Ponto unico de inclusao da configuracao. Os modulos incluem so isto.
 *
 * Mapa de onde mora cada coisa:
 *
 *   cfg_mode.h     modo (VEHICLE / BENCH_EVAL / SIMULATION) e versao
 *   cfg_board.h    pinos: saida de falha, LED, nSleep, entradas, CAN
 *   cfg_timing.h   ciclo, timeouts, watchdog do MCU
 *   cfg_chain.h    cadeia: numero de CSCs, canais de celula, broadcast, multiread
 *   cfg_cell.h     limites de tensao, histerese, fio aberto, desbalanceamento
 *   cfg_temp.h     NTCs: tipo por canal, curvas, limites de temperatura
 *   cfg_balance.h  balanceamento: R_BAL, alvo, orcamento, derating
 *   cfg_current.h  sensor de corrente do pack (LEM HO 150-S), escala e limites
 *   cfg_soc.h      dados da celula para o SOC e a resistencia interna
 *   cfg_fault.h    tabela de falhas (debounce, trava, acao, prioridade)
 *   cfg_can.h      mapa CAN, bit timing, comandos
 *   cfg_params.h   tabela de parametros na flash
 *   cfg_test.h     injecao de falha, forcamento de saidas, modelo de simulacao
 *
 * As verificacoes abaixo pegam configuracao incoerente na COMPILACAO, antes de
 * virar comportamento estranho em bancada.
 */

#ifndef BMS_CONFIG_H
#define BMS_CONFIG_H

#include "cfg_mode.h"
#include "cfg_board.h"
#include "cfg_timing.h"
#include "cfg_chain.h"
#include "cfg_cell.h"
#include "cfg_temp.h"
#include "cfg_balance.h"
#include "cfg_current.h"
#include "cfg_soc.h"
#include "cfg_fault.h"
#include "cfg_can.h"
#include "cfg_params.h"
#include "cfg_test.h"

/* --- Verificacoes de coerencia ------------------------------------------- */

/* Liga/desliga que nao pode sumir: macro indefinido vale 0 no #if e desligaria a
 * funcao em silencio. */
#if !defined(CFG_CURRENT_ENABLE) || !defined(CFG_OPEN_LOAD_ENABLE) || !defined(CFG_CSC_LED_ENABLE) ||     !defined(CFG_CAN_ENABLE) || !defined(CFG_TEST_FORCE_ENABLE) || !defined(CFG_TEST_INJECT_ENABLE)
#error "Um macro de liga/desliga (CFG_*_ENABLE) nao esta definido neste modo"
#endif

_Static_assert((CFG_CHAIN_NODES >= 1u) && (CFG_CHAIN_NODES <= 38u),
               "TLE9012 suporta ate 38 CIs na cadeia (DS12, p. 1)");
_Static_assert((CFG_NODE_ID_BASE >= 1u) &&
               ((CFG_NODE_ID_BASE + CFG_CHAIN_NODES) < 0x3Fu),
               "NODE_ID vai de 1 a 62; 0x3F e broadcast");
_Static_assert((CFG_CELL_CHANNEL_MASK != 0u) && ((CFG_CELL_CHANNEL_MASK & ~0x0FFFu) == 0u),
               "Mascara de canais: 12 bits, pelo menos um ativo");
_Static_assert((CFG_TEMP_CHANNELS >= 1u) && (CFG_TEMP_CHANNELS <= 5u),
               "TLE9012 tem 5 canais de NTC (TMP0..TMP4)");
_Static_assert(CFG_CELL_UV_MV < CFG_CELL_OV_MV, "UV precisa ficar abaixo de OV");
_Static_assert((CFG_CELL_HYST_MV * 2u) < (CFG_CELL_OV_MV - CFG_CELL_UV_MV),
               "Histerese maior que a faixa de operacao");
_Static_assert(CFG_CELL_OT_CLEAR_DC < CFG_CELL_OT_DC, "OT: retorno abaixo do disparo");
_Static_assert(CFG_BOARD_RESUME_DC < CFG_BOARD_CUT_DC, "Placa: religa abaixo do corte");
_Static_assert(CFG_BOARD_DERATE_START_DC <= CFG_BOARD_DERATE_STOP_DC, "Derating invertido");
_Static_assert(CFG_BAL_STOP_MV < CFG_BAL_START_MV, "Balanceamento: STOP abaixo de START");
_Static_assert(CFG_TEMP_I_NTC <= 3u, "I_NTC vai de 0 a 3");
_Static_assert(CFG_CYCLE_MS < CFG_IWDG_TIMEOUT_MS, "Ciclo maior que o watchdog do MCU");
_Static_assert((CFG_PARAMS_ADDR_B - CFG_PARAMS_ADDR_A) >= CFG_PARAMS_REGION_SIZE,
               "Copias A e B se sobrepoem");
_Static_assert((CFG_TEMP_BOARD_CH == 0xFFu) || (CFG_TEMP_BOARD_CH < CFG_TEMP_CHANNELS),
               "NTC de placa fora dos canais ativos");

_Static_assert((CFG_CURRENT_DIS_MAX_A <= CFG_CURRENT_RANGE_A) && (CFG_CURRENT_CHG_MAX_A <= CFG_CURRENT_RANGE_A),
               "Limite de corrente acima da faixa do sensor");
_Static_assert((CFG_CURRENT_SIGN == 1) || (CFG_CURRENT_SIGN == -1), "CFG_CURRENT_SIGN e +1 ou -1");

#endif /* BMS_CONFIG_H */
