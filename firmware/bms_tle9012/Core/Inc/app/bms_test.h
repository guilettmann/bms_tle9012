/**
 * @file    bms_test.h
 * @brief   Injecao de falhas e forcamento de saidas (cfg_test.h).
 *
 * Cada tipo de injecao cria a CONDICAO REAL que a protecao detecta pelo caminho
 * normal (D15, R-66):
 *
 *   tipo          hardware (bancada / carro)                 simulacao
 *   CELL_OV       limiar de OV abaixo da menor celula         celula do modelo acima do OV
 *   CELL_UV       limiar de UV acima da maior celula          celula do modelo abaixo do UV
 *   CELL_OT       limiares de OT (firmware e CI) abaixo da    NTC do modelo acima do OT
 *                 temperatura medida
 *   CELL_UT       subtemperatura ligada, limiar acima da      NTC do modelo abaixo do UT
 *                 medida
 *   OPEN_WIRE     liga o diagnostico de fio aberto (dispara   fio aberto no modelo
 *                 de verdade com o divisor da placa eval)
 *   TEMP_SENSOR   (nao suportado: exige abrir o NTC)          NTC aberto no modelo
 *   COMM_LOSS     manda o no alvo dormir                      link cortado no no alvo
 *   OVERCURRENT   (nao suportado: exige corrente de verdade)  corrente do modelo acima do limite
 *
 * NONE desfaz tudo e restaura os parametros.
 */

#ifndef BMS_TEST_H
#define BMS_TEST_H

#include <stdbool.h>
#include <stdint.h>

typedef enum
{
  TEST_INJECT_NONE = 0,
  TEST_INJECT_CELL_OV,
  TEST_INJECT_CELL_UV,
  TEST_INJECT_CELL_OT,
  TEST_INJECT_CELL_UT,
  TEST_INJECT_OPEN_WIRE,
  TEST_INJECT_TEMP_SENSOR,
  TEST_INJECT_COMM_LOSS,
  TEST_INJECT_OVERCURRENT,
  TEST_INJECT_FUSIBLE_LINK,
  TEST_INJECT_COUNT
} test_inject_t;

/** Resultado da ultima injecao (bms.test.inject_status). */
#define TEST_STATUS_OK            0u
#define TEST_STATUS_UNSUPPORTED   1u
#define TEST_STATUS_NO_DATA       2u
#define TEST_STATUS_COMM_ERROR    3u
#define TEST_STATUS_DISABLED      4u

void bms_test_init(void);

/** Botao de teste e pedidos pendentes. Chamar todo ciclo. */
void bms_test_service(uint32_t now_ms);

/** Pedido de injecao (CAN, depurador). false se a injecao esta desabilitada. */
bool bms_test_request_inject(uint8_t type, uint8_t node);

/** Forcamentos (CAN). false se desabilitado neste modo. */
bool bms_test_force_out(uint8_t mode);
bool bms_test_force_bal(uint8_t node, uint16_t mask);

#endif /* BMS_TEST_H */
