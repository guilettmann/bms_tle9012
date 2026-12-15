/**
 * @file    bms_app.c
 * @brief   Sequencia de inicializacao e laco principal.
 */

#include "app/bms_app.h"
#include "app/bms_state.h"
#include "app/bms_params.h"
#include "app/bms_chain.h"
#include "app/bms_meas.h"
#include "app/bms_temp.h"
#include "app/bms_protect.h"
#include "app/bms_fault.h"
#include "app/bms_balance.h"
#include "app/bms_output.h"
#include "app/bms_test.h"
#include "app/bms_can.h"
#include "app/bms_current.h"
#include "app/bms_soc.h"
#include "port/port_time.h"
#include "port/port_wdg.h"
#include "port/port_io.h"
#if BMS_IS_SIM
#include "port/port_sim.h"
#else
#include "port/port_isouart.h"
#endif

static uint32_t s_cycle_ms;

void bms_app_init(UART_HandleTypeDef *huart)
{
  /* 1. Saida de falha no estado seguro antes de qualquer outra coisa. */
  port_io_init();
  port_time_init();
  port_wdg_init();

  bms.sys.mode        = (uint8_t)BMS_MODE;
  bms.sys.reset_flags = port_wdg_reset_flags();

  /* 2. Parametros (flash ou defaults) e estado inicial dos modulos. */
  bms_params_init();
  bms_output_init();
  bms_balance_init();
  bms_test_init();

  /* 3. Transporte da iso UART: real ou o modelo da cadeia. */
#if BMS_IS_SIM
  (void)huart;
  port_sim_init();
  tle9012_bind(port_sim_transport());
#else
  port_isouart_init(huart);
  tle9012_bind(port_isouart_transport());
#endif

  /* 4. Sensor de corrente: zero medido agora, com os contatores ainda abertos. */
  bms_current_init();

  /* 5. CAN e primeira subida da cadeia (se falhar, o laco tenta de novo). */
  bms_can_init();
  tle9012_wakeup();
  (void)bms_chain_init();

  s_cycle_ms = port_time_ms();
}

/** Um ciclo de medicao e protecao. */
static void cycle(uint32_t now)
{
  bms.sys.now_ms = now;

  bms_chain_service(now);

  if (bms.chain.ready != 0u)
  {
    bms_meas_cycle(now);
    bms_protect_read_diag(now);

    if ((bms.sys.cycle_count % CFG_TEMP_EVERY_N_CYCLES) == 0u)
    {
      bms_temp_cycle(now);
    }
  }
  else
  {
    /* Cadeia caida: as medidas envelhecem e caem sozinhas. */
    bms_meas_update_age(now);
  }
  bms_temp_update_age(now);
  bms_soc_cycle(now);

  /* Pronto = primeira vez com cadeia de pe, tensao valida e temperatura lida. */
  if ((bms.sys.ready == 0u) && (bms.chain.ready != 0u) && (bms.meas.valid != 0u) &&
      (bms.temp.count != 0u))
  {
    bms.sys.ready = 1u;
  }

  bms_protect_evaluate(now);
  bms_fault_update(now);

  /* Saida antes do balanceamento: se algo adiante travar, o SDC ja abriu. */
  bms_output_update(now);
  bms_balance_cycle(now);
  bms_output_csc_leds(now);

  bms_test_service(now);

  bms.sys.cycle_count++;
}

void bms_app_step(void)
{
  const uint32_t now = port_time_ms();

  port_wdg_refresh();

#if BMS_IS_SIM
  port_sim_step(now);
#endif

  if ((uint32_t)(now - s_cycle_ms) >= CFG_CYCLE_MS)
  {
    s_cycle_ms = now;

    const uint32_t t0 = DWT->CYCCNT;
    cycle(now);
    bms.sys.cycle_us = (DWT->CYCCNT - t0) / (SystemCoreClock / 1000000u);
    if (bms.sys.cycle_us > bms.sys.cycle_us_max)
    {
      bms.sys.cycle_us_max = bms.sys.cycle_us;
    }
  }

  bms_current_service(now);
  bms_can_service(now);
  bms_output_led(now);
}
