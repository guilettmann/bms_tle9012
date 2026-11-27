/**
 * @file    tle9012.c
 * @brief   Driver do TLE9012DQU sobre iso UART.
 *
 * Formato dos quadros (o SYNC entra no CRC; validado contra as Tab. 7-20 do UM):
 *
 *   Escrita (6 bytes):  1E | 80|ID | ADDR | DATA_H | DATA_L | CRC8
 *   Leitura (4 bytes):  1E | 00|ID | ADDR | CRC8
 *
 * A linha e compartilhada, entao o host recebe o proprio eco:
 *   Escrita: 6 de eco + 1 byte de confirmacao (CRC3)          = 7 bytes
 *   Leitura: 4 de eco + 5 de resposta (SYNC ID DH DL CRC8)    = 9 bytes
 */

#include "drivers/tle9012.h"
#include "drivers/tle9012_regs.h"
#include "drivers/crc_j1850.h"

#include <stddef.h>

#define TLE9012_SYNC        0x1Eu
#define TLE9012_WRITE_BIT   0x80u

#define FRAME_LEN_WRITE     6u
#define FRAME_LEN_READ      4u
#define RESP_LEN_WRITE      7u
#define RESP_LEN_READ       9u

#define RESP_RD_BASE        4u   /* inicio do quadro de resposta, depois do eco */
#define RESP_RD_DATA_H      6u
#define RESP_RD_DATA_L      7u
#define RESP_RD_CRC         8u
#define RESP_WR_REPLY       6u

/* Quadro de cada celula na rajada do multiread: o mesmo da leitura simples. */
#define MR_FRAME_LEN        5u
#define MR_FRAME_DATA_H     2u
#define MR_FRAME_DATA_L     3u
#define MR_FRAME_CRC        4u

static const tle9012_transport_t *s_tp;

volatile tle9012_debug_t tle9012_dbg;

static void dbg_capture(const uint8_t *tx, uint16_t tx_len,
                        const uint8_t *rx, uint16_t rx_len, tle9012_status_t st)
{
  for (uint16_t i = 0u; (i < tx_len) && (i < sizeof(tle9012_dbg.tx)); i++)
  {
    tle9012_dbg.tx[i] = tx[i];
  }
  for (uint16_t i = 0u; (i < rx_len) && (i < sizeof(tle9012_dbg.rx)); i++)
  {
    tle9012_dbg.rx[i] = rx[i];
  }
  tle9012_dbg.rx_len = rx_len;
  tle9012_dbg.status = (uint8_t)st;

  if (st == TLE9012_OK) { tle9012_dbg.ok_count++;  }
  else                  { tle9012_dbg.err_count++; }
}

static bool tp_ready(void)
{
  return (s_tp != NULL) && (s_tp->send != NULL) && (s_tp->recv != NULL) &&
         (s_tp->flush != NULL);
}

static void tp_delay_us(uint32_t us)
{
  if ((s_tp != NULL) && (s_tp->delay_us != NULL))
  {
    s_tp->delay_us(us);
  }
}

/* Em timeout, guarda o que chegou: e isso que diz se o eco esta integro. */
static uint16_t tp_drain(uint8_t *buf, uint16_t max_len)
{
  return ((s_tp != NULL) && (s_tp->drain != NULL)) ? s_tp->drain(buf, max_len) : 0u;
}

void tle9012_bind(const tle9012_transport_t *transport)
{
  s_tp = transport;
}

/* ==========================================================================
 * Baixo nivel
 * ========================================================================== */

