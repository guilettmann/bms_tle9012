/**
 * @file    bms_protect.c
 * @brief   Condicoes de falha a partir das medidas e dos flags dos TLE9012.
 */

#include "app/bms_protect.h"
#include "app/bms_state.h"
#include "app/bms_fault.h"
#include "app/bms_chain.h"
#include "app/bms_temp.h"
#include "drivers/tle9012_regs.h"
#include "port/port_wdg.h"
#include "port/port_io.h"

#include <stddef.h>

#define NO_CTX  0xFFu

/** Ultima vez que cada bit de erro do GEN_DIAG foi visto, por no. */
static uint32_t s_gen_seen_ms[CFG_CHAIN_NODES][16];
/** Ultima vez que NTC aberto/curto foi visto, por no e canal. */
static uint32_t s_ntc_err_ms[CFG_CHAIN_NODES][TLE9012_TEMP_CHANNELS];
static uint16_t s_bal_oc[CFG_CHAIN_NODES];
static uint16_t s_bal_uc[CFG_CHAIN_NODES];
static uint8_t  s_mcu_reset_reported;

/** Celula (0..cells-1) de um canal, ou 0xFF se o canal nao e de celula. */
static uint8_t channel_cell(uint8_t ch)
{
  for (uint8_t c = 0u; c < CFG_CELLS_PER_NODE; c++)
  {
    if (bms_cell_channel(c) == ch)
    {
      return c;
    }
  }
  return 0xFFu;
}

static bool recent(uint32_t seen_ms, uint32_t now_ms)
{
  return (seen_ms != 0u) && ((uint32_t)(now_ms - seen_ms) < CFG_FAULT_IC_HOLD_MS);
}

/* ==========================================================================
 * Leitura do diagnostico
 * ========================================================================== */

void bms_protect_read_diag(uint32_t now_ms)
{
  for (uint8_t i = 0u; i < CFG_CHAIN_NODES; i++)
  {
    const uint8_t id = bms_node_id(i);
    tle9012_diag_t d;

    const tle9012_status_t st = tle9012_read_diag(id, &d);
    bms.fault.diag_status = (uint8_t)st;
    bms_chain_node_result(i, st);

    if (st != TLE9012_OK)
    {
      continue;
    }

    bms.fault.gen_diag[i] = d.gen_diag;
    bms.fault.ext_diag[i] = d.ext_temp_diag;
    s_bal_oc[i] = d.bal_oc;
    s_bal_uc[i] = d.bal_uc;

    for (uint8_t b = 5u; b < 16u; b++)
    {
      if ((d.gen_diag & (uint16_t)(1u << b)) != 0u)
      {
        s_gen_seen_ms[i][b] = now_ms;
      }
    }

    for (uint8_t z = 0u; z < CFG_TEMP_CHANNELS; z++)
    {
      if ((d.ext_temp_diag & (TLE9012_EXT_DIAG_OPEN(z) | TLE9012_EXT_DIAG_SHORT(z))) != 0u)
      {
        s_ntc_err_ms[i][z] = now_ms;
      }
      if ((d.ext_temp_diag & TLE9012_EXT_DIAG_OT(z)) != 0u)
      {
        bms.fault.hw_ot_mask[i] |= (uint8_t)(1u << z);   /* sai so com histerese */
      }
    }

    /* Sobre/subtensao: seta na hora, sai so com histerese (em evaluate). */
    bms.fault.ov_mask[i] |= (uint16_t)(d.cell_ov & CFG_CELL_CHANNEL_MASK);
    bms.fault.uv_mask[i] |= (uint16_t)(d.cell_uv & CFG_CELL_CHANNEL_MASK);

    /* Os demais erros sao limpos agora: o CI os acende de novo enquanto a causa
     * existir, e o tempo de "visto" acima segura a condicao entre as voltas.
     * UV/OV ficam: quem limpa e a histerese. */
    const uint16_t transient = (uint16_t)(d.gen_diag & TLE9012_DIAG_FAULT_MASK &
                                          (uint16_t)~(TLE9012_DIAG_CELL_UV | TLE9012_DIAG_CELL_OV));
    if (transient != 0u)
    {
      (void)tle9012_clear_bits(id, TLE9012_REG_GEN_DIAG, transient);
    }
  }
}

/* ==========================================================================
 * Tensao
 * ========================================================================== */

