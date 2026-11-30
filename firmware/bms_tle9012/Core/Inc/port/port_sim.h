/**
 * @file    port_sim.h
 * @brief   Modelo da cadeia de TLE9012 para o modo SIMULATION.
 *
 * Implementa a mesma tle9012_transport_t do transporte real: recebe os quadros
 * que o driver envia, devolve eco + resposta com CRC certo e mantem um banco de
 * registradores por CI. Com isso o firmware inteiro (cadeia, medicao, protecoes,
 * balanceamento, falhas, CAN) roda sem nenhuma placa, e a injecao de falha cria
 * condicoes reais no modelo (celula alta, NTC aberto, fio partido...).
 *
 * O que o modelo faz:
 *   - NODE_ID, final node, broadcast, sleep e reset de registradores
 *   - medicao (PCVM) e multiread a partir de cell_mv
 *   - temperatura a cada kick do watchdog (RR_SYNC), com escolha de INTC
 *   - flags de UV/OV, NTC aberto/curto/OT e fio aberto, com semantica rocw/rocwl
 *   - balanceamento: celulas com a chave ligada perdem tensao com o tempo
 *   - corte do link apos um no (para testar perda de comunicacao)
 */

#ifndef PORT_SIM_H
#define PORT_SIM_H

#include <stdint.h>
#include <stdbool.h>
#include "drivers/tle9012.h"
#include "config/bms_config.h"

#define PORT_SIM_NO_BREAK   0xFFu

/** Estado "fisico" do modelo. Mexer pelo depurador (bms_sim) ou pelas funcoes. */
typedef struct
{
  uint16_t cell_mv[CFG_CHAIN_NODES][TLE9012_CHANNELS];
  uint32_t ntc_ohm[CFG_CHAIN_NODES][TLE9012_TEMP_CHANNELS];
  uint16_t open_wire[CFG_CHAIN_NODES];          /**< bit = canal com fio aberto     */
  uint8_t  ntc_open[CFG_CHAIN_NODES];           /**< bit = NTC aberto               */
  uint8_t  ntc_short[CFG_CHAIN_NODES];          /**< bit = NTC em curto             */
  uint8_t  link_break_at;                       /**< nos a partir deste nao respondem */
  int16_t  trend_mv_per_s;                      /**< +carga / -descarga, todas as celulas */
  int32_t  current_ma;                          /**< corrente do pack vista pelo sensor (+ = descarga) */
  uint32_t frames;                              /**< quadros processados            */
} port_sim_model_t;

extern volatile port_sim_model_t bms_sim;

void port_sim_init(void);

const tle9012_transport_t *port_sim_transport(void);

/** Avanca a "fisica" do modelo (balanceamento, tendencia de carga). */
void port_sim_step(uint32_t now_ms);

#endif /* PORT_SIM_H */
