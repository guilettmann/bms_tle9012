/**
 * @file    bms_balance.c
 * @brief   Algoritmo de balanceamento e controle termico. Ver bms_balance.h.
 */

#include "app/bms_balance.h"
#include "app/bms_state.h"
#include "app/bms_chain.h"
#include "port/port_io.h"

static uint16_t s_written_mask[CFG_CHAIN_NODES];
static uint8_t  s_written_pwm[CFG_CHAIN_NODES];

void bms_balance_init(void)
{
  bms.bal.enable = bms.params.bal_enable;
  for (uint8_t i = 0u; i < CFG_CHAIN_NODES; i++)
  {
    s_written_pwm[i] = 0xFFu;   /* forca a primeira escrita */
  }
}

void bms_balance_set_enable(bool on)
{
  bms.bal.enable = on ? 1u : 0u;
}

/** Escreve a mascara e o PWM do no. BAL_SETTINGS e rwh (o CI pode zerar por
 *  falha), entao uma mascara ligada e reescrita todo ciclo. */
static void apply(uint8_t i, uint16_t mask, uint8_t steps)
{
  const uint8_t id = bms_node_id(i);
  tle9012_status_t st = TLE9012_OK;

  if ((mask != 0u) && (steps != s_written_pwm[i]) && (steps >= 1u))
  {
    st = tle9012_set_bal_pwm(id, steps);
    if (st == TLE9012_OK)
    {
      s_written_pwm[i] = steps;
    }
  }

  if ((st == TLE9012_OK) && ((mask != 0u) || (s_written_mask[i] != 0u)))
  {
    st = tle9012_set_balancing(id, mask);
    if (st == TLE9012_OK)
    {
      s_written_mask[i] = mask;
    }
  }

  bms_chain_node_result(i, st);
  bms.bal.mask[i]      = mask;
  bms.bal.pwm_steps[i] = (mask != 0u) ? steps : 0u;
}

void bms_balance_stop_all(void)
{
  for (uint8_t i = 0u; i < CFG_CHAIN_NODES; i++)
  {
    apply(i, 0u, 0u);
  }
  bms.bal.groups_on = 0u;
  bms.bal.power_mw  = 0u;
}

/** PWM termico (passos de 12,5 %) pelo NTC de placa do no. */
static uint8_t thermal_steps(uint8_t i)
{
#if CFG_TEMP_BOARD_CH != 0xFFu
  const uint8_t bit = (uint8_t)(1u << CFG_TEMP_BOARD_CH);

  if ((bms.temp.valid[i] & bit) == 0u)
  {
    return CFG_BAL_REQUIRE_BOARD_NTC ? 0u : CFG_BAL_PWM_STEPS;   /* D40: sem NTC, 0 % */
  }
  if (bms.bal.board_cut[i] != 0u)
  {
    return 0u;
  }

  const int32_t dc    = bms.temp.dc[i][CFG_TEMP_BOARD_CH];
  const int32_t start = bms.params.board_derate_start_dc;
  const int32_t stop  = bms.params.board_derate_stop_dc;

  if (dc <= start)
  {
    return CFG_BAL_PWM_STEPS;
  }
  if ((dc >= stop) || (stop <= start))
  {
    return CFG_BAL_PWM_MIN_STEP;
  }

  const int32_t span  = (int32_t)(CFG_BAL_PWM_STEPS - CFG_BAL_PWM_MIN_STEP);
  const int32_t steps = (int32_t)CFG_BAL_PWM_STEPS - (((dc - start) * span) / (stop - start));
  return (uint8_t)steps;
#else
  (void)i;
  return CFG_BAL_PWM_STEPS;
#endif
}

