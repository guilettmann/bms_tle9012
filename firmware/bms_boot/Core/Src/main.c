/**
 * @file    main.c
 * @brief   Bootloader do BMS: decide entre pular para o firmware ou esperar uma
 *          gravacao pela CAN (UDS).
 *
 *   reset -> recado "GO"?    -> pula para o firmware (perifericos ainda zerados)
 *         -> recado "ENTER"? -> fica em programacao
 *         -> app valido?     -> espera BOOT_WINDOW_MS por um 10 02; nada: "GO" e reset
 *         -> app invalido    -> fica aqui, piscando rapido, ate receber um firmware bom
 *
 * O pulo e feito sempre logo depois de um reset, para o firmware encontrar clock,
 * CAN e interrupcoes no estado que espera.
 */
#include "boot.h"

void SysTick_Handler(void)   { HAL_IncTick(); }
void HardFault_Handler(void) { NVIC_SystemReset(); }

void HAL_MspInit(void)
{
  __HAL_RCC_SYSCFG_CLK_ENABLE();
  __HAL_RCC_PWR_CLK_ENABLE();
  HAL_PWREx_DisableUCPDDeadBattery();              /* solta os pull-downs do PB4 e PB6 */
}

/** Libera o TAMP->BKP0R, que nao zera no reset (so sem energia). */
static void backup_on(void)
{
  RCC->APB1ENR1 |= RCC_APB1ENR1_PWREN | RCC_APB1ENR1_RTCAPBEN;
  (void)RCC->APB1ENR1;
  PWR->CR1 |= PWR_CR1_DBP;
  while ((PWR->CR1 & PWR_CR1_DBP) == 0u) { }
}

void boot_reset(uint32_t request)
{
  backup_on();
  TAMP->BKP0R = request;
  (void)TAMP->BKP0R;
  __DSB();
  NVIC_SystemReset();
}

static void __attribute__((noreturn, naked)) jump(uint32_t sp, uint32_t pc)
{
  __asm volatile ("msr msp, r0 \n isb \n bx r1 \n");
}

static void go_app(void)
{
  const uint32_t *v = (const uint32_t *)BOOT_APP_ADDR;
  SCB->VTOR = BOOT_APP_ADDR;
  __DSB();
  __ISB();
  jump(v[0], v[1]);
}

static void pins_init(void)
{
  GPIO_InitTypeDef g = {0};

  __HAL_RCC_GPIOA_CLK_ENABLE();
  __HAL_RCC_GPIOB_CLK_ENABLE();
  __HAL_RCC_GPIOC_CLK_ENABLE();
  g.Mode  = GPIO_MODE_OUTPUT_PP;
  g.Speed = GPIO_SPEED_FREQ_LOW;

  HAL_GPIO_WritePin(BOOT_LOW_PORT, BOOT_LOW_PINS, GPIO_PIN_RESET);
  g.Pin = BOOT_LOW_PINS;
  HAL_GPIO_Init(BOOT_LOW_PORT, &g);
#ifdef BOOT_HIGH_PORT
  HAL_GPIO_WritePin(BOOT_HIGH_PORT, BOOT_HIGH_PINS, GPIO_PIN_SET);
  g.Pin = BOOT_HIGH_PINS;
  HAL_GPIO_Init(BOOT_HIGH_PORT, &g);
#endif
  g.Pin = BOOT_LED_PIN;
  HAL_GPIO_Init(BOOT_LED_PORT, &g);
}

/** HSI 16 MHz -> PLL -> 170 MHz, igual ao firmware. */
static bool clock_init(void)
{
  RCC_OscInitTypeDef o = {0};
  RCC_ClkInitTypeDef c = {0};

  (void)HAL_PWREx_ControlVoltageScaling(PWR_REGULATOR_VOLTAGE_SCALE1_BOOST);
  o.OscillatorType      = RCC_OSCILLATORTYPE_HSI;
  o.HSIState            = RCC_HSI_ON;
  o.HSICalibrationValue = RCC_HSICALIBRATION_DEFAULT;
  o.PLL.PLLState        = RCC_PLL_ON;
  o.PLL.PLLSource       = RCC_PLLSOURCE_HSI;
  o.PLL.PLLM            = RCC_PLLM_DIV4;
  o.PLL.PLLN            = 85;
  o.PLL.PLLP            = RCC_PLLP_DIV2;
  o.PLL.PLLQ            = RCC_PLLQ_DIV2;
  o.PLL.PLLR            = RCC_PLLR_DIV2;
  if (HAL_RCC_OscConfig(&o) != HAL_OK) { return false; }

  c.ClockType      = RCC_CLOCKTYPE_HCLK | RCC_CLOCKTYPE_SYSCLK | RCC_CLOCKTYPE_PCLK1 | RCC_CLOCKTYPE_PCLK2;
  c.SYSCLKSource   = RCC_SYSCLKSOURCE_PLLCLK;
  c.AHBCLKDivider  = RCC_SYSCLK_DIV1;
  c.APB1CLKDivider = RCC_HCLK_DIV1;
  c.APB2CLKDivider = RCC_HCLK_DIV1;
  return HAL_RCC_ClockConfig(&c, FLASH_LATENCY_4) == HAL_OK;
}

int main(void)
{
  static uint8_t msg[ISOTP_MAX];

  backup_on();
  const uint32_t req = TAMP->BKP0R;
  TAMP->BKP0R = 0u;
  if ((req == BOOT_REQ_GO) && app_vector_ok()) { go_app(); }

  (void)HAL_Init();
  pins_init();
  if (!clock_init() || !can_init()) { NVIC_SystemReset(); }
  uds_init(req == BOOT_REQ_ENTER);

  uint32_t t_rx = HAL_GetTick();
  uint32_t t_led = t_rx;
  for (;;)
  {
    const int      n   = isotp_poll(msg);
    const uint32_t now = HAL_GetTick();

    if (n > 0)
    {
      uds_handle(msg, (uint16_t)n);
      t_rx = HAL_GetTick();
    }
    else if ((now - t_rx) > (uds_programming() ? BOOT_S3_MS : BOOT_WINDOW_MS))
    {
      /* Ninguem pediu nada (ou o PC sumiu). Sem firmware bom, continua esperando. */
      t_rx = now;
      if (app_valid())
      {
        can_flush();
        boot_reset(BOOT_REQ_GO);
      }
    }

    if ((now - t_led) >= 80u)
    {
      t_led = now;
      HAL_GPIO_TogglePin(BOOT_LED_PORT, BOOT_LED_PIN);
    }
  }
}
