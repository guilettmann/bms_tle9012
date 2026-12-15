/**
 * @file    boot_cfg.h
 * @brief   Placa e tempos do bootloader. Escolher com -DBOOT_BOARD=... (compila.py).
 */
#ifndef BOOT_CFG_H
#define BOOT_CFG_H

#include "boot_map.h"
#include "stm32g4xx_hal.h"

#ifndef BOOT_BOARD
#define BOOT_BOARD           BOOT_BOARD_MASTER
#endif

#define BOOT_VERSION_STR     "BMSBOOT 1.0.0"

/** Janela no boot em que ainda da para pedir a gravacao, mesmo com um firmware
 *  valido porem quebrado. Atrasa a partida do BMS neste tanto. */
#define BOOT_WINDOW_MS       60u
/** Sem mensagem por este tempo, volta ao firmware (S3server da ISO 14229). */
#define BOOT_S3_MS           5000u

#if BOOT_BOARD == BOOT_BOARD_MASTER
  #define BOOT_BOARD_STR     "MASTER AMP227"
  /* CAN2 de diagnostico: PB5 RX / PB6 TX */
  #define BOOT_FDCAN         FDCAN2
  #define BOOT_CAN_PORT      GPIOB
  #define BOOT_CAN_PINS      (GPIO_PIN_5 | GPIO_PIN_6)
  #define BOOT_CAN_AF        GPIO_AF9_FDCAN2
  #define BOOT_LED_PORT      GPIOA
  #define BOOT_LED_PIN       GPIO_PIN_5
  /* PB1 = BMS_OK: BAIXO = falha, SDC aberto durante toda a gravacao. */
  #define BOOT_LOW_PORT      GPIOB
  #define BOOT_LOW_PINS      GPIO_PIN_1
  /* PB0 = nSleep do TLE9015, ativo em baixo: manter alto. */
  #define BOOT_HIGH_PORT     GPIOB
  #define BOOT_HIGH_PINS     GPIO_PIN_0
#elif BOOT_BOARD == BOOT_BOARD_TMS
  #define BOOT_BOARD_STR     "PLACA TMS"
  #define BOOT_FDCAN         FDCAN1
  #define BOOT_CAN_PORT      GPIOA
  #define BOOT_CAN_PINS      (GPIO_PIN_11 | GPIO_PIN_12)
  #define BOOT_CAN_AF        GPIO_AF9_FDCAN1
  #define BOOT_LED_PORT      GPIOC
  #define BOOT_LED_PIN       GPIO_PIN_7
  /* PC1/PC2 = ponte H da Peltier, PC8 = shutdown do TMS: sempre em 0. */
  #define BOOT_LOW_PORT      GPIOC
  #define BOOT_LOW_PINS      (GPIO_PIN_1 | GPIO_PIN_2 | GPIO_PIN_8)
#else
  #error "BOOT_BOARD desconhecida"
#endif

#endif /* BOOT_CFG_H */
