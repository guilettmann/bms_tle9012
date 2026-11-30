/**
 * @file    bms_app.h
 * @brief   Ponto de entrada do BMS. O main.c do CubeMX so chama estas duas funcoes.
 *
 * Laco cooperativo, sem RTOS (D3):
 *   - rapido (cada volta): IWDG, corrente, CAN, LED, modelo de simulacao
 *   - ciclo (CFG_CYCLE_MS): cadeia -> tensoes -> diagnostico -> temperatura
 *     (a cada N) -> protecoes -> falhas -> saida -> balanceamento -> testes
 */

#ifndef BMS_APP_H
#define BMS_APP_H

#include "stm32g4xx_hal.h"

/** Inicializa tudo. @p huart = USART da iso UART (ignorado no modo SIMULATION). */
void bms_app_init(UART_HandleTypeDef *huart);

/** Uma volta do laco principal. Chamar sem parar dentro do while(1). */
void bms_app_step(void);

#endif /* BMS_APP_H */
