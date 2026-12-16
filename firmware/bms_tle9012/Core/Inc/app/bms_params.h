/**
 * @file    bms_params.h
 * @brief   Parametros alteraveis sem recompilar (R-100): tabela em cfg_params.h,
 *          copia em uso em bms.params, duas copias na flash com CRC32.
 */

#ifndef BMS_PARAMS_H
#define BMS_PARAMS_H

#include <stdbool.h>
#include <stdint.h>
#include "app/bms_state.h"

/** Carrega a copia valida mais nova da flash; sem copia valida, usa os defaults. */
void bms_params_init(void);

/** Volta os parametros em uso aos defaults de cfg_*.h (nao grava). */
void bms_params_defaults(void);

/** Grava os parametros em uso na copia da flash que NAO e a atual. */
bool bms_params_save(void);

/** Altera um parametro pelo ID da tabela. false = ID desconhecido ou fora da faixa. */
bool bms_params_set(uint8_t id, int32_t value);

/** Igual, mas aceita a faixa estendida de BMS_PARAM_FORCE_TABLE (teste de
 *  protecao). Enquanto houver valor fora da faixa normal, bms_params_save recusa. */
bool bms_params_force(uint8_t id, int32_t value);

/** Le um parametro pelo ID. */
bool bms_params_get(uint8_t id, int32_t *value);

/** Muda a cada alteracao: quem depende dos parametros compara para reaplicar. */
uint32_t bms_params_revision(void);

/** Curva OCV dos parametros, de 0 a 100 % em passos de 5 %. */
#define BMS_OCV_POINTS  21u
void bms_params_ocv(const bms_params_t *p, uint16_t mv[BMS_OCV_POINTS]);

#endif /* BMS_PARAMS_H */
