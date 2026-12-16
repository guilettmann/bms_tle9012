/**
 * @file    bms_soc.c
 * @brief   Liga as medicoes do BMS ao modelo de SOC e resistencia. Ver bms_soc.h.
 */

#include "app/bms_soc.h"
#include "app/bms_state.h"
#include "app/bms_current.h"
#include "app/bms_params.h"
#include "app/soc_model.h"

#include <math.h>

#if CFG_SOC_ENABLE

static uint16_t s_ocv[SOC_OCV_POINTS];
_Static_assert(SOC_OCV_POINTS == BMS_OCV_POINTS, "Tabela OCV: mesmo numero de pontos nos parametros");

static soc_ekf_t s_ekf;
static uint8_t   s_started;
static uint32_t  s_last_ms;
static int64_t   s_last_charge;
static uint32_t  s_last_count;

static float    s_sxx;
static float    s_sxy[CFG_TOTAL_CELLS];
static float    s_r[CFG_TOTAL_CELLS];       /* ohm                                */
static float    s_dev[CFG_TOTAL_CELLS];     /* SOC da celula - SOC medio          */

/* Fusible link: dV do grupo contra dV medio, nos mesmos degraus. */
static float    s_link_xx;
static float    s_link_xy[CFG_TOTAL_CELLS];
static float    s_link_last[CFG_TOTAL_CELLS][CFG_SOC_LINK_CONFIRM];
static uint8_t  s_link_pos;
static uint8_t  s_link_ready;                /* recomecar o SOC nao apaga a suspeita de link aberto */

static uint16_t s_prev_mv[CFG_TOTAL_CELLS]; /* ciclo anterior, para os degraus    */
static int32_t  s_prev_ma;
static uint32_t s_prev_ms;
static uint8_t  s_prev_ok;

static uint16_t cell_mv(uint16_t g)
{
  return bms.meas.mv[g / CFG_CELLS_PER_NODE][g % CFG_CELLS_PER_NODE];
}

static float clampf(float v, float lo, float hi)
{
  return (v < lo) ? lo : ((v > hi) ? hi : v);
}

static uint16_t permil(float soc)
{
  return (uint16_t)((clampf(soc, 0.0f, 1.0f) * 1000.0f) + 0.5f);
}

static soc_cfg_t config(void)
{
  bms_params_ocv(&bms.params, s_ocv);

  const soc_cfg_t c =
  {
    .ocv_mv  = s_ocv,
    .cap_as  = (float)bms.params.soc_cap_mah * 3.6f,
    .r0      = (float)bms.params.soc_r0_uohm * 1e-6f,
    .r1      = (float)bms.params.soc_r1_uohm * 1e-6f,
    .r2      = (float)bms.params.soc_r2_uohm * 1e-6f,
    .tau1    = (float)bms.params.soc_tau1_ds * 0.1f,
    .tau2    = (float)bms.params.soc_tau2_ds * 0.1f,
    .i_err_a = CFG_SOC_ERR_I_A,
    .v_err_v = CFG_SOC_ERR_V,
    .r_err   = CFG_SOC_ERR_R,
    .corr_s  = CFG_SOC_ERR_CORR_S
  };
  return c;
}

static void start(const soc_cfg_t *c, float v, float i)
{
  soc_ekf_init(&s_ekf, c, v, i, CFG_SOC_ERR_START);

  s_sxx = CFG_SOC_R_PRIOR_A2;
  for (uint16_t g = 0u; g < CFG_TOTAL_CELLS; g++)
  {
    s_r[g]   = c->r0;
    s_sxy[g] = CFG_SOC_R_PRIOR_A2 * c->r0;
    s_dev[g] = soc_from_ocv(c, ((float)cell_mv(g) * 0.001f) + (i * c->r0)) - s_ekf.x[0];
  }

  if (s_link_ready == 0u)
  {
    for (uint16_t g = 0u; g < CFG_TOTAL_CELLS; g++)
    {
      s_link_xy[g] = CFG_SOC_LINK_PRIOR_V2;
      for (uint8_t k = 0u; k < CFG_SOC_LINK_CONFIRM; k++) { s_link_last[g][k] = 1.0f; }
    }
    s_link_xx    = CFG_SOC_LINK_PRIOR_V2;
    s_link_ready = 1u;
  }
  bms.soc.r_steps = 0u;
  s_prev_ok = 0u;
  s_started = 1u;
}

