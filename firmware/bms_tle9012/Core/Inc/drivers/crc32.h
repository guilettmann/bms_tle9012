/**
 * @file    crc32.h
 * @brief   CRC-32 (IEEE 802.3, polinomio refletido 0xEDB88320), por software.
 *          Usado na tabela de parametros da flash. Sem dependencias.
 */

#ifndef CRC32_H
#define CRC32_H

#include <stdint.h>

/** CRC-32 de @p len bytes. Valor inicial 0xFFFFFFFF e XOR final 0xFFFFFFFF
 *  ("123456789" -> 0xCBF43926). */
uint32_t crc32_calc(const void *data, uint32_t len);

#endif /* CRC32_H */
