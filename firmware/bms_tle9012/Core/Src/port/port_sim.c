/**
 * @file    port_sim.c
 * @brief   Modelo da cadeia de TLE9012 (modo SIMULATION). Ver port_sim.h.
 *
 * O modelo vive inteiro dentro de send(): cada quadro enviado e decodificado na
 * hora e a resposta vai para uma fila que recv() consome. Como no fio real, o
 * eco de tudo o que sai volta primeiro.
 */

#include "port/port_sim.h"
#include "port/port_time.h"
#include "drivers/tle9012_regs.h"
#include "drivers/crc_j1850.h"

#include <string.h>

#define SIM_REGS        0x60u
#define SIM_QUEUE_SIZE  256u
#define SIM_SYNC        0x1Eu

typedef struct
{
  uint16_t reg[SIM_REGS];
  uint8_t  id;
  bool     asleep;
} sim_node_t;

volatile port_sim_model_t bms_sim;

static sim_node_t s_node[CFG_CHAIN_NODES];
static uint8_t    s_q[SIM_QUEUE_SIZE];
static uint16_t   s_q_len;
static uint16_t   s_q_pos;
static uint32_t   s_last_step_ms;
static uint32_t   s_bal_accum_ms[CFG_CHAIN_NODES];

/* ==========================================================================
 * Fila de recepcao
 * ========================================================================== */

static void q_push(const uint8_t *b, uint16_t n)
{
  for (uint16_t i = 0u; (i < n) && (s_q_len < SIM_QUEUE_SIZE); i++)
  {
    s_q[s_q_len++] = b[i];
  }
}

static uint16_t q_avail(void)
{
  return (uint16_t)(s_q_len - s_q_pos);
}

/* ==========================================================================
 * Registradores
 * ========================================================================== */

static void node_reset_regs(sim_node_t *n)
{
  memset(n->reg, 0, sizeof(n->reg));
  n->reg[TLE9012_REG_RR_CONFIG]    = 0x8024u;   /* valor de reset (UM p.70) */
  n->reg[TLE9012_REG_BAL_CURR_THR] = 0x00ACu;   /* valor de reset (UM p.86) */
  n->reg[TLE9012_REG_WDOG_CNT]     = TLE9012_WDOG_CNT_RELOAD;
  n->id = 0u;
}

static bool reachable(uint8_t idx)
{
  return (bms_sim.link_break_at == PORT_SIM_NO_BREAK) || (idx < bms_sim.link_break_at);
}

/** Primeiro no alcancavel e acordado com este ID (ID 0 = primeiro nao enderecado). */
static int find_node(uint8_t id)
{
  for (uint8_t i = 0u; i < CFG_CHAIN_NODES; i++)
  {
    if (!reachable(i))
    {
      break;
    }
    if (!s_node[i].asleep && (s_node[i].id == id))
    {
      return (int)i;
    }
  }
  return -1;
}

static uint16_t mv_to_raw(uint16_t mv)
{
  return (uint16_t)(((uint32_t)mv * 65536uL) / TLE9012_PCVM_FSR_MV);
}

static uint16_t mv_to_ovuv_code(uint16_t mv)
{
  return (uint16_t)(((uint32_t)mv * 1024uL) / TLE9012_OVUV_FSR_MV);
}

