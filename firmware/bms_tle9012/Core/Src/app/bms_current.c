/**
 * @file    bms_current.c
 * @brief   Leitura, escala, zero, filtro e contagem de carga da corrente do pack.
 *
 *   V_pino   = ADC x VDDA / 4095                (VDDA medido pelo VREFINT)
 *   V_sensor = V_pino x (R_TOP + R_BOTTOM) / R_BOTTOM
 *   I        = sinal x (V_sensor - zero) / S     (S = 5,333 mV/A [HO, p. 7])
 */

#include "app/bms_current.h"
#include "app/bms_state.h"
#include "port/port_adc.h"
#include "port/port_time.h"
#if BMS_IS_SIM
#include "port/port_sim.h"
#endif

#define DIV_SUM   ((int64_t)CFG_CURRENT_DIV_R_TOP_OHM + CFG_CURRENT_DIV_R_BOTTOM_OHM)
#define DIV_BOT   ((int64_t)CFG_CURRENT_DIV_R_BOTTOM_OHM)

static uint32_t s_last_ms;
static int64_t  s_charge_mams;   /* mA x ms acumulados */
static int32_t  s_filt_ma;

#if CFG_CURRENT_ENABLE
/** Tensao na saida do sensor, em uV. Negativo = falha de leitura. */
static int32_t read_sensor_uv(void)
{
#if BMS_IS_SIM
  /* Modelo: o mesmo caminho do hardware (sensor -> divisor -> ADC) ao contrario,
   * para a conta de escala ser exercitada inteira. */
  const int64_t sensor = (int64_t)CFG_CURRENT_UREF_UV +
                         ((int64_t)CFG_CURRENT_SIGN * bms_sim.current_ma * CFG_CURRENT_SENS_UV_PER_A) / 1000;
  const int64_t pin    = (sensor * DIV_BOT) / DIV_SUM;
  bms.cur.vdda_mv = 3300u;
  bms.cur.adc_mv  = (uint16_t)(pin / 1000);
  return (int32_t)((pin * DIV_SUM) / DIV_BOT);
#else
  /* Media do buffer do DMA (~2,2 ms de sinal): nao bloqueia. */
  uint16_t vdda = 0u;
  int32_t  pin  = 0;

  const bool ok = port_adc_read(&vdda, &pin);

  bms.cur.vdda_mv = vdda;   /* guarda mesmo fora da faixa, para diagnostico */
  if (!ok)
  {
    return -1;
  }
  bms.cur.adc_mv = (uint16_t)(pin / 1000);
  return (int32_t)(((int64_t)pin * DIV_SUM) / DIV_BOT);
#endif
}

static int32_t uv_to_ma(int32_t sensor_uv)
{
  const int64_t delta = (int64_t)sensor_uv - bms.cur.zero_uv;
  return (int32_t)((CFG_CURRENT_SIGN * delta * 1000) / CFG_CURRENT_SENS_UV_PER_A);
}

static bool in_range(int32_t sensor_uv)
{
  return (sensor_uv >= ((int32_t)CFG_CURRENT_VALID_MIN_MV * 1000)) &&
         (sensor_uv <= ((int32_t)CFG_CURRENT_VALID_MAX_MV * 1000));
}

/** Mede o zero; aceita so se cair perto do nominal (senao havia corrente). */
static void measure_zero(void)
{
  int64_t sum = 0;
  uint32_t n  = 0u;

  for (uint32_t k = 0u; k < CFG_CURRENT_ZERO_SAMPLES; k++)
  {
    const int32_t uv = read_sensor_uv();
    if (uv >= 0)
    {
      sum += uv;
      n++;
    }
    port_time_delay_ms(1u);
  }

  const int32_t avg = (n > 0u) ? (int32_t)(sum / n) : 0;
  const int32_t dev = avg - (int32_t)CFG_CURRENT_UREF_UV;

  if ((n == CFG_CURRENT_ZERO_SAMPLES) &&
      (dev <= CFG_CURRENT_ZERO_WINDOW_UV) && (dev >= -CFG_CURRENT_ZERO_WINDOW_UV))
  {
    bms.cur.zero_uv = avg;
    bms.cur.zeroed  = 1u;
  }
  else
  {
    bms.cur.zero_uv = CFG_CURRENT_UREF_UV;   /* fica no nominal: erro de ate +-3,75 A */
    bms.cur.zeroed  = 0u;
  }
}
#endif /* CFG_CURRENT_ENABLE */

void bms_current_init(void)
{
  bms.cur.zero_uv = CFG_CURRENT_UREF_UV;

#if CFG_CURRENT_ENABLE
  #if !BMS_IS_SIM
  if (!port_adc_init())
  {
    return;
  }
  /* O buffer do DMA nasce zerado: espera encher (~2,2 ms) antes de medir o zero. */
  port_time_delay_ms(10u);
  #endif
  measure_zero();
#endif

  s_last_ms = port_time_ms();
}

int64_t bms_current_charge_mams(void)
{
  return s_charge_mams;
}

bool bms_current_read_now(int32_t *ma)
{
#if CFG_CURRENT_ENABLE
  const int32_t uv = read_sensor_uv();

  if (in_range(uv))
  {
    *ma = uv_to_ma(uv);
    return true;
  }
#endif
  *ma = 0;
  return false;
}

void bms_current_service(uint32_t now_ms)
{
#if CFG_CURRENT_ENABLE
  const uint32_t dt = now_ms - s_last_ms;

  if (dt < CFG_CURRENT_PERIOD_MS)
  {
    return;
  }
  s_last_ms = now_ms;

  if (bms.cur.zero_request != 0u)
  {
    bms.cur.zero_request = 0u;
    measure_zero();
  }

  const int32_t uv = read_sensor_uv();
  const int32_t mv = (uv >= 0) ? (uv / 1000) : 0;

  bms.cur.sensor_mv = (uint16_t)((mv > 0xFFFF) ? 0xFFFF : mv);
  bms.cur.valid     = in_range(uv) ? 1u : 0u;

  if (bms.cur.valid == 0u)
  {
    return;   /* filtro e contagem param: nao acumular leitura ruim */
  }

  const int32_t ma = uv_to_ma(uv);
  bms.cur.ma_inst = ma;

  /* Primeira amostra inicializa o filtro, sem rampa a partir de zero. */
  if (bms.cur.samples == 0u)
  {
    s_filt_ma = ma;
  }
  s_filt_ma += (ma - s_filt_ma) / (int32_t)(1u << CFG_CURRENT_FILTER_SHIFT);
  bms.cur.ma = s_filt_ma;
  bms.cur.samples++;

  /* Contagem de carga com a leitura instantanea (o filtro nao muda a area). */
  s_charge_mams      += (int64_t)ma * (int64_t)dt;
  bms.cur.charge_mah  = (int32_t)(s_charge_mams / 3600000);
#else
  (void)now_ms;
  (void)s_last_ms;
  (void)s_charge_mams;
  (void)s_filt_ma;
#endif
}
