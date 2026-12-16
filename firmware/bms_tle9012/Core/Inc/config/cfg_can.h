/**
 * @file    cfg_can.h
 * @brief   Mapa de mensagens CAN do BMS. PROPOSTA inicial: trocar aqui quando a
 *          VCU / datalogger definirem o deles.
 *
 * Os mesmos quadros saem na CAN1 (FDCAN1, carro) e na CAN2 (FDCAN2, diagnostico:
 * interface do PC e bootloader), e os comandos sao aceitos das duas.
 *
 * CAN classica, 500 kbit/s, IDs de 11 bits, little-endian (byte menos
 * significativo primeiro). Escalas:
 *   tensao de celula   1 mV/bit, uint16
 *   tensao do pack     100 mV/bit, uint16
 *   temperatura        0,1 C/bit, int16
 *
 * --- TX (BMS -> carro) ------------------------------------------------------
 * STATUS   0x600  100 ms
 *   b0 flags: bit0 saida de falha em alto | bit1 saida travada | bit2 balanceando
 *             bit3 cadeia ok | bit4 dados validos | bit5 injecao/forcamento ativo
 *             bit6 balanceamento habilitado | bit7 SDC fechado
 *   b1 falha principal (fault_id_t, 0xFF = nenhuma)   b2 no   b3 celula/canal
 *   b4 modo (BMS_MODE)   b5 contador de vida   b6..b7 numero de falhas ativas
 * PACK     0x601  100 ms
 *   b0..1 tensao do pack   b2..3 menor celula   b4..5 maior celula
 *   b6 indice global da menor   b7 indice global da maior
 * TEMP     0x602  500 ms
 *   b0..1 maior temp de celula   b2..3 menor temp de celula   b4..5 maior temp de placa
 *   b6 indice global do NTC mais quente   b7 sensores validos (saturado em 255)
 * FAULTS   0x603  500 ms
 *   b0..3 mascara de falhas ativas (bit = fault_id_t)   b4..7 mascara de travadas
 * BALANCE  0x604  500 ms
 *   b0 grupos balanceando   b1 PWM da CSC mais limitada (0..8)   b2..3 alvo (menor celula)
 *   b4..5 potencia estimada total, em 100 mW   b6..7 reservado
 * CURRENT  0x605  100 ms
 *   b0..1 corrente filtrada (0,1 A, int16, + = descarga)   b2..3 corrente instantanea (0,1 A)
 *   b4..5 tensao na saida do sensor (mV)   b6 flags: bit0 valida, bit1 zero medido no boot
 *   b7 reservado
 * SOC      0x606  100 ms   (decimos de %)
 *   b0..1 SOC da menor celula   b2..3 SOC medio   b4..5 SOC da maior celula
 *   b6 duvida do SOC medio (0,5 %/bit)   b7 flags: bit0 valido, bit1 resistencia ja medida
 * RINT     0x607  500 ms   resistencia interna do grupo, 1 micro-ohm/bit
 *   b0..1 media   b2..3 maior   b4 indice global da maior   b5..6 degraus de corrente usados
 *   b7 indice global da celula de menor SOC
 * LINK     0x608  500 ms   fusible link
 *   b0..1 maior relacao resistencia do grupo / media (%)   b2 indice global do grupo
 *   b3 limite em uso (%)
 * CELLS    0x610  multiplexada: b0 indice do quadro k, b1..6 celulas 3k, 3k+1, 3k+2
 * TEMPS    0x611  multiplexada: b0 indice do quadro k, b1..6 sensores 3k, 3k+1, 3k+2
 * BALMASK  0x612  500 ms, um quadro por no: b0 no, b1..2 celulas balanceando
 *                 (bit k = celula k do no, na mesma ordem do CELLS)
 * CELLR    0x613  multiplexada, 1 quadro a cada 20 ms: b0 indice do quadro k,
 *                 b1..6 resistencia das celulas 3k, 3k+1, 3k+2 (micro-ohm)
 * VERSION  0x6FE  1000 ms: b0..2 versao, b3 modo, b4 nos, b5 celulas por no,
 *                 b6 canais de temperatura por no, b7 canal do NTC de placa (0xFF = nenhum)
 *
 * --- RX (carro / ferramenta -> BMS) -----------------------------------------
 * CMD      0x6F0  b0 comando, b1..7 argumentos (ver BMS_CAN_CMD_*)
 * ACK      0x6F1  resposta: b0 comando, b1 resultado (0 = ok)
 */

#ifndef CFG_CAN_H
#define CFG_CAN_H

#include "cfg_mode.h"

#define CFG_CAN_ENABLE              1u

/** 1 = usa tambem o FDCAN2 (CAN2, PB5 RX / PB6 TX). Precisa do FDCAN2 ativo no
 *  .ioc, com o mesmo bit timing do FDCAN1 e Std Filters Nbr >= 1: o firmware usa
 *  o hfdcan2 do main.c. */