/** Um degrau: atualiza a relacao dV do grupo / dV medio. So vale a MENOR das ultimas
 *  relacoes, entao uma leitura ruim isolada nao abre o SDC. */
static void update_link(void)
{
  float dv_mean = 0.0f;
  for (uint16_t g = 0u; g < CFG_TOTAL_CELLS; g++)
  {
    dv_mean += (float)((int32_t)cell_mv(g) - (int32_t)s_prev_mv[g]);
  }
  dv_mean *= 0.001f / (float)CFG_TOTAL_CELLS;

  if ((dv_mean < CFG_SOC_LINK_MIN_DV) && (dv_mean > -CFG_SOC_LINK_MIN_DV))
  {
    return;
  }

  s_link_xx  = (CFG_SOC_LINK_FORGET * s_link_xx) + (dv_mean * dv_mean);
  s_link_pos = (uint8_t)((s_link_pos + 1u) % CFG_SOC_LINK_CONFIRM);

  float worst = 0.0f;
  for (uint16_t g = 0u; g < CFG_TOTAL_CELLS; g++)
  {
    const float dv = (float)((int32_t)cell_mv(g) - (int32_t)s_prev_mv[g]) * 0.001f;

    s_link_xy[g] = (CFG_SOC_LINK_FORGET * s_link_xy[g]) + (dv_mean * dv);
    s_link_last[g][s_link_pos] = s_link_xy[g] / s_link_xx;

    float lo = s_link_last[g][0];
    for (uint8_t k = 1u; k < CFG_SOC_LINK_CONFIRM; k++)
    {
      if (s_link_last[g][k] < lo) { lo = s_link_last[g][k]; }
    }
    if (lo > worst) { worst = lo; bms.soc.link_idx = g; }
  }
  bms.soc.link_max_pct = (uint16_t)((clampf(worst, 0.0f, 10.0f) * 100.0f) + 0.5f);
}

/** Resistencia de cada celula, se a corrente deu um degrau desde o ciclo anterior. */
static void update_r(uint32_t now_ms, int32_t ma)
{
  const int32_t di = ma - s_prev_ma;

  if ((s_prev_ok != 0u) && ((now_ms - s_prev_ms) <= CFG_SOC_R_MAX_GAP_MS) &&
      ((di >= CFG_SOC_R_STEP_MA) || (di <= -CFG_SOC_R_STEP_MA)))
  {
    const float di_a = (float)di * 0.001f;

    rint_begin(&s_sxx, di_a, CFG_SOC_R_FORGET);
    for (uint16_t g = 0u; g < CFG_TOTAL_CELLS; g++)
    {
      const float dv = (float)((int32_t)cell_mv(g) - (int32_t)s_prev_mv[g]) * 0.001f;
      s_r[g] = rint_cell(&s_sxy[g], s_sxx, di_a, dv, CFG_SOC_R_FORGET);
    }
    update_link();
    bms.soc.r_steps++;
  }

  for (uint16_t g = 0u; g < CFG_TOTAL_CELLS; g++) { s_prev_mv[g] = cell_mv(g); }
  s_prev_ma = ma;
  s_prev_ms = now_ms;
  s_prev_ok = 1u;
}

static float mean_r(void)
{
  float s = 0.0f;
  for (uint16_t g = 0u; g < CFG_TOTAL_CELLS; g++) { s += s_r[g]; }
  return s / (float)CFG_TOTAL_CELLS;
}

