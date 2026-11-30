/**
 * @file    port_adc.c
 * @brief   Sensor de corrente pelo ADC1 do CubeMX (hadc1) com DMA circular.
 *
 * Toda a configuracao do ADC e do DMA fica no .ioc (ver cfg_board.h). Sem VREFINT:
 * a escala usa o VDDA nominal (CFG_CURRENT_VDDA_MV). Aqui so se
 * calibra, se dispara a conversao continua e se tira a media do buffer. Antes de
 * disparar, confere se o .ioc esta como o codigo espera: se nao estiver, o
 * sensor fica desligado (falha CURRENT_SENSOR) em vez de ler errado.
 */

#include "port/port_adc.h"
#include "config/bms_config.h"
#include "stm32g4xx_hal.h"

#include <stddef.h>

#define ADC_N_CH        1u   /* so o sensor (rank 1); VDDA vem de CFG_CURRENT_VDDA_MV */

static volatile uint16_t s_buf[CFG_CURRENT_ADC_BUF_SCANS * ADC_N_CH];
static bool              s_up;

#ifdef HAL_ADC_MODULE_ENABLED
extern ADC_HandleTypeDef hadc1;   /* main.c (CubeMX) */
#endif

bool port_adc_init(void)
{
#ifdef HAL_ADC_MODULE_ENABLED
  /* O .ioc tem de estar como esta leitura espera: 1 rank, continuo, DMA circular. */
  if ((hadc1.Init.NbrOfConversion != ADC_N_CH) ||
      (hadc1.Init.ContinuousConvMode != ENABLE) ||
      (hadc1.Init.DMAContinuousRequests != ENABLE) ||
      (hadc1.DMA_Handle == NULL) ||
      (hadc1.DMA_Handle->Init.Mode != DMA_CIRCULAR))
  {
    return false;
  }

  if (HAL_ADCEx_Calibration_Start(&hadc1, ADC_SINGLE_ENDED) != HAL_OK)
  {
    return false;
  }

  s_up = (HAL_ADC_Start_DMA(&hadc1, (uint32_t *)s_buf, CFG_CURRENT_ADC_BUF_SCANS * ADC_N_CH) == HAL_OK);
#endif
  return s_up;
}

bool port_adc_read(uint16_t *vdda_mv, int32_t *pin_uv)
{
  if (!s_up)
  {
    return false;
  }

  /* O DMA continua escrevendo durante a soma: cada elemento e de 16 bits
   * (leitura atomica), entao o pior caso e misturar amostras de poucos ms --
   * irrelevante para uma media. */
  uint32_t sum = 0u;

  for (uint32_t k = 0u; k < CFG_CURRENT_ADC_BUF_SCANS; k++)
  {
    sum += s_buf[k];
  }

  *vdda_mv = CFG_CURRENT_VDDA_MV;
  *pin_uv  = (int32_t)(((uint64_t)CFG_CURRENT_VDDA_MV * 1000u * sum) / (4095u * CFG_CURRENT_ADC_BUF_SCANS));
  return true;
}
