/**
 * @file    port_adc.h
 * @brief   ADC do STM32G4 para o sensor de corrente, em modo continuo com DMA.
 *
 * O ADC1 converte o sensor e o VREFINT sem parar, com oversampling x16 (cada
 * resultado ja e a media de 16 conversoes), e o DMA circular guarda as ultimas
 * CFG_CURRENT_ADC_BUF_SCANS varreduras. A leitura so tira a media do buffer:
 * nao bloqueia e nao depende do momento em que e chamada.
 *
 * A escala usa a referencia do ADC medida pelo VREFINT, nao um valor suposto.
 */

#ifndef PORT_ADC_H
#define PORT_ADC_H

#include <stdbool.h>
#include <stdint.h>

/** Liga ADC, pino e DMA, calibra e dispara a conversao continua. */
bool port_adc_init(void);

/**
 * Media do buffer: referencia do ADC em mV (medida) e tensao no pino do sensor em uV.
 * @return false se o ADC nao subiu (.ioc diferente do esperado) ou se a referencia
 *         medida esta fora de CFG_CURRENT_VDDA_MIN_MV..MAX_MV.
 */
bool port_adc_read(uint16_t *vdda_mv, int32_t *pin_uv);

#endif /* PORT_ADC_H */
