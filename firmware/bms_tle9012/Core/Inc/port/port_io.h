/**
 * @file    port_io.h
 * @brief   Entradas e saidas discretas do master: saida de falha, LED de vida,
 *          reset fisico, estado do SDC e botao de teste. Pinos em cfg_board.h.
 */

#ifndef PORT_IO_H
#define PORT_IO_H

#include <stdbool.h>

/** Configura os pinos. A saida de falha nasce JA em falha: escrita antes de virar
 *  saida, para nunca passar um instante em "OK" durante a inicializacao. */
void port_io_init(void);

/** true = linha de falha em alto (falha). Converte para o nivel do pino. */
void port_io_set_fault(bool fault);

void port_io_set_led(bool on);
void port_io_toggle_led(void);

/** Borda de acionamento do reset fisico desde a ultima chamada. */
bool port_io_reset_pressed(void);

/** Estado do SDC. Sem a entrada configurada, devolve @p fallback_closed. */
bool port_io_sdc_closed(bool fallback_closed);

/** ERR_ext do TLE9015 em alto (erro de algum TLE9012). false sem a entrada. */
bool port_io_err_ext(void);

/** ERR_loc do TLE9015 em alto (erro do proprio TLE9015). false sem a entrada. */
bool port_io_err_loc(void);

/** Toques do botao de teste desde a ultima chamada (contado na interrupcao). */
unsigned port_io_test_button_presses(void);

#endif /* PORT_IO_H */
