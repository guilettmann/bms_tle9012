/**
 * @file    cfg_soc.h
 * @brief   Dados da celula usados no SOC e na resistencia interna.
 *
 * TUDO AQUI E PROVISORIO ate sair o ensaio da equipe (HPPC + descarga lenta). Para
 * trocar a celula ou usar os dados proprios, so este arquivo muda. Valores do GRUPO
 * em paralelo (3P), a 25 C:
 *
 *   tabela OCV, R0, R1, R2, tau1, tau2   artigo: Zatta et al., Batteries 2024 (P28A)
 *   capacidade                           minimo do datasheet: 2700 mAh [P28A, p. 1]
 *
 * O R0 daqui e so o valor de partida: rodando, o firmware mede o dele a cada degrau
 * de corrente, e com isso acompanha temperatura e envelhecimento.
 */

#ifndef CFG_SOC_H
#define CFG_SOC_H

#define CFG_SOC_ENABLE              1u

/* ==========================================================================
 * Celula -- TROCAR PELOS DADOS DO ENSAIO
 * ========================================================================== */

/** Capacidade do grupo, em mAh: 3 x 2700. Tambem e parametro da CAN (0x40). */
#define CFG_SOC_CAP_MAH             8100u

/** Tensao de repouso em mV, de 0 a 100 % em passos de 5 % (21 pontos, crescente).
 *  Sai da descarga lenta (C/20 ou mais lento) ou dos repousos longos do HPPC. */
#define CFG_SOC_OCV_TABLE_MV \
  { 2540u, 3183u, 3324u, 3426u, 3488u, 3531u, 3572u, 3615u, 3653u, 3689u, 3725u, \
    3783u, 3834u, 3878u, 3919u, 3968u, 4025u, 4065u, 4084u, 4105u, 4172u }

/** Resistencia instantanea do grupo (queda em ~100 ms), em micro-ohm: 17,3 mohm / 3.
 *  Tambem e parametro da CAN (0x41). */
#define CFG_SOC_R0_UOHM             5770u

/** Quedas lentas do grupo: ramo rapido e ramo lento do ajuste do HPPC. */
#define CFG_SOC_R1_UOHM             3100u
#define CFG_SOC_TAU1_S              18.0f
#define CFG_SOC_R2_UOHM             3400u
#define CFG_SOC_TAU2_S              300.0f

/* ==========================================================================
 * Confianca: quanto cada fonte costuma errar
 * ========================================================================== */

#define CFG_SOC_ERR_I_A             1.0f     /* zero do sensor de corrente          */
#define CFG_SOC_ERR_V               0.015f   /* tabela OCV + medicao, V             */
#define CFG_SOC_ERR_R               0.15f    /* resistencias do modelo              */
#define CFG_SOC_ERR_CORR_S          30.0f    /* por quanto tempo o erro se repete   */
#define CFG_SOC_ERR_START           0.10f    /* SOC na partida, pela tensao         */

/* ==========================================================================
 * Algoritmo
 * ========================================================================== */

/** Menor degrau de corrente entre dois ciclos que vale para medir a resistencia.
 *  5 A x 5,8 mohm = 29 mV, longe do ruido do TLE9012 (~1 mV). Degrau maior pesa
 *  mais na conta (peso = dI^2). */
#define CFG_SOC_R_STEP_MA           5000
/** Maior intervalo entre as duas medicoes do degrau. */
#define CFG_SOC_R_MAX_GAP_MS        250u
/** Memoria da resistencia: cada degrau pesa 2 % menos que o seguinte (~50 degraus). */
#define CFG_SOC_R_FORGET            0.98f
/** Peso do valor de partida, em A^2: equivale a um degrau de 40 A. */
#define CFG_SOC_R_PRIOR_A2          1600.0f

/* ==========================================================================
 * Fusible link aberto
 * ==========================================================================
 * Com fusible link sem tensao nominal adequada, o BMS tem de detectar o link aberto
 * e abrir o SDC [FSAE 2027 V1, EV.7.6.5, p. 106].
 *
 * Com um link aberto o grupo fica com 2 das 3 celulas: a resistencia delas sobe 50 %.
 * Entao, no mesmo degrau de corrente, a tensao do grupo mexe ~1,5 vez a media do
 * pack. Comparar com a media (e nao com um valor fixo) cancela a temperatura do pack,
 * o envelhecimento e o erro do sensor de corrente.
 *
 * Solda ruim e grupo bem mais frio que os outros tambem sobem esta relacao. ANTES DE
 * ANDAR: ver na interface a maior relacao do pack bom. Passou de ~115 %? Achar o
 * motivo (barramento mais longo, solda) antes de confiar neste limite. */

/** Relacao grupo / media que abre o SDC, em %. Parametro da CAN (0x42). */
#define CFG_SOC_LINK_PCT            125u
/** Memoria curta, para reagir em poucos degraus. */
#define CFG_SOC_LINK_FORGET         0.6f
/** Degraus seguidos acima do limite para confirmar. */
#define CFG_SOC_LINK_CONFIRM        4u
/** Peso de partida (relacao = 100 %), em V^2: um degrau de 30 mV. */
#define CFG_SOC_LINK_PRIOR_V2       0.0009f
/** Menor variacao media de tensao para o degrau valer, em V. */
#define CFG_SOC_LINK_MIN_DV         0.015f

/** Desvio de SOC de cada celula: so com corrente baixa, filtro lento. */
#define CFG_SOC_CELL_MAX_MA         10000
#define CFG_SOC_CELL_TAU_S          60.0f

/** Fora desta faixa nao e celula (divisor da placa de avaliacao): SOC invalido. */
#define CFG_SOC_CELL_MIN_MV         2000u
#define CFG_SOC_CELL_MAX_MV         4400u

#endif /* CFG_SOC_H */
