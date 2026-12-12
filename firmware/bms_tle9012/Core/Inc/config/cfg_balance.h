/**
 * @file    cfg_balance.h
 * @brief   Balanceamento passivo externo (PMOS + R_BAL) e seu controle termico.
 *          Valores DEFAULT (a tabela de parametros pode sobrescrever).
 *
 * Hardware: um resistor de 12 ohm (2512, 2 W) por grupo;
 * ~0,35 A e ~1,47 W por grupo a 4,2 V (74 % da nominal; abaixo do orcamento
 * de 1,5 W por CSC). Com o pack inteiro ligado seriam ~41 W,
 * que o container fechado nao aguenta: quem decide quanto usar e o firmware (D40).
 * (Ate a slave 105 x 80 eram 2 x 18 ohm em paralelo = 9 ohm por grupo.)
 *
 * O TLE9012 desliga o balanceamento sozinho durante a medicao (MEAS_CTRL.PBOFF,
 * [DS12, sec. 13, p. 42-43]) -- o driver sempre mede com PBOFF = 1.
 */

#ifndef CFG_BALANCE_H
#define CFG_BALANCE_H

#include "cfg_mode.h"

/** Balanceamento ligado ao iniciar. Pode ser mudado pela CAN e pelo depurador. */
#if BMS_IS_BENCH
  #define CFG_BAL_ENABLE_DEFAULT    0u   /* placa eval: liga a mao para testar   */
#else
  #define CFG_BAL_ENABLE_DEFAULT    1u
#endif

/** Resistencia de balanceamento por grupo, em miliohms (um 12 ohm, 2512 de 2 W). */
#define CFG_BAL_R_MOHM              12000u

/** Comeca a balancear uma celula quando ela passa a menor do pack por mais que
 *  START; para quando a diferenca cai abaixo de STOP (histerese). */
#define CFG_BAL_START_MV            20u
#define CFG_BAL_STOP_MV             5u

/** Nao balanceia abaixo desta tensao (nao descarregar celula ja vazia). */
#if BMS_IS_BENCH
  #define CFG_BAL_MIN_CELL_MV       800u
#else
  #define CFG_BAL_MIN_CELL_MV       3300u
#endif

/**
 * Orcamento de potencia por CSC, em mW (D40). Limita quantos grupos ligam ao
 * mesmo tempo e o PWM: n x V^2 / R_BAL x PWM <= orcamento.
 * 1500 mW por CSC = 30 W no pack: estimativa inicial (relatorio, sec. 14),
 * a fechar no ensaio termico.
 */
#define CFG_BAL_BUDGET_MW_PER_CSC   1500u

/** Teto de grupos ligados por CSC, independente do orcamento. */
#define CFG_BAL_MAX_GROUPS_PER_CSC  7u

/** 1 = nunca liga dois grupos vizinhos ao mesmo tempo na mesma CSC. */
#define CFG_BAL_NO_ADJACENT         0u

/**
 * 1 = sem NTC de placa valido, a CSC nao balanceia (D40). Na bancada nao ha NTC
 * de placa, entao a exigencia cai.
 */
#if BMS_IS_BENCH
  #define CFG_BAL_REQUIRE_BOARD_NTC 0u
#else
  #define CFG_BAL_REQUIRE_BOARD_NTC 1u
#endif

/** PWM do TLE9012 (BAL_PWM, UM 4.51): 8 passos de 12,5 %; 0 % e "desligado". */
#define CFG_BAL_PWM_STEPS           8u
#define CFG_BAL_PWM_MIN_STEP        1u   /* 12,5 % */

#endif /* CFG_BALANCE_H */
