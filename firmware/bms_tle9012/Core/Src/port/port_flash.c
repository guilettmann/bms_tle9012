/**
 * @file    port_flash.c
 * @brief   Flash do STM32G491: banco unico, paginas de FLASH_PAGE_SIZE, gravacao
 *          em palavra dupla (64 bits).
 */

#include "port/port_flash.h"
#include "port/port_wdg.h"
#include "stm32g4xx_hal.h"

#include <string.h>

bool port_flash_erase(uint32_t addr, uint32_t size)
{
  if (((addr - FLASH_BASE) % FLASH_PAGE_SIZE) != 0u)
  {
    return false;
  }

  FLASH_EraseInitTypeDef e = {0};
  uint32_t bad_page = 0u;

  e.TypeErase = FLASH_TYPEERASE_PAGES;
  e.Banks     = FLASH_BANK_1;
  e.Page      = (addr - FLASH_BASE) / FLASH_PAGE_SIZE;
  e.NbPages   = (size + FLASH_PAGE_SIZE - 1u) / FLASH_PAGE_SIZE;

  port_wdg_refresh();
  (void)HAL_FLASH_Unlock();
  __HAL_FLASH_CLEAR_FLAG(FLASH_FLAG_ALL_ERRORS);

  const HAL_StatusTypeDef st = HAL_FLASHEx_Erase(&e, &bad_page);

  (void)HAL_FLASH_Lock();
  port_wdg_refresh();

  return (st == HAL_OK);
}

bool port_flash_write(uint32_t addr, const void *data, uint32_t len)
{
  if ((addr % 8u) != 0u)
  {
    return false;
  }

  const uint8_t *p  = (const uint8_t *)data;
  bool           ok = true;

  (void)HAL_FLASH_Unlock();
  __HAL_FLASH_CLEAR_FLAG(FLASH_FLAG_ALL_ERRORS);

  for (uint32_t off = 0u; (off < len) && ok; off += 8u)
  {
    uint8_t  chunk[8];
    uint64_t dw;
    const uint32_t n = ((len - off) >= 8u) ? 8u : (len - off);

    memset(chunk, 0xFF, sizeof(chunk));
    memcpy(chunk, &p[off], n);
    memcpy(&dw, chunk, sizeof(dw));

    ok = (HAL_FLASH_Program(FLASH_TYPEPROGRAM_DOUBLEWORD, addr + off, dw) == HAL_OK);
    port_wdg_refresh();
  }

  (void)HAL_FLASH_Lock();

  /* Confere o que ficou gravado. */
  return ok && (memcmp((const void *)addr, data, len) == 0);
}