static void eval_voltage(void)
{
  const bms_thresholds_t *t = &bms.chain.thr;
  uint8_t ov_node = NO_CTX, ov_cell = NO_CTX;
  uint8_t uv_node = NO_CTX, uv_cell = NO_CTX;

  for (uint8_t i = 0u; i < CFG_CHAIN_NODES; i++)
  {
    uint16_t clr_ov = 0u;
    uint16_t clr_uv = 0u;

    if (bms.meas.node_valid[i] != 0u)
    {
      for (uint8_t c = 0u; c < CFG_CELLS_PER_NODE; c++)
      {
        const uint8_t  ch  = bms_cell_channel(c);
        const uint16_t bit = (uint16_t)(1u << ch);
        const uint16_t mv  = bms.meas.mv[i][c];

        /* Comparacao redundante no firmware: vale mesmo se o CI perder a config. */
        if (mv >= t->ov_mv) { bms.fault.ov_mask[i] |= bit; }
        if (mv <= t->uv_mv) { bms.fault.uv_mask[i] |= bit; }

        /* Histerese de retorno: so com leitura valida (dado velho nunca tira
         * ninguem de falha). */
        if (((bms.fault.ov_mask[i] & bit) != 0u) && (t->ov_mv > t->hyst_mv) &&
            (mv < (uint16_t)(t->ov_mv - t->hyst_mv)))
        {
          clr_ov |= bit;
        }
        if (((bms.fault.uv_mask[i] & bit) != 0u) &&
            (mv > (uint16_t)(t->uv_mv + t->hyst_mv)))
        {
          clr_uv |= bit;
        }
      }
    }

    if ((clr_ov | clr_uv) != 0u)
    {
      const uint8_t id = bms_node_id(i);

      /* Limpa tambem no CI (rocw): sem isso o flag voltaria na proxima leitura. */
      if ((tle9012_clear_bits(id, TLE9012_REG_CELL_OV, clr_ov) == TLE9012_OK) &&
          (tle9012_clear_bits(id, TLE9012_REG_CELL_UV, clr_uv) == TLE9012_OK))
      {
        bms.fault.ov_mask[i] &= (uint16_t)~clr_ov;
        bms.fault.uv_mask[i] &= (uint16_t)~clr_uv;

        /* E o bit-resumo do GEN_DIAG, que fica preso se nao for limpo junto. */
        uint16_t summary = 0u;
        if (bms.fault.ov_mask[i] == 0u) { summary |= TLE9012_DIAG_CELL_OV; }
        if (bms.fault.uv_mask[i] == 0u) { summary |= TLE9012_DIAG_CELL_UV; }
        (void)tle9012_clear_bits(id, TLE9012_REG_GEN_DIAG,
                                 (uint16_t)(summary & bms.fault.gen_diag[i]));
      }
    }

    if ((ov_node == NO_CTX) && (bms.fault.ov_mask[i] != 0u))
    {
      ov_node = i;
      ov_cell = channel_cell(bms_first_bit(bms.fault.ov_mask[i]));
    }
    if ((uv_node == NO_CTX) && (bms.fault.uv_mask[i] != 0u))
    {
      uv_node = i;
      uv_cell = channel_cell(bms_first_bit(bms.fault.uv_mask[i]));
    }
  }

  bms_fault_set(FAULT_CELL_OV, ov_node != NO_CTX, ov_node, ov_cell);
  bms_fault_set(FAULT_CELL_UV, uv_node != NO_CTX, uv_node, uv_cell);

  bms_fault_set(FAULT_CELL_DELTA,
                (bms.meas.valid != 0u) && (bms.meas.delta_mv > bms.params.delta_warn_mv),
                (uint8_t)(bms.meas.max_idx / CFG_CELLS_PER_NODE),
                (uint8_t)(bms.meas.max_idx % CFG_CELLS_PER_NODE));
}

/* ==========================================================================
 * Temperatura
 * ========================================================================== */

