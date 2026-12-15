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
 *  copias de versao diferente sao ignoradas e o firmware volta aos defaults. */
#define CFG_PARAMS_MAGIC            0x424D5350u  /* "BMSP" */
#define CFG_PARAMS_VERSION          3u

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
  X(0x42u, link_pct,              uint16_t, CFG_SOC_LINK_PCT,           110,    200)

#endif /* CFG_PARAMS_H */
