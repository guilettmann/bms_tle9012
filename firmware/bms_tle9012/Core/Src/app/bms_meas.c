/**
 * @file    bms_meas.c
 * @brief   Medicao das tensoes de celula.
 */

#include "app/bms_meas.h"
#include "app/bms_state.h"
#include "app/bms_chain.h"
#include "app/bms_current.h"

static tle9012_status_t read_node(uint8_t i, uint16_t raw[TLE9012_CHANNELS])
{
  const uint8_t id = bms_node_id(i);

  tle9012_status_t st = tle9012_wait_measurement(id, CFG_CONV_MAX_POLLS);

  /* Fim da conversao (a mesma para todos os CIs): a corrente de agora e a que
   * corresponde a estas tensoes. O SOC e a resistencia precisam do par. */
  if (i == 0u)
  {
    bms.meas.sync_valid = bms_current_read_now(&bms.meas.sync_ma) ? 1u : 0u;
  }

  if (st == TLE9012_OK)
  {
#if CFG_MEAS_USE_MULTIREAD
    st = tle9012_multiread_cells_raw(id, raw);
#else
    st = tle9012_read_cells_raw(id, CFG_CELL_CHANNEL_MASK, raw);
#endif
  }
  return st;
}

void bms_meas_cycle(uint32_t now_ms)
{
  /* Kick antes de medir: sem ele o CI dorme e o NODE_ID volta a 0 (D9). O kick
   * tambem reinicia o round robin (RR_SYNC), que mede os NTCs. */
  bms_chain_kick_all();

#if CFG_CHAIN_USE_BROADCAST
  /* Uma escrita dispara a conversao em todos os CIs ao mesmo tempo (UM 3.3.1). */
  bms_chain_node_result((uint8_t)(CFG_CHAIN_NODES - 1u),
                        tle9012_start_measurement(TLE9012_BROADCAST_ID));
#else
  for (uint8_t i = 0u; i < CFG_CHAIN_NODES; i++)
  {
    bms_chain_node_result(i, tle9012_start_measurement(bms_node_id(i)));
  }
#endif

  for (uint8_t i = 0u; i < CFG_CHAIN_NODES; i++)
  {
    uint16_t raw[TLE9012_CHANNELS] = {0};
    const tle9012_status_t st = read_node(i, raw);

    bms_chain_node_result(i, st);

    if (st != TLE9012_OK)
    {
      bms.meas.node_valid[i] = 0u;   /* mv[i] vira historico, nao medicao */
      bms.meas.fail_count++;
      continue;
    }

    bool plausible = true;

    for (uint8_t c = 0u; c < CFG_CELLS_PER_NODE; c++)
    {
      const uint16_t mv = tle9012_raw_to_mv(raw[bms_cell_channel(c)]);

      bms.meas.mv[i][c] = mv;
      plausible = plausible && (mv >= CFG_CELL_PLAUSIBLE_MIN_MV) && (mv <= CFG_CELL_PLAUSIBLE_MAX_MV);
    }

    /* Leitura implausivel (0 V num canal, 5 V cheio) nao conta como medicao boa:
     * e fio aberto ou canal ruim, e quem trata e o diagnostico de fio aberto. */
    bms.meas.node_valid[i] = plausible ? 1u : 0u;
    if (plausible)
    {
      bms.meas.node_ms[i] = now_ms;
    }
  }

  /* Estatisticas do pack, so com nos validos. */
  uint16_t vmin = 0xFFFFu;
  uint16_t vmax = 0u;
  uint32_t sum  = 0u;
  bool     all  = true;

  for (uint8_t i = 0u; i < CFG_CHAIN_NODES; i++)
  {
    if (bms.meas.node_valid[i] == 0u)
    {
      all = false;
      continue;
    }

    for (uint8_t c = 0u; c < CFG_CELLS_PER_NODE; c++)
    {
      const uint16_t mv  = bms.meas.mv[i][c];
      const uint16_t idx = (uint16_t)((i * CFG_CELLS_PER_NODE) + c);

      sum += mv;
      if (mv < vmin) { vmin = mv; bms.meas.min_idx = idx; }
      if (mv > vmax) { vmax = mv; bms.meas.max_idx = idx; }
    }
  }

  if (vmax >= vmin)
  {
    bms.meas.min_mv   = vmin;
    bms.meas.max_mv   = vmax;
    bms.meas.delta_mv = (uint16_t)(vmax - vmin);
    bms.meas.pack_mv  = sum;
  }

  if (all)
  {
    bms.meas.count++;
  }

  bms_meas_update_age(now_ms);
}

void bms_meas_update_age(uint32_t now_ms)
{
  uint32_t oldest = 0u;
  bool     valid  = (bms.chain.ready != 0u);

  for (uint8_t i = 0u; i < CFG_CHAIN_NODES; i++)
  {
    const uint32_t age = now_ms - bms.meas.node_ms[i];

    if (age > oldest)
    {
      oldest = age;
    }
    if ((bms.meas.node_valid[i] == 0u) || (age > CFG_MEAS_MAX_AGE_MS))
    {
      valid = false;
    }
  }

  bms.meas.age_ms = oldest;
  bms.meas.valid  = valid ? 1u : 0u;
}
