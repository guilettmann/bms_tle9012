/**
 * @file    cfg_chain.h
 * @brief   Topologia da cadeia iso UART e o que cada TLE9012 mede.
 */

#ifndef CFG_CHAIN_H
#define CFG_CHAIN_H

#include "cfg_mode.h"

/* ==========================================================================
 * Topologia
 * ========================================================================== */
#if BMS_IS_BENCH
  #define CFG_CHAIN_NODES             1u      /* uma placa de avaliacao          */
  #define CFG_CELL_CHANNEL_MASK       0x0FFFu /* 12 celulas no divisor           */
  #define CFG_TEMP_CHANNELS           1u      /* so o TMP0 tem NTC na bancada    */
#else
  #define CFG_CHAIN_NODES             20u     /* 5 slaves x 4 CSCs (D26, D27)    */
  #define CFG_CELL_CHANNEL_MASK       0x0FE0u /* 7 grupos nos canais 5..11 (D29) */
  #define CFG_TEMP_CHANNELS           5u      /* TMP0 placa + TMP1..4 celula     */
#endif

/** CSCs por slave: usado so para numerar slave/CSC na CAN e no depurador. */
#define CFG_CSC_PER_SLAVE             4u

/** Canais de tensao do TLE9012 (fixo pelo CI). */
#define CFG_CHANNELS_PER_IC           12u

/** Celulas por no: numero de bits em CFG_CELL_CHANNEL_MASK. */
#define CFG_CELLS_PER_NODE            ((uint8_t)__builtin_popcount(CFG_CELL_CHANNEL_MASK))

/** Maximo de celulas por no, para dimensionar vetores (todos os canais). */
#define CFG_CELLS_PER_NODE_MAX        12u

/** Total de celulas (grupos) no pack. */
#define CFG_TOTAL_CELLS               (CFG_CHAIN_NODES * CFG_CELLS_PER_NODE)

/* ==========================================================================
 * Comunicacao
 * ========================================================================== */

/** Primeiro NODE_ID atribuido. Os nos ficam em ID = base + indice. */
#define CFG_NODE_ID_BASE              1u

/** Kick do watchdog do TLE9012 e disparo da medicao por broadcast: um comando
 *  para a cadeia toda. 0 = um comando por no. */
#define CFG_CHAIN_USE_BROADCAST       1u

/** Leitura das tensoes por multiread (uma transacao por no). 0 = 12 leituras
 *  simples por no. O formato da rajada foi levantado em bancada com 12 canais
 *  ativos; com PART_CONFIG = 0x0FE0 ainda nao foi verificado -- se der timeout
 *  ou CRC com o pack real, desligar aqui. */
#define CFG_MEAS_USE_MULTIREAD        1u

/**
 * Diagnostico de fio aberto (open load) do TLE9012. Com o divisor resistivo da
 * placa de avaliacao ele dispara falso (UM 1.1.2), entao fica desligado na
 * bancada. Com celulas reais ele e o que detecta fusivel de sensoriamento aberto
 * (EV.8.3.4b, R-18).
 */
#if BMS_IS_BENCH
  #define CFG_OPEN_LOAD_ENABLE        0u
#else
  #define CFG_OPEN_LOAD_ENABLE        1u
#endif

/**
 * Todas as falhas do TLE9012 geram o EMM, que sobe pela iso UART ate o TLE9015
 * (ERRQ / ERR_loc_out): caminho de protecao que nao depende do firmware (D18).
 * Valor do FAULT_MASK (0x0A); 0xFFC0 = todas, com ERR_PIN = 0 (EMM ativo).
 */
#define CFG_FAULT_MASK_EMM            0xFFC0u

/* ==========================================================================
 * LED de comunicacao das CSCs (D44)
 * ==========================================================================
 * LED no pino PWM0 de cada TLE9012, usado como saida pelo registrador GPIO.
 * Pisca so enquanto aquela CSC responde com CRC certo. A placa de avaliacao nao
 * tem esse LED.
 */
#if BMS_IS_BENCH
  #define CFG_CSC_LED_ENABLE          0u
#else
  #define CFG_CSC_LED_ENABLE          1u
#endif

#endif /* CFG_CHAIN_H */
