/**
 * @file    port_io.c
 * @brief   Entradas e saidas discretas sobre a HAL. O botao azul da Nucleo e
 *          configurado pelo BSP (main.c); aqui so se trata o callback dele.
 */

#include "port/port_io.h"
#include "config/bms_config.h"
#include "stm32g4xx_hal.h"
#include "stm32g4xx_nucleo.h"

static volatile unsigned s_button_presses;
static bool              s_reset_last;

static GPIO_PinState level(uint32_t l)
{
  return (l != 0u) ? GPIO_PIN_SET : GPIO_PIN_RESET;
}

void port_io_init(void)
{
  GPIO_InitTypeDef g = {0};

  /* --- Saida de falha: estado de falha ANTES de virar saida --- */
  CFG_FAULT_OUT_CLK_ENABLE();
  HAL_GPIO_WritePin(CFG_FAULT_OUT_PORT, CFG_FAULT_OUT_PIN, level(CFG_FAULT_OUT_LEVEL_ON_FAULT));
  g.Pin   = CFG_FAULT_OUT_PIN;
  g.Mode  = GPIO_MODE_OUTPUT_PP;
  g.Pull  = GPIO_NOPULL;
  g.Speed = GPIO_SPEED_FREQ_LOW;
  HAL_GPIO_Init(CFG_FAULT_OUT_PORT, &g);

  /* --- LED de vida: comeca aceso (falha) ate o primeiro ciclo bom --- */
  CFG_LED_CLK_ENABLE();
  HAL_GPIO_WritePin(CFG_LED_PORT, CFG_LED_PIN, level(CFG_LED_LEVEL_ON));
  g.Pin = CFG_LED_PIN;
  HAL_GPIO_Init(CFG_LED_PORT, &g);

#if CFG_NSLEEP_ENABLE
  /* nSleep do TLE9015: alto ANTES de virar saida, para nunca gerar a borda de
   * descida que manda o transceiver dormir. */
  CFG_NSLEEP_CLK_ENABLE();
  HAL_GPIO_WritePin(CFG_NSLEEP_PORT, CFG_NSLEEP_PIN, GPIO_PIN_SET);
  g.Pin = CFG_NSLEEP_PIN;
  HAL_GPIO_Init(CFG_NSLEEP_PORT, &g);
#endif

#if CFG_RESET_IN_ENABLE
  CFG_RESET_IN_CLK_ENABLE();
  g.Pin  = CFG_RESET_IN_PIN;
  g.Mode = GPIO_MODE_INPUT;
  g.Pull = CFG_RESET_IN_PULL;
  HAL_GPIO_Init(CFG_RESET_IN_PORT, &g);
  s_reset_last = true;   /* exige soltar antes do primeiro acionamento */
#endif

#if CFG_SDC_IN_ENABLE
  CFG_SDC_IN_CLK_ENABLE();
  g.Pin  = CFG_SDC_IN_PIN;
  g.Mode = GPIO_MODE_INPUT;
  g.Pull = CFG_SDC_IN_PULL;
  HAL_GPIO_Init(CFG_SDC_IN_PORT, &g);
#endif
}

void port_io_set_fault(bool fault)
{
  const uint32_t on  = CFG_FAULT_OUT_LEVEL_ON_FAULT;
  const uint32_t lvl = fault ? on : (on ^ 1u);

  HAL_GPIO_WritePin(CFG_FAULT_OUT_PORT, CFG_FAULT_OUT_PIN, level(lvl));
}

void port_io_set_led(bool on)
{
  const uint32_t lvl = on ? CFG_LED_LEVEL_ON : (CFG_LED_LEVEL_ON ^ 1u);
  HAL_GPIO_WritePin(CFG_LED_PORT, CFG_LED_PIN, level(lvl));
}

void port_io_toggle_led(void)
{
  HAL_GPIO_TogglePin(CFG_LED_PORT, CFG_LED_PIN);
}

bool port_io_reset_pressed(void)
{
#if CFG_RESET_IN_ENABLE
  const bool now = (HAL_GPIO_ReadPin(CFG_RESET_IN_PORT, CFG_RESET_IN_PIN)
                    == level(CFG_RESET_IN_LEVEL_ACTIVE));
  const bool edge = now && !s_reset_last;   /* so a borda: botao grudado nao reseta */
  s_reset_last = now;
  return edge;
#else
  (void)s_reset_last;
  return false;
#endif
}

bool port_io_sdc_closed(bool fallback_closed)
{
#if CFG_SDC_IN_ENABLE
  (void)fallback_closed;
  return HAL_GPIO_ReadPin(CFG_SDC_IN_PORT, CFG_SDC_IN_PIN) == level(CFG_SDC_IN_LEVEL_CLOSED);
#else
  return fallback_closed;
#endif
}

unsigned port_io_test_button_presses(void)
{
  __disable_irq();
  const unsigned n = s_button_presses;
  s_button_presses = 0u;
  __enable_irq();
  return n;
}

/** Callback do BSP para o botao azul (PC13, EXTI). */
void BSP_PB_Callback(Button_TypeDef Button)
{
#if CFG_TEST_BUTTON_ENABLE
  if (Button == BUTTON_USER)
  {
    s_button_presses++;
  }
#else
  (void)Button;
#endif
}