/** Conversao das celulas: PCVM, flags de UV/OV e fio aberto. */
static void do_measurement(uint8_t i)
{
  sim_node_t *n   = &s_node[i];
  const uint16_t mask   = n->reg[TLE9012_REG_PART_CONFIG] & 0x0FFFu;
  const uint16_t ov_thr = n->reg[TLE9012_REG_OL_OV_THR] & TLE9012_OVUV_THR_MASK;
  const uint16_t uv_thr = n->reg[TLE9012_REG_OL_UV_THR] & TLE9012_OVUV_THR_MASK;
  const bool     ol_on  = ((n->reg[TLE9012_REG_OL_OV_THR] >> TLE9012_OL_THR_SHIFT) != 0u);

  for (uint8_t ch = 0u; ch < TLE9012_CHANNELS; ch++)
  {
    const uint16_t bit = (uint16_t)(1u << ch);
    const uint16_t mv  = ((bms_sim.open_wire[i] & bit) != 0u) ? 0u : bms_sim.cell_mv[i][ch];

    n->reg[TLE9012_REG_PCVM_0 + ch] = mv_to_raw(mv);

    if ((mask & bit) == 0u)
    {
      continue;
    }

    const uint16_t code = mv_to_ovuv_code(mv);

    if ((ov_thr != 0u) && (code > ov_thr))
    {
      n->reg[TLE9012_REG_CELL_OV]  |= bit;
      n->reg[TLE9012_REG_GEN_DIAG] |= TLE9012_DIAG_CELL_OV;
    }
    if ((uv_thr != 0u) && (code < uv_thr))
    {
      n->reg[TLE9012_REG_CELL_UV]  |= bit;
      n->reg[TLE9012_REG_GEN_DIAG] |= TLE9012_DIAG_CELL_UV;
    }
    if (ol_on && ((bms_sim.open_wire[i] & bit) != 0u))
    {
      n->reg[TLE9012_REG_DIAG_OL]  |= bit;
      n->reg[TLE9012_REG_GEN_DIAG] |= TLE9012_DIAG_OL_ERR;
    }
  }

  n->reg[TLE9012_REG_MEAS_CTRL] &= (uint16_t)~TLE9012_MEAS_CTRL_PCVM_START;
}

/** Volta do round robin: atualiza os NTCs (com escolha de INTC) e o diag de OT. */
static void do_round_robin(uint8_t i)
{
  sim_node_t *n = &s_node[i];
  const uint16_t conf  = n->reg[TLE9012_REG_TEMP_CONF];
  const uint8_t  n_ntc = (uint8_t)((conf >> TLE9012_TEMP_CONF_NR_SHIFT) & 0x7u);
  const uint8_t  i_ntc = (uint8_t)((conf >> TLE9012_TEMP_CONF_INTC_SHIFT) & 0x3u);
  const uint16_t ot    = conf & TLE9012_TEMP_CONF_OT_MASK;

  for (uint8_t z = 0u; (z < n_ntc) && (z < TLE9012_TEMP_CHANNELS); z++)
  {
    const uint8_t bit = (uint8_t)(1u << z);
    uint16_t reg;

    if ((bms_sim.ntc_open[i] & bit) != 0u)
    {
      reg = (uint16_t)(TLE9012_TEMP_RESULT_MASK | (3u << TLE9012_TEMP_INTC_SHIFT));
      n->reg[TLE9012_REG_EXT_TEMP_DIAG] |= TLE9012_EXT_DIAG_OPEN(z);
      n->reg[TLE9012_REG_GEN_DIAG]      |= TLE9012_DIAG_EXT_T_ERR;
    }
    else if ((bms_sim.ntc_short[i] & bit) != 0u)
    {
      reg = 0u;
      n->reg[TLE9012_REG_EXT_TEMP_DIAG] |= TLE9012_EXT_DIAG_SHORT(z);
      n->reg[TLE9012_REG_GEN_DIAG]      |= TLE9012_DIAG_EXT_T_ERR;
    }
    else
    {
      /* O CI escolhe a menor corrente que mantem o resultado em 10 bits. */
      const uint32_t r = tle9012_apply_parallel(bms_sim.ntc_ohm[i][z], CFG_TEMP_R_PARALLEL_OHM);
      uint8_t intc = 0u;
      uint16_t res = tle9012_ohms_to_temp_result(r, 0u, CFG_TEMP_R_SERIES_OHM);

      while ((res >= TLE9012_TEMP_RESULT_MASK) && (intc < 3u))
      {
        intc++;
        res = tle9012_ohms_to_temp_result(r, intc, CFG_TEMP_R_SERIES_OHM);
      }
      reg = (uint16_t)(res | ((uint16_t)intc << TLE9012_TEMP_INTC_SHIFT));

      /* OT compara na corrente configurada em I_NTC. */
      const uint16_t res_cmp = tle9012_ohms_to_temp_result(r, i_ntc, CFG_TEMP_R_SERIES_OHM);
      if ((ot != 0u) && (res_cmp < ot))
      {
        n->reg[TLE9012_REG_EXT_TEMP_DIAG] |= TLE9012_EXT_DIAG_OT(z);
        n->reg[TLE9012_REG_GEN_DIAG]      |= TLE9012_DIAG_EXT_T_ERR;
      }
    }

    n->reg[TLE9012_REG_EXT_TEMP_0 + z] = (uint16_t)(reg | TLE9012_TEMP_VALID_BIT);
  }
}

