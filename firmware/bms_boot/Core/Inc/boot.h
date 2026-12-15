/**
 * @file    boot.h
 * @brief   Interfaces internas do bootloader.
 */
#ifndef BOOT_H
#define BOOT_H

#include <stdbool.h>
#include <stdint.h>
#include "boot_cfg.h"

/* boot_can.c: um quadro por vez, por polling */
bool can_init(void);
bool can_send(const uint8_t d[8]);
bool can_recv(uint8_t d[8], uint8_t *len);
void can_flush(void);                 /* espera os quadros pendentes sairem */

/* boot_isotp.c: ISO 15765-2, enderecamento normal */
#define ISOTP_MAX 1026u               /* 36 + contador + 1024 bytes */
int  isotp_poll(uint8_t *msg);        /* > 0: chegou uma mensagem inteira desse tamanho */
bool isotp_send(const uint8_t *msg, uint16_t len);

/* boot_uds.c */
void uds_init(bool programming);
void uds_handle(const uint8_t *msg, uint16_t len);
bool uds_programming(void);

/* boot_flash.c */
bool     flash_erase_page(uint32_t addr);
bool     flash_write(uint32_t addr, const uint8_t *p, uint32_t len);
uint32_t crc32_calc(const uint8_t *p, uint32_t len);
bool     app_valid(void);
bool     app_vector_ok(void);
const boot_app_info_t *app_info(void);

/* main.c */
void boot_reset(uint32_t request);    /* deixa o recado e reinicia */

#endif /* BOOT_H */
