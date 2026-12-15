/**
 * @file    bms_test.c
 * @brief   Injecao de falhas e forcamento de saidas. Ver bms_test.h.
 */

#include "app/bms_test.h"
#include "app/bms_state.h"
#include "app/bms_chain.h"
#include "app/bms_ntc.h"
#include "app/bms_temp.h"
#include "app/bms_fault.h"
#include "drivers/tle9012_regs.h"
#include "port/port_io.h"
#if BMS_IS_SIM
#include "port/port_sim.h"
#endif

/* Desfazer da simulacao: o que foi mexido no modelo. */
#if BMS_IS_SIM
static struct
{
  uint8_t  kind;
  uint8_t  node;
  uint8_t  ch;
  uint32_t old;
} s_undo;
#endif

/** Nome de cada tipo de injecao, na ordem de test_inject_t. */
static const char *const s_inject_name[TEST_INJECT_COUNT] =
{
  "NONE", "CELL_OV", "CELL_UV", "CELL_OT", "CELL_UT", "OPEN_WIRE",
  "TEMP_SENSOR", "COMM_LOSS", "OVERCURRENT", "FUSIBLE_LINK"
};

void bms_test_init(void)
{
  bms.test.inject_name    = s_inject_name[TEST_INJECT_NONE];
  bms.test.inject_req     = TEST_INJECT_NONE;
  bms.test.inject_active  = TEST_INJECT_NONE;
  bms.test.force_bal_node = 0xFFu;
}

#if BMS_IS_SIM
/** Primeiro canal de NTC de celula (para mexer no modelo). */
static uint8_t first_cell_ntc(void)
{
  for (uint8_t z = 0u; z < CFG_TEMP_CHANNELS; z++)
  {
    const uint8_t t = bms_temp_channel_type(z);
    if ((t == NTC_TYPE_CELL) || (t == NTC_TYPE_BENCH))
    {
      return z;
    }
  }
  return 0xFFu;
}
#endif

/* ==========================================================================
 * Restaurar
 * ========================================================================== */

static void restore(void)
{
#if BMS_IS_SIM
  switch (s_undo.kind)
  {
    case TEST_INJECT_CELL_OV:
    case TEST_INJECT_CELL_UV:      bms_sim.cell_mv[s_undo.node][s_undo.ch] = (uint16_t)s_undo.old; break;
    case TEST_INJECT_CELL_OT:
    case TEST_INJECT_CELL_UT:      bms_sim.ntc_ohm[s_undo.node][s_undo.ch] = s_undo.old;           break;
    case TEST_INJECT_OPEN_WIRE:    bms_sim.open_wire[s_undo.node] = (uint16_t)s_undo.old;          break;
    case TEST_INJECT_TEMP_SENSOR:  bms_sim.ntc_open[s_undo.node]  = (uint8_t)s_undo.old;           break;
    case TEST_INJECT_COMM_LOSS:    bms_sim.link_break_at = PORT_SIM_NO_BREAK;                       break;
    case TEST_INJECT_OVERCURRENT:  bms_sim.current_ma = (int32_t)s_undo.old;                        break;
    default:                                                                                        break;
  }
  s_undo.kind = TEST_INJECT_NONE;
#endif

  /* Limiares de volta aos parametros, no firmware e no CI. */
  bms_chain_refresh_thresholds();
  if (bms.chain.ready != 0u)
  {
    (void)bms_chain_write_thresholds();
    for (uint8_t i = 0u; i < CFG_CHAIN_NODES; i++)
    {
      (void)tle9012_clear_all_faults(bms_node_id(i));
    }
  }

  /* Estado com histerese do firmware recomeca limpo; o que ainda for real volta
   * a ser detectado no proximo ciclo. */
  for (uint8_t i = 0u; i < CFG_CHAIN_NODES; i++)
  {
    bms.fault.ov_mask[i]    = 0u;
    bms.fault.uv_mask[i]    = 0u;
    bms.fault.ot_mask[i]    = 0u;
    bms.fault.ut_mask[i]    = 0u;
    bms.fault.hw_ot_mask[i] = 0u;
  }
}

/* ==========================================================================
 * Injetar
 * ========================================================================== */

