/**
 * @file    bms_chain.c
 * @brief   Subida e saude da cadeia de TLE9012.
 */

#include "app/bms_chain.h"
#include "app/bms_state.h"
#include "app/bms_params.h"
#include "app/bms_ntc.h"
#include "drivers/tle9012_regs.h"
#include "port/port_time.h"
#include "port/port_wdg.h"

static uint32_t s_last_retry_ms;
static uint32_t s_params_rev;

uint8_t bms_node_id(uint8_t idx)
{
  return (uint8_t)(CFG_NODE_ID_BASE + idx);
}

/* ==========================================================================
 * Limiares
 * ========================================================================== */

static uint16_t hw_ot_result(int16_t dc)
{
#if CFG_HW_OT_ENABLE
  /* O CI compara o RESULT medido (NTC em paralelo com o resistor da placa, se
   * houver) com EXT_OT_THR, na corrente I_NTC. */
  const uint32_t ntc = bms_ntc_dc_to_ohm(CFG_HW_OT_REF_TYPE, dc);
  const uint32_t r   = tle9012_apply_parallel(ntc, CFG_TEMP_R_PARALLEL_OHM);
  return tle9012_ohms_to_temp_result(r, CFG_TEMP_I_NTC, CFG_TEMP_R_SERIES_OHM);
#else
  (void)dc;
  return 0u;
#endif
}

void bms_chain_refresh_thresholds(void)
{
  bms_thresholds_t *t = &bms.chain.thr;
  const bms_params_t *p = &bms.params;

  t->ov_mv            = p->cell_ov_mv;
  t->uv_mv            = p->cell_uv_mv;
  t->hyst_mv          = p->cell_hyst_mv;
#if CFG_OPEN_LOAD_ENABLE
  t->ol_min_mv        = p->ol_min_mv;
  t->ol_max_mv        = p->ol_max_mv;
#else
  t->ol_min_mv        = 0u;   /* 0/0 desliga o diagnostico de fio aberto */
  t->ol_max_mv        = 0u;
#endif
  t->cell_ot_dc       = p->cell_ot_dc;
  t->cell_ot_clear_dc = p->cell_ot_clear_dc;
  t->cell_ut_enable   = p->cell_ut_enable;
  t->cell_ut_dc       = p->cell_ut_dc;
  t->cell_ut_clear_dc = p->cell_ut_clear_dc;
  t->link_pct         = p->link_pct;
  t->hw_ot_dc         = CFG_HW_OT_DC;
  t->hw_ot_result     = hw_ot_result(t->hw_ot_dc);

  s_params_rev = bms_params_revision();
}

static tle9012_status_t write_node_thresholds(uint8_t id)
{
  const bms_thresholds_t *t = &bms.chain.thr;

  tle9012_status_t st = tle9012_set_thresholds(id, t->uv_mv, t->ov_mv, t->ol_min_mv, t->ol_max_mv);

  if (st == TLE9012_OK)
  {
    st = tle9012_config_temp(id, CFG_TEMP_CHANNELS, CFG_TEMP_I_NTC,
                             (uint16_t)(t->hw_ot_result & 0x03FFu));
  }
  return st;
}

bool bms_chain_write_thresholds(void)
{
  bool ok = true;

  for (uint8_t i = 0u; i < CFG_CHAIN_NODES; i++)
  {
    const tle9012_status_t st = write_node_thresholds(bms_node_id(i));
    bms_chain_node_result(i, st);
    ok = ok && (st == TLE9012_OK);
  }
  return ok;
}

/* ==========================================================================
 * Saude
 * ========================================================================== */

