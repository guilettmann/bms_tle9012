/**
 * @file    cfg_cell.h
 * @brief   Limites de tensao de celula. Valores DEFAULT: a tabela de parametros
 *          na flash (bms_params) pode sobrescrever sem recompilar.
 *
 * Celula Molicel INR-18650-P28A: carga ate 4,2 V, corte de descarga em 2,5 V
 * [P28A, p. 1]. O regulamento pede ficar dentro desses limites CONSIDERANDO a
 * exatidao da medicao (EV.8.4.2), por isso os limiares ficam dentro da faixa.
 * Margem de 10 mV / 50 mV: valor inicial meu, a fechar com a exatidao levantada.
 */

#ifndef CFG_CELL_H
#define CFG_CELL_H

#include "cfg_mode.h"

#if BMS_IS_BENCH
  /* Divisor resistivo de 12,67 V em 12 celulas: ~1056 mV cada. */
  #define CFG_CELL_OV_MV            2000u
  #define CFG_CELL_UV_MV            500u
#else
  #define CFG_CELL_OV_MV            4190u   /* 4,20 V - 10 mV                    */
  #define CFG_CELL_UV_MV            2550u   /* 2,50 V + 50 mV                    */
#endif

/** Histerese de RETORNO (D13): a falha dispara no limiar exato e so sai depois
 *  de a tensao voltar esta margem para dentro. Nunca atrasa o disparo. */
#define CFG_CELL_HYST_MV            200u

/**
 * Faixa do diagnostico de fio aberto (OL_THR_MIN / OL_THR_MAX, passos de 20 mV,
 * UM Tab. 13-16). Ignorado se CFG_OPEN_LOAD_ENABLE = 0.
 *
 * Placa de avaliacao: balanceamento INTERNO, a queda e I_OL x R_F, e valem os
 * 60/220 mV do manual (UM 3.2.3, p. 53).
 *
 * Slave: PMOS EXTERNO. O teste puxa o Gn, o PMOS liga e passa a corrente do R_BAL
 * (~0,35 A) pelo fio, fusivel e trilha da tomada. Com o fio bom a queda fica em
 * dezenas a poucas centenas de mV e pode ser menor que 60 mV; com o fio aberto a
 * leitura do grupo cai mais de 1 V. Por isso o minimo fica desligado (0) e o
 * maximo em 1 V.
 * VALORES CALCULADOS: CONFIRMAR NA SLAVE MONTADA, desconectando uma tomada.
 */
#if BMS_IS_BENCH
  #define CFG_OL_MIN_MV             60u
  #define CFG_OL_MAX_MV             220u
#else
  #define CFG_OL_MIN_MV             0u
  #define CFG_OL_MAX_MV             1000u
#endif

/** Aviso de desbalanceamento: diferenca entre a maior e a menor celula do pack.
 *  So aviso (nao abre o SDC) -- ver cfg_fault.h. */
#define CFG_CELL_DELTA_WARN_MV      100u

/** Plausibilidade: tensao fora desta faixa e tratada como leitura invalida
 *  (canal ruim), nao como sobre/subtensao. */
#define CFG_CELL_PLAUSIBLE_MIN_MV   100u
#define CFG_CELL_PLAUSIBLE_MAX_MV   4900u

#endif /* CFG_CELL_H */
