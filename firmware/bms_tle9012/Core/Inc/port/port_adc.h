/**
 * @file    port_adc.h
 * @brief   ADC do STM32G4 para o sensor de corrente, em modo continuo com DMA.
 *
 * O ADC1 converte o sensor sem parar, com oversampling x16 (cada resultado ja e
 * a media de 16 conversoes), e o DMA circular guarda as ultimas
 * CFG_CURRENT_ADC_BUF_SCANS conversoes. A leitura so tira a media do buffer:
 * nao bloqueia e nao depende do momento em que e chamada.
 *
 * Escala pelo VDDA nominal (CFG_CURRENT_VDDA_MV): o .ioc nao tem VREFINT.
 */

#ifndef PORT_ADC_H
#define PORT_ADC_H

#include <stdbool.h>
#include <stdint.h>

/** Liga ADC, pino e DMA, calibra e dispara a conversao continua. */
bool port_adc_init(void);

/**
 * Media do buffer: VDDA em mV (o nominal) e tensao no pino do sensor em uV.
 * @return false se o ADC nao subiu (.ioc diferente do esperado).
 */
bool port_adc_read(uint16_t *vdda_mv, int32_t *pin_uv);

#endif /* PORT_ADC_H */
