/**
 * @file    tle9012_regs.h
 * @brief   Registradores e campos do TLE9012DQU.
 *
 * Enderecos: Tabela 27 "Registers overview" do user manual da Infineon
 * (Z8F80064984 Rev. 1.0, 2022-01-24), p. 61-63. Campos: capitulo 4 do mesmo
 * manual, com a pagina ao lado de cada um.
 */

#ifndef TLE9012_REGS_H
#define TLE9012_REGS_H

/* ==========================================================================
 * Enderecos
 * ========================================================================== */

/* --- Configuracao --- */
#define TLE9012_REG_PART_CONFIG     0x01u  /* canais de celula ativos                */
#define TLE9012_REG_OL_OV_THR       0x02u  /* OV + open load max     Tab. 13-16      */
#define TLE9012_REG_OL_UV_THR       0x03u  /* UV + open load min     Tab. 13-16      */
#define TLE9012_REG_TEMP_CONF       0x04u  /* NTCs externos                     p.67 */
#define TLE9012_REG_INT_OT_CONF     0x05u  /* temperatura interna               p.68 */
#define TLE9012_REG_RR_ERR_CNT      0x08u  /* contadores do round robin              */
#define TLE9012_REG_RR_CONFIG       0x09u  /* round robin                       p.70 */
#define TLE9012_REG_FAULT_MASK      0x0Au  /* mascara ERR / EMM                 p.72 */
#define TLE9012_REG_OP_MODE         0x14u  /* sleep / reset de registradores    p.85 */
#define TLE9012_REG_BAL_CURR_THR    0x15u  /* limiares do diag. de balanceam.   p.86 */
#define TLE9012_REG_BAL_SETTINGS    0x16u  /* chaves de balanceamento           p.87 */
#define TLE9012_REG_AVM_CONFIG      0x17u  /* medicao auxiliar                       */
#define TLE9012_REG_MEAS_CTRL       0x18u  /* controle de medicao               p.90 */
#define TLE9012_REG_MULTI_READ      0x31u  /* comando multiread                p.104 */
#define TLE9012_REG_MULTI_READ_CFG  0x32u  /* configuracao do multiread        p.105 */
#define TLE9012_REG_CONFIG          0x36u  /* NODE_ID e final node             p.109 */
#define TLE9012_REG_GPIO            0x37u  /* GPIO / PWM0 / PWM1               p.110 */
#define TLE9012_REG_GPIO_PWM        0x38u  /* PWM dos pinos GPIO               p.112 */
#define TLE9012_REG_WDOG_CNT        0x3Du  /* watchdog                         p.117 */
#define TLE9012_REG_BAL_PWM         0x5Bu  /* PWM do balanceamento             p.120 */

/* --- Diagnostico --- */
#define TLE9012_REG_GEN_DIAG        0x0Bu  /* diagnostico geral                 p.75 */
#define TLE9012_REG_CELL_UV         0x0Cu  /* flags de subtensao                p.77 */
#define TLE9012_REG_CELL_OV         0x0Du  /* flags de sobretensao              p.78 */
#define TLE9012_REG_EXT_TEMP_DIAG   0x0Eu  /* NTC aberto / curto / OT           p.79 */
#define TLE9012_REG_DIAG_OL         0x10u  /* fio aberto por canal              p.81 */
#define TLE9012_REG_REG_CRC_ERR     0x11u  /* CRC de registrador                     */
#define TLE9012_REG_BAL_DIAG_OC     0x33u  /* sobrecorrente de balanceamento   p.106 */
#define TLE9012_REG_BAL_DIAG_UC     0x34u  /* subcorrente de balanceamento     p.107 */
#define TLE9012_REG_ICVID           0x39u  /* versao do CI                     p.113 */

/* --- Resultados --- */
#define TLE9012_REG_PCVM_0          0x19u  /* PCVM_i = 0x19 + i, i de 0 a 11        */
#define TLE9012_REG_SCVM_HIGH       0x25u
#define TLE9012_REG_SCVM_LOW        0x26u
#define TLE9012_REG_BVM             0x28u  /* tensao do bloco                       */
#define TLE9012_REG_EXT_TEMP_0      0x29u  /* EXT_TEMP_z = 0x29 + z, z de 0 a 4     */
#define TLE9012_REG_INT_TEMP        0x30u  /* temperatura do chip                   */

/* ==========================================================================
 * Campos
 * ========================================================================== */

/* --- CONFIG (0x36) --- */
#define TLE9012_CONFIG_NODE_ID_MASK   0x003Fu
#define TLE9012_CONFIG_FINAL_NODE     0x0800u  /* FN: ultimo no da cadeia (Tab. 10) */

/* --- MEAS_CTRL (0x18), p.90-91 ---
 *   bit 15     PCVM_START (rwh: o CI limpa ao terminar)
 *   bits 14:12 CVM_MODE   (110b = 16 bits)
 *   bit 5      PBOFF      (1 = pausa o balanceamento durante a medicao)
 *   bits 4:0   CVM_DEL    (espera antes de converter, com PBOFF = 1)
 * 0xE021 = PCVM_START | 16 bits | PBOFF | CVM_DEL = 1 (UM 3.3.1, p. 55). */
