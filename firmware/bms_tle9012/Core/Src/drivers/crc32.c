/**
 * @file    crc32.c
 * @brief   CRC-32 bit a bit: a tabela de parametros tem centenas de bytes e e
 *          calculada so no boot e ao gravar, entao nao compensa gastar 1 KB de tabela.
 */

#include "drivers/crc32.h"

uint32_t crc32_calc(const void *data, uint32_t len)
{
  const uint8_t *p = (const uint8_t *)data;
  uint32_t crc = 0xFFFFFFFFu;

  for (uint32_t i = 0u; i < len; i++)
  {
    crc ^= p[i];

    for (uint8_t b = 0u; b < 8u; b++)
    {
      crc = ((crc & 1u) != 0u) ? ((crc >> 1) ^ 0xEDB88320u) : (crc >> 1);
    }
  }

  return crc ^ 0xFFFFFFFFu;
}