#if BMS_IS_SIM
static uint8_t apply_sim(uint8_t type, uint8_t n)
{
  const bms_thresholds_t *t = &bms.chain.thr;
  const uint8_t ch = bms_cell_channel(0u);
  const uint8_t z  = first_cell_ntc();

  s_undo.kind = type;
  s_undo.node = n;

  switch (type)
  {
    case TEST_INJECT_CELL_OV:
      s_undo.ch = ch; s_undo.old = bms_sim.cell_mv[n][ch];
      bms_sim.cell_mv[n][ch] = (uint16_t)(t->ov_mv + CFG_TEST_INJECT_MARGIN_MV);
      return TEST_STATUS_OK;

    case TEST_INJECT_CELL_UV:
      s_undo.ch = ch; s_undo.old = bms_sim.cell_mv[n][ch];
      bms_sim.cell_mv[n][ch] = (t->uv_mv > CFG_TEST_INJECT_MARGIN_MV)
                             ? (uint16_t)(t->uv_mv - CFG_TEST_INJECT_MARGIN_MV) : CFG_CELL_PLAUSIBLE_MIN_MV;
      return TEST_STATUS_OK;

    case TEST_INJECT_CELL_OT:
      if (z == 0xFFu) { return TEST_STATUS_UNSUPPORTED; }
      s_undo.ch = z; s_undo.old = bms_sim.ntc_ohm[n][z];
      bms_sim.ntc_ohm[n][z] = bms_ntc_dc_to_ohm(NTC_TYPE_CELL, (int16_t)(t->cell_ot_dc + CFG_TEST_INJECT_MARGIN_DC));
      return TEST_STATUS_OK;

    case TEST_INJECT_CELL_UT:
      if (z == 0xFFu) { return TEST_STATUS_UNSUPPORTED; }
      bms.chain.thr.cell_ut_enable = 1u;
      s_undo.ch = z; s_undo.old = bms_sim.ntc_ohm[n][z];
      bms_sim.ntc_ohm[n][z] = bms_ntc_dc_to_ohm(NTC_TYPE_CELL, (int16_t)(t->cell_ut_dc - CFG_TEST_INJECT_MARGIN_DC));
      return TEST_STATUS_OK;

    case TEST_INJECT_OPEN_WIRE:
      s_undo.old = bms_sim.open_wire[n];
      bms_sim.open_wire[n] |= (uint16_t)(1u << ch);
      return TEST_STATUS_OK;

    case TEST_INJECT_TEMP_SENSOR:
      if (z == 0xFFu) { return TEST_STATUS_UNSUPPORTED; }
      s_undo.old = bms_sim.ntc_open[n];
      bms_sim.ntc_open[n] |= (uint8_t)(1u << z);
      return TEST_STATUS_OK;

    case TEST_INJECT_COMM_LOSS:
      bms_sim.link_break_at = n;
      return TEST_STATUS_OK;

    case TEST_INJECT_OVERCURRENT:
      s_undo.old = (uint32_t)bms_sim.current_ma;
      bms_sim.current_ma = ((int32_t)bms.params.cur_dis_max_a + 20) * 1000;
      return TEST_STATUS_OK;

    case TEST_INJECT_FUSIBLE_LINK:
      bms.chain.thr.link_pct = CFG_TEST_INJECT_LINK_PCT;
      return TEST_STATUS_OK;

    default:
      s_undo.kind = TEST_INJECT_NONE;
      return TEST_STATUS_OK;
  }
}
#endif

#if !BMS_IS_SIM
static uint8_t apply_hw(uint8_t type, uint8_t n)
{
  bms_thresholds_t *t = &bms.chain.thr;

  if ((type != TEST_INJECT_NONE) && (type != TEST_INJECT_COMM_LOSS) && (bms.chain.ready == 0u))
  {
    return TEST_STATUS_COMM_ERROR;
  }

  switch (type)
  {
    case TEST_INJECT_CELL_OV:
      /* OV abaixo da menor celula: todas ficam legitimamente acima do limite. */
      if ((bms.meas.valid == 0u) ||
          (bms.meas.min_mv <= (uint16_t)(t->uv_mv + t->hyst_mv + CFG_TEST_INJECT_MARGIN_MV)))
      {
        return TEST_STATUS_NO_DATA;
      }
      t->ov_mv = (uint16_t)(bms.meas.min_mv - CFG_TEST_INJECT_MARGIN_MV);
      return bms_chain_write_thresholds() ? TEST_STATUS_OK : TEST_STATUS_COMM_ERROR;

    case TEST_INJECT_CELL_UV:
      if ((bms.meas.valid == 0u) ||
          ((uint32_t)bms.meas.max_mv + CFG_TEST_INJECT_MARGIN_MV + t->hyst_mv >= t->ov_mv))
      {
        return TEST_STATUS_NO_DATA;
      }
      t->uv_mv = (uint16_t)(bms.meas.max_mv + CFG_TEST_INJECT_MARGIN_MV);
      return bms_chain_write_thresholds() ? TEST_STATUS_OK : TEST_STATUS_COMM_ERROR;

    case TEST_INJECT_CELL_OT:
    {
      /* Firmware: limiar logo abaixo da medida. CI: EXT_OT_THR logo ACIMA do
       * RESULT medido (RESULT maior = mais frio), para o proprio CI disparar. */
      const uint16_t idx = bms.temp.cell_max_idx;
      const uint8_t  ni  = (uint8_t)(idx / TLE9012_TEMP_CHANNELS);
      const uint8_t  z   = (uint8_t)(idx % TLE9012_TEMP_CHANNELS);

      if ((bms.temp.cell_valid_count == 0u) || (ni >= CFG_CHAIN_NODES))
      {
        return TEST_STATUS_NO_DATA;
      }
      t->cell_ot_dc       = (int16_t)(bms.temp.cell_max_dc - CFG_TEST_INJECT_MARGIN_DC);
      t->cell_ot_clear_dc = (int16_t)(t->cell_ot_dc - 50);

      const uint32_t seen = tle9012_apply_parallel(bms.temp.ohm[ni][z], CFG_TEMP_R_PARALLEL_OHM);
      const uint16_t res  = tle9012_ohms_to_temp_result(seen, CFG_TEMP_I_NTC, CFG_TEMP_R_SERIES_OHM);
      const uint32_t thr  = (uint32_t)res + (res / 10u) + 1u;
      t->hw_ot_result = (uint16_t)((thr > TLE9012_TEMP_RESULT_MASK) ? TLE9012_TEMP_RESULT_MASK : thr);

      return bms_chain_write_thresholds() ? TEST_STATUS_OK : TEST_STATUS_COMM_ERROR;
    }

    case TEST_INJECT_CELL_UT:
      if (bms.temp.cell_valid_count == 0u)
      {
        return TEST_STATUS_NO_DATA;
      }
      t->cell_ut_enable   = 1u;
      t->cell_ut_dc       = (int16_t)(bms.temp.cell_min_dc + CFG_TEST_INJECT_MARGIN_DC);
      t->cell_ut_clear_dc = (int16_t)(t->cell_ut_dc + 50);
      return TEST_STATUS_OK;   /* so firmware: o CI nao tem limiar frio */

    case TEST_INJECT_OPEN_WIRE:
#if CFG_OPEN_LOAD_ENABLE
      return TEST_STATUS_UNSUPPORTED;   /* com celulas reais nao ha como abrir o fio por firmware */
#else
      /* Bancada: o divisor resistivo faz o diagnostico disparar de verdade. */
      t->ol_min_mv = CFG_OL_MIN_MV;
      t->ol_max_mv = CFG_OL_MAX_MV;
      return bms_chain_write_thresholds() ? TEST_STATUS_OK : TEST_STATUS_COMM_ERROR;
#endif

    case TEST_INJECT_TEMP_SENSOR:
    case TEST_INJECT_OVERCURRENT:   /* exigem abrir o NTC / passar corrente de verdade */
      return TEST_STATUS_UNSUPPORTED;

    case TEST_INJECT_FUSIBLE_LINK:
      /* Limite abaixo da relacao de um pack bom (~100 %). */
      t->link_pct = CFG_TEST_INJECT_LINK_PCT;
      return TEST_STATUS_OK;

    case TEST_INJECT_COMM_LOSS:
      /* O CI dorme de verdade: a comunicacao cai e a recuperacao automatica e
       * exercitada junto. */
      (void)tle9012_sleep(bms_node_id(n));
      return TEST_STATUS_OK;

    default:
      return TEST_STATUS_OK;
  }
}
#endif

