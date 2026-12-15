/**
 * @file    soc_model.c
 * @brief   Kalman estendido do SOC e minimos quadrados da resistencia. Ver soc_model.h.
 */

#include "app/soc_model.h"

#include <math.h>

#define NO_SENSOR_I_A   30.0f    /* corrente "possivel" quando o sensor esta invalido */

static float clampf(float v, float lo, float hi)
{
  return (v < lo) ? lo : ((v > hi) ? hi : v);
}

float soc_ocv(const soc_cfg_t *c, float soc, float *slope)
{
  const float pos = clampf(soc, 0.0f, 1.0f) * (float)(SOC_OCV_POINTS - 1u);
  uint32_t    k   = (uint32_t)pos;

  if (k > (SOC_OCV_POINTS - 2u)) { k = SOC_OCV_POINTS - 2u; }

  const float a = (float)c->ocv_mv[k] * 0.001f;
  const float b = (float)c->ocv_mv[k + 1u] * 0.001f;

  if (slope != 0) { *slope = (b - a) * (float)(SOC_OCV_POINTS - 1u); }
  return a + ((b - a) * (pos - (float)k));
}

float soc_from_ocv(const soc_cfg_t *c, float v)
{
  const float mv = v * 1000.0f;

  if (mv <= (float)c->ocv_mv[0])                    { return 0.0f; }
  if (mv >= (float)c->ocv_mv[SOC_OCV_POINTS - 1u])  { return 1.0f; }

  uint32_t k = 0u;
  while (mv > (float)c->ocv_mv[k + 1u]) { k++; }

  const float a = (float)c->ocv_mv[k];
  const float b = (float)c->ocv_mv[k + 1u];
  return ((float)k + ((mv - a) / (b - a))) / (float)(SOC_OCV_POINTS - 1u);
}

void soc_ekf_init(soc_ekf_t *e, const soc_cfg_t *c, float v, float i, float sigma)
{
  e->x[0] = soc_from_ocv(c, v + (i * c->r0));
  e->x[1] = 0.0f;
  e->x[2] = 0.0f;

  for (uint32_t a = 0u; a < 3u; a++)
  {
    for (uint32_t b = 0u; b < 3u; b++) { e->P[a][b] = 0.0f; }
  }
  e->P[0][0] = sigma * sigma;
  e->P[1][1] = 1e-6f;
  e->P[2][2] = 0.01f * 0.01f;    /* pode ter ligado logo depois de andar */
  e->innov_v = 0.0f;
}

void soc_ekf_predict(soc_ekf_t *e, const soc_cfg_t *c, float dt, float i, bool i_ok, float r_scale)
{
  const float f[3] = { 1.0f, expf(-dt / c->tau1), expf(-dt / c->tau2) };
  const float ii   = i_ok ? i : 0.0f;

  e->x[0] = clampf(e->x[0] - ((ii * dt) / c->cap_as), 0.0f, 1.0f);
  e->x[1] = (f[1] * e->x[1]) + (c->r1 * r_scale * (1.0f - f[1]) * ii);
  e->x[2] = (f[2] * e->x[2]) + (c->r2 * r_scale * (1.0f - f[2]) * ii);

  for (uint32_t a = 0u; a < 3u; a++)
  {
    for (uint32_t b = 0u; b < 3u; b++) { e->P[a][b] *= f[a] * f[b]; }
  }

  /* O erro de zero do sensor nao e ruido: fica igual por muito tempo. Para o
   * filtro dar o peso certo, ele entra como um passeio com memoria de corr_s. */
  const float ie  = i_ok ? c->i_err_a : NO_SENSOR_I_A;
  const float qz  = ie / c->cap_as;
  const float q1  = c->r_err * c->r1 * r_scale * ii;
  const float q2  = c->r_err * c->r2 * r_scale * ii;

  e->P[0][0] += qz * qz * c->corr_s * dt;
  e->P[1][1] += q1 * q1 * (1.0f - (f[1] * f[1]));
  e->P[2][2] += q2 * q2 * (1.0f - (f[2] * f[2]));

  if (e->P[0][0] > 0.25f) { e->P[0][0] = 0.25f; }
}

void soc_ekf_correct(soc_ekf_t *e, const soc_cfg_t *c, float dt, float v, float i, float r0)
{
  float h0;
  const float ocv = soc_ocv(c, e->x[0], &h0);
  const float y   = v - (ocv - (r0 * i) - e->x[1] - e->x[2]);
  const float er  = c->r_err * r0 * i;

  /* O mesmo erro de modelo se repete em todas as amostras dentro de corr_s: 300
   * leituras erradas do mesmo jeito valem por uma, nao por 300. */
  const float r = ((c->v_err_v * c->v_err_v) + (er * er)) * (c->corr_s / dt);

  /* H = [h0, -1, -1] */
  float ph[3];
  for (uint32_t a = 0u; a < 3u; a++)
  {
    ph[a] = (e->P[a][0] * h0) - e->P[a][1] - e->P[a][2];
  }
  const float s = (h0 * ph[0]) - ph[1] - ph[2] + r;

  for (uint32_t a = 0u; a < 3u; a++)
  {
    e->x[a] += (ph[a] / s) * y;
    for (uint32_t b = 0u; b < 3u; b++) { e->P[a][b] -= (ph[a] * ph[b]) / s; }
  }
  e->x[0]    = clampf(e->x[0], 0.0f, 1.0f);
  e->innov_v = y;
}

void rint_begin(float *sxx, float di, float lambda)
{
  *sxx = (lambda * *sxx) + (di * di);
}

float rint_cell(float *sxy, float sxx, float di, float dv, float lambda)
{
  *sxy = (lambda * *sxy) - (di * dv);
  return *sxy / sxx;
}
