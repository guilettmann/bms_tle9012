/**
 * @file    bms_state.h
 * @brief   Estado inteiro do BMS numa variavel global, "bms".
 *
 * No Live Expressions do CubeIDE basta adicionar "bms" e abrir o assunto (D19):
 *
 *   bms.sys     tempo, modo, causa do ultimo reset, carga do laco
 *   bms.params  parametros em uso (flash ou default)
 *   bms.chain   cadeia: pronta, falhas por no, limiares em uso
 *   bms.meas    tensoes por no/celula, minima, maxima, validade e idade
 *   bms.temp    temperaturas por no/canal, brutos e validade
 *   bms.cur     corrente do pack (sensor LEM), zero, carga acumulada
 *   bms.soc     SOC (medio, menor, maior) e resistencia interna por celula
 *   bms.fault   cada falha: condicao, ativa, travada, contexto, contagem
 *   bms.bal     balanceamento: mascara e PWM por no, motivo de bloqueio
 *   bms.out     saida de falha, trava, LED
 *   bms.test    injecao de falha e forcamento de saidas
 *   bms.can     contadores da CAN
 *
 * Campos marcados "CMD" sao comandos: escrever pelo depurador faz o firmware agir.
 */

#ifndef BMS_STATE_H
#define BMS_STATE_H

#include <stdint.h>
#include <stdbool.h>
#include "config/bms_config.h"
#include "drivers/tle9012.h"

/* ==========================================================================
 * Falhas: enum gerado da tabela de cfg_fault.h
 * ========================================================================== */
typedef enum
{
#define X(id, en, set_ms, clr_ms, latch, action, text) FAULT_##id,
  BMS_FAULT_TABLE(X)
#undef X
  FAULT_COUNT,
  FAULT_NONE = 0xFF
} fault_id_t;

_Static_assert(FAULT_COUNT <= 32, "Mascara de falhas e de 32 bits (CAN 0x603)");

/** Tamanho do texto com a lista de falhas ativas (bms.fault.active_list). */
#define BMS_FAULT_LIST_LEN  160u

/* ==========================================================================
 * Parametros: struct gerada da tabela de cfg_params.h
 * ========================================================================== */
typedef struct
{
#define X(id, name, type, def, min, max) type name;
  BMS_PARAM_TABLE(X)
#undef X
} bms_params_t;

/* ==========================================================================
 * Assuntos
 * ========================================================================== */

typedef struct
{
  uint32_t now_ms;
  uint8_t  mode;               /**< BMS_MODE                                    */
  uint8_t  ready;              /**< 1 apos o primeiro ciclo completo e valido   */
  uint32_t cycle_count;
  uint32_t cycle_us;           /**< duracao do ultimo ciclo                     */
  uint32_t cycle_us_max;
  uint32_t reset_flags;        /**< RCC_CSR do boot                             */
  uint8_t  params_from_flash;  /**< 0 = defaults                                */
} bms_sys_state_t;

/** Limiares em uso agora: parametros, ou o que a injecao de falha moveu. */
typedef struct
{
  uint16_t ov_mv;
  uint16_t uv_mv;
  uint16_t hyst_mv;
  uint16_t ol_min_mv;
  uint16_t ol_max_mv;
  int16_t  cell_ot_dc;
  int16_t  cell_ot_clear_dc;
  uint8_t  cell_ut_enable;
  int16_t  cell_ut_dc;
  int16_t  cell_ut_clear_dc;
  int16_t  hw_ot_dc;           /**< limiar do CI, em graus do sensor de referencia */
  uint16_t link_pct;           /**< fusible link: relacao grupo / media, em %    */
  uint16_t hw_ot_result;       /**< o mesmo, em codigo RESULT (EXT_OT_THR)     */
} bms_thresholds_t;

typedef struct
{
  uint8_t  ready;              /**< cadeia enderecada, configurada e respondendo */
  uint8_t  config_ok;          /**< releitura da configuracao conferiu          */
  uint32_t init_attempts;
  uint32_t init_ok;
  uint8_t  init_fail_step;     /**< em que passo a ultima subida parou          */
  uint8_t  init_fail_node;
  uint8_t  init_fail_status;   /**< tle9012_status_t                            */
  uint8_t  node_ok[CFG_CHAIN_NODES];      /**< ultima transacao com o no deu certo */
  uint8_t  consec_fail[CFG_CHAIN_NODES];
  uint32_t fail_count[CFG_CHAIN_NODES];
  bms_thresholds_t thr;
} bms_chain_state_t;

