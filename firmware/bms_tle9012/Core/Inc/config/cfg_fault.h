/**
 * @file    cfg_fault.h
 * @brief   Tabela de falhas: o que existe, como confirma, se trava e o que faz.
 *
 * Para criar uma falha nova: uma linha aqui e a condicao em bms_protect.c.
 * O resto (debounce, trava, prioridade, saida, CAN, depurador) sai desta tabela.
 *
 * Colunas:
 *   ID       nome curto; vira FAULT_<ID> no enum fault_id_t
 *   EN       1 = avaliada; 0 = ignorada (a condicao continua visivel no estado)
 *   SET_MS   tempo que a condicao precisa durar para a falha confirmar
 *   CLR_MS   tempo que a condicao precisa sumir para a falha sair
 *   LATCH    1 = depois de confirmada, so sai com reset (botao, CAN, depurador)
 *   ACTION   FA_TRIP     -> saida de falha em ALTO (abre o SDC) e desliga o balanceamento
 *            FA_BAL_OFF  -> so desliga o balanceamento
 *            FA_WARN     -> so sinaliza (CAN, LED, depurador)
 *
 * A ORDEM DAS LINHAS E A PRIORIDADE: a primeira ativa e a que aparece como
 * "falha principal". Sem comunicacao, nenhuma outra protecao vale -- por isso
 * ela vem primeiro.
 *
 * R-70: reacao a falha <= 500 ms. Os SET_MS das falhas de seguranca somados ao
 * ciclo (100 ms) ficam abaixo disso.
 */

#ifndef CFG_FAULT_H
#define CFG_FAULT_H

#include "cfg_mode.h"

#define FA_WARN      0u
#define FA_BAL_OFF   1u
#define FA_TRIP      2u

/** NTC aberto/em curto/sem leitura. Na bancada o NTC pode nao estar ligado em
 *  todas as placas de avaliacao, entao a falha fica desligada nesse modo; a
 *  condicao continua visivel em bms.fault.cond[FAULT_TEMP_SENSOR]. No carro e
 *  na simulacao ela e obrigatoria (EV.8.3.4d). */
#if BMS_IS_BENCH
  #define CFG_FAULT_TEMP_SENSOR_EN  0u
#else
  #define CFG_FAULT_TEMP_SENSOR_EN  1u
#endif