void bms_balance_cycle(uint32_t now_ms)
{
  (void)now_ms;

  bms_bal_state_t *b = &bms.bal;
  uint8_t block = 0u;

  b->sdc_closed = port_io_sdc_closed(bms.out.line_fault == 0u) ? 1u : 0u;

  /* bms.params.bal_enable e so o valor de partida; quem vale e o enable em uso. */
  if (b->enable == 0u)                                     { block |= BAL_BLOCK_DISABLED; }
  if (bms.fault.bal_inhibit != 0u)                         { block |= BAL_BLOCK_FAULT; }
  if (b->sdc_closed == 0u)                                 { block |= BAL_BLOCK_SDC_OPEN; }
  if ((bms.meas.valid == 0u) || (bms.chain.ready == 0u))   { block |= BAL_BLOCK_NO_DATA; }
  if (bms.meas.min_mv < bms.params.bal_min_cell_mv)        { block |= BAL_BLOCK_LOW_CELL; }

#if CFG_TEST_FORCE_ENABLE
  /* Teste de hardware: liga a mao os grupos de um no. Respeita falha de TRIP,
   * a menos que o forcamento inseguro esteja liberado. */
  if (bms.test.force_bal_node < CFG_CHAIN_NODES)
  {
    const bool unsafe_ok = (CFG_TEST_ALLOW_UNSAFE_FORCE != 0u) || (bms.fault.trip == 0u);

    for (uint8_t i = 0u; i < CFG_CHAIN_NODES; i++)
    {
      const uint16_t m = (unsafe_ok && (i == bms.test.force_bal_node))
                       ? (uint16_t)(bms.test.force_bal_mask & CFG_CELL_CHANNEL_MASK) : 0u;
      apply(i, m, CFG_BAL_PWM_STEPS);
    }
    b->block   = BAL_BLOCK_FORCED;
    b->allowed = 0u;
    return;
  }
#endif

  b->block   = block;
  b->allowed = (block == 0u) ? 1u : 0u;

  if (b->allowed == 0u)
  {
    if (b->groups_on != 0u)
    {
      bms_balance_stop_all();
    }
    else
    {
      for (uint8_t i = 0u; i < CFG_CHAIN_NODES; i++)
      {
        if (s_written_mask[i] != 0u) { apply(i, 0u, 0u); }   /* garante tudo desligado */
      }
    }
    return;
  }

  b->target_mv = bms.meas.min_mv;
  b->groups_on = 0u;
  b->power_mw  = 0u;

  for (uint8_t i = 0u; i < CFG_CHAIN_NODES; i++)
  {
    /* --- Candidatas, da mais alta para a mais baixa --- */
    uint8_t  cand[CFG_CELLS_PER_NODE_MAX];
    uint8_t  n_cand = 0u;

    for (uint8_t c = 0u; c < CFG_CELLS_PER_NODE; c++)
    {
      const uint16_t mv    = bms.meas.mv[i][c];
      const uint16_t over  = (mv > b->target_mv) ? (uint16_t)(mv - b->target_mv) : 0u;
      const bool     is_on = (b->mask[i] & (uint16_t)(1u << bms_cell_channel(c))) != 0u;

      if ((over > bms.params.bal_start_mv) || (is_on && (over > bms.params.bal_stop_mv)))
      {
        uint8_t k = n_cand++;
        while ((k > 0u) && (bms.meas.mv[i][cand[k - 1u]] < mv))
        {
          cand[k] = cand[k - 1u];
          k--;
        }
        cand[k] = c;
      }
    }

    /* --- PWM: o menor entre o termico e o que o orcamento permite para 1 grupo --- */
    uint8_t steps = thermal_steps(i);
    b->thermal_steps[i] = steps;

    uint32_t p_group = 0u;   /* mW de um grupo a 100 % (a mais alta da lista) */
    if (n_cand > 0u)
    {
      const uint32_t mv = bms.meas.mv[i][cand[0]];
      p_group = (mv * mv) / CFG_BAL_R_MOHM;
    }

    uint32_t n_max = 0u;
    if ((steps > 0u) && (p_group > 0u))
    {
      const uint32_t budget = bms.params.bal_budget_mw;
      uint32_t steps_budget = (budget * CFG_BAL_PWM_STEPS) / p_group;   /* para 1 grupo */

      if (steps_budget < steps)
      {
        steps = (uint8_t)steps_budget;   /* 0 se o orcamento nao paga nem 12,5 % */
      }
      if (steps > 0u)
      {
        n_max = (budget * CFG_BAL_PWM_STEPS) / (p_group * steps);
      }
    }

    if (n_max > bms.params.bal_max_groups) { n_max = bms.params.bal_max_groups; }

    /* --- Escolhe as mais altas, respeitando vizinhas se configurado --- */
    uint16_t mask = 0u;
    uint8_t  n_on = 0u;

    for (uint8_t k = 0u; (k < n_cand) && (n_on < n_max); k++)
    {
      const uint8_t c = cand[k];

#if CFG_BAL_NO_ADJACENT
      const uint16_t near = (uint16_t)(((c > 0u) ? (1u << bms_cell_channel((uint8_t)(c - 1u))) : 0u) |
                                       ((c + 1u < CFG_CELLS_PER_NODE) ? (1u << bms_cell_channel((uint8_t)(c + 1u))) : 0u));
      if ((mask & near) != 0u)
      {
        continue;
      }
#endif
      mask |= (uint16_t)(1u << bms_cell_channel(c));
      n_on++;
      b->power_mw += (uint32_t)(((uint32_t)bms.meas.mv[i][c] * bms.meas.mv[i][c]) / CFG_BAL_R_MOHM)
                     * steps / CFG_BAL_PWM_STEPS;
    }

    apply(i, mask, steps);
    b->groups_on = (uint8_t)(b->groups_on + n_on);
  }
}
