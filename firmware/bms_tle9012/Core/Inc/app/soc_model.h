/**
 * @file    soc_model.h
 * @brief   SOC e resistencia interna: so a conta, sem nada do STM32 nem do BMS,
 *          para o mesmo arquivo rodar no PC contra um modelo de bateria.
 *
 * Modelo do grupo (celulas em paralelo), corrente I positiva = descarga:
 *
 *   V = OCV(soc) - R0 x I - V1 - V2
 *   V1: ramo rapido (R1, tau1, dezenas de s)   V2: ramo lento (R2, tau2, minutos)
 *
 * SOC: filtro de Kalman estendido na celula MEDIA do pack. A corrente integrada
 * move o SOC; a tensao corrige devagar o que a integral erra (zero do sensor,
 * partida desconhecida). Cada celula tem so um desvio em relacao a media.
 *
 * Resistencia: minimos quadrados recursivos nos degraus de corrente entre dois
 * ciclos (dV = -R x dI), celula a celula. E a resistencia "de 100 ms", e inclui a
 * solda e o barramento do grupo: solda ruim aparece aqui.
 */

#ifndef SOC_MODEL_H
#define SOC_MODEL_H

#include <stdbool.h>
#include <stdint.h>

#define SOC_OCV_POINTS   21u     /* 0, 5, 10 ... 100 % */

typedef struct
{
  const uint16_t *ocv_mv;        /* SOC_OCV_POINTS valores crescentes, de 0 a 100 % */
  float cap_as;                  /* capacidade do grupo, em A.s                     */
  float r0, r1, r2;              /* ohm, do grupo                                   */
  float tau1, tau2;              /* s                                               */
  float i_err_a;                 /* erro tipico da corrente (zero do sensor)        */
  float v_err_v;                 /* erro tipico do modelo em repouso (OCV, sensor)  */
  float r_err;                   /* erro tipico da resistencia (fracao)             */
  float corr_s;                  /* por quanto tempo esses erros ficam iguais       */
} soc_cfg_t;

typedef struct
{
  float x[3];                    /* soc (0..1), V1, V2 */
  float P[3][3];
  float innov_v;                 /* tensao medida - prevista */
} soc_ekf_t;

/** Tensao de repouso e inclinacao dV/dsoc (V por 1,0 de SOC). */
float soc_ocv(const soc_cfg_t *c, float soc, float *slope);
/** SOC de uma tensao de repouso. */
float soc_from_ocv(const soc_cfg_t *c, float v);

/** Parte da tensao. @p sigma: duvida inicial do SOC (0,1 = 10 %). */
void soc_ekf_init(soc_ekf_t *e, const soc_cfg_t *c, float v, float i, float sigma);

/** Anda dt com a corrente media @p i. @p i_ok = false: sem sensor, so cresce a duvida. */
void soc_ekf_predict(soc_ekf_t *e, const soc_cfg_t *c, float dt, float i, bool i_ok, float r_scale);

/** Corrige com a tensao media @p v e a corrente @p i do MESMO instante. @p r0: resistencia em uso. */
void soc_ekf_correct(soc_ekf_t *e, const soc_cfg_t *c, float dt, float v, float i, float r0);

/** Um degrau de corrente. @p sxy: um acumulador por celula; @p sxx: um para todas. */
void  rint_begin(float *sxx, float di, float lambda);
float rint_cell(float *sxy, float sxx, float di, float dv, float lambda);

#endif /* SOC_MODEL_H */