static void apply(uint8_t type)
{
  const uint8_t n = (bms.test.inject_node < CFG_CHAIN_NODES) ? bms.test.inject_node : 0u;

  restore();

#if CFG_TEST_INJECT_ENABLE
  #if BMS_IS_SIM
  bms.test.inject_status = apply_sim(type, n);
  #else
  bms.test.inject_status = apply_hw(type, n);
  #endif
#else
  (void)n;
  bms.test.inject_status = (type == TEST_INJECT_NONE) ? TEST_STATUS_OK : TEST_STATUS_DISABLED;
#endif

  bms.test.inject_active = type;
  bms.test.inject_name   = (type < TEST_INJECT_COUNT) ? s_inject_name[type] : "?";

  /* Cada troca de injecao pede um reset: a falha do teste anterior, que ja nao
   * esta presente, solta; o que ainda for real continua travado (R-74). Assim
   * cada tipo aparece sozinho na demonstracao. */
  bms_fault_request_reset();
}

/* ==========================================================================
 * Servico e comandos
 * ========================================================================== */

void bms_test_service(uint32_t now_ms)
{
  (void)now_ms;

  const unsigned presses = port_io_test_button_presses();

  if (presses != 0u)
  {
    bms.test.inject_req = (uint8_t)((bms.test.inject_req + presses) % TEST_INJECT_COUNT);
  }

  if (bms.test.inject_req >= TEST_INJECT_COUNT)
  {
    bms.test.inject_req = TEST_INJECT_NONE;
  }

  if (bms.test.inject_req != bms.test.inject_active)
  {
    apply(bms.test.inject_req);
  }
}

bool bms_test_request_inject(uint8_t type, uint8_t node)
{
#if CFG_TEST_INJECT_ENABLE
  if (type >= TEST_INJECT_COUNT)
  {
    return false;
  }
  bms.test.inject_node = node;
  bms.test.inject_req  = type;
  return true;
#else
  (void)type;
  (void)node;
  return false;
#endif
}

bool bms_test_force_out(uint8_t mode)
{
#if CFG_TEST_FORCE_ENABLE
  if (mode > 2u)
  {
    return false;
  }
  bms.test.force_out = mode;
  return true;
#else
  (void)mode;
  return false;
#endif
}

bool bms_test_force_bal(uint8_t node, uint16_t mask)
{
#if CFG_TEST_FORCE_ENABLE
  bms.test.force_bal_node = node;   /* 0xFF (ou >= nos) sai do modo forcado */
  bms.test.force_bal_mask = mask;
  return true;
#else
  (void)node;
  (void)mask;
  return false;
#endif
}
