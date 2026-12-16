/**
 * @file    port_adc.c
 * @brief   Sensor de corrente pelo ADC1 do CubeMX (hadc1) com DMA circular.
 *
 * Toda a configuracao do ADC e do DMA fica no .ioc (ver cfg_board.h). Aqui so se
 * calibra, se dispara a conversao continua e se tira a media do buffer. Antes de
 * disparar, confere se o .ioc esta como o codigo espera: se nao estiver, o
 * sensor fica desligado (falha CURRENT_SENSOR) em vez de ler errado.
 *
 * Referencia do ADC medida, nao suposta: o VREFINT e uma tensao fixa do proprio
 * chip. A ST gravou em cada um a leitura dele com Vref+ = 3,0 V (VREFINT_CAL).
 * Se hoje ele le outro numero, foi a referencia que mudou:
 *   Vref+ = 3000 mV x VREFINT_CAL / leitura do VREFINT
 */

#include "port/port_adc.h"
#include "config/bms_config.h"
#include "stm32g4xx_hal.h"

#include <stddef.h>

#define ADC_N_CH        2u   /* rank 1 = sensor (IN1), rank 2 = VREFINT */
#define IDX_SENSOR      0u
#define IDX_VREFINT     1u

static volatile uint16_t s_buf[CFG_CURRENT_ADC_BUF_SCANS * ADC_N_CH];
static bool              s_up;

#ifdef HAL_ADC_MODULE_ENABLED
extern ADC_HandleTypeDef hadc1;   /* main.c (CubeMX) */

/** Rank 2 = VREFINT, ligado ao ADC e com amostragem longa (minimo de 4 us). */
static bool vrefint_ok(void)
{
  const uint32_t ch = LL_ADC_REG_GetSequencerRanks(hadc1.Instance, LL_ADC_REG_RANK_2);

  return (__LL_ADC_CHANNEL_TO_DECIMAL_NB(ch) == __LL_ADC_CHANNEL_TO_DECIMAL_NB(LL_ADC_CHANNEL_VREFINT)) &&
         ((LL_ADC_GetCommonPathInternalCh(__LL_ADC_COMMON_INSTANCE(hadc1.Instance)) &
           LL_ADC_PATH_INTERNAL_VREFINT) != 0u) &&
         (LL_ADC_GetChannelSamplingTime(hadc1.Instance, LL_ADC_CHANNEL_VREFINT) >= LL_ADC_SAMPLINGTIME_247CYCLES_5);
}
#endif

bool port_adc_init(void)
{
#ifdef HAL_ADC_MODULE_ENABLED
  /* O .ioc tem de estar como esta leitura espera: 2 ranks, continuo, DMA circular. */
  if ((hadc1.Init.NbrOfConversion != ADC_N_CH) ||
      (hadc1.Init.ContinuousConvMode != ENABLE) ||
      (hadc1.Init.DMAContinuousRequests != ENABLE) ||
      (hadc1.DMA_Handle == NULL) ||
      (hadc1.DMA_Handle->Init.Mode != DMA_CIRCULAR) ||
      !vrefint_ok())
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
  uint32_t sum_sensor = 0u;
  uint32_t sum_vref   = 0u;

  for (uint32_t k = 0u; k < CFG_CURRENT_ADC_BUF_SCANS; k++)
  {
    sum_sensor += s_buf[(k * ADC_N_CH) + IDX_SENSOR];
    sum_vref   += s_buf[(k * ADC_N_CH) + IDX_VREFINT];
  }

  if (sum_vref == 0u)
  {
    return false;
  }

  const uint32_t vdda_uv = (uint32_t)(((uint64_t)VREFINT_CAL_VREF * 1000u * (*VREFINT_CAL_ADDR) *
                                       CFG_CURRENT_ADC_BUF_SCANS) / sum_vref);

  *vdda_mv = (uint16_t)((vdda_uv > 65535000u) ? 65535u : (vdda_uv / 1000u));

  /* Referencia fora da faixa possivel: JP8 solto ou VREFINT lido errado. */
  if ((*vdda_mv < CFG_CURRENT_VDDA_MIN_MV) || (*vdda_mv > CFG_CURRENT_VDDA_MAX_MV))
  {
    return false;
  }

  *pin_uv = (int32_t)(((uint64_t)vdda_uv * sum_sensor) / (4095u * CFG_CURRENT_ADC_BUF_SCANS));
  return true;
}