#define CFG_CAN2_ENABLE             1u

/** Fila de transmissao em software, por barramento (o FDCAN so tem 3 posicoes).
 *  64 quadros = ~1,5 KB de RAM nos dois; cobre ~200 ms de telemetria parada. */
#define CFG_CAN_TX_QUEUE            64u

/** 1 = loopback interno (testa a pilha CAN sem transceiver nem barramento). */
#if BMS_IS_SIM
  #define CFG_CAN_LOOPBACK          1u
#else
  #define CFG_CAN_LOOPBACK          0u
#endif

/* Bit timing, pinos e clock: no .ioc (FDCAN1). Para 500 kbit/s com o kernel em
 * PCLK1 = 170 MHz: Prescaler 17, SJW 4, Seg1 15, Seg2 4 (20 quanta, amostra em
 * 80 %). O .ioc tambem precisa de Std Filters Nbr >= 1 (o firmware usa 1). */

/* --- IDs --- */
#define CFG_CAN_ID_STATUS           0x600u
#define CFG_CAN_ID_PACK             0x601u
#define CFG_CAN_ID_TEMP             0x602u
#define CFG_CAN_ID_FAULTS           0x603u
#define CFG_CAN_ID_BALANCE          0x604u
#define CFG_CAN_ID_CURRENT          0x605u
#define CFG_CAN_ID_SOC              0x606u
#define CFG_CAN_ID_RINT             0x607u
#define CFG_CAN_ID_LINK             0x608u
#define CFG_CAN_ID_CELLS            0x610u
#define CFG_CAN_ID_TEMPS            0x611u
#define CFG_CAN_ID_BALMASK          0x612u
#define CFG_CAN_ID_CELLR            0x613u
#define CFG_CAN_ID_VERSION          0x6FEu
#define CFG_CAN_ID_CMD              0x6F0u
#define CFG_CAN_ID_ACK              0x6F1u

/* --- Periodos (ms) --- */
#define CFG_CAN_PERIOD_STATUS_MS    100u
#define CFG_CAN_PERIOD_PACK_MS      100u
#define CFG_CAN_PERIOD_TEMP_MS      500u
#define CFG_CAN_PERIOD_FAULTS_MS    500u
#define CFG_CAN_PERIOD_BALANCE_MS   500u
#define CFG_CAN_PERIOD_CURRENT_MS   100u
#define CFG_CAN_PERIOD_SOC_MS       100u
#define CFG_CAN_PERIOD_RINT_MS      500u
#define CFG_CAN_PERIOD_VERSION_MS   1000u

/** Quadros multiplexados de celulas e de temperaturas: quantos por rodada e de
 *  quanto em quanto tempo. 140 celulas / 3 = 47 quadros; 4 a cada 20 ms = ~240 ms
 *  para o pack inteiro. */
#define CFG_CAN_MUX_PERIOD_MS       20u
#define CFG_CAN_MUX_FRAMES_PER_TICK 4u

/* --- Comandos (b0 do CMD) --- */
#define BMS_CAN_CMD_FAULT_RESET     0x01u  /* reset de falhas travadas e da saida        */
#define BMS_CAN_CMD_INJECT          0x02u  /* b1 = test_inject_t, b2 = no                */
#define BMS_CAN_CMD_BAL_ENABLE      0x03u  /* b1 = 0 desliga, 1 liga                     */
#define BMS_CAN_CMD_PARAM_SET       0x04u  /* b1 = id do parametro, b2..5 = valor int32  */
#define BMS_CAN_CMD_PARAM_SAVE      0x05u  /* grava a tabela atual na flash              */
#define BMS_CAN_CMD_PARAM_DEFAULTS  0x06u  /* volta aos defaults (sem gravar)            */
#define BMS_CAN_CMD_FORCE_OUT       0x07u  /* b1 = 0 auto, 1 forca falha, 2 forca OK     */
#define BMS_CAN_CMD_FORCE_BAL       0x08u  /* b1 = no (0xFF = sai), b2..3 = mascara      */
#define BMS_CAN_CMD_PARAM_GET       0x09u  /* b1 = id; ACK traz o valor em b2..5         */
#define BMS_CAN_CMD_CURRENT_ZERO    0x0Au  /* mede o zero do sensor agora (com corrente zero!) */
#define BMS_CAN_CMD_SOC_RESTART     0x0Bu  /* recomeca o SOC pela tensao (pack em repouso)     */
#define BMS_CAN_CMD_PARAM_FORCE     0x0Cu  /* como PARAM_SET, na faixa estendida (nao salva)   */

/** Comandos de teste (INJECT, FORCE_*) so sao aceitos pela CAN se isto for 1. */
#if BMS_IS_VEHICLE
  #define CFG_CAN_ALLOW_TEST_CMDS   0u
#else
  #define CFG_CAN_ALLOW_TEST_CMDS   1u
#endif

#endif /* CFG_CAN_H */