static void eval_temperature(uint32_t now_ms)
{
  const bms_thresholds_t *t = &bms.chain.thr;
  uint8_t ot_n = NO_CTX, ot_z = NO_CTX;
  uint8_t ut_n = NO_CTX, ut_z = NO_CTX;
  uint8_t hw_n = NO_CTX, hw_z = NO_CTX;
  uint8_t se_n = NO_CTX, se_z = NO_CTX;
  uint8_t bn_n = NO_CTX;
  uint8_t bc_n = NO_CTX;

  for (uint8_t i = 0u; i < CFG_CHAIN_NODES; i++)
  {
    for (uint8_t z = 0u; z < CFG_TEMP_CHANNELS; z++)
    {
      const uint8_t type  = bms_temp_channel_type(z);
      const uint8_t bit   = (uint8_t)(1u << z);
      const bool    valid = (bms.temp.valid[i] & bit) != 0u;
      const int16_t dc    = bms.temp.dc[i][z];
      const bool    err   = recent(s_ntc_err_ms[i][z], now_ms);

      if (type == NTC_TYPE_NONE)
      {
        continue;
      }

      /* OT do CI: o limiar e um codigo RESULT unico para todos os canais (curvas
       * diferentes), entao o retorno tambem e decidido em RESULT, na corrente da
       * comparacao: sai com ~6 % de folga acima do limiar (mais frio). */
      if (((bms.fault.hw_ot_mask[i] & bit) != 0u) && valid)
      {
        const uint32_t seen = tle9012_apply_parallel(bms.temp.ohm[i][z], CFG_TEMP_R_PARALLEL_OHM);
        const uint16_t res  = tle9012_ohms_to_temp_result(seen, CFG_TEMP_I_NTC, CFG_TEMP_R_SERIES_OHM);

        if ((t->hw_ot_result == 0u) || (res > (uint16_t)(t->hw_ot_result + (t->hw_ot_result / 16u))))
        {
          bms.fault.hw_ot_mask[i] &= (uint8_t)~bit;
        }
      }
      if ((hw_n == NO_CTX) && ((bms.fault.hw_ot_mask[i] & bit) != 0u))
      {
        hw_n = i; hw_z = z;
      }

      if (type == NTC_TYPE_BOARD)
      {
        /* NTC de placa: corte do balanceamento com histerese (D40). */
        if (valid)
        {
          if (dc >= bms.params.board_cut_dc)         { bms.bal.board_cut[i] = 1u; }
          else if (dc <= bms.params.board_resume_dc) { bms.bal.board_cut[i] = 0u; }
        }
        if ((bc_n == NO_CTX) && (bms.bal.board_cut[i] != 0u)) { bc_n = i; }
        if ((bn_n == NO_CTX) && (!valid || err))              { bn_n = i; }
        continue;
      }

      /* Celula (ou NTC da bancada). Canal invalido mantem o estado: quem acusa
       * a falta de leitura e TEMP_SENSOR. */
      if (valid)
      {
        if (dc >= t->cell_ot_dc)            { bms.fault.ot_mask[i] |= bit; }
        else if (dc <= t->cell_ot_clear_dc) { bms.fault.ot_mask[i] &= (uint8_t)~bit; }

        if (t->cell_ut_enable == 0u)        { bms.fault.ut_mask[i] &= (uint8_t)~bit; }
        else if (dc <= t->cell_ut_dc)       { bms.fault.ut_mask[i] |= bit; }
        else if (dc >= t->cell_ut_clear_dc) { bms.fault.ut_mask[i] &= (uint8_t)~bit; }
      }

      if ((ot_n == NO_CTX) && ((bms.fault.ot_mask[i] & bit) != 0u)) { ot_n = i; ot_z = z; }
      if ((ut_n == NO_CTX) && ((bms.fault.ut_mask[i] & bit) != 0u)) { ut_n = i; ut_z = z; }
      if ((se_n == NO_CTX) && (!valid || err))                      { se_n = i; se_z = z; }
    }
  }

  bms_fault_set(FAULT_CELL_OT,     ot_n != NO_CTX, ot_n, ot_z);
  bms_fault_set(FAULT_CELL_UT,     ut_n != NO_CTX, ut_n, ut_z);
  bms_fault_set(FAULT_TEMP_HW_OT,  hw_n != NO_CTX, hw_n, hw_z);
  bms_fault_set(FAULT_TEMP_SENSOR, se_n != NO_CTX, se_n, se_z);
  bms_fault_set(FAULT_BOARD_OT,    bc_n != NO_CTX, bc_n, (uint8_t)CFG_TEMP_BOARD_CH);
#if CFG_BAL_REQUIRE_BOARD_NTC
  bms_fault_set(FAULT_BOARD_NTC,   bn_n != NO_CTX, bn_n, (uint8_t)CFG_TEMP_BOARD_CH);
#else
  bms_fault_set(FAULT_BOARD_NTC,   false, NO_CTX, NO_CTX);
  (void)bn_n;
#endif
}

/* ==========================================================================
 * Corrente
 * ========================================================================== */

static void eval_current(void)
{
#if CFG_CURRENT_ENABLE
  const int32_t dis_ma = (int32_t)bms.params.cur_dis_max_a * 1000;
  const int32_t chg_ma = (int32_t)bms.params.cur_chg_max_a * 1000;
  const bool    oc     = (bms.cur.valid != 0u) && ((bms.cur.ma > dis_ma) || (bms.cur.ma < -chg_ma));

  /* Sensor fora da faixa, ou zero que nao pode ser medido no boot (erro de ate
   * +-3,75 A no zero nominal): so aviso, o pack continua protegido pelas tensoes. */
  bms_fault_set(FAULT_CURRENT_SENSOR, (bms.cur.valid == 0u) || (bms.cur.zeroed == 0u), NO_CTX, NO_CTX);
  bms_fault_set(FAULT_PACK_OVERCURRENT, oc, NO_CTX, NO_CTX);
#else
  bms_fault_set(FAULT_CURRENT_SENSOR, false, NO_CTX, NO_CTX);
  bms_fault_set(FAULT_PACK_OVERCURRENT, false, NO_CTX, NO_CTX);
#endif
}

