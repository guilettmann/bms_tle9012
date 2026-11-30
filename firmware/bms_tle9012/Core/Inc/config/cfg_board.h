/**
 * @file    cfg_board.h
 * @brief   Pinos do master e o que o firmware espera do .ioc.
 *
 * A CONFIGURACAO dos perifericos (modo do pino, clock, ADC, DMA, CAN, IWDG) e
 * feita no CubeMX (.ioc): e a unica fonte, e regenerar nao apaga nada do BMS.
 * Aqui ficam so os pinos que o firmware LE ou ESCREVE em tempo de execucao, e
 * eles precisam bater com o .ioc. Checklist do .ioc (NUCLEO-G491RE):
 *
 *   PB1   GPIO_Output, nivel inicial HIGH        saida de falha
 *   PB0   GPIO_Output, nivel inicial HIGH        nSleep do TLE9015
 *   PA5   LD2 (BSP da Nucleo)                    LED de vida
 *   PC4/PC5  USART1 2 Mbit/s, MSB first, DMA     iso UART
 *   PA0   ADC1_IN1, 1 rank, continuo, oversampling x16, DMA1_Ch3 circular
 *   PA11/PA12  FDCAN1, 500 kbit/s (17/4/15/4), 1 filtro padrao, auto-retransmissao
 *   IWDG  Prescaler 32, Reload 500 (= CFG_IWDG_TIMEOUT_MS), Window 4095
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
 * Em qualquer caso a LINHA vai a alto na falha. No .ioc, o nivel inicial do pino
 * deve ser o de FALHA (HIGH, com o valor abaixo em 1), para o boot nunca passar
 * um instante em "OK".
 */
#define CFG_FAULT_OUT_PORT            GPIOB
#define CFG_FAULT_OUT_PIN             GPIO_PIN_1

/** Nivel do PINO com falha ativa: 1 = alto, 0 = baixo (ver acima). */
#define CFG_FAULT_OUT_LEVEL_ON_FAULT  1u

/* ==========================================================================
 * iso UART (USART1 do .ioc)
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
 */
#define CFG_LED_PORT                GPIOA
#define CFG_LED_PIN                 GPIO_PIN_5
#define CFG_LED_LEVEL_ON            1u

/* ==========================================================================
 * nSleep do TLE9015
 * ==========================================================================
 * Ativo em baixo, por BORDA de descida: manda dormir, nao acorda. No .ioc o nivel
 * inicial tem de ser HIGH (uma borda de descida no boot poria o TLE9015 para
 * dormir). O firmware so confirma o nivel alto. 0 = pino nao usado.
 */
#define CFG_NSLEEP_ENABLE           1u
#define CFG_NSLEEP_PORT             GPIOB
#define CFG_NSLEEP_PIN              GPIO_PIN_0

/* ==========================================================================
 * Entradas opcionais (configurar o pino como entrada no .ioc antes de ligar)
 * ==========================================================================
 * Reset fisico de falha (EV.8.2.3: reset manual, por pessoa junto ao carro).
 * Atua so na borda, para um botao grudado nao virar auto-reset.
 */
#define CFG_RESET_IN_ENABLE         0u
#define CFG_RESET_IN_PORT           GPIOC
#define CFG_RESET_IN_PIN            GPIO_PIN_0
#define CFG_RESET_IN_LEVEL_ACTIVE   0u

/** Leitura do estado do SDC (EV.8.3.3: sem balanceamento com o SDC aberto).
 *  Sem esta entrada, o firmware usa a propria saida de falha como estado do SDC. */
#define CFG_SDC_IN_ENABLE           0u
#define CFG_SDC_IN_PORT             GPIOC
#define CFG_SDC_IN_PIN              GPIO_PIN_1
#define CFG_SDC_IN_LEVEL_CLOSED     1u

/** Botao de teste (B1 da Nucleo, PC13, configurado pelo BSP com interrupcao).
 *  Cada toque avanca o modo de injecao de falha (cfg_test.h). */
#define CFG_TEST_BUTTON_ENABLE      1u

/* ==========================================================================
 * Sensor de corrente (ADC1 do .ioc)
 * ==========================================================================
 * O .ioc precisa estar assim (o firmware confere e, se nao bater, desliga o
 * sensor em vez de ler errado):
 *   - 1 conversao: Rank 1 = IN1 (PA0), 92,5 ciclos
 *   - conversao continua, DMA Continuous Requests, oversampling x16 / shift 4
 *   - DMA1 Channel 3, circular, meia palavra
 *
 * Conversoes guardadas no buffer circular. Cada uma leva ~40 us (oversampling
 * x16 de 105 ciclos a 42,5 MHz), entao 32 cobrem ~1,3 ms de sinal. */
#define CFG_CURRENT_ADC_BUF_SCANS   32u

#endif /* CFG_BOARD_H */
