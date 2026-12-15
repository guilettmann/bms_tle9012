/**
 * @file    boot_uds.c
 * @brief   Servicos UDS (ISO 14229) da gravacao. Sequencia do PC:
 *
 *   10 02              sessao de programacao
 *   22 F1 80 / F1 91   versao do boot / nome da placa
 *   27 01, 27 02       destrava (ver key_from_seed)
 *   31 01 FF 00 44 ..  apaga (endereco e tamanho)
 *   34 00 44 ..        pede o download
 *   36 nn ..           blocos de 1024 bytes, contador de 1 a FF e volta em 00
 *   37                 fim da transferencia
 *   31 01 FF 01 ..     confere o CRC32 e grava o registro que libera o app
 *   11 01              reinicia
 */
#include "boot.h"
#include <string.h>

#define NRC_NOT_SUPPORTED   0x11u
#define NRC_SUBFUNCTION     0x12u
#define NRC_LENGTH          0x13u
#define NRC_CONDITIONS      0x22u
#define NRC_SEQUENCE        0x24u
#define NRC_RANGE           0x31u
#define NRC_SECURITY        0x33u
#define NRC_KEY             0x35u
#define NRC_PROGRAMMING     0x72u
#define NRC_BLOCK_COUNTER   0x73u
#define NRC_PENDING         0x78u
#define NRC_SESSION         0x7Fu

#define BLOCK_BYTES         (ISOTP_MAX - 2u)

static uint8_t  s_session;          /* 1 = padrao, 2 = programacao */
static bool     s_unlocked, s_seeded;
static bool     s_erased, s_active, s_done;
static uint32_t s_seed, s_size, s_erased_size, s_off;
static uint8_t  s_block;

static uint32_t be32(const uint8_t *p)
{
  return ((uint32_t)p[0] << 24) | ((uint32_t)p[1] << 16) | ((uint32_t)p[2] << 8) | p[3];
}

static void nrc(uint8_t sid, uint8_t code)
{
  const uint8_t r[3] = { 0x7Fu, sid, code };
  (void)isotp_send(r, 3u);
}

/** Protege contra acidente (outra ferramenta no barramento), nao contra ataque:
 *  o algoritmo esta neste arquivo, que e publico. */
static uint32_t key_from_seed(uint32_t s)
{
  s ^= 0x414D5032u;                       /* "AMP2" */
  s  = (s << 7) | (s >> 25);
  return (s * 0x9E3779B1u) + 227u;
}

static void clear_download(void)
{
  s_erased = false;
  s_active = false;
  s_done   = false;
  s_off    = 0u;
}

void uds_init(bool programming)
{
  s_session  = programming ? 2u : 1u;
  s_unlocked = false;
  s_seeded   = false;
  clear_download();
  if (programming)                        /* responde o 10 02 que o firmware recebeu */
  {
    const uint8_t r[6] = { 0x50u, 0x02u, 0x00u, 0x32u, 0x01u, 0xF4u };
    (void)isotp_send(r, 6u);
  }
}

bool uds_programming(void)
{
  return s_session == 2u;
}

static bool erase(uint32_t size)
{
  uint32_t t0 = HAL_GetTick();

  nrc(0x31u, NRC_PENDING);
  clear_download();
  /* O registro cai primeiro: daqui em diante o app velho nao vale mais. */
  if (!flash_erase_page(BOOT_REC_ADDR)) { return false; }
  for (uint32_t a = BOOT_APP_ADDR; a < (BOOT_APP_ADDR + size); a += FLASH_PAGE_SIZE)
  {
    if (!flash_erase_page(a)) { return false; }
    if ((HAL_GetTick() - t0) > 1000u)
    {
      t0 = HAL_GetTick();
      nrc(0x31u, NRC_PENDING);
    }
  }
  s_erased      = true;
  s_erased_size = size;
  return true;
}

static bool finish(uint32_t crc, uint32_t size)
{
  if ((size != s_size) || !app_vector_ok() || (app_info()->magic != BOOT_INFO_MAGIC) ||
      (app_info()->board != BOOT_BOARD) || (crc32_calc((const uint8_t *)BOOT_APP_ADDR, size) != crc))
  {
    return false;
  }
  const boot_record_t r = { .size = size, .crc = crc, .magic = BOOT_REC_MAGIC, .not_crc = ~crc };
  return flash_write(BOOT_REC_ADDR, (const uint8_t *)&r, sizeof(r)) && app_valid();
}

