/**
 * @file    tle9012.h
 * @brief   Driver do TLE9012DQU sobre iso UART. Sem HAL e sem configuracao do BMS:
 *          so o protocolo, os registradores e as conversoes do CI.
 *
 * Toda a dependencia de hardware entra pela struct tle9012_transport_t, o que
 * mantem o driver portavel entre STM32, AURIX e o modelo de simulacao (D6, R-99).
 * Reaproveitavel em outro projeto copiando tle9012.*, tle9012_regs.h e crc_j1850.*.
 */

#ifndef TLE9012_H
#define TLE9012_H

#include <stdint.h>
#include <stdbool.h>

#define TLE9012_CHANNELS          12u
#define TLE9012_TEMP_CHANNELS     5u
#define TLE9012_BROADCAST_ID      0x3Fu
#define TLE9012_UNASSIGNED_ID     0x00u

typedef enum
{
  TLE9012_OK = 0,
  TLE9012_ERR_TIMEOUT,    /**< nao chegou o numero esperado de bytes          */
  TLE9012_ERR_CRC,        /**< CRC8 (leitura) ou CRC3 (escrita) nao fechou    */
  TLE9012_ERR_TRANSPORT,  /**< falha ao transmitir                            */
  TLE9012_ERR_PARAM       /**< argumento invalido                             */
} tle9012_status_t;

/**
 * @brief Interface de transporte injetada pela camada de porte.
 * @note  recv() devolve exatamente @p len bytes ou falha por timeout. flush()
 *        descarta o pendente antes de cada transacao (a linha e compartilhada e
 *        devolve o eco do TX). drain() e opcional: guarda o parcial no timeout.
 */
typedef struct
{
  bool     (*send)(const uint8_t *buf, uint16_t len);
  bool     (*recv)(uint8_t *buf, uint16_t len, uint32_t timeout_ms);
  void     (*flush)(void);
  void     (*delay_us)(uint32_t us);
  uint16_t (*drain)(uint8_t *buf, uint16_t max_len);
  uint32_t timeout_ms;
} tle9012_transport_t;

/** Ultima transacao, para o depurador (o que saiu e o que voltou no fio). */
typedef struct
{
  uint8_t  tx[6];
  uint8_t  rx[9];
  uint16_t rx_len;
  uint8_t  status;
  uint32_t ok_count;
  uint32_t err_count;
} tle9012_debug_t;

extern volatile tle9012_debug_t tle9012_dbg;

/** Associa o driver a um transporte. Chamar antes de tudo. */
void tle9012_bind(const tle9012_transport_t *transport);

/* --- Acesso de baixo nivel ------------------------------------------------ */
tle9012_status_t tle9012_write_reg(uint8_t node_id, uint8_t addr, uint16_t data);
tle9012_status_t tle9012_read_reg (uint8_t node_id, uint8_t addr, uint16_t *out);

/* --- Cadeia ------------------------------------------------------------- */

/** Acorda o TLE9015 (padrao alternado de ~500 kHz) e a cadeia (um comando de
 *  leitura, UM 3.6.2). O resultado da leitura e descartado de proposito. */
void tle9012_wakeup(void);

/** Reseta os registradores de todos os CIs (SLEEP_REG_RESET por broadcast) e os
 *  acorda de novo: todos voltam com NODE_ID = 0, prontos para enderecar.
 *  Resolve o CI que guardou o NODE_ID de uma sessao anterior (UM 3.6.2). */
void tle9012_reset_chain(void);

/** Atribui NODE_ID ao proximo CI ainda nao enderecado. @p final_node marca o
 *  ultimo (sem isso o broadcast nunca responde). */
tle9012_status_t tle9012_assign_node_id(uint8_t new_id, bool final_node);

/** Manda o no dormir (perde o NODE_ID). Usado na injecao de falha de comunicacao. */
tle9012_status_t tle9012_sleep(uint8_t node_id);

/** Recarrega o watchdog (WD_CNT). Sem isso o CI dorme e perde o NODE_ID. */
tle9012_status_t tle9012_kick_watchdog(uint8_t node_id);

/* --- Configuracao ------------------------------------------------------- */

/** Canais de celula ativos (PART_CONFIG). Bit i = canal i. */
tle9012_status_t tle9012_set_channel_mask(uint8_t node_id, uint16_t mask);

/** Limiares de UV/OV e de fio aberto. Escritos juntos porque dividem registrador.
 *  UV arredonda para cima e OV para baixo: o erro de quantizacao sempre faz
 *  disparar mais cedo. ol_min = ol_max = 0 desliga o diagnostico de fio aberto. */
tle9012_status_t tle9012_set_thresholds(uint8_t node_id, uint16_t uv_mv, uint16_t ov_mv,
                                        uint16_t ol_min_mv, uint16_t ol_max_mv);

/** NTCs: quantos canais (1..5), fonte de corrente da comparacao (0..3) e o limiar
 *  de sobretemperatura do CI em codigo RESULT (0 desliga). OT dispara com RESULT
 *  ABAIXO do limiar: a resistencia do NTC cai quando esquenta. */
tle9012_status_t tle9012_config_temp(uint8_t node_id, uint8_t n_sensors,
                                     uint8_t i_ntc, uint16_t ot_threshold);

/** Amarra o round robin ao kick do watchdog (RR_SYNC): o kick passa a agendar
 *  a medicao de temperatura (UM 3.2.4). */
tle9012_status_t tle9012_sync_round_robin(uint8_t node_id);

/** Mascara do EMM/ERR (FAULT_MASK). */
tle9012_status_t tle9012_set_fault_mask(uint8_t node_id, uint16_t mask);