/** GEN_DIAG e rocwl: '0' limpa o bit e o registrador detalhado associado. */
static void write_gen_diag(sim_node_t *n, uint16_t data)
{
  const uint16_t cleared = (uint16_t)(n->reg[TLE9012_REG_GEN_DIAG] & ~data);

  if ((cleared & TLE9012_DIAG_CELL_UV)   != 0u) { n->reg[TLE9012_REG_CELL_UV] = 0u; }
  if ((cleared & TLE9012_DIAG_CELL_OV)   != 0u) { n->reg[TLE9012_REG_CELL_OV] = 0u; }
  if ((cleared & TLE9012_DIAG_EXT_T_ERR) != 0u) { n->reg[TLE9012_REG_EXT_TEMP_DIAG] = 0u; }
  if ((cleared & TLE9012_DIAG_OL_ERR)    != 0u) { n->reg[TLE9012_REG_DIAG_OL] = 0u; }
  if ((cleared & TLE9012_DIAG_BAL_ERR_OC)!= 0u) { n->reg[TLE9012_REG_BAL_DIAG_OC] = 0u; }
  if ((cleared & TLE9012_DIAG_BAL_ERR_UC)!= 0u) { n->reg[TLE9012_REG_BAL_DIAG_UC] = 0u; }

  n->reg[TLE9012_REG_GEN_DIAG] &= (uint16_t)(data | 0x001Fu);   /* status (0-4) fica */
}

static void node_write(uint8_t i, uint8_t addr, uint16_t data)
{
  sim_node_t *n = &s_node[i];

  if (addr >= SIM_REGS)
  {
    return;
  }

  switch (addr)
  {
    case TLE9012_REG_CONFIG:
      n->id = (uint8_t)(data & TLE9012_CONFIG_NODE_ID_MASK);
      n->reg[addr] = data;
      break;

    case TLE9012_REG_OP_MODE:
      if (data == TLE9012_OP_MODE_SLEEP_REG_RESET)
      {
        node_reset_regs(n);
        n->asleep = true;
      }
      else if (data == TLE9012_OP_MODE_SLEEP)
      {
        n->id     = 0u;
        n->asleep = true;
      }
      break;

    case TLE9012_REG_MEAS_CTRL:
      n->reg[addr] = data;
      if ((data & TLE9012_MEAS_CTRL_PCVM_START) != 0u)
      {
        do_measurement(i);
      }
      break;

    case TLE9012_REG_WDOG_CNT:
      n->reg[addr] = data;
      if ((n->reg[TLE9012_REG_RR_CONFIG] & 0x0080u) != 0u)   /* RR_SYNC */
      {
        do_round_robin(i);
      }
      break;

    case TLE9012_REG_GEN_DIAG:
      write_gen_diag(n, data);
      break;

    case TLE9012_REG_CELL_UV:
    case TLE9012_REG_CELL_OV:
    case TLE9012_REG_EXT_TEMP_DIAG:
    case TLE9012_REG_DIAG_OL:
    case TLE9012_REG_BAL_DIAG_OC:
    case TLE9012_REG_BAL_DIAG_UC:
      n->reg[addr] &= data;   /* rocw: '0' limpa, '1' preserva */
      break;

    case TLE9012_REG_BAL_SETTINGS:
      n->reg[addr] = (uint16_t)(data & 0x0FFFu);
      if (data != 0u) { n->reg[TLE9012_REG_GEN_DIAG] |=  TLE9012_DIAG_BAL_ACTIVE; }
      else            { n->reg[TLE9012_REG_GEN_DIAG] &= (uint16_t)~TLE9012_DIAG_BAL_ACTIVE; }
      break;

    default:
      n->reg[addr] = data;
      break;
  }
}

