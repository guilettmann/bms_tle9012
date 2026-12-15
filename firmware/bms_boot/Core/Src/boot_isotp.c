/**
 * @file    boot_isotp.c
 * @brief   ISO-TP (ISO 15765-2): junta os quadros de 8 bytes numa mensagem.
 *          0x0n quadro unico | 0x1n primeiro | 0x2n consecutivo | 0x3n controle de fluxo
 */
#include "boot.h"
#include <string.h>

#define N_CR_MS 1000u    /* tempo maximo entre quadros consecutivos */

static uint8_t  s_buf[ISOTP_MAX];
static uint16_t s_total, s_got;
static uint8_t  s_sn;
static uint32_t s_t;

int isotp_poll(uint8_t *msg)
{
  uint8_t d[8], n;

  if ((s_total != 0u) && ((HAL_GetTick() - s_t) > N_CR_MS)) { s_total = 0u; }
  if (!can_recv(d, &n) || (n < 2u)) { return 0; }

  switch (d[0] >> 4)
  {
    case 0x0u:
    {
      const uint8_t len = d[0] & 0x0Fu;
      s_total = 0u;
      if ((len == 0u) || (len > 7u) || (len > (n - 1u))) { return 0; }
      memcpy(msg, &d[1], len);
      return len;
    }
    case 0x1u:
    {
      /* Controle de fluxo: pode mandar tudo, sem pausa. */
      uint8_t fc[8] = { 0x30u, 0u, 0u, 0xCCu, 0xCCu, 0xCCu, 0xCCu, 0xCCu };
      const uint16_t len = (uint16_t)(((d[0] & 0x0Fu) << 8) | d[1]);
      s_total = 0u;
      if ((n < 8u) || (len < 8u)) { return 0; }
      if (len > ISOTP_MAX)                /* nao cabe */
      {
        fc[0] = 0x32u;
        (void)can_send(fc);
        return 0;
      }
      memcpy(s_buf, &d[2], 6u);
      s_total = len;
      s_got   = 6u;
      s_sn    = 1u;
      s_t     = HAL_GetTick();
      (void)can_send(fc);
      return 0;
    }
    case 0x2u:
    {
      if (s_total == 0u) { return 0; }
      const uint16_t rest = (uint16_t)(s_total - s_got);
      const uint8_t  k    = (uint8_t)((rest < 7u) ? rest : 7u);
      if (((d[0] & 0x0Fu) != s_sn) || (n < (k + 1u)))   /* perdeu quadro: o PC repete o bloco */
      {
        s_total = 0u;
        return 0;
      }
      memcpy(&s_buf[s_got], &d[1], k);
      s_got = (uint16_t)(s_got + k);
      s_sn  = (s_sn + 1u) & 0x0Fu;
      s_t   = HAL_GetTick();
      if (s_got < s_total) { return 0; }

      const int len = s_total;
      s_total = 0u;
      memcpy(msg, s_buf, (size_t)len);
      return len;
    }
    default:
      return 0;
  }
}

/** Espera o controle de fluxo do PC. */
static bool wait_fc(uint8_t *bs, uint8_t *st)
{
  uint8_t d[8], n;
  uint32_t t0 = HAL_GetTick();

  while ((HAL_GetTick() - t0) < N_CR_MS)
  {
    if (can_recv(d, &n) && (n >= 3u) && ((d[0] >> 4) == 0x3u))
    {
      if ((d[0] & 0x0Fu) == 1u) { t0 = HAL_GetTick(); continue; }   /* "espere" */
      if ((d[0] & 0x0Fu) != 0u) { return false; }
      *bs = d[1];
      *st = (d[2] <= 127u) ? d[2] : 1u;
      return true;
    }
  }
  return false;
}

bool isotp_send(const uint8_t *msg, uint16_t len)
{
  uint8_t d[8];
  memset(d, 0xCC, sizeof(d));

  if (len <= 7u)
  {
    d[0] = (uint8_t)len;
    memcpy(&d[1], msg, len);
    return can_send(d);
  }

  d[0] = (uint8_t)(0x10u | (len >> 8));
  d[1] = (uint8_t)len;
  memcpy(&d[2], msg, 6u);

  uint8_t bs = 0u, st = 0u, sn = 1u, sent = 0u;
  if (!can_send(d) || !wait_fc(&bs, &st)) { return false; }

  for (uint16_t off = 6u; off < len; )
  {
    if ((bs != 0u) && (sent == bs))
    {
      if (!wait_fc(&bs, &st)) { return false; }
      sent = 0u;
    }
    const uint16_t rest = (uint16_t)(len - off);
    const uint16_t k    = (rest < 7u) ? rest : 7u;
    memset(d, 0xCC, sizeof(d));
    d[0] = (uint8_t)(0x20u | sn);
    memcpy(&d[1], &msg[off], k);
    if (st != 0u) { HAL_Delay(st); }
    if (!can_send(d)) { return false; }
    sn  = (sn + 1u) & 0x0Fu;
    off = (uint16_t)(off + k);
    sent++;
  }
  return true;
}