/** Configura o multiread para trazer as 12 celulas. Por broadcast (UM 4.37). */
tle9012_status_t tle9012_multiread_configure(void);

/* --- Medicao ------------------------------------------------------------- */

/** Dispara a medicao primaria em 16 bits com PBOFF = 1 (balanceamento pausado
 *  durante a conversao, DS12 sec. 13). Aceita TLE9012_BROADCAST_ID. */
tle9012_status_t tle9012_start_measurement(uint8_t node_id);

/** Espera o CI limpar PCVM_START (fim da conversao) em vez de um tempo fixo. */
tle9012_status_t tle9012_wait_measurement(uint8_t node_id, uint16_t max_polls);

/** Le as 12 celulas por multiread. raw[i] = canal i (resultado bruto de 16 bits).
 *  Formato levantado em bancada: 4 bytes de eco + 12 quadros de 5 bytes, da celula
 *  11 para a 0 (UM, MULTI_READ_CFG). */
tle9012_status_t tle9012_multiread_cells_raw(uint8_t node_id, uint16_t raw[TLE9012_CHANNELS]);

/** Le so os canais da mascara, uma leitura por canal. raw[i] = canal i. */
tle9012_status_t tle9012_read_cells_raw(uint8_t node_id, uint16_t mask,
                                        uint16_t raw[TLE9012_CHANNELS]);

/** Bruto de PCVM para milivolts: V = 5 V x RAW / 2^16 (UM 3.4.1). */
uint16_t tle9012_raw_to_mv(uint16_t raw);

/* --- Temperatura --------------------------------------------------------- */

typedef struct
{
  uint16_t reg;      /**< EXT_TEMP_z inteiro                                 */
  uint16_t result;   /**< RESULT, bits 9:0                                   */
  uint8_t  intc;     /**< INTC, bits 11:10: fonte de corrente usada          */
  bool     valid;    /**< VALID, bit 13: resultado novo desde a ultima leitura */
  bool     pd_err;   /**< PD_ERR, bit 14                                     */
} tle9012_temp_raw_t;

tle9012_status_t tle9012_read_temp_raw(uint8_t node_id, tle9012_temp_raw_t *out, uint8_t n);

/** RESULT para ohms, so com inteiros (UM 3.4.2):
 *  R = RESULT x 2 V x 4^INTC / (2^10 x 320 uA) - R_serie = RESULT x 4^INTC x 25000/4096 - R_serie */
uint32_t tle9012_temp_raw_to_ohms(uint16_t result, uint8_t intc, uint16_t r_series_ohm);

/** Inverso: ohms do NTC para o codigo RESULT, na fonte de corrente @p intc.
 *  Usado para converter um limiar em graus para o EXT_OT_THR. */
uint16_t tle9012_ohms_to_temp_result(uint32_t ntc_ohm, uint8_t intc, uint16_t r_series_ohm);

/** Remove uma resistencia em paralelo com o NTC. 0 desliga. Devolve 0 se a conta
 *  for impossivel (medido >= paralelo). */
uint32_t tle9012_compensate_parallel(uint32_t r_measured, uint32_t r_parallel);

/** Aplica o paralelo (inverso da compensacao): o que o ADC veria. */
uint32_t tle9012_apply_parallel(uint32_t r_ntc, uint32_t r_parallel);

/* --- Diagnostico ---------------------------------------------------------- */

typedef struct
{
  uint16_t gen_diag;     /**< GEN_DIAG: bits 0-4 status, 5-15 erro          */
  uint16_t cell_uv;      /**< bit i = subtensao no canal i                  */
  uint16_t cell_ov;      /**< bit i = sobretensao no canal i                */
  uint16_t ext_temp_diag;/**< aberto / curto / OT por canal de NTC          */
  uint16_t bal_oc;       /**< sobrecorrente de balanceamento por canal      */
  uint16_t bal_uc;       /**< subcorrente de balanceamento por canal        */
} tle9012_diag_t;

/** Le GEN_DIAG, CELL_UV, CELL_OV, EXT_TEMP_DIAG e, se houver erro de balanceamento
 *  no GEN_DIAG, tambem BAL_DIAG_OC/UC. Nao limpa nada. */
tle9012_status_t tle9012_read_diag(uint8_t node_id, tle9012_diag_t *out);

/** Limpa tudo o que esta travado (GEN_DIAG = 0 limpa tambem os detalhados). */
tle9012_status_t tle9012_clear_all_faults(uint8_t node_id);

/** Limpa bits especificos de um registrador do tipo rocw/rocwl: escreve 0 nas
 *  posicoes de @p clear_mask e 1 no resto (que preserva). */
tle9012_status_t tle9012_clear_bits(uint8_t node_id, uint8_t addr, uint16_t clear_mask);

/* --- Balanceamento e GPIO ------------------------------------------------- */

/** Liga as chaves de balanceamento da mascara (BAL_SETTINGS). 0 desliga tudo. */
tle9012_status_t tle9012_set_balancing(uint8_t node_id, uint16_t mask);

/** PWM do balanceamento em passos de 12,5 %: steps de 1 (12,5 %) a 8 (100 %).
 *  Um so por CI (BAL_PWM, UM 4.51). */
tle9012_status_t tle9012_set_bal_pwm(uint8_t node_id, uint8_t steps);

/** Pino PWM0 como saida digital (LED de comunicacao). */
tle9012_status_t tle9012_set_pwm0_output(uint8_t node_id, bool high);

#endif /* TLE9012_H */
