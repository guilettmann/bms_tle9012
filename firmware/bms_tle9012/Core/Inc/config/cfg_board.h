/**
 * @file    cfg_board.h
 * @brief   Pinos do master e o que o firmware espera do .ioc.
 *
 * A CONFIGURACAO dos perifericos (modo do pino, clock, ADC, DMA, CAN, IWDG) e
 * feita no CubeMX (.ioc): e a unica fonte, e regenerar nao apaga nada do BMS.
 * Aqui ficam so os pinos que o firmware LE ou ESCREVE em tempo de execucao, e
 * eles precisam bater com o .ioc. Checklist do .ioc (NUCLEO-G491RE):
 *
 *   PB1   GPIO_Output, nivel inicial LOW         saida BMS_OK (alto = OK, baixo = falha)
 *   PB0   GPIO_Output, nivel inicial HIGH        nSleep do TLE9015
 *   PA5   LD2 (BSP da Nucleo)                    LED de vida
 *   PC4/PC5  USART1 2 Mbit/s, MSB first, DMA     iso UART
 *   PA0   ADC1_IN1 (rank 1) + VREFINT (rank 2), continuo, oversampling x16, DMA1_Ch3 circular
 *   PA11/PA12  FDCAN1, 500 kbit/s (17/4/15/4), 1 filtro padrao, auto-retransmissao
 *   IWDG  Prescaler 32, Reload 500 (= CFG_IWDG_TIMEOUT_MS), Window 4095
 *   PB4   GPIO_Input                             SDC_3V3 (estado do SDC), placa master
 *   PA8   GPIO_Input, pull-down                  ERR_ext do TLE9015, placa master
 *   PB10  GPIO_Input, pull-down                  ERR_loc do TLE9015, placa master
 *   SYS   Debug = Serial Wire (libera o PB4)
 */

#ifndef CFG_BOARD_H
#define CFG_BOARD_H

#include "cfg_mode.h"

/* ==========================================================================
 * Saida de falha (vai para a placa auxiliar do SDC)
 * ==========================================================================
 * Contrato com a placa auxiliar (definido pelo usuario em 01/12/2026), igual a
 * saida OK do IMD: linha BMS_OKS em ALTO = OK, BAIXA ou solta = FALHA. A entrada
 * da auxiliar tem pull-down de 1 k (R207) e precisa que o BMS FORNECA ~11 mA.
 *
 * Na placa master, saida high-side com bipolares (fail-safe):
 *   PB1 -> 4k7 -> base do Q1 BC847 (NPN, 100 k base-terra); coletor do Q1 -> 4k7
 *   -> base do Q2 BC857 (PNP, emissor em 12 V, 10 k base-emissor); coletor do
 *   Q2 = BMS_OKS.
 *   pino ALTO  -> Q1 e Q2 conduzem -> linha ~11 V -> OK
 *   pino BAIXO -> Q1 e Q2 abertos  -> linha 0 V   -> FALHA
 * Micro em reset, sem firmware, travado (o IWDG reseta) ou sem energia: pino
 * solto, os 100 k desligam o Q1 -> FALHA. Por isso o pino fica BAIXO na falha
 * (valor abaixo em 0) e o nivel inicial do PB1 no .ioc e LOW.
 *
 * Na bancada, medindo direto no PB1: alto = OK, baixo = falha.
 */
#define CFG_FAULT_OUT_PORT            GPIOB
#define CFG_FAULT_OUT_PIN             GPIO_PIN_1

/** Nivel do PINO com falha ativa: 1 = alto, 0 = baixo (ver acima). */
#define CFG_FAULT_OUT_LEVEL_ON_FAULT  0u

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
 *  Sinal SDC_3V3 da placa master no D5 = PB4 (o PB4 so fica livre com o Debug
 *  do .ioc em Serial Wire, nao JTAG). Alto = SDC fechado.
 *  Ligada so no modo VEHICLE: na bancada a Nucleo nao tem esse sinal, e sem a
 *  entrada o firmware usa a propria saida de falha como estado do SDC. */
#if BMS_IS_VEHICLE
  #define CFG_SDC_IN_ENABLE         1u
#else
  #define CFG_SDC_IN_ENABLE         0u
#endif
#define CFG_SDC_IN_PORT             GPIOB
#define CFG_SDC_IN_PIN              GPIO_PIN_4
#define CFG_SDC_IN_LEVEL_CLOSED     1u

/** Saidas de erro do TLE9015, ativas em ALTO, no nivel do VIO = 3,3 V
 *  [DS15, PRQ-709/710, p. 22]. Precisam de pull-down (externo ou no .ioc), para
 *  nao flutuar com o TLE9015 dormindo.
 *   ERR_ext (D7 = PA8): erro de qualquer TLE9012 da cadeia, que sobe pela iso
 *     UART por hardware (EMM, cfg_chain.h), sem depender da leitura de
 *     registradores -> falha CHAIN_HW_ERR (TRIP).
 *   ERR_loc (D6 = PB10): erro do proprio TLE9015 -> falha TLE9015_ERR (WARN).
 *  Ligadas so no modo VEHICLE (na bancada o adaptador do TLE9015 nao tem esses
 *  fios ate a Nucleo). */
#if BMS_IS_VEHICLE
  #define CFG_ERR_EXT_ENABLE        1u
  #define CFG_ERR_LOC_ENABLE        1u
#else
  #define CFG_ERR_EXT_ENABLE        0u
  #define CFG_ERR_LOC_ENABLE        0u
#endif
#define CFG_ERR_EXT_PORT            GPIOA
#define CFG_ERR_EXT_PIN             GPIO_PIN_8
#define CFG_ERR_LOC_PORT            GPIOB
#define CFG_ERR_LOC_PIN             GPIO_PIN_10

/** Botao de teste (B1 da Nucleo, PC13, configurado pelo BSP com interrupcao).
 *  Cada toque avanca o modo de injecao de falha (cfg_test.h). */
#define CFG_TEST_BUTTON_ENABLE      1u

/* ==========================================================================
 * Sensor de corrente (ADC1 do .ioc)
 * ==========================================================================
 * O .ioc precisa estar assim (o firmware confere e, se nao bater, desliga o
 * sensor em vez de ler errado):
 *   - 2 conversoes: Rank 1 = IN1 (PA0), 92,5 ciclos; Rank 2 = VREFINT, 247,5 ciclos
 *   - conversao continua, DMA Continuous Requests, oversampling x16 / shift 4
 *   - DMA1 Channel 3, circular, meia palavra
 *
 * Varreduras guardadas no buffer circular. Cada uma leva ~137 us a 42,5 MHz com
 * oversampling x16 (sensor 105 ciclos, VREFINT 260), entao 16 cobrem ~2,2 ms. */
#define CFG_CURRENT_ADC_BUF_SCANS   16u

#endif /* CFG_BOARD_H */