/* ==========================================================================
 * Flags do CI
 * ========================================================================== */

/** Condicao de um bit do GEN_DIAG visto recentemente em qualquer no. */
static void eval_gen_bit(fault_id_t id, uint16_t mask, uint32_t now_ms, const uint16_t *detail)
{
  const uint8_t b = bms_first_bit(mask);

  for (uint8_t i = 0u; i < CFG_CHAIN_NODES; i++)
  {
    if (recent(s_gen_seen_ms[i][b], now_ms))
    {
      const uint8_t idx = (detail != NULL) ? channel_cell(bms_first_bit(detail[i])) : NO_CTX;
      bms_fault_set(id, true, i, idx);
      return;
    }
  }
  bms_fault_set(id, false, NO_CTX, NO_CTX);
}

void bms_protect_evaluate(uint32_t now_ms)
{
  /* --- Comunicacao e dado --- */
  uint8_t bad = NO_CTX;
  for (uint8_t i = 0u; i < CFG_CHAIN_NODES; i++)
  {
    if (bms.chain.consec_fail[i] != 0u) { bad = i; break; }
  }
  bms_fault_set(FAULT_COMM_LOSS, bms.chain.ready == 0u, bad, NO_CTX);
  bms_fault_set(FAULT_DATA_STALE, bms.meas.valid == 0u, NO_CTX, NO_CTX);
  bms_fault_set(FAULT_CHAIN_CONFIG, bms.chain.init_fail_step == (uint8_t)CHAIN_STEP_READBACK,
                bms.chain.init_fail_node, NO_CTX);

  /* --- Medidas --- */
  eval_voltage();
  eval_temperature(now_ms);
  eval_current();
  bms_fault_set(FAULT_FUSIBLE_LINK, bms.soc.link_max_pct >= bms.chain.thr.link_pct,
                (uint8_t)(bms.soc.link_idx / CFG_CELLS_PER_NODE), (uint8_t)(bms.soc.link_idx % CFG_CELLS_PER_NODE));

  /* --- Flags do CI --- */
  eval_gen_bit(FAULT_OPEN_WIRE,        TLE9012_DIAG_OL_ERR,       now_ms, NULL);
  eval_gen_bit(FAULT_IC_INT_OT,        TLE9012_DIAG_INT_OT,       now_ms, NULL);
  eval_gen_bit(FAULT_IC_ADC,           TLE9012_DIAG_ADC_ERR,      now_ms, NULL);
  eval_gen_bit(FAULT_IC_INTERNAL,      TLE9012_DIAG_INT_IC_ERR,   now_ms, NULL);
  eval_gen_bit(FAULT_IC_REG_CRC,       TLE9012_DIAG_REG_CRC_ERR,  now_ms, NULL);
  eval_gen_bit(FAULT_IC_PS_SLEEP,      TLE9012_DIAG_PS_ERR_SLEEP, now_ms, NULL);
  eval_gen_bit(FAULT_BAL_OVERCURRENT,  TLE9012_DIAG_BAL_ERR_OC,   now_ms, s_bal_oc);
  eval_gen_bit(FAULT_BAL_UNDERCURRENT, TLE9012_DIAG_BAL_ERR_UC,   now_ms, s_bal_uc);

  /* --- Pinos de erro do TLE9015 (caminho por hardware, nao depende da leitura
   *     dos registradores dos TLE9012) --- */
  bms_fault_set(FAULT_CHAIN_HW_ERR, port_io_err_ext(), NO_CTX, NO_CTX);
  bms_fault_set(FAULT_TLE9015_ERR,  port_io_err_loc(), NO_CTX, NO_CTX);

  /* --- Sistema --- */
  bms_fault_set(FAULT_PARAMS_DEFAULT, bms.sys.params_from_flash == 0u, NO_CTX, NO_CTX);
  bms_fault_set(FAULT_CAN_BUS, bms.can.bus_off != 0u, NO_CTX, NO_CTX);

  /* Reset por watchdog: a condicao fica de pe ate o sistema ficar pronto, para
   * a falha conseguir travar; depois a trava segura ate um reset manual. */
  const bool wdg = port_wdg_was_reset_by_watchdog() && (s_mcu_reset_reported == 0u);
  bms_fault_set(FAULT_MCU_RESET, wdg, NO_CTX, NO_CTX);
  if (wdg && (bms.sys.ready != 0u) && (bms.fault.latched[FAULT_MCU_RESET] != 0u))
  {
    s_mcu_reset_reported = 1u;
  }
}
