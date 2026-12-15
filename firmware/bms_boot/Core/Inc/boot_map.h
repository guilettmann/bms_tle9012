/**
 * @file    boot_map.h
 * @brief   Contrato entre bootloader, firmware e gravador do PC.
 *          Copiado em Core/Inc/config/ do firmware: mudou aqui, mudar la (e no
 *          gravador.py da interface).
 *
 *   0x0800 0000  BOOT       32 KB   paginas 0..15, so o ST-Link grava
 *   0x0800 8000  APP       462 KB   vetores; descritor em +0x200
 *   0x0807 B800  REGISTRO    2 KB   tamanho e CRC32 do app, gravados no fim
 *   0x0807 C000  PARAMS     16 KB   copias A e B (cfg_params.h): o boot nao mexe
 */
#ifndef BOOT_MAP_H
#define BOOT_MAP_H

#include <stdint.h>

#define BOOT_APP_ADDR        0x08008000u
#define BOOT_APP_MAX         0x00073800u      /* 462 KB */
#define BOOT_REC_ADDR        0x0807B800u
#define BOOT_REC_MAGIC       0x52534D42u      /* "BMSR" */

/** Descritor do firmware: fica logo depois da tabela de vetores. */
#define BOOT_INFO_OFFSET     0x200u
#define BOOT_INFO_MAGIC      0x41534D42u      /* "BMSA" */

typedef struct
{
  uint32_t magic;
  uint32_t board;            /* BOOT_BOARD_*: o boot recusa firmware de outra placa */
  uint8_t  major, minor, patch, mode;
  uint32_t reserved;
} boot_app_info_t;

typedef struct
{
  uint32_t size;
  uint32_t crc;              /* CRC-32 do zlib sobre [BOOT_APP_ADDR, +size) */
  uint32_t magic;            /* na 2a palavra dupla: e a ultima coisa gravada */
  uint32_t not_crc;
} boot_record_t;

#define BOOT_BOARD_MASTER    0x4D415354u      /* master AMP 227 */
#define BOOT_BOARD_TMS       0x544D5331u      /* placa do TMS, bancada */

/** Recado que sobrevive ao reset (TAMP->BKP0R). */
#define BOOT_REQ_ENTER       0xB007B007u      /* firmware -> boot: fique para gravar  */
#define BOOT_REQ_GO          0x60A960A9u      /* boot -> boot: app ja conferido, pule */

/* UDS: ISO 14229 sobre ISO-TP (ISO 15765-2), CAN classica, 500 kbit/s */
#define BOOT_CAN_ID_REQ      0x7E0u
#define BOOT_CAN_ID_RESP     0x7E8u

#endif /* BOOT_MAP_H */