tle9012_status_t tle9012_write_reg(uint8_t node_id, uint8_t addr, uint16_t data)
{
  if (!tp_ready())
  {
    return TLE9012_ERR_PARAM;
  }

  uint8_t tx[FRAME_LEN_WRITE];
  uint8_t rx[RESP_LEN_WRITE];

  tx[0] = TLE9012_SYNC;
  tx[1] = (uint8_t)(TLE9012_WRITE_BIT | (node_id & 0x3Fu));
  tx[2] = addr;
  tx[3] = (uint8_t)(data >> 8);
  tx[4] = (uint8_t)(data & 0xFFu);
  tx[5] = crc8_j1850(tx, 5u);

  s_tp->flush();

  if (!s_tp->send(tx, FRAME_LEN_WRITE))
  {
    dbg_capture(tx, FRAME_LEN_WRITE, rx, 0u, TLE9012_ERR_TRANSPORT);
    return TLE9012_ERR_TRANSPORT;
  }

  if (!s_tp->recv(rx, RESP_LEN_WRITE, s_tp->timeout_ms))
  {
    const uint16_t got = tp_drain(rx, RESP_LEN_WRITE);
    dbg_capture(tx, FRAME_LEN_WRITE, rx, got, TLE9012_ERR_TIMEOUT);
    return TLE9012_ERR_TIMEOUT;
  }

  if (!crc3_reply_valid(rx[RESP_WR_REPLY]))
  {
    dbg_capture(tx, FRAME_LEN_WRITE, rx, RESP_LEN_WRITE, TLE9012_ERR_CRC);
    return TLE9012_ERR_CRC;
  }

  dbg_capture(tx, FRAME_LEN_WRITE, rx, RESP_LEN_WRITE, TLE9012_OK);
  return TLE9012_OK;
}

tle9012_status_t tle9012_read_reg(uint8_t node_id, uint8_t addr, uint16_t *out)
{
  if ((out == NULL) || !tp_ready())
  {
    return TLE9012_ERR_PARAM;
  }

  uint8_t tx[FRAME_LEN_READ];
  uint8_t rx[RESP_LEN_READ];

  tx[0] = TLE9012_SYNC;
  tx[1] = (uint8_t)(node_id & 0x3Fu);   /* MSB = 0: leitura */
  tx[2] = addr;
  tx[3] = crc8_j1850(tx, 3u);

  s_tp->flush();

  if (!s_tp->send(tx, FRAME_LEN_READ))
  {
    dbg_capture(tx, FRAME_LEN_READ, rx, 0u, TLE9012_ERR_TRANSPORT);
    return TLE9012_ERR_TRANSPORT;
  }

  if (!s_tp->recv(rx, RESP_LEN_READ, s_tp->timeout_ms))
  {
    const uint16_t got = tp_drain(rx, RESP_LEN_READ);
    dbg_capture(tx, FRAME_LEN_READ, rx, got, TLE9012_ERR_TIMEOUT);
    return TLE9012_ERR_TIMEOUT;
  }

  /* O CRC da resposta cobre os 4 bytes do quadro, SYNC incluso. */
  if (crc8_j1850(&rx[RESP_RD_BASE], 4u) != rx[RESP_RD_CRC])
  {
    dbg_capture(tx, FRAME_LEN_READ, rx, RESP_LEN_READ, TLE9012_ERR_CRC);
    return TLE9012_ERR_CRC;
  }

  *out = (uint16_t)(((uint16_t)rx[RESP_RD_DATA_H] << 8) | (uint16_t)rx[RESP_RD_DATA_L]);

  dbg_capture(tx, FRAME_LEN_READ, rx, RESP_LEN_READ, TLE9012_OK);
  return TLE9012_OK;
}

/* ==========================================================================
 * Cadeia
 * ========================================================================== */

void tle9012_wakeup(void)
{
  if (!tp_ready())
  {
    return;
  }

  /* Wake-up do TLE9015 (DS15 sec. 5.1): sinal ALTERNADO de 48 kHz a 1,5 MHz,
   * 4 a 8 periodos. 0x33 a 2 Mbit/s alterna a cada 2 bits (~500 kHz); 8 bytes
   * dao ~16 periodos. Sem isto o transceiver so acordava mexendo no cabo. */
  static const uint8_t wake_pattern[8] =
  {
    0x33u, 0x33u, 0x33u, 0x33u, 0x33u, 0x33u, 0x33u, 0x33u
  };

  s_tp->flush();
  (void)s_tp->send(wake_pattern, (uint16_t)sizeof(wake_pattern));
  tp_delay_us(1000u);   /* t_WAKE: 200 a 500 us */
  s_tp->flush();

  /* Com o transceiver acordado, uma leitura acorda o TLE9012 (UM 3.6.2). */
  uint16_t scratch = 0u;
  (void)tle9012_read_reg(TLE9012_UNASSIGNED_ID, TLE9012_REG_CONFIG, &scratch);
  tp_delay_us(1000u);
}