static void routine(const uint8_t *m, uint16_t len)
{
  if (len < 4u)       { nrc(0x31u, NRC_LENGTH); return; }
  if (m[1] != 0x01u)  { nrc(0x31u, NRC_SUBFUNCTION); return; }

  const uint16_t id = (uint16_t)((m[2] << 8) | m[3]);
  uint8_t r[5] = { 0x71u, 0x01u, m[2], m[3], 0u };

  if (id == 0xFF00u)
  {
    if (len != 13u) { nrc(0x31u, NRC_LENGTH); return; }
    const uint32_t size = be32(&m[9]);
    if ((m[4] != 0x44u) || (be32(&m[5]) != BOOT_APP_ADDR) || (size == 0u) || (size > BOOT_APP_MAX))
    {
      nrc(0x31u, NRC_RANGE);
      return;
    }
    if (!erase(size)) { nrc(0x31u, NRC_PROGRAMMING); return; }
  }
  else if (id == 0xFF01u)
  {
    if (len != 12u) { nrc(0x31u, NRC_LENGTH); return; }
    if (!s_done)    { nrc(0x31u, NRC_SEQUENCE); return; }
    r[4] = finish(be32(&m[4]), be32(&m[8])) ? 0u : 1u;
    clear_download();
  }
  else
  {
    nrc(0x31u, NRC_RANGE);
    return;
  }
  (void)isotp_send(r, 5u);
}

static void transfer(const uint8_t *m, uint16_t len)
{
  if (len < 3u)  { nrc(0x36u, NRC_LENGTH); return; }
  if (!s_active) { nrc(0x36u, NRC_SEQUENCE); return; }

  const uint8_t  r[2] = { 0x76u, m[1] };
  const uint32_t n    = (uint32_t)len - 2u;
  const uint32_t rest = s_size - s_off;

  if ((m[1] == (uint8_t)(s_block - 1u)) && (s_off != 0u))
  {
    (void)isotp_send(r, 2u);              /* repetido: a resposta se perdeu; ja esta gravado */
    return;
  }
  if (m[1] != s_block) { nrc(0x36u, NRC_BLOCK_COUNTER); return; }
  /* So o ultimo bloco pode ser menor: a flash grava de 8 em 8 bytes. */
  if ((n > rest) || ((n != BLOCK_BYTES) && (n != rest))) { nrc(0x36u, NRC_RANGE); return; }
  if (!flash_write(BOOT_APP_ADDR + s_off, &m[2], n))
  {
    clear_download();
    nrc(0x36u, NRC_PROGRAMMING);
    return;
  }
  s_off += n;
  s_block++;
  (void)isotp_send(r, 2u);
}

static void read_did(const uint8_t *m, uint16_t len)
{
  uint8_t  r[32] = { 0x62u };
  uint16_t n     = 3u;

  if (len != 3u) { nrc(0x22u, NRC_LENGTH); return; }
  r[1] = m[1];
  r[2] = m[2];
  switch ((m[1] << 8) | m[2])
  {
    case 0xF180:
      memcpy(&r[3], BOOT_VERSION_STR, sizeof(BOOT_VERSION_STR) - 1u);
      n = (uint16_t)(n + sizeof(BOOT_VERSION_STR) - 1u);
      break;
    case 0xF191:
      memcpy(&r[3], BOOT_BOARD_STR, sizeof(BOOT_BOARD_STR) - 1u);
      n = (uint16_t)(n + sizeof(BOOT_BOARD_STR) - 1u);
      break;
    case 0xF186:
      r[3] = s_session;
      n = 4u;
      break;
    case 0xF189:                          /* versao e modo do app gravado */
      if (!app_valid()) { nrc(0x22u, NRC_CONDITIONS); return; }
      memcpy(&r[3], &app_info()->major, 4u);
      n = 7u;
      break;
    default:
      nrc(0x22u, NRC_RANGE);
      return;
  }
  (void)isotp_send(r, n);
}