/* ==========================================================================
 * Quadros
 * ========================================================================== */

static void reply_write(void)
{
  const uint8_t reply = 0x00u;   /* 5 bits de status em zero: CRC3 tambem zero */
  q_push(&reply, 1u);
}

static void reply_read(uint8_t id, uint16_t v)
{
  uint8_t f[5];
  f[0] = SIM_SYNC;
  f[1] = id;
  f[2] = (uint8_t)(v >> 8);
  f[3] = (uint8_t)(v & 0xFFu);
  f[4] = crc8_j1850(f, 4u);
  q_push(f, 5u);
}

static void wake_all(void)
{
  for (uint8_t i = 0u; i < CFG_CHAIN_NODES; i++)
  {
    if (reachable(i))
    {
      s_node[i].asleep = false;
    }
  }
}

static void handle_write(const uint8_t *b)
{
  const uint8_t  id   = (uint8_t)(b[1] & 0x3Fu);
  const uint8_t  addr = b[2];
  const uint16_t data = (uint16_t)(((uint16_t)b[3] << 8) | b[4]);

  if (crc8_j1850(b, 5u) != b[5])
  {
    return;   /* o CI real descarta quadro com CRC errado: sem resposta */
  }

  if (id == TLE9012_BROADCAST_ID)
  {
    bool final_seen = false;

    for (uint8_t i = 0u; i < CFG_CHAIN_NODES; i++)
    {
      if (!reachable(i) || s_node[i].asleep)
      {
        continue;
      }
      final_seen |= ((s_node[i].reg[TLE9012_REG_CONFIG] & TLE9012_CONFIG_FINAL_NODE) != 0u);
      node_write(i, addr, data);
    }

    if (final_seen)
    {
      reply_write();   /* broadcast so confirma com final node na cadeia */
    }
    return;
  }

  const int i = find_node(id);

  if (i >= 0)
  {
    node_write((uint8_t)i, addr, data);
    reply_write();
  }
}

static void handle_read(const uint8_t *b)
{
  const uint8_t id   = (uint8_t)(b[1] & 0x3Fu);
  const uint8_t addr = b[2];

  if (crc8_j1850(b, 3u) != b[3])
  {
    return;
  }

  /* Comando de leitura acorda quem esta dormindo (UM 3.6.2) e e consumido. */
  bool any_woke = false;
  for (uint8_t i = 0u; i < CFG_CHAIN_NODES; i++)
  {
    if (reachable(i) && s_node[i].asleep)
    {
      s_node[i].asleep = false;
      any_woke = true;
    }
  }
  if (any_woke)
  {
    return;
  }

  const int i = find_node(id);

  if ((i < 0) || (addr >= SIM_REGS))
  {
    return;
  }

  sim_node_t *n = &s_node[i];

  if (addr == TLE9012_REG_MULTI_READ)
  {
    for (uint8_t k = 0u; k < TLE9012_MULTIREAD_CELL_FRAMES; k++)
    {
      const uint8_t ch = (uint8_t)(TLE9012_MULTIREAD_CELL_FRAMES - 1u - k);
      reply_read(n->id, n->reg[TLE9012_REG_PCVM_0 + ch]);
    }
    return;
  }

  reply_read(n->id, n->reg[addr]);

  if ((addr >= TLE9012_REG_EXT_TEMP_0) && (addr < (TLE9012_REG_EXT_TEMP_0 + TLE9012_TEMP_CHANNELS)))
  {
    n->reg[addr] &= (uint16_t)~TLE9012_TEMP_VALID_BIT;   /* VALID limpa ao ler */
  }
}

/* ==========================================================================
 * Transporte
 * ========================================================================== */

static void tp_flush(void)
{
  s_q_len = 0u;
  s_q_pos = 0u;
}