void tle9012_reset_chain(void)
{
  /* Broadcast alcanca todos os CIs, tenham o NODE_ID que tiverem. Se ninguem
   * estiver enderecado, nao ha final node para confirmar e a escrita "falha":
   * e o caso bom, por isso o resultado e ignorado. */
  (void)tle9012_write_reg(TLE9012_BROADCAST_ID, TLE9012_REG_OP_MODE,
                          TLE9012_OP_MODE_SLEEP_REG_RESET);
  tp_delay_us(5000u);   /* o manual pede 4 ms */

  tle9012_wakeup();
}

tle9012_status_t tle9012_assign_node_id(uint8_t new_id, bool final_node)
{
  if ((new_id == 0u) || (new_id >= TLE9012_BROADCAST_ID))
  {
    return TLE9012_ERR_PARAM;
  }

  uint16_t data = (uint16_t)new_id;

  if (final_node)
  {
    data |= TLE9012_CONFIG_FINAL_NODE;
  }

  /* Enderecado ao ID 0: responde o primeiro CI ainda nao enderecado. */
  return tle9012_write_reg(TLE9012_UNASSIGNED_ID, TLE9012_REG_CONFIG, data);
}

tle9012_status_t tle9012_sleep(uint8_t node_id)
{
  return tle9012_write_reg(node_id, TLE9012_REG_OP_MODE, TLE9012_OP_MODE_SLEEP);
}

tle9012_status_t tle9012_kick_watchdog(uint8_t node_id)
{
  return tle9012_write_reg(node_id, TLE9012_REG_WDOG_CNT, TLE9012_WDOG_CNT_RELOAD);
}

/* ==========================================================================
 * Configuracao
 * ========================================================================== */

tle9012_status_t tle9012_set_channel_mask(uint8_t node_id, uint16_t mask)
{
  if ((mask == 0u) || ((mask & ~0x0FFFu) != 0u))
  {
    return TLE9012_ERR_PARAM;
  }

  return tle9012_write_reg(node_id, TLE9012_REG_PART_CONFIG, mask);
}

static uint16_t ovuv_code_floor(uint16_t mv)
{
  const uint32_t code = ((uint32_t)mv * 1024uL) / TLE9012_OVUV_FSR_MV;
  return (uint16_t)((code > TLE9012_OVUV_THR_MASK) ? TLE9012_OVUV_THR_MASK : code);
}

static uint16_t ovuv_code_ceil(uint16_t mv)
{
  const uint32_t code = (((uint32_t)mv * 1024uL) + (TLE9012_OVUV_FSR_MV - 1uL))
                        / TLE9012_OVUV_FSR_MV;
  return (uint16_t)((code > TLE9012_OVUV_THR_MASK) ? TLE9012_OVUV_THR_MASK : code);
}

static uint16_t ol_code(uint16_t mv)
{
  const uint32_t code = (uint32_t)mv / TLE9012_OL_THR_LSB_MV;
  return (uint16_t)((code > TLE9012_OL_THR_MASK) ? TLE9012_OL_THR_MASK : code);
}

tle9012_status_t tle9012_set_thresholds(uint8_t node_id, uint16_t uv_mv, uint16_t ov_mv,
                                        uint16_t ol_min_mv, uint16_t ol_max_mv)
{
  if (uv_mv >= ov_mv)
  {
    return TLE9012_ERR_PARAM;
  }

  const uint16_t ov_reg = (uint16_t)((ol_code(ol_max_mv) << TLE9012_OL_THR_SHIFT)
                                     | ovuv_code_floor(ov_mv));
  const uint16_t uv_reg = (uint16_t)((ol_code(ol_min_mv) << TLE9012_OL_THR_SHIFT)
                                     | ovuv_code_ceil(uv_mv));

  const tle9012_status_t st = tle9012_write_reg(node_id, TLE9012_REG_OL_OV_THR, ov_reg);

  if (st != TLE9012_OK)
  {
    return st;
  }

  return tle9012_write_reg(node_id, TLE9012_REG_OL_UV_THR, uv_reg);
}

