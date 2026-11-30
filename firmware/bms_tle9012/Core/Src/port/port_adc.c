/**
 * @file    port_adc.c
 * @brief   ADC1 do STM32G4 por polling. Clock sincrono HCLK/4 = 42,5 MHz.
 */

#include "port/port_adc.h"
#include "config/bms_config.h"
#include "stm32g4xx_hal.h"

static ADC_HandleTypeDef s_adc;
static bool              s_up;

bool port_adc_init(void)
{
  GPIO_InitTypeDef g = {0};

  CFG_CURRENT_ADC_CLK_ENABLE();
  CFG_CURRENT_GPIO_CLK_ENABLE();

  g.Pin  = CFG_CURRENT_GPIO_PIN;
  g.Mode = GPIO_MODE_ANALOG;
  g.Pull = GPIO_NOPULL;
  HAL_GPIO_Init(CFG_CURRENT_GPIO_PORT, &g);

  s_adc.Instance                   = CFG_CURRENT_ADC_INSTANCE;
  s_adc.Init.ClockPrescaler        = ADC_CLOCK_SYNC_PCLK_DIV4;
  s_adc.Init.Resolution            = ADC_RESOLUTION_12B;
  s_adc.Init.DataAlign             = ADC_DATAALIGN_RIGHT;
  s_adc.Init.GainCompensation      = 0u;
  s_adc.Init.ScanConvMode          = ADC_SCAN_DISABLE;
  s_adc.Init.EOCSelection          = ADC_EOC_SINGLE_CONV;
  s_adc.Init.LowPowerAutoWait      = DISABLE;
  s_adc.Init.ContinuousConvMode    = DISABLE;
  s_adc.Init.NbrOfConversion       = 1u;
  s_adc.Init.DiscontinuousConvMode = DISABLE;
  s_adc.Init.ExternalTrigConv      = ADC_SOFTWARE_START;
  s_adc.Init.ExternalTrigConvEdge  = ADC_EXTERNALTRIGCONVEDGE_NONE;
  s_adc.Init.DMAContinuousRequests = DISABLE;
  s_adc.Init.Overrun               = ADC_OVR_DATA_OVERWRITTEN;

  /* Oversampling x16 com deslocamento de 4: a leitura continua em 12 bits, mas e
   * a media de 16 conversoes (menos ruido do inversor). */
  s_adc.Init.OversamplingMode              = ENABLE;
  s_adc.Init.Oversampling.Ratio            = ADC_OVERSAMPLING_RATIO_16;
  s_adc.Init.Oversampling.RightBitShift    = ADC_RIGHTBITSHIFT_4;
  s_adc.Init.Oversampling.TriggeredMode    = ADC_TRIGGEREDMODE_SINGLE_TRIGGER;
  s_adc.Init.Oversampling.OversamplingStopReset = ADC_REGOVERSAMPLING_CONTINUED_MODE;

  if (HAL_ADC_Init(&s_adc) != HAL_OK)
  {
    return false;
  }

  s_up = (HAL_ADCEx_Calibration_Start(&s_adc, ADC_SINGLE_ENDED) == HAL_OK);
  return s_up;
}

static bool convert(uint32_t channel, uint32_t sampling, uint32_t *raw)
{
  ADC_ChannelConfTypeDef c = {0};

  c.Channel      = channel;
  c.Rank         = ADC_REGULAR_RANK_1;
  c.SamplingTime = sampling;
  c.SingleDiff   = ADC_SINGLE_ENDED;
  c.OffsetNumber = ADC_OFFSET_NONE;
  c.Offset       = 0u;

  if (!s_up || (HAL_ADC_ConfigChannel(&s_adc, &c) != HAL_OK) || (HAL_ADC_Start(&s_adc) != HAL_OK))
  {
    return false;
  }

  const bool ok = (HAL_ADC_PollForConversion(&s_adc, 2u) == HAL_OK);
  *raw = HAL_ADC_GetValue(&s_adc);
  (void)HAL_ADC_Stop(&s_adc);
  return ok;
}

uint16_t port_adc_vdda_mv(void)
{
  uint32_t raw = 0u;

  /* VREFINT pede >= 4 us de amostragem: 247,5 ciclos a 42,5 MHz = 5,8 us. */
  if (!convert(ADC_CHANNEL_VREFINT, ADC_SAMPLETIME_247CYCLES_5, &raw) || (raw == 0u))
  {
    return 0u;
  }

  return (uint16_t)__HAL_ADC_CALC_VREFANALOG_VOLTAGE(raw, ADC_RESOLUTION_12B);
}

int32_t port_adc_current_uv(uint16_t vdda_mv)
{
  uint32_t raw = 0u;

  /* A saida do buffer tem impedancia baixa: 92,5 ciclos sobram. */
  if ((vdda_mv == 0u) || !convert(CFG_CURRENT_ADC_CHANNEL, ADC_SAMPLETIME_92CYCLES_5, &raw))
  {
    return -1;
  }

  return (int32_t)(((uint64_t)vdda_mv * 1000u * raw) / 4095u);
}