typedef struct
{
  uint16_t mv[CFG_CHAIN_NODES][CFG_CELLS_PER_NODE_MAX];  /**< [no][celula], celula 0 = canal mais baixo da mascara */
  uint8_t  node_valid[CFG_CHAIN_NODES];
  uint32_t node_ms[CFG_CHAIN_NODES];      /**< instante da ultima medicao boa   */
  uint8_t  valid;              /**< todos os nos com medicao recente e plausivel */
  uint32_t age_ms;             /**< idade da medicao mais velha                 */
  uint16_t min_mv;
  uint16_t max_mv;
  uint16_t delta_mv;
  uint16_t min_idx;            /**< indice global da celula: no x celulas + celula */
  uint16_t max_idx;
  uint32_t pack_mv;
  uint32_t count;
  uint32_t fail_count;
  int32_t  sync_ma;            /**< corrente lida junto com a conversao das tensoes */
  uint8_t  sync_valid;
} bms_meas_state_t;

typedef struct
{
  int16_t  dc[CFG_CHAIN_NODES][TLE9012_TEMP_CHANNELS];      /**< decimos de grau      */
  uint32_t ohm[CFG_CHAIN_NODES][TLE9012_TEMP_CHANNELS];     /**< NTC isolado          */
  uint16_t result[CFG_CHAIN_NODES][TLE9012_TEMP_CHANNELS];  /**< RESULT bruto         */
  uint8_t  intc[CFG_CHAIN_NODES][TLE9012_TEMP_CHANNELS];
  uint32_t ms[CFG_CHAIN_NODES][TLE9012_TEMP_CHANNELS];      /**< ultima leitura valida */
  uint8_t  valid[CFG_CHAIN_NODES];        /**< bit z = canal z valido e recente  */
  int16_t  cell_max_dc;
  int16_t  cell_min_dc;
  int16_t  board_max_dc;
  uint16_t cell_max_idx;       /**< no x 5 + canal                              */
  uint8_t  cell_valid_count;
  uint32_t count;
  uint32_t fail_count;
} bms_temp_state_t;

typedef struct
{
  uint8_t  cond[FAULT_COUNT];     /**< condicao agora (antes do debounce)         */
  uint8_t  active[FAULT_COUNT];   /**< falha confirmada                           */
  uint8_t  latched[FAULT_COUNT];  /**< travada: so sai com reset                  */
  uint8_t  node[FAULT_COUNT];     /**< contexto da primeira ocorrencia            */
  uint8_t  index[FAULT_COUNT];    /**< celula ou canal                            */
  uint32_t count[FAULT_COUNT];    /**< quantas vezes confirmou desde o boot       */
  uint32_t cond_ms[FAULT_COUNT];  /**< desde quando a condicao esta no estado atual */
  uint32_t active_mask;
  uint32_t latched_mask;
  uint8_t  n_active;
  uint8_t  top;                   /**< fault_id_t da falha principal (prioridade) */
  const char *top_name;           /**< nome da falha principal, ex.: "CELL_OV"     */
  const char *top_text;           /**< descricao, ex.: "Sobretensao de celula"     */
  char     active_list[BMS_FAULT_LIST_LEN]; /**< todas as ativas, ex.: "CELL_OV, CELL_DELTA" */
  uint8_t  top_node;
  uint8_t  top_index;
  uint8_t  trip;                  /**< alguma FA_TRIP ativa                       */
  uint8_t  bal_inhibit;           /**< alguma FA_TRIP ou FA_BAL_OFF ativa         */

  /* Brutos do CI, por no */
  uint16_t gen_diag[CFG_CHAIN_NODES];
  uint16_t ext_diag[CFG_CHAIN_NODES];
  uint16_t uv_mask[CFG_CHAIN_NODES];      /**< por canal, com histerese           */
  uint16_t ov_mask[CFG_CHAIN_NODES];
  uint8_t  ot_mask[CFG_CHAIN_NODES];      /**< por canal de NTC, firmware         */
  uint8_t  ut_mask[CFG_CHAIN_NODES];
  uint8_t  hw_ot_mask[CFG_CHAIN_NODES];   /**< OT do CI, com histerese            */
  uint8_t  diag_status;                   /**< tle9012_status_t da ultima leitura */

  volatile uint8_t reset_request;         /**< CMD: 1 = reset de falhas e da saida */
  uint8_t  reset_applied;                 /**< o reset foi processado neste ciclo  */
} bms_fault_state_t;

typedef struct
{
  int32_t  ma;                 /**< corrente filtrada, mA (+ = descarga)         */
  int32_t  ma_inst;            /**< ultima leitura, sem filtro                   */
  uint16_t adc_mv;             /**< tensao no pino do ADC                        */
  uint16_t sensor_mv;          /**< tensao na saida do sensor (antes do divisor) */
  uint16_t vdda_mv;            /**< VDDA medido pelo VREFINT                     */
  int32_t  zero_uv;            /**< zero em uso, na saida do sensor              */
  uint8_t  valid;              /**< leitura dentro da faixa do sensor            */
  uint8_t  zeroed;             /**< 1 = zero medido; 0 = zero nominal (2,5 V)    */
  int32_t  charge_mah;         /**< carga acumulada desde o boot (+ = descarga). So contagem bruta, nao e SOC */
  uint32_t samples;
  volatile uint8_t zero_request; /**< CMD: mede o zero agora (so com corrente zero!) */
} bms_current_state_t;

