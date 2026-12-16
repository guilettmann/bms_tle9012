/**
 * @file    bms_can.c
 * @brief   Montagem dos quadros e tratamento dos comandos. Layout em cfg_can.h.
 */

#include "app/bms_can.h"
#include "app/bms_state.h"
#include "app/bms_fault.h"
#include "app/bms_params.h"
#include "app/bms_balance.h"
#include "app/bms_test.h"
#include "port/port_can.h"
#include "port/port_time.h"

#define TOTAL_TEMPS   (CFG_CHAIN_NODES * CFG_TEMP_CHANNELS)
#define CELL_FRAMES   ((CFG_TOTAL_CELLS + 2u) / 3u)
#define TEMP_FRAMES   ((TOTAL_TEMPS + 2u) / 3u)

static uint8_t  s_up;
static uint32_t s_t_status, s_t_pack, s_t_temp, s_t_faults, s_t_bal, s_t_ver, s_t_mux, s_t_cur;
static uint16_t s_cell_frame;
static uint16_t s_temp_frame;
#if CFG_SOC_ENABLE
static uint32_t s_t_soc, s_t_rint;
static uint16_t s_r_frame;
#endif
static uint8_t  s_alive;

/* ==========================================================================
 * Utilitarios
 * ========================================================================== */

static void put16(uint8_t *d, uint16_t v) { d[0] = (uint8_t)v; d[1] = (uint8_t)(v >> 8); }
static void put32(uint8_t *d, uint32_t v) { put16(d, (uint16_t)v); put16(&d[2], (uint16_t)(v >> 16)); }
static int32_t get32(const uint8_t *d)
{
  return (int32_t)((uint32_t)d[0] | ((uint32_t)d[1] << 8) | ((uint32_t)d[2] << 16) | ((uint32_t)d[3] << 24));
}

static void tx(uint32_t id, const uint8_t *d, uint8_t len)
{
  if (port_can_send(id, d, len)) { bms.can.tx_ok++;   }
  else                           { bms.can.tx_fail++; }
}

static uint8_t sat8(uint32_t v) { return (uint8_t)((v > 255u) ? 255u : v); }

/* ==========================================================================
 * Quadros
 * ========================================================================== */

static void send_status(void)
{
  uint8_t d[8] = {0};

  d[0] = (uint8_t)(((bms.out.line_fault != 0u)                        ? 0x01u : 0u) |
                   ((bms.out.latched != 0u)                           ? 0x02u : 0u) |
                   ((bms.bal.groups_on != 0u)                         ? 0x04u : 0u) |
                   ((bms.chain.ready != 0u)                           ? 0x08u : 0u) |
                   ((bms.meas.valid != 0u)                            ? 0x10u : 0u) |
                   (((bms.test.inject_active != 0u) || (bms.test.force_out != 0u) ||
                     (bms.test.force_bal_node < CFG_CHAIN_NODES))     ? 0x20u : 0u) |
                   ((bms.bal.enable != 0u)                            ? 0x40u : 0u) |
                   ((bms.bal.sdc_closed != 0u)                        ? 0x80u : 0u));
  d[1] = bms.fault.top;
  d[2] = bms.fault.top_node;
  d[3] = bms.fault.top_index;
  d[4] = (uint8_t)BMS_MODE;
  d[5] = s_alive++;
  put16(&d[6], bms.fault.n_active);
  tx(CFG_CAN_ID_STATUS, d, 8u);
}

static void send_pack(void)
{
  uint8_t d[8];
  put16(&d[0], (uint16_t)(bms.meas.pack_mv / 100u));
  put16(&d[2], bms.meas.min_mv);
  put16(&d[4], bms.meas.max_mv);
  d[6] = sat8(bms.meas.min_idx);
  d[7] = sat8(bms.meas.max_idx);
  tx(CFG_CAN_ID_PACK, d, 8u);
}

static void send_temp(void)
{
  uint8_t d[8];
  put16(&d[0], (uint16_t)bms.temp.cell_max_dc);
  put16(&d[2], (uint16_t)bms.temp.cell_min_dc);
  put16(&d[4], (uint16_t)bms.temp.board_max_dc);
  d[6] = sat8(bms.temp.cell_max_idx);
  d[7] = bms.temp.cell_valid_count;
  tx(CFG_CAN_ID_TEMP, d, 8u);
}