static void publish(float r_mean)
{
  float    lo = 2.0f, hi = -2.0f, r_hi = -1.0f;

  for (uint16_t g = 0u; g < CFG_TOTAL_CELLS; g++)
  {
    const float   z = s_ekf.x[0] + s_dev[g];
    const uint8_t n = (uint8_t)(g / CFG_CELLS_PER_NODE);
    const uint8_t c = (uint8_t)(g % CFG_CELLS_PER_NODE);

    bms.soc.cell_pm[n][c] = permil(z);
    bms.soc.r_uohm[n][c]  = (uint16_t)clampf(s_r[g] * 1e6f, 0.0f, 65535.0f);

    if (z < lo)         { lo = z;        bms.soc.min_idx   = g; }
    if (z > hi)         { hi = z;        bms.soc.max_idx   = g; }
    if (s_r[g] > r_hi)  { r_hi = s_r[g]; bms.soc.r_max_idx = g; }
  }

  bms.soc.mean_pm     = permil(s_ekf.x[0]);
  bms.soc.min_pm      = permil(lo);
  bms.soc.max_pm      = permil(hi);
  bms.soc.sigma_pm    = permil(sqrtf(s_ekf.P[0][0]));
  bms.soc.innov_mv    = (int16_t)(s_ekf.innov_v * 1000.0f);
  bms.soc.r_mean_uohm = (uint16_t)clampf(r_mean * 1e6f, 0.0f, 65535.0f);
  bms.soc.r_max_uohm  = (uint16_t)clampf(r_hi * 1e6f, 0.0f, 65535.0f);
}

void bms_soc_cycle(uint32_t now_ms)
{
  const soc_cfg_t c      = config();
  const int64_t   charge = bms_current_charge_mams();
  const uint32_t  dt_ms  = now_ms - s_last_ms;
  const int64_t   dq     = charge - s_last_charge;

  /* Medicao nova de TODAS as celulas neste ciclo, com cara de celula, e a corrente
   * lida no instante da conversao. */
  const bool fresh = (bms.meas.count != s_last_count) && (bms.meas.valid != 0u) &&
                     (bms.meas.min_mv >= CFG_SOC_CELL_MIN_MV) && (bms.meas.max_mv <= CFG_SOC_CELL_MAX_MV);
  const bool  i_ok = (bms.cur.valid != 0u) && (bms.meas.sync_valid != 0u);
  const float i    = (float)bms.meas.sync_ma * 0.001f;

  s_last_ms     = now_ms;
  s_last_charge = charge;
  s_last_count  = bms.meas.count;

  if (bms.soc.restart != 0u)
  {
    bms.soc.restart = 0u;
    s_started = 0u;
  }

  if (s_started == 0u)
  {
    bms.soc.valid = 0u;
    if (s_link_ready == 0u) { bms.soc.link_max_pct = 100u; }   /* sem medida ainda: pack bom */
    if (!fresh || !i_ok) { return; }
    start(&c, ((float)bms.meas.pack_mv * 0.001f) / (float)CFG_TOTAL_CELLS, i);
    publish(c.r0);
    bms.soc.valid = 1u;
    return;
  }

  if (dt_ms == 0u) { return; }

  const float dt = (float)dt_ms * 0.001f;
  const float r  = clampf(mean_r(), 0.5f * c.r0, 3.0f * c.r0);

  soc_ekf_predict(&s_ekf, &c, dt, ((float)dq * 0.001f) / (float)dt_ms, bms.cur.valid != 0u, r / c.r0);

  if (!fresh || !i_ok)
  {
    s_prev_ok = 0u;             /* degrau com buraco no meio nao serve */
    publish(mean_r());
    bms.soc.valid = bms.cur.valid;
    return;
  }

  update_r(now_ms, bms.meas.sync_ma);

  const float r_now = clampf(mean_r(), 0.5f * c.r0, 3.0f * c.r0);
  const float v     = ((float)bms.meas.pack_mv * 0.001f) / (float)CFG_TOTAL_CELLS;

  soc_ekf_correct(&s_ekf, &c, dt, v, i, r_now);

  if ((bms.meas.sync_ma < CFG_SOC_CELL_MAX_MA) && (bms.meas.sync_ma > -CFG_SOC_CELL_MAX_MA))
  {
    float slope;
    (void)soc_ocv(&c, s_ekf.x[0], &slope);
    if (slope < 0.3f) { slope = 0.3f; }     /* trecho plano: nao amplificar ruido */

    const float k = dt / CFG_SOC_CELL_TAU_S;
    for (uint16_t g = 0u; g < CFG_TOTAL_CELLS; g++)
    {
      const float dv = ((float)cell_mv(g) * 0.001f) - v + ((s_r[g] - r_now) * i);
      s_dev[g] += ((dv / slope) - s_dev[g]) * k;
    }
  }

  publish(mean_r());
  bms.soc.valid = 1u;
}

#else

void bms_soc_cycle(uint32_t now_ms)
{
  (void)now_ms;
}

#endif /* CFG_SOC_ENABLE */