void bms_chain_node_result(uint8_t idx, tle9012_status_t st)
{
  if (idx >= CFG_CHAIN_NODES)
  {
    return;
  }

  if (st == TLE9012_OK)
  {
    bms.chain.node_ok[idx]     = 1u;
    bms.chain.consec_fail[idx] = 0u;
    return;
  }

  bms.chain.node_ok[idx] = 0u;
  bms.chain.fail_count[idx]++;

  if (bms.chain.consec_fail[idx] < 0xFFu)
  {
    bms.chain.consec_fail[idx]++;
  }

  /* Canal morto: em vez de insistir para sempre, volta a subir a cadeia. Cobre
   * CSC sem alimentacao e watchdog do TLE9012 que zerou o NODE_ID. */
  if (bms.chain.consec_fail[idx] >= CFG_CHAIN_MAX_CONSEC_FAIL)
  {
    bms.chain.ready = 0u;
  }
}

void bms_chain_kick_all(void)
{
#if CFG_CHAIN_USE_BROADCAST
  const tle9012_status_t st = tle9012_kick_watchdog(TLE9012_BROADCAST_ID);

  /* O broadcast so confirma pelo final node: falha aqui conta para o ultimo. */
  bms_chain_node_result((uint8_t)(CFG_CHAIN_NODES - 1u), st);
#else
  for (uint8_t i = 0u; i < CFG_CHAIN_NODES; i++)
  {
    bms_chain_node_result(i, tle9012_kick_watchdog(bms_node_id(i)));
  }
#endif
}

/* ==========================================================================
 * Subida
 * ========================================================================== */

static bool fail(chain_step_t step, uint8_t node, tle9012_status_t st)
{
  bms.chain.init_fail_step   = (uint8_t)step;
  bms.chain.init_fail_node   = node;
  bms.chain.init_fail_status = (uint8_t)st;
  return false;
}