tle9012_status_t tle9012_config_temp(uint8_t node_id, uint8_t n_sensors,
                                     uint8_t i_ntc, uint16_t ot_threshold)
{
  if ((n_sensors == 0u) || (n_sensors > TLE9012_TEMP_CHANNELS) || (i_ntc > 3u))
  {
    return TLE9012_ERR_PARAM;
  }

  /* NR_TEMP_SENSE codifica a QUANTIDADE de sensores a partir do TMP0. */
  const uint16_t cfg = (uint16_t)(((uint16_t)n_sensors << TLE9012_TEMP_CONF_NR_SHIFT)
                                | ((uint16_t)i_ntc    << TLE9012_TEMP_CONF_INTC_SHIFT)
                                | (ot_threshold & TLE9012_TEMP_CONF_OT_MASK));

  return tle9012_write_reg(node_id, TLE9012_REG_TEMP_CONF, cfg);
}

tle9012_status_t tle9012_sync_round_robin(uint8_t node_id)
{
  return tle9012_write_reg(node_id, TLE9012_REG_RR_CONFIG, TLE9012_RR_CONFIG_SYNC_ON);
}

tle9012_status_t tle9012_set_fault_mask(uint8_t node_id, uint16_t mask)
{
  return tle9012_write_reg(node_id, TLE9012_REG_FAULT_MASK, mask);
}

tle9012_status_t tle9012_multiread_configure(void)
{
  return tle9012_write_reg(TLE9012_BROADCAST_ID, TLE9012_REG_MULTI_READ_CFG,
                           TLE9012_MULTIREAD_CFG_ALL_CELLS);
}

/* ==========================================================================
 * Medicao
 * ========================================================================== */

tle9012_status_t tle9012_start_measurement(uint8_t node_id)
{
  return tle9012_write_reg(node_id, TLE9012_REG_MEAS_CTRL, TLE9012_MEAS_CTRL_PCVM_16BIT);
}

tle9012_status_t tle9012_wait_measurement(uint8_t node_id, uint16_t max_polls)
{
  for (uint16_t i = 0u; i < max_polls; i++)
  {
    uint16_t ctrl = 0u;
    const tle9012_status_t st = tle9012_read_reg(node_id, TLE9012_REG_MEAS_CTRL, &ctrl);

    if (st != TLE9012_OK)
    {
      return st;
    }

    if ((ctrl & TLE9012_MEAS_CTRL_PCVM_START) == 0u)
    {
      return TLE9012_OK;   /* o CI limpou o bit: conversao concluida */
    }

    tp_delay_us(100u);
  }

  return TLE9012_ERR_TIMEOUT;
}

tle9012_status_t tle9012_multiread_cells_raw(uint8_t node_id, uint16_t raw[TLE9012_CHANNELS])
{
  if ((raw == NULL) || !tp_ready())
  {
    return TLE9012_ERR_PARAM;
  }

  uint8_t tx[FRAME_LEN_READ];
  uint8_t rx[FRAME_LEN_READ + (TLE9012_MULTIREAD_CELL_FRAMES * MR_FRAME_LEN)];
  const uint16_t expected = (uint16_t)sizeof(rx);

  tx[0] = TLE9012_SYNC;
  tx[1] = (uint8_t)(node_id & 0x3Fu);
  tx[2] = TLE9012_REG_MULTI_READ;
  tx[3] = crc8_j1850(tx, 3u);

  s_tp->flush();

  if (!s_tp->send(tx, FRAME_LEN_READ))
  {
    dbg_capture(tx, FRAME_LEN_READ, rx, 0u, TLE9012_ERR_TRANSPORT);
    return TLE9012_ERR_TRANSPORT;
  }

  if (!s_tp->recv(rx, expected, s_tp->timeout_ms))
  {
    const uint16_t got = tp_drain(rx, expected);
    dbg_capture(tx, FRAME_LEN_READ, rx, got, TLE9012_ERR_TIMEOUT);
    return TLE9012_ERR_TIMEOUT;
  }

  /* Todos os CRCs antes de aceitar qualquer valor: se fecham, o passo de 5 bytes
   * esta certo e a rajada foi interpretada certo. */
  for (uint8_t i = 0u; i < TLE9012_MULTIREAD_CELL_FRAMES; i++)
  {
    const uint8_t *f = &rx[FRAME_LEN_READ + ((uint16_t)i * MR_FRAME_LEN)];

    if (crc8_j1850(f, 4u) != f[MR_FRAME_CRC])
    {
      dbg_capture(tx, FRAME_LEN_READ, rx, expected, TLE9012_ERR_CRC);
      return TLE9012_ERR_CRC;
    }
  }

  for (uint8_t i = 0u; i < TLE9012_MULTIREAD_CELL_FRAMES; i++)
  {
    const uint8_t *f = &rx[FRAME_LEN_READ + ((uint16_t)i * MR_FRAME_LEN)];

    /* PCVM_SEL = 0xC entrega "Cell 11-0": ordem decrescente. A ordem ainda nao
     * foi conferida com celulas desbalanceadas (relatorio, sec. 7). */
    const uint8_t ch = (uint8_t)(TLE9012_MULTIREAD_CELL_FRAMES - 1u - i);

    raw[ch] = (uint16_t)(((uint16_t)f[MR_FRAME_DATA_H] << 8) | (uint16_t)f[MR_FRAME_DATA_L]);
  }

  dbg_capture(tx, FRAME_LEN_READ, rx, FRAME_LEN_READ, TLE9012_OK);
  return TLE9012_OK;
}