#define TLE9012_MEAS_CTRL_PCVM_START  0x8000u
#define TLE9012_MEAS_CTRL_PBOFF       0x0020u
#define TLE9012_MEAS_CTRL_PCVM_16BIT  0xE021u

/* --- MULTI_READ_CFG (0x32): PCVM_SEL = 0xC = resultados das celulas 11..0. */
#define TLE9012_MULTIREAD_CFG_ALL_CELLS  0x000Cu
#define TLE9012_MULTIREAD_CELL_FRAMES    12u

/* --- TEMP_CONF (0x04), p.67 --- */
#define TLE9012_TEMP_CONF_NR_SHIFT    12u      /* NR_TEMP_SENSE, bits 14:12        */
#define TLE9012_TEMP_CONF_INTC_SHIFT  10u      /* I_NTC, bits 11:10                */
#define TLE9012_TEMP_CONF_OT_MASK     0x03FFu  /* EXT_OT_THR, bits 9:0             */

/* --- EXT_TEMP_z (0x29..0x2D), p.97 --- */
#define TLE9012_TEMP_RESULT_MASK      0x03FFu  /* bits 9:0                         */
#define TLE9012_TEMP_INTC_SHIFT       10u      /* bits 11:10                       */
#define TLE9012_TEMP_INTC_MASK        0x0003u
#define TLE9012_TEMP_VALID_BIT        0x2000u  /* bit 13, limpo ao ler             */
#define TLE9012_TEMP_PD_ERR_BIT       0x4000u  /* bit 14                           */

/* --- EXT_TEMP_DIAG (0x0E), p.79: 3 bits por canal z em 3z, 3z+1, 3z+2 --- */
#define TLE9012_EXT_DIAG_OPEN(z)      ((uint16_t)(1u << (3u * (z))))
#define TLE9012_EXT_DIAG_SHORT(z)     ((uint16_t)(1u << ((3u * (z)) + 1u)))
#define TLE9012_EXT_DIAG_OT(z)        ((uint16_t)(1u << ((3u * (z)) + 2u)))

/* --- RR_CONFIG (0x09), p.70: reset 0x8024; RR_SYNC = bit 7 --- */
#define TLE9012_RR_CONFIG_SYNC_ON     0x80A4u

/* --- OL_OV_THR / OL_UV_THR (0x02/0x03), Tab. 13-16 ---
 *   bits 9:0   OV_THR / UV_THR, passo 5 V / 1024 = 4,88 mV
 *   bits 15:10 OL_THR_MAX / OL_THR_MIN, passo 20 mV */
#define TLE9012_OVUV_THR_MASK         0x03FFu
#define TLE9012_OL_THR_SHIFT          10u
#define TLE9012_OL_THR_MASK           0x003Fu
#define TLE9012_OVUV_FSR_MV           5000u
#define TLE9012_OL_THR_LSB_MV         20u

/* --- GEN_DIAG (0x0B), p.75. Bits 0-4 sao status, 5-15 erro (rocwl). --- */
#define TLE9012_DIAG_UART_WAKEUP      0x0001u
#define TLE9012_DIAG_MOT_MOB_N        0x0002u
#define TLE9012_DIAG_BAL_ACTIVE       0x0004u
#define TLE9012_DIAG_LOCK_MEAS        0x0008u
#define TLE9012_DIAG_RR_ACTIVE        0x0010u
#define TLE9012_DIAG_PS_ERR_SLEEP     0x0020u
#define TLE9012_DIAG_ADC_ERR          0x0040u
#define TLE9012_DIAG_OL_ERR           0x0080u
#define TLE9012_DIAG_INT_IC_ERR       0x0100u
#define TLE9012_DIAG_REG_CRC_ERR      0x0200u
#define TLE9012_DIAG_EXT_T_ERR        0x0400u
#define TLE9012_DIAG_INT_OT           0x0800u
#define TLE9012_DIAG_CELL_UV          0x1000u
#define TLE9012_DIAG_CELL_OV          0x2000u
#define TLE9012_DIAG_BAL_ERR_UC       0x4000u
#define TLE9012_DIAG_BAL_ERR_OC       0x8000u
#define TLE9012_DIAG_FAULT_MASK       0xFFE0u

/* --- OP_MODE (0x14), p.85 --- */
#define TLE9012_OP_MODE_SLEEP            0xC401u  /* dorme (perde o NODE_ID)         */
#define TLE9012_OP_MODE_SLEEP_REG_RESET  0xC404u  /* reseta registradores e dorme   */

/* --- WDOG_CNT (0x3D), p.117: WD_CNT bits 6:0. NUNCA escrever 0 (dorme). --- */
#define TLE9012_WDOG_CNT_RELOAD       0x007Fu

/* --- GPIO (0x37), p.110-111: pino PWM0 como saida (LED de comunicacao, D44) --- */
#define TLE9012_GPIO_DIR_PWM0         0x2000u  /* bit 13 */
#define TLE9012_GPIO_OUT_PWM0         0x1000u  /* bit 12 */

/* --- BAL_PWM (0x5B), p.120: 000b = 100 %, 001b = 87,5 % ... 111b = 12,5 % --- */
#define TLE9012_BAL_PWM_MASK          0x0007u

/* --- Fundos de escala --- */
#define TLE9012_PCVM_FSR_MV           5000u    /* ADC de celula: V = 5 V x RAW / 2^16 */

#endif /* TLE9012_REGS_H */
