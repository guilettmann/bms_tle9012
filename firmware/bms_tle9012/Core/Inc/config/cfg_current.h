/**
 * @file    cfg_current.h
 * @brief   Sensor de corrente do pack: LEM HO 150-S-0100 e o condicionamento.
 *
 * Sensor [HO, p. 7]: Uout = Uref + S x I, com Uref = 2,5 V (2,48 a 2,52 V) e
 * S = 5,333 mV/A (800 mV em 150 A); faixa de medida +-375 A (Uout de 0,5 a 4,5 V).
 * A saida do sensor com EEPROM em erro vai a 0 V [HO, nota 2, p. 7].
 *
 * Condicionamento (mesmo circuito da Lovelace): divisor R_TOP / R_BOTTOM
 * (10 k / 20 k = 2/3) seguido de seguidor de tensao, para caber no ADC de 3,3 V.
 * No ADC: 0,33 a 3,0 V; zero de corrente em ~1,67 V; ~0,23 A por LSB de 12 bits.
 *
 * Convencao de sinal: corrente POSITIVA = DESCARGA (saindo do pack).
 */

#ifndef CFG_CURRENT_H
#define CFG_CURRENT_H

#include "cfg_mode.h"

/** 1 = le o sensor de corrente (em todos os modos). 0 = desliga a leitura, as
 *  falhas de corrente e o quadro CAN 0x605 -- use 0 se o pino A0 ficar solto. */
#define CFG_CURRENT_ENABLE          1u

/* --- Sensor --- */
#define CFG_CURRENT_SENS_UV_PER_A   5333      /* S, em uV/A (800 mV / 150 A)      */
#define CFG_CURRENT_UREF_UV         2500000   /* zero nominal, em uV              */
#define CFG_CURRENT_RANGE_A         375       /* faixa de medida do sensor        */

/** Inverte o sinal se o sensor estiver montado ao contrario da seta. */
#define CFG_CURRENT_SIGN            (+1)

/** Fora desta faixa de tensao na SAIDA do sensor a leitura e invalida (sensor
 *  desligado, cabo solto, EEPROM em erro forca 0 V). */
#define CFG_CURRENT_VALID_MIN_MV    400u
#define CFG_CURRENT_VALID_MAX_MV    4600u

/* --- ADC --- */
/** A referencia do ADC (Vref+ = VDDA, JP8 em 2-3) e medida o tempo todo pelo
 *  VREFINT do chip, entao o erro do regulador nao entra na corrente. Sobra o da
 *  calibracao de fabrica: 3,0 V +-10 mV, ou +-0,33 % [stm32g4xx_ll_adc.h].
 *  Fora da faixa abaixo a leitura e invalida (falha CURRENT_SENSOR). */
#define CFG_CURRENT_VDDA_MIN_MV     2900u
#define CFG_CURRENT_VDDA_MAX_MV     3600u

/* --- Condicionamento --- */
#define CFG_CURRENT_DIV_R_TOP_OHM     10000u  /* R5 */
#define CFG_CURRENT_DIV_R_BOTTOM_OHM  20000u  /* R6 */

/* --- Amostragem --- */
/** Leitura a cada N ms (no laco rapido). Com o oversampling x16 do ADC, cada
 *  leitura ja e uma media de 16 conversoes. */
#define CFG_CURRENT_PERIOD_MS       10u
/** Filtro exponencial: novo = antigo + (amostra - antigo) / 2^SHIFT.
 *  SHIFT = 3 -> constante de tempo de ~8 amostras (~80 ms). */
#define CFG_CURRENT_FILTER_SHIFT    3u

/* --- Zero automatico no boot --- */
/**
 * O zero do sensor varia +-20 mV de fabrica (Uref) [HO, p. 7]: +-3,75 A. No boot
 * os contatores estao abertos (corrente zero), entao o firmware mede o zero ali.
 * Se o MCU reiniciar com corrente passando, a medida cai fora da janela abaixo e
 * o firmware fica com o zero nominal, em vez de "zerar" uma corrente real.
 */
#define CFG_CURRENT_ZERO_SAMPLES    64u
#define CFG_CURRENT_ZERO_WINDOW_UV  40000     /* +-40 mV do nominal (~7,5 A)      */

/* --- Limites (defaults; parametros alteraveis pela CAN) --- */
/** P28A: descarga maxima 35 A e carga maxima 8,4 A por celula [P28A, p. 1];
 *  em 3P, 105 A e 25 A no pack. */
#define CFG_CURRENT_DIS_MAX_A       105u
#define CFG_CURRENT_CHG_MAX_A       25u

#endif /* CFG_CURRENT_H */
