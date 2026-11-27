/**
 * @file    bms_state.c
 * @brief   A variavel global "bms" (estado inteiro) e utilitarios de bits.
 */

#include "app/bms_state.h"

bms_state_t bms;

uint8_t bms_cell_channel(uint8_t cell)
{
  uint8_t k = 0u;

  for (uint8_t ch = 0u; ch < CFG_CHANNELS_PER_IC; ch++)
  {
    if ((CFG_CELL_CHANNEL_MASK & (1u << ch)) != 0u)
    {
      if (k == cell)
      {
        return ch;
      }
      k++;
    }
  }
  return 0u;
}

uint8_t bms_popcount16(uint16_t v)
{
  uint8_t n = 0u;

  while (v != 0u)
  {
    v &= (uint16_t)(v - 1u);
    n++;
  }
  return n;
}

uint8_t bms_first_bit(uint32_t v)
{
  for (uint8_t i = 0u; i < 32u; i++)
  {
    if ((v & (1uL << i)) != 0u)
    {
      return i;
    }
  }
  return 0xFFu;
}