static void security(const uint8_t *m, uint16_t len)
{
  if (s_session != 2u) { nrc(0x27u, NRC_SESSION); return; }
  if (len < 2u)        { nrc(0x27u, NRC_LENGTH); return; }

  if (m[1] == 0x01u)
  {
    if (len != 2u) { nrc(0x27u, NRC_LENGTH); return; }
    s_seed = (HAL_GetTick() * 2654435761u) ^ SysTick->VAL ^ HAL_GetUIDw0();
    if (s_seed == 0u) { s_seed = 1u; }
    const uint32_t v = s_unlocked ? 0u : s_seed;         /* semente 0 = ja destravado */
    const uint8_t  r[6] = { 0x67u, 0x01u, (uint8_t)(v >> 24), (uint8_t)(v >> 16), (uint8_t)(v >> 8), (uint8_t)v };
    s_seeded = !s_unlocked;
    (void)isotp_send(r, 6u);
  }
  else if (m[1] == 0x02u)
  {
    const uint8_t r[2] = { 0x67u, 0x02u };
    if (len != 6u)  { nrc(0x27u, NRC_LENGTH); return; }
    if (!s_seeded)  { nrc(0x27u, NRC_SEQUENCE); return; }
    s_seeded = false;
    if (be32(&m[2]) != key_from_seed(s_seed)) { nrc(0x27u, NRC_KEY); return; }
    s_unlocked = true;
    (void)isotp_send(r, 2u);
  }
  else
  {
    nrc(0x27u, NRC_SUBFUNCTION);
  }
}

void uds_handle(const uint8_t *m, uint16_t len)
{
  const uint8_t sid = m[0];

  /* Servicos que mexem na flash: so em programacao e destravado. */
  if ((sid == 0x31u) || (sid == 0x34u) || (sid == 0x36u) || (sid == 0x37u))
  {
    if (s_session != 2u) { nrc(sid, NRC_SESSION); return; }
    if (!s_unlocked)     { nrc(sid, NRC_SECURITY); return; }
  }

  switch (sid)
  {
    case 0x10u:                           /* DiagnosticSessionControl */
    {
      if (len != 2u) { nrc(sid, NRC_LENGTH); return; }
      const uint8_t sub = m[1] & 0x7Fu;
      if ((sub != 1u) && (sub != 2u)) { nrc(sid, NRC_SUBFUNCTION); return; }
      const uint8_t r[6] = { 0x50u, sub, 0x00u, 0x32u, 0x01u, 0xF4u };   /* P2 50 ms, P2* 5 s */
      s_session  = sub;
      s_unlocked = false;
      s_seeded   = false;
      clear_download();
      if ((m[1] & 0x80u) == 0u) { (void)isotp_send(r, 6u); }
      return;
    }
    case 0x11u:                           /* ECUReset */
    {
      const uint8_t r[2] = { 0x51u, 0x01u };
      if (len != 2u) { nrc(sid, NRC_LENGTH); return; }
      if ((m[1] & 0x7Fu) != 1u) { nrc(sid, NRC_SUBFUNCTION); return; }
      if ((m[1] & 0x80u) == 0u) { (void)isotp_send(r, 2u); }
      can_flush();
      boot_reset(0u);
      return;
    }
    case 0x3Eu:                           /* TesterPresent */
    {
      const uint8_t r[2] = { 0x7Eu, 0x00u };
      if (len != 2u) { nrc(sid, NRC_LENGTH); return; }
      if ((m[1] & 0x7Fu) != 0u) { nrc(sid, NRC_SUBFUNCTION); return; }
      if ((m[1] & 0x80u) == 0u) { (void)isotp_send(r, 2u); }
      return;
    }
    case 0x22u: read_did(m, len); return;
    case 0x27u: security(m, len); return;
    case 0x31u: routine(m, len);  return;

    case 0x34u:                           /* RequestDownload */
    {
      const uint8_t r[4] = { 0x74u, 0x20u, (uint8_t)(ISOTP_MAX >> 8), (uint8_t)ISOTP_MAX };
      if (len != 11u) { nrc(sid, NRC_LENGTH); return; }
      if (!s_erased)  { nrc(sid, NRC_SEQUENCE); return; }
      if ((m[1] != 0x00u) || (m[2] != 0x44u) || (be32(&m[3]) != BOOT_APP_ADDR) || (be32(&m[7]) != s_erased_size))
      {
        nrc(sid, NRC_RANGE);
        return;
      }
      clear_download();
      s_size   = s_erased_size;
      s_active = true;
      s_block  = 1u;
      (void)isotp_send(r, 4u);
      return;
    }
    case 0x36u: transfer(m, len); return;

    case 0x37u:                           /* RequestTransferExit */
    {
      const uint8_t r[1] = { 0x77u };
      if (!s_active || (s_off != s_size)) { nrc(sid, NRC_SEQUENCE); return; }
      s_active = false;
      s_done   = true;
      (void)isotp_send(r, 1u);
      return;
    }
    default:
      nrc(sid, NRC_NOT_SUPPORTED);
      return;
  }
}
