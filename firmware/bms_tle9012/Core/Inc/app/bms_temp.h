/**
 * @file    bms_temp.h
 * @brief   Temperaturas dos NTCs de todos os nos (medidas pelo round robin do CI).
 */

#ifndef BMS_TEMP_H
#define BMS_TEMP_H

#include <stdint.h>

/** Le os EXT_TEMP de todos os nos, converte e atualiza validade e extremos. */
void bms_temp_cycle(uint32_t now_ms);

/** Invalida canais sem leitura recente. Chamar todo ciclo. */
void bms_temp_update_age(uint32_t now_ms);

/** Tipo do sensor no canal z (cfg_temp.h). */
uint8_t bms_temp_channel_type(uint8_t z);

#endif /* BMS_TEMP_H */
