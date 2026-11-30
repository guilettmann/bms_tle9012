/**
 * @file    cfg_board.h
 * @brief   Pinos e perifericos do master. Trocar de placa = mexer so aqui.
 *
 * Valores para a NUCLEO-G491RE. A UART da iso UART (USART1, PC4/PC5, 2 Mbit/s,
 * MSB first, DMA) continua configurada pelo CubeMX; aqui ficam os pinos que o
 * firmware inicializa sozinho, para nao depender de regerar o .ioc.
 */

#ifndef CFG_BOARD_H
#define CFG_BOARD_H

#include "cfg_mode.h"

/* ==========================================================================
 * Saida de falha (vai para a placa auxiliar do SDC)
 * ==========================================================================
 * Contrato com a placa auxiliar: linha em 0 V = OK, 12 V = FALHA.
 *
 * Fail-safe: na placa master, este pino comanda um transistor (dreno aberto) que
 * PUXA a linha para 0 V enquanto esta tudo OK; o pull-up de 10 k para 12 V fica
 * na auxiliar. MCU morto, travado (IWDG) ou em reset => transistor desligado =>
 * linha sobe => falha. Por isso o nivel do PINO depende de como ele aciona o
 * transistor:
 *
 *   Pino direto na auxiliar (bancada, medindo no pino):  FAULT = nivel ALTO
 *   Pino no gate de um NMOS que afunda a linha:          FAULT = nivel BAIXO
 *
 * Em qualquer caso a LINHA vai a alto na falha.
 */
#define CFG_FAULT_OUT_PORT          GPIOB
#define CFG_FAULT_OUT_PIN           GPIO_PIN_1
#define CFG_FAULT_OUT_CLK_ENABLE()  __HAL_RCC_GPIOB_CLK_ENABLE()

/** Nivel do PINO com falha ativa: 1 = alto, 0 = baixo (ver acima). */
#define CFG_FAULT_OUT_LEVEL_ON_FAULT  1u

/* ==========================================================================
 * iso UART (USART1 do CubeMX: PC4 TX, PC5 RX, 2 Mbit/s, 8N1, MSB first)
 * ==========================================================================
 * RX por DMA circular num anel (potencia de 2: o indice usa mascara). 128 bytes
 * cabem a rajada do multiread (4 de eco + 12 x 5 = 64). */
#define CFG_ISOUART_RX_RING_SIZE    128u
/** Timeout de uma transacao. A 2 Mbit/s, 64 bytes levam ~320 us; o SysTick tem
 *  resolucao de 1 ms, entao menos de 2 ms nao faz sentido. */
#define CFG_ISOUART_TIMEOUT_MS      10u
/** Guarda do TX por DMA. */
#define CFG_ISOUART_TX_TIMEOUT_MS   5u

/* ==========================================================================
 * LED de vida (LD2 da Nucleo)
 * ==========================================================================
 * Piscando = vivo e sem falha. Aceso fixo = falha. Apagado = firmware parado.
 * Apagado nunca significa "tudo bem": um firmware travado nao pode parecer normal.
 */
#define CFG_LED_PORT                GPIOA
#define CFG_LED_PIN                 GPIO_PIN_5
#define CFG_LED_CLK_ENABLE()        __HAL_RCC_GPIOA_CLK_ENABLE()
#define CFG_LED_LEVEL_ON            1u

/* ==========================================================================
 * nSleep do TLE9015
 * ==========================================================================
 * Ativo em baixo, por BORDA de descida, com pull-up interno: manda dormir, nao
 * acorda. O firmware so fixa o nivel alto. 0 desliga o uso do pino.
 */
#define CFG_NSLEEP_ENABLE           1u
#define CFG_NSLEEP_PORT             GPIOB
#define CFG_NSLEEP_PIN              GPIO_PIN_0
#define CFG_NSLEEP_CLK_ENABLE()     __HAL_RCC_GPIOB_CLK_ENABLE()

/* ==========================================================================
 * Entradas opcionais
 * ==========================================================================
 * Reset fisico de falha (EV.8.2.3: reset manual, por pessoa junto ao carro).
 * Atua so na borda, para um botao grudado nao virar auto-reset.
 */
#define CFG_RESET_IN_ENABLE         0u
#define CFG_RESET_IN_PORT           GPIOC
#define CFG_RESET_IN_PIN            GPIO_PIN_0
#define CFG_RESET_IN_CLK_ENABLE()   __HAL_RCC_GPIOC_CLK_ENABLE()
#define CFG_RESET_IN_PULL           GPIO_PULLUP
#define CFG_RESET_IN_LEVEL_ACTIVE   0u

/**
 * Leitura do estado do SDC (EV.8.3.3: sem balanceamento com o SDC aberto).
 * Sem esta entrada, o firmware usa a propria saida de falha como estado do SDC.
 */
#define CFG_SDC_IN_ENABLE           0u
#define CFG_SDC_IN_PORT             GPIOC
#define CFG_SDC_IN_PIN              GPIO_PIN_1
#define CFG_SDC_IN_CLK_ENABLE()     __HAL_RCC_GPIOC_CLK_ENABLE()
#define CFG_SDC_IN_PULL             GPIO_PULLDOWN
#define CFG_SDC_IN_LEVEL_CLOSED     1u

/**
 * Botao de teste (botao azul B1 da Nucleo, PC13, ja configurado pelo BSP com
 * interrupcao). Cada toque avanca o modo de injecao de falha (cfg_test.h).
 */
#define CFG_TEST_BUTTON_ENABLE      1u

/* ==========================================================================
 * Sensor de corrente do pack (LEM HO 150-S, via divisor + buffer)
 * ==========================================================================
 * PA0 = ADC1_IN1 = pino A0 do conector Arduino da Nucleo. O sinal chega ja
 * atenuado (divisor de cfg_current.h) e bufferizado por operacional.
 */
#define CFG_CURRENT_ADC_INSTANCE    ADC1
#define CFG_CURRENT_ADC_CHANNEL     ADC_CHANNEL_1
#define CFG_CURRENT_GPIO_PORT       GPIOA
#define CFG_CURRENT_GPIO_PIN        GPIO_PIN_0
#define CFG_CURRENT_GPIO_CLK_ENABLE() __HAL_RCC_GPIOA_CLK_ENABLE()
#define CFG_CURRENT_ADC_CLK_ENABLE()  __HAL_RCC_ADC12_CLK_ENABLE()

/* ==========================================================================
 * CAN (FDCAN1, modo classico)
 * ==========================================================================
 * PA11 = FDCAN1_RX, PA12 = FDCAN1_TX, AF9. Na Nucleo ficam no conector morpho
 * (CN10). A Nucleo nao tem transceiver: ligar um externo (ex.: TJA1051).
 */
#define CFG_CAN_INSTANCE            FDCAN1
#define CFG_CAN_GPIO_PORT           GPIOA
#define CFG_CAN_RX_PIN              GPIO_PIN_11
#define CFG_CAN_TX_PIN              GPIO_PIN_12
#define CFG_CAN_GPIO_AF             GPIO_AF9_FDCAN1
#define CFG_CAN_GPIO_CLK_ENABLE()   __HAL_RCC_GPIOA_CLK_ENABLE()

#endif /* CFG_BOARD_H */
