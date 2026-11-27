/**
 * @file    port_flash.h
 * @brief   Apagar e gravar a flash interna (so a regiao de parametros).
 */

#ifndef PORT_FLASH_H
#define PORT_FLASH_H

#include <stdbool.h>
#include <stdint.h>

/** Apaga @p size bytes a partir de @p addr (alinhado a pagina). */
bool port_flash_erase(uint32_t addr, uint32_t size);

/** Grava @p len bytes (completa com 0xFF ate multiplo de 8). @p addr alinhado a 8. */
bool port_flash_write(uint32_t addr, const void *data, uint32_t len);

#endif /* PORT_FLASH_H */
