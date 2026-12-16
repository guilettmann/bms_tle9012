/**
 * @file    cfg_params.h
 * @brief   Onde e como a tabela de parametros fica na flash (R-100).
 *
 * Duas copias (A e B), cada uma com contador de gravacao e CRC32. No boot vale a
 * copia valida de contador maior; a gravacao sempre vai para a OUTRA copia, entao
 * um corte de energia no meio deixa a anterior intacta. Mapa da flash
 * (relatorio, plano das fases 3 e 4):
 *
 *   0x0800 0000  APP (o bootloader, na fase 4, assume os primeiros 16 KB)
 *   0x0807 C000  PARAMS A   8 KB
 *   0x0807 E000  PARAMS B   8 KB
 *
 * O linker script (STM32G491RETX_FLASH.ld) foi encurtado para 496 KB para o
 * codigo nunca chegar aqui.
 */

#ifndef CFG_PARAMS_H
#define CFG_PARAMS_H

#define CFG_PARAMS_ENABLE           1u

#define CFG_PARAMS_ADDR_A           0x0807C000u
#define CFG_PARAMS_ADDR_B           0x0807E000u
#define CFG_PARAMS_REGION_SIZE      0x2000u      /* 8 KB por copia              */

/** Marca e versao do formato. Mudou a struct bms_params_t? Incrementar a versao:
 *  copias de versao diferente sao ignoradas e o firmware volta aos defaults.
 *  O mesmo vale para copias gravadas em outro BMS_MODE: os limites da bancada
 *  (subtensao de 0,5 V, por exemplo) nunca valem no carro. */
#define CFG_PARAMS_MAGIC            0x424D5350u  /* "BMSP" */
#define CFG_PARAMS_VERSION          5u

/* ==========================================================================
 * Tabela de parametros alteraveis sem recompilar
 * ==========================================================================
 * Cada linha vira um campo de bms_params_t, com o default de cfg_*.h e a faixa
 * aceita pela CAN (BMS_CAN_CMD_PARAM_SET). O ID e o que vai no quadro CAN:
 * NUNCA reaproveitar um ID para outro significado.
 *
 * Para incluir um parametro: uma linha aqui (e incrementar CFG_PARAMS_VERSION).
 *
 *   X(ID,   campo,                tipo,     default,                    min,    max)
 */
