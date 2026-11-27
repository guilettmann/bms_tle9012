/**
 * @file    bms_ntc.c
 * @brief   Equacao Beta: 1/T = 1/T25 + ln(R/R25)/B. Curvas em cfg_temp.h.
 */

#include "app/bms_ntc.h"
#include "config/bms_config.h"

#include <math.h>

#define T25_K   298.15f
#define K0      273.15f

static int curve(uint8_t type, float *r25, float *beta)
{
  switch (type)
  {
    case NTC_TYPE_CELL:  *r25 = CFG_NTC_CELL_R25_OHM;  *beta = CFG_NTC_CELL_BETA;  return 1;
    case NTC_TYPE_BOARD: *r25 = CFG_NTC_BOARD_R25_OHM; *beta = CFG_NTC_BOARD_BETA; return 1;
    case NTC_TYPE_BENCH: *r25 = CFG_NTC_BENCH_R25_OHM; *beta = CFG_NTC_BENCH_BETA; return 1;
    default:             return 0;
  }
}

int16_t bms_ntc_ohm_to_dc(uint8_t type, uint32_t ohm)
{
  float r25;
  float beta;

  if ((ohm == 0u) || (curve(type, &r25, &beta) == 0))
  {
    return INT16_MIN;
  }

  const float t_k  = 1.0f / ((1.0f / T25_K) + (logf((float)ohm / r25) / beta));
  const float dc   = (t_k - K0) * 10.0f;

  if ((dc < -1000.0f) || (dc > 3000.0f))
  {
    return INT16_MIN;
  }

  return (int16_t)lroundf(dc);
}

uint32_t bms_ntc_dc_to_ohm(uint8_t type, int16_t dc)
{
  float r25;
  float beta;

  if (curve(type, &r25, &beta) == 0)
  {
    return 0u;
  }

  const float t_k = ((float)dc / 10.0f) + K0;
  const float r   = r25 * expf(beta * ((1.0f / t_k) - (1.0f / T25_K)));

  return (uint32_t)lroundf(r);
}