static void send_faults(void)
{
  uint8_t d[8];
  put32(&d[0], bms.fault.active_mask);
  put32(&d[4], bms.fault.latched_mask);
  tx(CFG_CAN_ID_FAULTS, d, 8u);
}

static void send_balance(void)
{
  uint8_t d[8] = {0};
  uint8_t min_steps = CFG_BAL_PWM_STEPS;

  for (uint8_t i = 0u; i < CFG_CHAIN_NODES; i++)
  {
    if ((bms.bal.mask[i] != 0u) && (bms.bal.pwm_steps[i] < min_steps))
    {
      min_steps = bms.bal.pwm_steps[i];
    }
  }

  d[0] = bms.bal.groups_on;
  d[1] = (bms.bal.groups_on != 0u) ? min_steps : 0u;
  put16(&d[2], bms.bal.target_mv);
  put16(&d[4], (uint16_t)(bms.bal.power_mw / 100u));
  tx(CFG_CAN_ID_BALANCE, d, 8u);
}

#if CFG_CURRENT_ENABLE
static int16_t sat16_da(int32_t ma)   /* mA -> 0,1 A, saturado em int16 */
{
  const int32_t da = ma / 100;
  return (int16_t)((da > INT16_MAX) ? INT16_MAX : ((da < INT16_MIN) ? INT16_MIN : da));
}

static void send_current(void)
{
  uint8_t d[8] = {0};
  put16(&d[0], (uint16_t)sat16_da(bms.cur.ma));
  put16(&d[2], (uint16_t)sat16_da(bms.cur.ma_inst));
  put16(&d[4], bms.cur.sensor_mv);
  d[6] = (uint8_t)(((bms.cur.valid != 0u) ? 0x01u : 0u) | ((bms.cur.zeroed != 0u) ? 0x02u : 0u));
  tx(CFG_CAN_ID_CURRENT, d, 8u);
}
#endif

#if CFG_SOC_ENABLE
static void send_soc(void)
{
  uint8_t d[8];
  put16(&d[0], bms.soc.min_pm);
  put16(&d[2], bms.soc.mean_pm);
  put16(&d[4], bms.soc.max_pm);
  d[6] = sat8(bms.soc.sigma_pm / 5u);
  d[7] = (uint8_t)(((bms.soc.valid != 0u) ? 0x01u : 0u) | ((bms.soc.r_steps != 0u) ? 0x02u : 0u));
  tx(CFG_CAN_ID_SOC, d, 8u);
}

static void send_rint(void)
{
  uint8_t d[8];
  put16(&d[0], bms.soc.r_mean_uohm);
  put16(&d[2], bms.soc.r_max_uohm);
  d[4] = sat8(bms.soc.r_max_idx);
  put16(&d[5], (uint16_t)((bms.soc.r_steps > 0xFFFFu) ? 0xFFFFu : bms.soc.r_steps));
  d[7] = sat8(bms.soc.min_idx);
  tx(CFG_CAN_ID_RINT, d, 8u);
}

static void send_link(void)
{
  uint8_t d[8] = {0};
  put16(&d[0], bms.soc.link_max_pct);
  d[2] = sat8(bms.soc.link_idx);
  d[3] = sat8(bms.chain.thr.link_pct);
  tx(CFG_CAN_ID_LINK, d, 8u);
}

static void send_cell_r(void)
{
  uint8_t d[8] = {0};
  d[0] = (uint8_t)s_r_frame;
  for (uint8_t j = 0u; j < 3u; j++)
  {
    const uint16_t g = (uint16_t)((s_r_frame * 3u) + j);
    put16(&d[1u + (2u * j)], (g < CFG_TOTAL_CELLS)
          ? bms.soc.r_uohm[g / CFG_CELLS_PER_NODE][g % CFG_CELLS_PER_NODE] : 0u);
  }
  tx(CFG_CAN_ID_CELLR, d, 7u);
  s_r_frame = (uint16_t)((s_r_frame + 1u) % CELL_FRAMES);
}
#endif

static void send_version(void)
{
  uint8_t d[8] = {0};
  d[0] = BMS_FW_VERSION_MAJOR;
  d[1] = BMS_FW_VERSION_MINOR;
  d[2] = BMS_FW_VERSION_PATCH;
  d[3] = (uint8_t)BMS_MODE;
  d[4] = (uint8_t)CFG_CHAIN_NODES;
  d[5] = (uint8_t)CFG_CELLS_PER_NODE;
  d[6] = (uint8_t)CFG_TEMP_CHANNELS;
  d[7] = (uint8_t)CFG_TEMP_BOARD_CH;
  tx(CFG_CAN_ID_VERSION, d, 8u);
}

