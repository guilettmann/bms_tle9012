/**
 * @file    bms_can.h
 * @brief   Mensagens CAN do BMS (mapa em cfg_can.h): status periodico, celulas e
 *          temperaturas multiplexadas, e comandos (reset, injecao, parametros...).
 */

#ifndef BMS_CAN_H
#define BMS_CAN_H

#include <stdint.h>

void bms_can_init(void);

/** Transmite o que venceu o periodo e trata os comandos recebidos. Chamar no
 *  laco rapido (nao so a cada ciclo de medicao). */
void bms_can_service(uint32_t now_ms);

#endif /* BMS_CAN_H */
