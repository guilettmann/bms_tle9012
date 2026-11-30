/**
 * @file    cfg_mode.h
 * @brief   Modo de operacao do firmware. E O PRIMEIRO macro a conferir antes de gravar.
 *
 * Cada modo ajusta, nos outros cfg_*.h, so o que precisa mudar. O resto e igual
 * em todos os modos, para que o que foi testado em bancada seja o que roda no carro.
 *
 *   BMS_MODE_VEHICLE     Pack completo: 20 CSCs (5 slaves x 4), 7 grupos por CSC
 *                        nos canais 5 a 11, NTC de placa no TMP0 e de celula no
 *                        TMP1..TMP4. Testes perigosos (forcar saida em "OK")
 *                        ficam fora do binario.
 *
 *   BMS_MODE_BENCH_EVAL  Bancada com a placa de avaliacao da Infineon: 1 CSC,
 *                        12 "celulas" no divisor resistivo, open load desligado
 *                        (o divisor dispara falso), compensacao do resistor de
 *                        5,1 k em paralelo com o NTC (jumpers X40-X44 fechados).
 *
 *   BMS_MODE_SIMULATION  Sem nenhum hardware alem da Nucleo: o transporte iso UART
 *                        e trocado por um modelo da cadeia (port_sim.c) que responde
 *                        como os TLE9012 de verdade, inclusive falhas. Usa a mesma
 *                        cadeia do modo VEHICLE.
 *
 * Pode ser definido tambem pela linha de comando do compilador (-DBMS_MODE=...),
 * para ter uma configuracao de build por modo no CubeIDE.
 */

#ifndef CFG_MODE_H
#define CFG_MODE_H

#define BMS_MODE_VEHICLE      0
#define BMS_MODE_BENCH_EVAL   1
#define BMS_MODE_SIMULATION   2

#ifndef BMS_MODE
#define BMS_MODE BMS_MODE_BENCH_EVAL
//#define BMS_MODE BMS_MODE_SIMULATION
//#define BMS_MODE BMS_MODE_VEHICLE
#endif

#if (BMS_MODE != BMS_MODE_VEHICLE) && (BMS_MODE != BMS_MODE_BENCH_EVAL) && \
    (BMS_MODE != BMS_MODE_SIMULATION)
#error "BMS_MODE invalido: use BMS_MODE_VEHICLE, BMS_MODE_BENCH_EVAL ou BMS_MODE_SIMULATION"
#endif

/** Atalhos de leitura para os outros cfg_*.h. */
#define BMS_IS_VEHICLE     (BMS_MODE == BMS_MODE_VEHICLE)
#define BMS_IS_BENCH       (BMS_MODE == BMS_MODE_BENCH_EVAL)
#define BMS_IS_SIM         (BMS_MODE == BMS_MODE_SIMULATION)

/** Versao do firmware, publicada na CAN e no estado do depurador. */
#define BMS_FW_VERSION_MAJOR  2u
#define BMS_FW_VERSION_MINOR  0u
#define BMS_FW_VERSION_PATCH  0u

#endif /* CFG_MODE_H */