/** Celulas balanceando, um quadro por no. bms.bal.mask e por canal do TLE9012;
 *  aqui vira bit k = celula k do no (mesma numeracao do quadro CELLS). */
static void send_balmask(void)
{
  for (uint8_t i = 0u; i < CFG_CHAIN_NODES; i++)
  {
    uint8_t  d[8] = {0};
    uint16_t m    = 0u;

    for (uint8_t c = 0u; c < CFG_CELLS_PER_NODE; c++)
    {
      if ((bms.bal.mask[i] & (1u << bms_cell_channel(c))) != 0u)
      {
        m |= (uint16_t)(1u << c);
      }
    }
    d[0] = i;
    put16(&d[1], m);
    tx(CFG_CAN_ID_BALMASK, d, 3u);
  }
}

/** Celula de indice global g, ou 0 se nao existe. */
static uint16_t cell_mv(uint16_t g)
{
  return (g < CFG_TOTAL_CELLS)
       ? bms.meas.mv[g / CFG_CELLS_PER_NODE][g % CFG_CELLS_PER_NODE] : 0u;
}

static int16_t temp_dc(uint16_t g)
{
  if (g >= TOTAL_TEMPS)
  {
    return INT16_MIN;
  }
  const uint8_t i = (uint8_t)(g / CFG_TEMP_CHANNELS);
  const uint8_t z = (uint8_t)(g % CFG_TEMP_CHANNELS);
  return ((bms.temp.valid[i] & (1u << z)) != 0u) ? bms.temp.dc[i][z] : INT16_MIN;
}

static void send_mux(void)
{
  for (uint8_t k = 0u; k < CFG_CAN_MUX_FRAMES_PER_TICK; k++)
  {
    uint8_t d[8] = {0};

    /* alterna celulas e temperaturas */
    if ((k & 1u) == 0u)
    {
      const uint16_t f = s_cell_frame;
      d[0] = (uint8_t)f;
      for (uint8_t j = 0u; j < 3u; j++) { put16(&d[1u + (2u * j)], cell_mv((uint16_t)((f * 3u) + j))); }
      tx(CFG_CAN_ID_CELLS, d, 7u);
      s_cell_frame = (uint16_t)((s_cell_frame + 1u) % CELL_FRAMES);
    }
    else
    {
      const uint16_t f = s_temp_frame;
      d[0] = (uint8_t)f;
      for (uint8_t j = 0u; j < 3u; j++) { put16(&d[1u + (2u * j)], (uint16_t)temp_dc((uint16_t)((f * 3u) + j))); }
      tx(CFG_CAN_ID_TEMPS, d, 7u);
      s_temp_frame = (uint16_t)((s_temp_frame + 1u) % TEMP_FRAMES);
    }
  }
}

/* ==========================================================================
 * Comandos
 * ========================================================================== */