/** SOC em decimos de % (0 a 1000); resistencia em micro-ohm, do grupo em paralelo. */
typedef struct
{
  uint8_t  valid;
  uint16_t min_pm;             /**< SOC da menor celula: o que vale para o carro */
  uint16_t mean_pm;
  uint16_t max_pm;
  uint16_t sigma_pm;           /**< duvida do SOC medio (1 desvio padrao)        */
  uint16_t min_idx;            /**< indice global da celula                      */
  uint16_t max_idx;
  int16_t  innov_mv;           /**< tensao medida - prevista: longe de 0 = modelo ruim */
  uint16_t cell_pm[CFG_CHAIN_NODES][CFG_CELLS_PER_NODE_MAX];
  uint16_t r_uohm[CFG_CHAIN_NODES][CFG_CELLS_PER_NODE_MAX];  /**< inclui solda e barramento */
  uint16_t r_mean_uohm;
  uint16_t r_max_uohm;
  uint16_t r_max_idx;
  uint32_t r_steps;            /**< degraus usados; 0 = ainda e o valor de partida */
  uint16_t link_max_pct;       /**< maior relacao grupo / media, ja confirmada (%) */
  uint16_t link_idx;           /**< indice global desse grupo                   */
  volatile uint8_t restart;    /**< CMD: 1 = recomeca pela tensao (pack em repouso!) */
} bms_soc_state_t;

typedef struct
{
  volatile uint8_t enable;     /**< CMD: liga/desliga em tempo de execucao       */
  uint8_t  allowed;            /**< todas as condicoes atendidas                 */
  uint8_t  block;              /**< motivo de bloqueio (BAL_BLOCK_*)             */
  uint8_t  sdc_closed;
  uint16_t target_mv;
  uint16_t mask[CFG_CHAIN_NODES];        /**< por canal                          */
  uint8_t  pwm_steps[CFG_CHAIN_NODES];   /**< 0..8 (x 12,5 %)                    */
  uint8_t  thermal_steps[CFG_CHAIN_NODES];
  uint8_t  board_cut[CFG_CHAIN_NODES];   /**< 1 = cortado pela temp. da placa    */
  uint8_t  groups_on;
  uint32_t power_mw;           /**< estimativa da potencia dissipada agora       */
} bms_bal_state_t;

typedef struct
{
  uint8_t  line_fault;         /**< 1 = linha de falha em alto                   */
  uint8_t  latched;            /**< trava da saida (D17)                         */
  uint8_t  cause;              /**< fault_id_t que travou a saida                */
  const char *cause_name;      /**< nome da falha que travou a saida             */
  const char *cause_text;      /**< descricao da falha que travou a saida        */
  uint32_t trip_count;
  uint32_t reset_count;
  uint32_t reset_refused;      /**< resets ignorados por falha ativa (R-74)      */
} bms_out_state_t;

typedef struct
{
  volatile uint8_t inject_req;     /**< CMD: test_inject_t a injetar             */
  volatile uint8_t inject_node;    /**< CMD: no alvo (comunicacao e simulacao)   */
  uint8_t  inject_active;
  const char *inject_name;         /**< injecao ativa em texto, ex.: "CELL_OV" */
  uint8_t  inject_status;          /**< 0 ok, 1 nao suportado, 2 sem dado, 3 erro de comunicacao */
  volatile uint8_t force_out;      /**< CMD: 0 auto, 1 forca falha, 2 forca OK   */
  volatile uint8_t force_bal_node; /**< CMD: no para balancear a mao (0xFF = auto) */
  volatile uint16_t force_bal_mask;/**< CMD: canais ligados a mao                */
  volatile uint8_t force_csc_led;  /**< CMD: 1 = acende todos os LEDs de CSC     */
} bms_test_state_t;

typedef struct
{
  uint32_t tx_ok;
  uint32_t tx_fail;
  uint32_t rx_count;
  uint8_t  bus_off;
  uint8_t  last_cmd;
  uint8_t  last_result;
} bms_can_state_t;

typedef struct
{
  bms_sys_state_t   sys;
  bms_params_t      params;
  bms_chain_state_t chain;
  bms_meas_state_t  meas;
  bms_temp_state_t  temp;
  bms_current_state_t cur;
  bms_soc_state_t   soc;
  bms_fault_state_t fault;
  bms_bal_state_t   bal;
  bms_out_state_t   out;
  bms_test_state_t  test;
  bms_can_state_t   can;
} bms_state_t;

extern bms_state_t bms;

/* --- Utilitarios comuns -------------------------------------------------- */

/** Canal do TLE9012 da k-esima celula do no (k-esimo bit da mascara). */
uint8_t bms_cell_channel(uint8_t cell);

/** Numero de bits em 1. */
uint8_t bms_popcount16(uint16_t v);

/** Indice do bit menos significativo em 1, ou 0xFF. */
uint8_t bms_first_bit(uint32_t v);

#endif /* BMS_STATE_H */
