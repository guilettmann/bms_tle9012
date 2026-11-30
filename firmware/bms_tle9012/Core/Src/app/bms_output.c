/**
 * @file    bms_output.c
 * @brief   Linha de falha, trava da saida e LEDs.
 */

#include "app/bms_output.h"
#include "app/bms_state.h"
#include "app/bms_fault.h"
#include "app/bms_chain.h"
#include "port/port_io.h"

static uint32_t s_led_ms;
static uint32_t s_csc_led_ms;
static uint8_t  s_csc_led_on;

void bms_output_init(void)
{
  /* port_io_init() ja deixou a linha em falha; o estado comeca coerente com isso. */
  bms.out.line_fault = 1u;
  bms.out.latched    = 0u;
  bms.out.cause      = (uint8_t)FAULT_NONE;
  bms.out.cause_name = "NONE";
  bms.out.cause_text = "Sem falha";
}

void bms_output_update(uint32_t now_ms)
{
  (void)now_ms;

  bms_out_state_t *o = &bms.out;
  const bool trip = (bms.fault.trip != 0u);

  /* Reset fisico (borda) entra pelo mesmo caminho dos outros resets. */
  if (port_io_reset_pressed())
  {
    bms_fault_request_reset();
  }

#if CFG_FAULT_OUTPUT_LATCH
  /* Trava so depois de o sistema ficar pronto: a falha "sem dado ainda" da
   * partida nao exige reset manual (CFG_FAULT_NO_LATCH_BEFORE_READY). */
  if (trip && (o->latched == 0u) &&
      ((bms.sys.ready != 0u) || (CFG_FAULT_NO_LATCH_BEFORE_READY == 0u)))
  {
    o->latched = 1u;
    o->cause      = bms.fault.top;
    o->cause_name = bms_fault_name((fault_id_t)o->cause);
    o->cause_text = bms_fault_text((fault_id_t)o->cause);
    o->trip_count++;
  }

  if (bms.fault.reset_applied != 0u)
  {
    if (!trip)
    {
      if (o->latched != 0u) { o->reset_count++; }
      o->latched = 0u;
    }
    else
    {
      o->reset_refused++;   /* R-74: reset com falha ativa e ignorado, nao enfileirado */
    }
  }
#endif

  bool line = trip || (o->latched != 0u);

#if CFG_TEST_FORCE_ENABLE
  if (bms.test.force_out == 1u)
  {
    line = true;
  }
  else if (bms.test.force_out == 2u)
  {
    /* Forcar "OK" com falha ativa so com o forcamento inseguro liberado. */
    if (!line || (CFG_TEST_ALLOW_UNSAFE_FORCE != 0u))
    {
      line = false;
    }
  }
  else
  {
    /* automatico */
  }
#endif

  o->line_fault = line ? 1u : 0u;
  port_io_set_fault(line);
}

void bms_output_led(uint32_t now_ms)
{
  /* Aceso fixo = falha; piscando = vivo e sem falha; apagado = travado. */
  if (bms.out.line_fault != 0u)
  {
    port_io_set_led(true);
  }
  else if ((uint32_t)(now_ms - s_led_ms) >= CFG_LED_BLINK_MS)
  {
    s_led_ms = now_ms;
    port_io_toggle_led();
  }
  else
  {
    /* mantem */
  }
}

void bms_output_csc_leds(uint32_t now_ms)
{
#if CFG_CSC_LED_ENABLE
  if ((uint32_t)(now_ms - s_csc_led_ms) < CFG_CSC_LED_BLINK_MS)
  {
    return;
  }
  s_csc_led_ms = now_ms;
  s_csc_led_on ^= 1u;

  for (uint8_t i = 0u; i < CFG_CHAIN_NODES; i++)
  {
    /* Pisca so com resposta valida daquele no; parado = a cadeia parou ali (D44). */
    const bool on = (bms.test.force_csc_led != 0u) ||
                    ((s_csc_led_on != 0u) && (bms.chain.node_ok[i] != 0u));

    if (bms.chain.ready != 0u)
    {
      (void)tle9012_set_pwm0_output(bms_node_id(i), on);
    }
  }
#else
  (void)now_ms;
  (void)s_csc_led_ms;
  (void)s_csc_led_on;
#endif
}