static uint8_t handle_cmd(const uint8_t *d, uint8_t len, uint8_t *ack)
{
  if (len == 0u)
  {
    return 0xFEu;
  }

  switch (d[0])
  {
    case BMS_CAN_CMD_FAULT_RESET:
      bms_fault_request_reset();
      return 0u;

    case BMS_CAN_CMD_BAL_ENABLE:
      if (len < 2u) { return 0xFEu; }
      bms_balance_set_enable(d[1] != 0u);
      return 0u;

    case BMS_CAN_CMD_PARAM_SET:
      if (len < 6u) { return 0xFEu; }
      return bms_params_set(d[1], get32(&d[2])) ? 0u : 1u;

    case BMS_CAN_CMD_PARAM_FORCE:
      if (len < 6u) { return 0xFEu; }
      return bms_params_force(d[1], get32(&d[2])) ? 0u : 1u;

    case BMS_CAN_CMD_PARAM_GET:
    {
      int32_t v = 0;
      if (len < 2u) { return 0xFEu; }
      if (!bms_params_get(d[1], &v)) { return 1u; }
      ack[2] = d[1];
      put32(&ack[3], (uint32_t)v);
      return 0u;
    }

    case BMS_CAN_CMD_PARAM_SAVE:
      return bms_params_save() ? 0u : 1u;

    case BMS_CAN_CMD_PARAM_DEFAULTS:
      bms_params_defaults();
      return 0u;

    case BMS_CAN_CMD_CURRENT_ZERO:
      bms.cur.zero_request = 1u;   /* so faz sentido com corrente zero no pack */
      return 0u;

    case BMS_CAN_CMD_SOC_RESTART:
      if ((bms.cur.valid == 0u) || (bms.cur.ma > CFG_SOC_RESTART_MAX_MA) || (bms.cur.ma < -CFG_SOC_RESTART_MAX_MA))
      {
        return 1u;                 /* com corrente, a tensao nao diz o SOC */
      }
      bms.soc.restart = 1u;
      return 0u;

#if CFG_CAN_ALLOW_TEST_CMDS
    case BMS_CAN_CMD_INJECT:
      if (len < 3u) { return 0xFEu; }
      return bms_test_request_inject(d[1], d[2]) ? 0u : 1u;

    case BMS_CAN_CMD_FORCE_OUT:
      if (len < 2u) { return 0xFEu; }
      return bms_test_force_out(d[1]) ? 0u : 1u;

    case BMS_CAN_CMD_FORCE_BAL:
      if (len < 4u) { return 0xFEu; }
      return bms_test_force_bal(d[1], (uint16_t)(d[2] | ((uint16_t)d[3] << 8))) ? 0u : 1u;
#endif

    default:
      return 0xFFu;   /* comando desconhecido (ou de teste, bloqueado neste modo) */
  }
}

/* ==========================================================================
 * Servico
 * ========================================================================== */

void bms_can_init(void)
{
#if CFG_CAN_ENABLE
  s_up = port_can_init(CFG_CAN_ID_CMD, CFG_CAN_LOOPBACK != 0u) ? 1u : 0u;
#endif
}

void bms_can_service(uint32_t now_ms)
{
  if (s_up == 0u)
  {
    return;
  }

  uint32_t id;
  uint8_t  d[8];
  uint8_t  len;

  port_can_poll();

  while (port_can_receive(&id, d, &len))
  {
    if (id != CFG_CAN_ID_CMD)
    {
      continue;
    }

    uint8_t ack[8] = {0};
    bms.can.rx_count++;
    bms.can.last_cmd    = d[0];
    bms.can.last_result = handle_cmd(d, len, ack);
    ack[0] = d[0];
    ack[1] = bms.can.last_result;
    tx(CFG_CAN_ID_ACK, ack, 8u);
  }

  bms.can.bus_off = port_can_bus_off() ? 1u : 0u;

  if (port_time_elapsed(&s_t_status, now_ms, CFG_CAN_PERIOD_STATUS_MS))  { send_status();  }
  if (port_time_elapsed(&s_t_pack,   now_ms, CFG_CAN_PERIOD_PACK_MS))    { send_pack();    }
  if (port_time_elapsed(&s_t_temp,   now_ms, CFG_CAN_PERIOD_TEMP_MS))    { send_temp();    }
  if (port_time_elapsed(&s_t_faults, now_ms, CFG_CAN_PERIOD_FAULTS_MS))  { send_faults();  }
  if (port_time_elapsed(&s_t_bal,    now_ms, CFG_CAN_PERIOD_BALANCE_MS)) { send_balance(); send_balmask(); }
  if (port_time_elapsed(&s_t_ver,    now_ms, CFG_CAN_PERIOD_VERSION_MS)) { send_version(); }
#if CFG_CURRENT_ENABLE
  if (port_time_elapsed(&s_t_cur,    now_ms, CFG_CAN_PERIOD_CURRENT_MS)) { send_current(); }
#else
  (void)s_t_cur;
#endif
#if CFG_SOC_ENABLE
  if (port_time_elapsed(&s_t_soc,    now_ms, CFG_CAN_PERIOD_SOC_MS))     { send_soc();     }
  if (port_time_elapsed(&s_t_rint,   now_ms, CFG_CAN_PERIOD_RINT_MS))    { send_rint(); send_link(); }
#endif
  if (port_time_elapsed(&s_t_mux,    now_ms, CFG_CAN_MUX_PERIOD_MS))
  {
    send_mux();
#if CFG_SOC_ENABLE
    if (bms.soc.valid != 0u) { send_cell_r(); }
#endif
  }
}