static bool tp_send(const uint8_t *buf, uint16_t len)
{
  bms_sim.frames++;
  q_push(buf, len);   /* eco da linha compartilhada */

  if ((len == 6u) && (buf[0] == SIM_SYNC) && ((buf[1] & 0x80u) != 0u))
  {
    handle_write(buf);
  }
  else if ((len == 4u) && (buf[0] == SIM_SYNC))
  {
    handle_read(buf);
  }
  else
  {
    wake_all();   /* padrao de wake-up do TLE9015 (ou ruido): acorda a linha */
  }

  return true;
}

static bool tp_recv(uint8_t *buf, uint16_t len, uint32_t timeout_ms)
{
  (void)timeout_ms;   /* o modelo responde na hora: se nao esta na fila, nao vem */

  if (q_avail() < len)
  {
    return false;
  }

  memcpy(buf, &s_q[s_q_pos], len);
  s_q_pos = (uint16_t)(s_q_pos + len);
  return true;
}

static uint16_t tp_drain(uint8_t *buf, uint16_t max_len)
{
  uint16_t n = q_avail();

  if (n > max_len)
  {
    n = max_len;
  }

  memcpy(buf, &s_q[s_q_pos], n);
  s_q_pos = (uint16_t)(s_q_pos + n);
  return n;
}

static const tle9012_transport_t s_transport =
{
  .send       = tp_send,
  .recv       = tp_recv,
  .flush      = tp_flush,
  .delay_us   = port_time_delay_us,
  .drain      = tp_drain,
  .timeout_ms = 1u
};

const tle9012_transport_t *port_sim_transport(void)
{
  return &s_transport;
}

/* ==========================================================================
 * Fisica
 * ========================================================================== */

void port_sim_init(void)
{
  memset((void *)&bms_sim, 0, sizeof(bms_sim));
  bms_sim.link_break_at = PORT_SIM_NO_BREAK;

  for (uint8_t i = 0u; i < CFG_CHAIN_NODES; i++)
  {
    node_reset_regs(&s_node[i]);
    s_node[i].asleep = true;

    for (uint8_t ch = 0u; ch < TLE9012_CHANNELS; ch++)
    {
      /* Espalhamento deterministico entre 0 e SPREAD: da trabalho ao balanceamento. */
      const uint16_t k = (uint16_t)(((i * 7u) + (ch * 13u)) % 17u);
      bms_sim.cell_mv[i][ch] = (uint16_t)(CFG_SIM_CELL_MV + ((k * CFG_SIM_CELL_SPREAD_MV) / 16u));
    }
    for (uint8_t z = 0u; z < TLE9012_TEMP_CHANNELS; z++)
    {
      bms_sim.ntc_ohm[i][z] = CFG_SIM_NTC_OHM;
    }
  }

  s_last_step_ms = port_time_ms();
}

void port_sim_step(uint32_t now_ms)
{
  const uint32_t dt = now_ms - s_last_step_ms;

  if (dt < 100u)
  {
    return;
  }
  s_last_step_ms = now_ms;

  for (uint8_t i = 0u; i < CFG_CHAIN_NODES; i++)
  {
    const uint16_t bal = s_node[i].reg[TLE9012_REG_BAL_SETTINGS];
    const uint8_t  pwm = (uint8_t)(8u - (s_node[i].reg[TLE9012_REG_BAL_PWM] & 7u));  /* passos */

    s_bal_accum_ms[i] += dt * pwm / 8u;
    const uint32_t drop = (s_bal_accum_ms[i] * CFG_SIM_BAL_DROP_MV_PER_S) / 1000u;
    if (drop > 0u)
    {
      s_bal_accum_ms[i] -= (drop * 1000u) / CFG_SIM_BAL_DROP_MV_PER_S;
    }

    for (uint8_t ch = 0u; ch < TLE9012_CHANNELS; ch++)
    {
      int32_t mv = bms_sim.cell_mv[i][ch];

      if ((bal & (uint16_t)(1u << ch)) != 0u)
      {
        mv -= (int32_t)drop;
      }
      mv += ((int32_t)bms_sim.trend_mv_per_s * (int32_t)dt) / 1000;

      if (mv < 0)     { mv = 0; }
      if (mv > 5000)  { mv = 5000; }
      bms_sim.cell_mv[i][ch] = (uint16_t)mv;
    }
  }
}
