/**
 * @file    bms_temp.c
 * @brief   Leitura e conversao dos NTCs.
 *
 * A armadilha que mais custou em bancada: TEMP_CONF.I_NTC (corrente da
 * comparacao de OT) e EXT_TEMP.INTC (corrente que o CI usou para medir) sao
 * campos diferentes. A conversao usa sempre o INTC lido junto com o RESULT.
 */

#include "app/bms_temp.h"
#include "app/bms_state.h"
#include "app/bms_chain.h"
#include "app/bms_ntc.h"

static const uint8_t s_types[TLE9012_TEMP_CHANNELS] = CFG_TEMP_CH_TYPES;

uint8_t bms_temp_channel_type(uint8_t z)
{
  return (z < CFG_TEMP_CHANNELS) ? s_types[z] : NTC_TYPE_NONE;
}

/** Converte um canal. Devolve false se a leitura nao serve. */
static bool convert(uint8_t i, uint8_t z, const tle9012_temp_raw_t *r)
{
  const uint8_t type = s_types[z];

  bms.temp.result[i][z] = r->result;
  bms.temp.intc[i][z]   = r->intc;

  if ((type == NTC_TYPE_NONE) || !r->valid || r->pd_err)
  {
    return false;   /* VALID = 0: o round robin ainda nao mediu de novo */
  }

  const uint32_t measured = tle9012_temp_raw_to_ohms(r->result, r->intc, CFG_TEMP_R_SERIES_OHM);

#if CFG_TEMP_R_PARALLEL_OHM != 0u
  /* Perto do resistor em paralelo a compensacao perde o sentido (frio). */
  if (measured >= ((CFG_TEMP_R_PARALLEL_OHM * CFG_TEMP_TRUST_PCT) / 100u))
  {
    return false;
  }
#endif

  const uint32_t ohm = tle9012_compensate_parallel(measured, CFG_TEMP_R_PARALLEL_OHM);
  const int16_t  dc  = bms_ntc_ohm_to_dc(type, ohm);

  if ((ohm == 0u) || (dc < CFG_TEMP_PLAUSIBLE_MIN_DC) || (dc > CFG_TEMP_PLAUSIBLE_MAX_DC))
  {
    return false;
  }

  bms.temp.ohm[i][z] = ohm;
  bms.temp.dc[i][z]  = dc;
  return true;
}

void bms_temp_cycle(uint32_t now_ms)
{
  for (uint8_t i = 0u; i < CFG_CHAIN_NODES; i++)
  {
    tle9012_temp_raw_t raw[TLE9012_TEMP_CHANNELS];
    const tle9012_status_t st = tle9012_read_temp_raw(bms_node_id(i), raw, CFG_TEMP_CHANNELS);

    bms_chain_node_result(i, st);

    if (st != TLE9012_OK)
    {
      bms.temp.fail_count++;
      continue;   /* os canais envelhecem e caem sozinhos em bms_temp_update_age() */
    }

    for (uint8_t z = 0u; z < CFG_TEMP_CHANNELS; z++)
    {
      if (convert(i, z, &raw[z]))
      {
        bms.temp.ms[i][z] = now_ms;
      }
    }
  }

  bms.temp.count++;
  bms_temp_update_age(now_ms);
}

void bms_temp_update_age(uint32_t now_ms)
{
  int16_t  cmax = INT16_MIN;
  int16_t  cmin = INT16_MAX;
  int16_t  bmax = INT16_MIN;
  uint8_t  n    = 0u;

  for (uint8_t i = 0u; i < CFG_CHAIN_NODES; i++)
  {
    uint8_t valid = 0u;

    for (uint8_t z = 0u; z < CFG_TEMP_CHANNELS; z++)
    {
      const bool fresh = (bms.temp.ms[i][z] != 0u) &&
                         ((uint32_t)(now_ms - bms.temp.ms[i][z]) <= CFG_TEMP_MAX_AGE_MS);

      if (!fresh || (s_types[z] == NTC_TYPE_NONE))
      {
        continue;
      }

      valid |= (uint8_t)(1u << z);
      const int16_t dc = bms.temp.dc[i][z];

      if (s_types[z] == NTC_TYPE_BOARD)
      {
        if (dc > bmax) { bmax = dc; }
      }
      else
      {
        n++;
        if (dc > cmax) { cmax = dc; bms.temp.cell_max_idx = (uint16_t)((i * TLE9012_TEMP_CHANNELS) + z); }
        if (dc < cmin) { cmin = dc; }
      }
    }

    bms.temp.valid[i] = valid;
  }

  bms.temp.cell_max_dc      = cmax;
  bms.temp.cell_min_dc      = cmin;
  bms.temp.board_max_dc     = bmax;
  bms.temp.cell_valid_count = n;
}
