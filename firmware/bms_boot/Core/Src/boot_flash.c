/**
 * @file    boot_flash.c
 * @brief   Flash do STM32G491 (paginas de 2 KB, palavra de 64 bits), CRC e registro do app.
 */
#include "boot.h"
#include <string.h>

/** So o app e o registro: o bootloader nunca apaga a si mesmo nem os parametros. */
static bool in_range(uint32_t addr, uint32_t len)
{
  const uint32_t end = BOOT_REC_ADDR + FLASH_PAGE_SIZE;
  return (addr >= BOOT_APP_ADDR) && (addr < end) && (len <= (end - addr));
}

bool flash_erase_page(uint32_t addr)
{
  FLASH_EraseInitTypeDef e = {0};
  uint32_t bad = 0u;

  if (!in_range(addr, FLASH_PAGE_SIZE) || ((addr % FLASH_PAGE_SIZE) != 0u)) { return false; }
  e.TypeErase = FLASH_TYPEERASE_PAGES;
  e.Banks     = FLASH_BANK_1;
  e.Page      = (addr - FLASH_BASE) / FLASH_PAGE_SIZE;
  e.NbPages   = 1u;

  (void)HAL_FLASH_Unlock();
  __HAL_FLASH_CLEAR_FLAG(FLASH_FLAG_ALL_ERRORS);
  const bool ok = (HAL_FLASHEx_Erase(&e, &bad) == HAL_OK);
  (void)HAL_FLASH_Lock();
  return ok;
}

bool flash_write(uint32_t addr, const uint8_t *p, uint32_t len)
{
  bool ok = in_range(addr, len) && ((addr % 8u) == 0u);
  if (!ok) { return false; }

  (void)HAL_FLASH_Unlock();
  __HAL_FLASH_CLEAR_FLAG(FLASH_FLAG_ALL_ERRORS);
  for (uint32_t off = 0u; ok && (off < len); off += 8u)
  {
    uint64_t dw = UINT64_MAX;
    memcpy(&dw, &p[off], ((len - off) < 8u) ? (len - off) : 8u);
    ok = (HAL_FLASH_Program(FLASH_TYPEPROGRAM_DOUBLEWORD, addr + off, dw) == HAL_OK);
  }
  (void)HAL_FLASH_Lock();

  /* A conferencia tem de ler a flash, e nao uma copia antiga na cache. */
  __HAL_FLASH_DATA_CACHE_DISABLE();
  __HAL_FLASH_DATA_CACHE_RESET();
  __HAL_FLASH_DATA_CACHE_ENABLE();
  return ok && (memcmp((const void *)addr, p, len) == 0);
}

/** CRC-32 do zlib (0xEDB88320), meio byte por vez. */
uint32_t crc32_calc(const uint8_t *p, uint32_t len)
{
  static const uint32_t t[16] = {
    0x00000000u, 0x1DB71064u, 0x3B6E20C8u, 0x26D930ACu, 0x76DC4190u, 0x6B6B51F4u, 0x4DB26158u, 0x5005713Cu,
    0xEDB88320u, 0xF00F9344u, 0xD6D6A3E8u, 0xCB61B38Cu, 0x9B64C2B0u, 0x86D3D2D4u, 0xA00AE278u, 0xBDBDF21Cu };
  uint32_t c = 0xFFFFFFFFu;

  while (len-- != 0u)
  {
    c ^= *p++;
    c = (c >> 4) ^ t[c & 0x0Fu];
    c = (c >> 4) ^ t[c & 0x0Fu];
  }
  return ~c;
}

const boot_app_info_t *app_info(void)
{
  return (const boot_app_info_t *)(BOOT_APP_ADDR + BOOT_INFO_OFFSET);
}

/** Pilha dentro da RAM e vetor de reset dentro do app. */
bool app_vector_ok(void)
{
  const uint32_t sp = ((const uint32_t *)BOOT_APP_ADDR)[0];
  const uint32_t pc = ((const uint32_t *)BOOT_APP_ADDR)[1];
  return (sp > SRAM1_BASE) && (sp <= (SRAM1_BASE + (112u * 1024u))) && ((sp % 8u) == 0u) &&
         ((pc & 1u) != 0u) && (pc > BOOT_APP_ADDR) && (pc < (BOOT_APP_ADDR + BOOT_APP_MAX));
}

bool app_valid(void)
{
  const boot_record_t *r = (const boot_record_t *)BOOT_REC_ADDR;
  return (r->magic == BOOT_REC_MAGIC) && (r->not_crc == ~r->crc) &&
         (r->size > (BOOT_INFO_OFFSET + sizeof(boot_app_info_t))) && (r->size <= BOOT_APP_MAX) &&
         app_vector_ok() && (app_info()->magic == BOOT_INFO_MAGIC) && (app_info()->board == BOOT_BOARD) &&
         (crc32_calc((const uint8_t *)BOOT_APP_ADDR, r->size) == r->crc);
}