#define BMS_PARAM_TABLE(X) \
  X(0x01u, cell_ov_mv,            uint16_t, CFG_CELL_OV_MV,             1000,   4500) \
  X(0x02u, cell_uv_mv,            uint16_t, CFG_CELL_UV_MV,                0,   4000) \
  X(0x03u, cell_hyst_mv,          uint16_t, CFG_CELL_HYST_MV,             10,    500) \
  X(0x04u, ol_min_mv,             uint16_t, CFG_OL_MIN_MV,                 0,   1260) \
  X(0x05u, ol_max_mv,             uint16_t, CFG_OL_MAX_MV,                 0,   1260) \
  X(0x06u, delta_warn_mv,         uint16_t, CFG_CELL_DELTA_WARN_MV,       10,   2000) \
  X(0x10u, cell_ot_dc,            int16_t,  CFG_CELL_OT_DC,              200,    800) \
  X(0x11u, cell_ot_clear_dc,      int16_t,  CFG_CELL_OT_CLEAR_DC,        150,    790) \
  X(0x12u, cell_ut_enable,        uint8_t,  CFG_CELL_UT_ENABLE,            0,      1) \
  X(0x13u, cell_ut_dc,            int16_t,  CFG_CELL_UT_DC,             -400,    200) \
  X(0x14u, cell_ut_clear_dc,      int16_t,  CFG_CELL_UT_CLEAR_DC,       -390,    250) \
  X(0x18u, board_derate_start_dc, int16_t,  CFG_BOARD_DERATE_START_DC,   300,   1200) \
  X(0x19u, board_derate_stop_dc,  int16_t,  CFG_BOARD_DERATE_STOP_DC,    300,   1200) \
  X(0x1Au, board_cut_dc,          int16_t,  CFG_BOARD_CUT_DC,            300,   1250) \
  X(0x1Bu, board_resume_dc,       int16_t,  CFG_BOARD_RESUME_DC,         300,   1200) \
  X(0x20u, bal_enable,            uint8_t,  CFG_BAL_ENABLE_DEFAULT,        0,      1) \
  X(0x21u, bal_start_mv,          uint16_t, CFG_BAL_START_MV,              2,    500) \
  X(0x22u, bal_stop_mv,           uint16_t, CFG_BAL_STOP_MV,               1,    400) \
  X(0x23u, bal_min_cell_mv,       uint16_t, CFG_BAL_MIN_CELL_MV,           0,   4200) \
  X(0x24u, bal_budget_mw,         uint16_t, CFG_BAL_BUDGET_MW_PER_CSC,     0,  15000) \
  X(0x25u, bal_max_groups,        uint8_t,  CFG_BAL_MAX_GROUPS_PER_CSC,    0,     12) \
  X(0x30u, cur_dis_max_a,         uint16_t, CFG_CURRENT_DIS_MAX_A,         1,    375) \
  X(0x31u, cur_chg_max_a,         uint16_t, CFG_CURRENT_CHG_MAX_A,         1,    375) \
  X(0x40u, soc_cap_mah,           uint16_t, CFG_SOC_CAP_MAH,            1000,  20000) \
  X(0x41u, soc_r0_uohm,           uint16_t, CFG_SOC_R0_UOHM,             500,  50000) \
  X(0x42u, link_pct,              uint16_t, CFG_SOC_LINK_PCT,           110,    200) \
  X(0x43u, soc_r1_uohm,          uint16_t, CFG_SOC_R1_UOHM,               0,  50000) \
  X(0x44u, soc_tau1_ds,          uint16_t, CFG_SOC_TAU1_DS,               1,   6000) \
  X(0x45u, soc_r2_uohm,          uint16_t, CFG_SOC_R2_UOHM,               0,  50000) \
  X(0x46u, soc_tau2_ds,          uint16_t, CFG_SOC_TAU2_DS,               1,  60000) \
  X(0x50u, ocv_000_mv,           uint16_t, CFG_SOC_OCV_000,            2000,   4500) \
  X(0x51u, ocv_005_mv,           uint16_t, CFG_SOC_OCV_005,            2000,   4500) \
  X(0x52u, ocv_010_mv,           uint16_t, CFG_SOC_OCV_010,            2000,   4500) \
  X(0x53u, ocv_015_mv,           uint16_t, CFG_SOC_OCV_015,            2000,   4500) \
  X(0x54u, ocv_020_mv,           uint16_t, CFG_SOC_OCV_020,            2000,   4500) \
  X(0x55u, ocv_025_mv,           uint16_t, CFG_SOC_OCV_025,            2000,   4500) \
  X(0x56u, ocv_030_mv,           uint16_t, CFG_SOC_OCV_030,            2000,   4500) \
  X(0x57u, ocv_035_mv,           uint16_t, CFG_SOC_OCV_035,            2000,   4500) \
  X(0x58u, ocv_040_mv,           uint16_t, CFG_SOC_OCV_040,            2000,   4500) \
  X(0x59u, ocv_045_mv,           uint16_t, CFG_SOC_OCV_045,            2000,   4500) \
  X(0x5Au, ocv_050_mv,           uint16_t, CFG_SOC_OCV_050,            2000,   4500) \
  X(0x5Bu, ocv_055_mv,           uint16_t, CFG_SOC_OCV_055,            2000,   4500) \
  X(0x5Cu, ocv_060_mv,           uint16_t, CFG_SOC_OCV_060,            2000,   4500) \
  X(0x5Du, ocv_065_mv,           uint16_t, CFG_SOC_OCV_065,            2000,   4500) \
  X(0x5Eu, ocv_070_mv,           uint16_t, CFG_SOC_OCV_070,            2000,   4500) \
  X(0x5Fu, ocv_075_mv,           uint16_t, CFG_SOC_OCV_075,            2000,   4500) \
  X(0x60u, ocv_080_mv,           uint16_t, CFG_SOC_OCV_080,            2000,   4500) \
  X(0x61u, ocv_085_mv,           uint16_t, CFG_SOC_OCV_085,            2000,   4500) \
  X(0x62u, ocv_090_mv,           uint16_t, CFG_SOC_OCV_090,            2000,   4500) \
  X(0x63u, ocv_095_mv,           uint16_t, CFG_SOC_OCV_095,            2000,   4500) \
  X(0x64u, ocv_100_mv,           uint16_t, CFG_SOC_OCV_100,            2000,   4500)

/**
 * Faixa estendida, so com confirmacao (BMS_CAN_CMD_PARAM_FORCE): serve para
 * provocar uma protecao de proposito, como na inspecao. Ela so se abre para o
 * lado que faz desarmar ANTES (OV e OT mais baixos, UV e UT mais altos, corrente
 * menor); o outro lado continua na faixa normal, entao nao da para usar isto
 * para enfraquecer uma protecao. Valor fora da faixa normal nao vai para a flash:
 * vale ate desligar.
 *
 *   X(ID,   campo,              min,    max)
 */
#define BMS_PARAM_FORCE_TABLE(X) \
  X(0x01u, cell_ov_mv,            0,   4500) \
  X(0x02u, cell_uv_mv,            0,   4500) \
  X(0x10u, cell_ot_dc,         -400,    800) \
  X(0x11u, cell_ot_clear_dc,   -450,    790) \
  X(0x13u, cell_ut_dc,         -400,    800) \
  X(0x14u, cell_ut_clear_dc,   -390,    850) \
  X(0x30u, cur_dis_max_a,         0,    375) \
  X(0x31u, cur_chg_max_a,         0,    375)

#endif /* CFG_PARAMS_H */