/*        ID            EN  SET_MS CLR_MS LATCH ACTION      descricao                              */
#define BMS_FAULT_TABLE(X) \
  X(COMM_LOSS,          1u,    0u,    0u,  1u, FA_TRIP,    "Perda de comunicacao com a cadeia")    \
  X(DATA_STALE,         1u,    0u,    0u,  1u, FA_TRIP,    "Medicao velha ou ausente")             \
  X(CHAIN_CONFIG,       1u,    0u,    0u,  1u, FA_TRIP,    "Configuracao do TLE9012 nao confere")  \
  X(CELL_OV,            1u,    0u,    0u,  1u, FA_TRIP,    "Sobretensao de celula")                \
  X(CELL_UV,            1u,    0u,    0u,  1u, FA_TRIP,    "Subtensao de celula")                  \
  X(PACK_OVERCURRENT,   1u,  500u,    0u,  1u, FA_TRIP,    "Corrente do pack acima do limite")     \
  X(CELL_OT,            1u,    0u,    0u,  1u, FA_TRIP,    "Sobretemperatura de celula")           \
  X(TEMP_HW_OT,         1u,    0u,    0u,  1u, FA_TRIP,    "Sobretemperatura detectada pelo CI")   \
  X(OPEN_WIRE,          1u,  200u,    0u,  1u, FA_TRIP,    "Fio de celula aberto (fusivel)")       \
  X(FUSIBLE_LINK,       1u,    0u,    0u,  1u, FA_TRIP,    "Fusible link aberto (resistencia do grupo alta)") \
  X(TEMP_SENSOR,        CFG_FAULT_TEMP_SENSOR_EN, 1000u,    0u,  1u, FA_TRIP,    "NTC de celula aberto, em curto ou sem leitura") \
  X(CELL_UT,            1u,    0u,    0u,  1u, FA_TRIP,    "Subtemperatura de celula")             \
  X(IC_INT_OT,          1u,    0u,    0u,  1u, FA_TRIP,    "Sobretemperatura interna do TLE9012")  \
  X(IC_ADC,             1u,    0u,    0u,  1u, FA_TRIP,    "Erro de ADC do TLE9012")               \
  X(IC_INTERNAL,        1u,    0u,    0u,  1u, FA_TRIP,    "Erro interno do TLE9012")              \
  X(IC_REG_CRC,         1u,    0u,    0u,  1u, FA_TRIP,    "Erro de CRC de registrador do TLE9012") \
  X(CHAIN_HW_ERR,       CFG_ERR_EXT_ENABLE, 200u, 0u, 1u, FA_TRIP, "Erro na cadeia pelo pino ERR do TLE9015") \
  X(BOARD_OT,           1u,    0u, 5000u,  0u, FA_BAL_OFF, "Placa quente: balanceamento cortado")  \
  X(BOARD_NTC,          1u, 1000u,    0u,  0u, FA_BAL_OFF, "NTC de placa sem leitura valida")      \
  X(BAL_OVERCURRENT,    1u,    0u,    0u,  1u, FA_BAL_OFF, "Sobrecorrente de balanceamento")       \
  X(BAL_UNDERCURRENT,   1u,    0u,    0u,  0u, FA_WARN,    "Subcorrente de balanceamento")         \
  X(CELL_DELTA,         1u, 5000u, 5000u,  0u, FA_WARN,    "Desbalanceamento acima do aviso")      \
  X(IC_PS_SLEEP,        1u,    0u,    0u,  0u, FA_WARN,    "PS_ERR_SLEEP do TLE9012")              \
  X(TLE9015_ERR,        CFG_ERR_LOC_ENABLE, 200u, 1000u, 0u, FA_WARN, "Erro local do TLE9015 (pino ERR_loc)") \
  X(CURRENT_SENSOR,     1u,  500u, 1000u,  0u, FA_WARN,    "Sensor de corrente fora da faixa ou sem zero") \
  X(PARAMS_DEFAULT,     1u,    0u,    0u,  0u, FA_WARN,    "Parametros da flash invalidos: usando default") \
  X(MCU_RESET,          1u,    0u,    0u,  1u, FA_WARN,    "MCU reiniciou pelo watchdog")          \
  X(CAN_BUS,            1u, 1000u, 1000u,  0u, FA_WARN,    "CAN em bus-off ou sem confirmacao")

/**
 * Falhas que acontecem antes da primeira medicao completa (cadeia subindo,
 * dado ainda inexistente) NAO travam: a saida de falha fica em alto, mas solta
 * sozinha quando o sistema fica pronto. Sem isto, todo liga-desliga exigiria um
 * reset manual alem do da placa auxiliar.
 */
#define CFG_FAULT_NO_LATCH_BEFORE_READY   1u

/**
 * Trava da SAIDA de falha (D17): uma vez em alto por FA_TRIP, so volta a baixo
 * com reset, mesmo que a falha suma. 0 = a saida segue a falha.
 * O reset e ignorado enquanto houver falha ativa (R-74).
 */
#define CFG_FAULT_OUTPUT_LATCH            1u

/**
 * Os flags de erro do TLE9012 sao limpos todo ciclo depois de lidos, e o CI os
 * acende de novo enquanto a causa existir (o round robin repete o diagnostico a
 * cada volta). Para a condicao nao piscar entre uma volta e outra, cada flag
 * visto vale por este tempo.
 */
#define CFG_FAULT_IC_HOLD_MS              1000u

#endif /* CFG_FAULT_H */