tle9012_status_t tle9012_read_cells_raw(uint8_t node_id, uint16_t mask,
                                        uint16_t raw[TLE9012_CHANNELS])
{
  if (raw == NULL)
  {
    return TLE9012_ERR_PARAM;
  }

  for (uint8_t ch = 0u; ch < TLE9012_CHANNELS; ch++)
  {
    if ((mask & (uint16_t)(1u << ch)) == 0u)
    {
      continue;
    }

    const tle9012_status_t st = tle9012_read_reg(node_id,
                                                 (uint8_t)(TLE9012_REG_PCVM_0 + ch),
                                                 &raw[ch]);
    if (st != TLE9012_OK)
    {
      return st;
    }
  }

  return TLE9012_OK;
}

uint16_t tle9012_raw_to_mv(uint16_t raw)
{
  return (uint16_t)(((uint32_t)raw * TLE9012_PCVM_FSR_MV) >> 16);
}

/* ==========================================================================
 * Temperatura
 * ========================================================================== */

tle9012_status_t tle9012_read_temp_raw(uint8_t node_id, tle9012_temp_raw_t *out, uint8_t n)
{
  if ((out == NULL) || (n == 0u) || (n > TLE9012_TEMP_CHANNELS))
  {
    return TLE9012_ERR_PARAM;
  }

  for (uint8_t z = 0u; z < n; z++)
  {
    uint16_t reg = 0u;
    const tle9012_status_t st = tle9012_read_reg(node_id,
                                                 (uint8_t)(TLE9012_REG_EXT_TEMP_0 + z), &reg);
    if (st != TLE9012_OK)
    {
      return st;
    }

    out[z].reg    = reg;
    out[z].result = (uint16_t)(reg & TLE9012_TEMP_RESULT_MASK);
    out[z].intc   = (uint8_t)((reg >> TLE9012_TEMP_INTC_SHIFT) & TLE9012_TEMP_INTC_MASK);
    out[z].valid  = ((reg & TLE9012_TEMP_VALID_BIT)  != 0u);
    out[z].pd_err = ((reg & TLE9012_TEMP_PD_ERR_BIT) != 0u);
  }

  return TLE9012_OK;
}

uint32_t tle9012_temp_raw_to_ohms(uint16_t result, uint8_t intc, uint16_t r_series_ohm)
{
  /* 2 V / (2^10 x 320 uA) = 6,103515625 = 25000 / 4096 exatos.
   * Pior caso: 1023 x 64 x 25000 = 1,64e9, cabe em uint32. */
  const uint32_t gain   = 1uL << (2u * (intc & 3u));
  const uint32_t scaled = ((uint32_t)result * gain * 25000uL) >> 12;

  return (scaled > (uint32_t)r_series_ohm) ? (scaled - (uint32_t)r_series_ohm) : 0u;
}

uint16_t tle9012_ohms_to_temp_result(uint32_t ntc_ohm, uint8_t intc, uint16_t r_series_ohm)
{
  const uint64_t num = ((uint64_t)ntc_ohm + r_series_ohm) * 4096uLL;
  const uint64_t den = 25000uLL << (2u * (intc & 3u));
  const uint64_t res = (num + (den / 2u)) / den;

  return (uint16_t)((res > TLE9012_TEMP_RESULT_MASK) ? TLE9012_TEMP_RESULT_MASK : res);
}

