/**
 * @file    port_adc.h
 * @brief   ADC do STM32G4 para entradas analogicas lentas (sensor de corrente).
 *
 * Conversao unica por software, com oversampling x16 no proprio ADC (cada leitura
 * ja e a media de 16 conversoes) e VDDA medido pelo VREFINT, para a escala nao
 * depender de o 3,3 V estar exato.
 */

#ifndef PORT_ADC_H
#define PORT_ADC_H

#include <stdbool.h>
#include <stdint.h>

/** Liga o ADC, o pino e calibra. */
bool port_adc_init(void);

/** Le VDDA em mV pelo VREFINT (calibracao de fabrica). 0 = falha. */
uint16_t port_adc_vdda_mv(void);

/** Le o canal do sensor de corrente e devolve a tensao no pino em uV.
 *  @p vdda_mv vem de port_adc_vdda_mv(). Negativo = falha. */
int32_t port_adc_current_uv(uint16_t vdda_mv);

#endif /* PORT_ADC_H */
