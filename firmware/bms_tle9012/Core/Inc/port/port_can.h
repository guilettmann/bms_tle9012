/**
 * @file    port_can.h
 * @brief   CAN classica sobre o FDCAN do STM32G4. Pinos e bit timing em cfg_board.h
 *          e cfg_can.h.
 */

#ifndef PORT_CAN_H
#define PORT_CAN_H

#include <stdbool.h>
#include <stdint.h>

/** Inicializa o FDCAN (normal ou loopback interno) e aceita so o ID @p rx_id. */
bool port_can_init(uint32_t rx_id, bool loopback);

/** Poe um quadro de dados de 11 bits na fila de software. false = fila da CAN1
 *  cheia ou CAN parada. */
bool port_can_send(uint32_t id, const uint8_t *data, uint8_t len);

/** Passa o que estiver na fila de software para o controlador. Chamar sempre
 *  (o bms_can_service ja chama). */
void port_can_poll(void);

/** Retira um quadro recebido. false = nada na fila. */
bool port_can_receive(uint32_t *id, uint8_t *data, uint8_t *len);

/** true se o controlador esta em bus-off. Tenta sair sozinho (limpa o INIT). */
bool port_can_bus_off(void);

#endif /* PORT_CAN_H */