uint32_t tle9012_compensate_parallel(uint32_t r_measured, uint32_t r_parallel)
{
  if (r_parallel == 0u)
  {
    return r_measured;
  }

  /* O paralelo de qualquer coisa com R_paralelo e sempre menor que ele: se o
   * medido chegou la, a leitura ou o valor do paralelo estao errados. */
  if (r_measured >= r_parallel)
  {
    return 0u;
  }

  return (uint32_t)(((uint64_t)r_measured * r_parallel) / (uint64_t)(r_parallel - r_measured));
}

uint32_t tle9012_apply_parallel(uint32_t r_ntc, uint32_t r_parallel)
{
  if (r_parallel == 0u)
  {
    return r_ntc;
  }

  return (uint32_t)(((uint64_t)r_ntc * r_parallel) / ((uint64_t)r_ntc + r_parallel));
}

/* ==========================================================================
 * Diagnostico
 * ========================================================================== */

tle9012_status_t tle9012_read_diag(uint8_t node_id, tle9012_diag_t *out)
{
  if (out == NULL)
  {
    return TLE9012_ERR_PARAM;
  }

  tle9012_status_t st = tle9012_read_reg(node_id, TLE9012_REG_GEN_DIAG, &out->gen_diag);
  if (st == TLE9012_OK) { st = tle9012_read_reg(node_id, TLE9012_REG_CELL_UV, &out->cell_uv); }
  if (st == TLE9012_OK) { st = tle9012_read_reg(node_id, TLE9012_REG_CELL_OV, &out->cell_ov); }
  if (st == TLE9012_OK) { st = tle9012_read_reg(node_id, TLE9012_REG_EXT_TEMP_DIAG,
                                                &out->ext_temp_diag); }
  if (st != TLE9012_OK)
  {
    return st;
  }

  out->bal_oc = 0u;
  out->bal_uc = 0u;

  /* Detalhe do balanceamento so quando o resumo acusa: poupa duas leituras por no. */
  if ((out->gen_diag & TLE9012_DIAG_BAL_ERR_OC) != 0u)
  {
    st = tle9012_read_reg(node_id, TLE9012_REG_BAL_DIAG_OC, &out->bal_oc);
  }
  if ((st == TLE9012_OK) && ((out->gen_diag & TLE9012_DIAG_BAL_ERR_UC) != 0u))
  {
    st = tle9012_read_reg(node_id, TLE9012_REG_BAL_DIAG_UC, &out->bal_uc);
  }

  return st;
}

tle9012_status_t tle9012_clear_all_faults(uint8_t node_id)
{
  /* GEN_DIAG e rocwl: '0' limpa o bit e reseta o registrador detalhado. */
  return tle9012_write_reg(node_id, TLE9012_REG_GEN_DIAG, 0x0000u);
}

tle9012_status_t tle9012_clear_bits(uint8_t node_id, uint8_t addr, uint16_t clear_mask)
{
  if (clear_mask == 0u)
  {
    return TLE9012_OK;
  }

  return tle9012_write_reg(node_id, addr, (uint16_t)~clear_mask);
}

/* ==========================================================================
 * Balanceamento e GPIO
 * ========================================================================== */

tle9012_status_t tle9012_set_balancing(uint8_t node_id, uint16_t mask)
{
  return tle9012_write_reg(node_id, TLE9012_REG_BAL_SETTINGS, (uint16_t)(mask & 0x0FFFu));
}

tle9012_status_t tle9012_set_bal_pwm(uint8_t node_id, uint8_t steps)
{
  if ((steps == 0u) || (steps > 8u))
  {
    return TLE9012_ERR_PARAM;   /* 0 % e "desligar as chaves", nao um PWM */
  }

  /* BAL_PWM: 000b = 100 % (8 passos), 001b = 87,5 % ... 111b = 12,5 % (1 passo). */
  return tle9012_write_reg(node_id, TLE9012_REG_BAL_PWM,
                           (uint16_t)((8u - steps) & TLE9012_BAL_PWM_MASK));
}

tle9012_status_t tle9012_set_pwm0_output(uint8_t node_id, bool high)
{
  const uint16_t v = (uint16_t)(TLE9012_GPIO_DIR_PWM0 | (high ? TLE9012_GPIO_OUT_PWM0 : 0u));
  return tle9012_write_reg(node_id, TLE9012_REG_GPIO, v);
}