bool bms_chain_init(void)
{
  tle9012_status_t st;

  bms.chain.init_attempts++;
  bms.chain.ready     = 0u;
  bms.chain.config_ok = 0u;

  /* Todos os CIs voltam a NODE_ID = 0, inclusive os que guardaram o ID de uma
   * sessao anterior -- sem isto a cadeia nunca mais subia sozinha. */
  tle9012_reset_chain();

  /* Enderecamento: cada escrita no ID 0 pega o primeiro CI ainda sem ID, do
   * mais perto do master para o mais longe. O ultimo leva o bit de final node. */
  for (uint8_t i = 0u; i < CFG_CHAIN_NODES; i++)
  {
    const bool last = (i == (CFG_CHAIN_NODES - 1u));
    st = tle9012_assign_node_id(bms_node_id(i), last);

    if (st != TLE9012_OK)
    {
      return fail(CHAIN_STEP_ASSIGN, i, st);
    }
  }

  /* Watchdog logo depois do enderecamento: a propria subida pode demorar mais
   * que o intervalo dele, e o ID recem-dado se perderia. */
  for (uint8_t i = 0u; i < CFG_CHAIN_NODES; i++)
  {
    st = tle9012_kick_watchdog(bms_node_id(i));
    if (st != TLE9012_OK) { return fail(CHAIN_STEP_WATCHDOG, i, st); }
  }

  bms_chain_refresh_thresholds();

  for (uint8_t i = 0u; i < CFG_CHAIN_NODES; i++)
  {
    const uint8_t id = bms_node_id(i);

    st = tle9012_set_thresholds(id, bms.chain.thr.uv_mv, bms.chain.thr.ov_mv,
                                bms.chain.thr.ol_min_mv, bms.chain.thr.ol_max_mv);
    if (st != TLE9012_OK) { return fail(CHAIN_STEP_THRESHOLDS, i, st); }

    st = tle9012_set_channel_mask(id, CFG_CELL_CHANNEL_MASK);
    if (st != TLE9012_OK) { return fail(CHAIN_STEP_CHANNELS, i, st); }

    st = tle9012_config_temp(id, CFG_TEMP_CHANNELS, CFG_TEMP_I_NTC,
                             (uint16_t)(bms.chain.thr.hw_ot_result & 0x03FFu));
    if (st != TLE9012_OK) { return fail(CHAIN_STEP_TEMP, i, st); }

    st = tle9012_sync_round_robin(id);
    if (st != TLE9012_OK) { return fail(CHAIN_STEP_ROUND_ROBIN, i, st); }

    st = tle9012_set_fault_mask(id, CFG_FAULT_MASK_EMM);
    if (st != TLE9012_OK) { return fail(CHAIN_STEP_FAULT_MASK, i, st); }

    st = tle9012_set_balancing(id, 0u);
    if (st != TLE9012_OK) { return fail(CHAIN_STEP_BALANCE_OFF, i, st); }
  }

#if CFG_MEAS_USE_MULTIREAD
  st = tle9012_multiread_configure();
  if (st != TLE9012_OK) { return fail(CHAIN_STEP_MULTIREAD, 0u, st); }
#endif

  /* Deixa o round robin dar algumas voltas antes de limpar as falhas: as
   * primeiras conversoes apos ligar os NTCs acusam erro que nao e real (fontes
   * de corrente e filtros assentando). O watchdog do CI e realimentado junto. */
  const uint32_t steps = CFG_CHAIN_SETTLE_MS / CFG_CYCLE_MS;
  for (uint32_t k = 0u; k < steps; k++)
  {
    port_time_delay_ms(CFG_CYCLE_MS);
    for (uint8_t i = 0u; i < CFG_CHAIN_NODES; i++)
    {
      (void)tle9012_kick_watchdog(bms_node_id(i));
    }
  }

  /* Releitura (UM 3.1.2): a configuracao pegou em todos os nos? Inclui limpar o
   * PS_ERR_SLEEP, que fica setado depois do reset de registradores (UM 3.6.2). */
  for (uint8_t i = 0u; i < CFG_CHAIN_NODES; i++)
  {
    const uint8_t id = bms_node_id(i);
    uint16_t part = 0u;
    uint16_t conf = 0u;

    (void)tle9012_clear_all_faults(id);

    st = tle9012_read_reg(id, TLE9012_REG_PART_CONFIG, &part);
    if (st == TLE9012_OK)
    {
      st = tle9012_read_reg(id, TLE9012_REG_TEMP_CONF, &conf);
    }
    if (st != TLE9012_OK)
    {
      return fail(CHAIN_STEP_READBACK, i, st);
    }

    const uint16_t conf_expected =
        (uint16_t)(((uint16_t)CFG_TEMP_CHANNELS << TLE9012_TEMP_CONF_NR_SHIFT) |
                   ((uint16_t)CFG_TEMP_I_NTC    << TLE9012_TEMP_CONF_INTC_SHIFT) |
                   (bms.chain.thr.hw_ot_result & TLE9012_TEMP_CONF_OT_MASK));

    if ((part != CFG_CELL_CHANNEL_MASK) || ((conf & 0x7FFFu) != conf_expected))
    {
      return fail(CHAIN_STEP_READBACK, i, TLE9012_OK);
    }

    bms.chain.node_ok[i]     = 1u;
    bms.chain.consec_fail[i] = 0u;
  }

  bms.chain.init_fail_step = (uint8_t)CHAIN_STEP_NONE;
  bms.chain.config_ok      = 1u;
  bms.chain.ready          = 1u;
  bms.chain.init_ok++;
  return true;
}

void bms_chain_service(uint32_t now_ms)
{
  if (bms.chain.ready == 0u)
  {
    if ((uint32_t)(now_ms - s_last_retry_ms) >= CFG_CHAIN_RETRY_MS)
    {
      s_last_retry_ms = now_ms;
      tle9012_wakeup();
      (void)bms_chain_init();
    }
    return;
  }

  /* Parametro mudou (CAN, depurador): reaplica os limiares no CI. A injecao de
   * falha mexe em bms.chain.thr diretamente e nao passa por aqui. */
  if (bms_params_revision() != s_params_rev)
  {
    bms_chain_refresh_thresholds();
    (void)bms_chain_write_thresholds();
  }
}
