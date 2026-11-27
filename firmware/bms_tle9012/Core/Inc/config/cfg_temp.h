/**
 * @file    cfg_temp.h
 * @brief   Termistores: tipo de cada canal, curvas e limites de temperatura.
 *          Limites sao DEFAULT (a tabela de parametros pode sobrescrever).
 *
 * Temperaturas em DECIMOS de grau (int16): 600 = 60,0 C.
 */

#ifndef CFG_TEMP_H
#define CFG_TEMP_H

#include "cfg_mode.h"

/* ==========================================================================
 * Tipos de sensor
 * ========================================================================== */
#define NTC_TYPE_NONE        0u   /* canal sem sensor                            */
#define NTC_TYPE_CELL        1u   /* Eaton NRNE104F3950B1F, colado nas celulas   */
#define NTC_TYPE_BOARD       2u   /* Bourns BTN06G103H3HF1T0A, no meio dos R_BAL */
#define NTC_TYPE_BENCH       3u   /* NTC MF52 da bancada (B = 3950 assumido)     */

/** Tipo de cada canal TMP0..TMP4, na ordem. */
#if BMS_IS_BENCH
  #define CFG_TEMP_CH_TYPES  { NTC_TYPE_BENCH, NTC_TYPE_NONE, NTC_TYPE_NONE, NTC_TYPE_NONE, NTC_TYPE_NONE }
#else
  /* D37: TMP0 = NTC de placa; TMP1..TMP4 = NTCs de celula. */
  #define CFG_TEMP_CH_TYPES  { NTC_TYPE_BOARD, NTC_TYPE_CELL, NTC_TYPE_CELL, NTC_TYPE_CELL, NTC_TYPE_CELL }
#endif

/** Canal do NTC de placa (controle termico do balanceamento, D40). 0xFF = nenhum. */
#if BMS_IS_BENCH
  #define CFG_TEMP_BOARD_CH  0xFFu
#else
  #define CFG_TEMP_BOARD_CH  0u
#endif

/* ==========================================================================
 * Curvas (equacao Beta). R25 em ohms, B em kelvin.
 * ==========================================================================
 * Eaton NRNE: 10 k +-1 %, B25/50 = 3950 K +-1 % [NTC, Tab. 1, p. 1]. O datasheet
 * traz tabela R-T; a equacao Beta e suficiente para limiares, mas a exatidao
 * final (EV.8.5.2) deve ser conferida contra a tabela.
 * Bourns BTN06G: 10 k +-3 %, B25/50 = 3380 K +-1 % [NTC2, p. 1-2].
 */
#define CFG_NTC_CELL_R25_OHM      10000.0f
#define CFG_NTC_CELL_BETA         3950.0f
#define CFG_NTC_BOARD_R25_OHM     10000.0f
#define CFG_NTC_BOARD_BETA        3380.0f
#define CFG_NTC_BENCH_R25_OHM     10000.0f
#define CFG_NTC_BENCH_BETA        3950.0f

/* ==========================================================================
 * Circuito de medicao
 * ========================================================================== */

/** Resistor em serie com cada NTC (R_TMP = 100 ohm, UM Tab. 3). */
#define CFG_TEMP_R_SERIES_OHM     100u

/**
 * Resistor em PARALELO com o NTC. Na placa de avaliacao, R109..R113 = 5,1 k
 * ligados pelos jumpers X40..X44 (fechados de fabrica) [SCH, folha 3]; medido
 * 5197 ohm. Na placa propria nao existe: 0 desliga a compensacao.
 */
#if BMS_IS_BENCH
  #define CFG_TEMP_R_PARALLEL_OHM 5197u
#else
  #define CFG_TEMP_R_PARALLEL_OHM 0u
#endif

/** Acima desta fracao de R_PARALLEL a compensacao nao e confiavel e o canal vira
 *  invalido (perto do limite o erro explode no frio). */
#define CFG_TEMP_TRUST_PCT        90u

/** Fonte de corrente do TLE9012 usada na comparacao de sobretemperatura do CI
 *  (TEMP_CONF.I_NTC). Precisa ser a mesma que o CI usa ao medir (INTC); 0 =
 *  ITMPz_0 (320 uA), que e a usada perto de 60 C com NTC de 10 k. */
#define CFG_TEMP_I_NTC            0u

/* ==========================================================================
 * Limites (decimos de grau)
 * ========================================================================== */

/**
 * Sobretemperatura de CELULA, no firmware. EV.8.5.2: abaixo de 60 C CONSIDERANDO
 * a exatidao, sem tolerancia na inspecao (IN.2.2.3). 55 C e valor inicial: o
 * limiar final depende da exatidao do conjunto NTC + CI, ainda a levantar.
 */
#define CFG_CELL_OT_DC            550
#define CFG_CELL_OT_CLEAR_DC      500     /* histerese de 5 C (D13)             */

/** Subtemperatura de celula, no firmware (o CI nao tem limiar frio). A P28A so
 *  carrega acima de 0 C [P28A, p. 1]. R-72, importancia 2: desligada por padrao. */
#define CFG_CELL_UT_ENABLE        0u
#define CFG_CELL_UT_DC            0
#define CFG_CELL_UT_CLEAR_DC      50

/**
 * NTC de placa (D40): reduz o PWM de balanceamento e, acima do corte, desliga.
 * Nao abre o SDC (o calor e dos R_BAL, nao das celulas).
 *   <= DERATE_START  -> ate 100 %
 *   START..STOP      -> cai linear ate o PWM minimo
 *   >= CUT           -> 0 %, religa abaixo de RESUME
 * Valores iniciais meus, a fechar no ensaio termico com o container fechado.
 */
#define CFG_BOARD_DERATE_START_DC 750
#define CFG_BOARD_DERATE_STOP_DC  900
#define CFG_BOARD_CUT_DC          900
#define CFG_BOARD_RESUME_DC       850

/**
 * Sobretemperatura do proprio TLE9012 (EXT_OT_THR, TEMP_CONF): ULTIMO RECURSO,
 * vale mesmo com o firmware travado e desliga o balanceamento no CI.
 *
 * O limiar e UM so por CI, comparado em todos os canais. Como o NTC de placa
 * opera ate 90 C (derating acima), o limiar e posto na temperatura de corte da
 * PLACA. Para os NTCs de celula (curva diferente) isso equivale a ~79 C: a
 * protecao de celula de verdade e a do firmware (CFG_CELL_OT_DC).
 * 0 desliga.
 */
#define CFG_HW_OT_ENABLE          1u
#if BMS_IS_BENCH
  #define CFG_HW_OT_REF_TYPE      NTC_TYPE_BENCH
  #define CFG_HW_OT_DC            600
#else
  #define CFG_HW_OT_REF_TYPE      NTC_TYPE_BOARD
  #define CFG_HW_OT_DC            CFG_BOARD_CUT_DC
#endif

/** Plausibilidade: fora desta faixa o canal e tratado como sensor ruim. */
#define CFG_TEMP_PLAUSIBLE_MIN_DC (-400)
#define CFG_TEMP_PLAUSIBLE_MAX_DC 1250

#endif /* CFG_TEMP_H */
