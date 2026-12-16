/**
 * @file    bms_params.c
 * @brief   Tabela de parametros: defaults, validacao, flash A/B com CRC32.
 */

#include "app/bms_params.h"
#include "app/bms_state.h"
#include "drivers/crc32.h"
#include "port/port_flash.h"

#include <string.h>
#include <stddef.h>

typedef struct
{
  uint32_t     magic;
  uint16_t     version;
  uint16_t     size;       /**< sizeof(bms_params_t), pega struct alterada     */
  uint32_t     mode;       /**< BMS_MODE de quem gravou: bancada nao vale no carro */
  uint32_t     seq;        /**< contador de gravacao: a maior copia valida vale */
  bms_params_t p;
  uint32_t     crc;        /**< CRC32 de tudo acima                            */
} params_blob_t;

_Static_assert(sizeof(params_blob_t) <= CFG_PARAMS_REGION_SIZE, "Parametros nao cabem na regiao");

static uint32_t s_seq;
static uint32_t s_current_addr;
static uint32_t s_revision;

/* ==========================================================================
 * Faixas
 * ========================================================================== */

void bms_params_ocv(const bms_params_t *p, uint16_t mv[BMS_OCV_POINTS])
{
  const uint16_t v[BMS_OCV_POINTS] =
  {
    p->ocv_000_mv, p->ocv_005_mv, p->ocv_010_mv, p->ocv_015_mv, p->ocv_020_mv,
    p->ocv_025_mv, p->ocv_030_mv, p->ocv_035_mv, p->ocv_040_mv, p->ocv_045_mv,
    p->ocv_050_mv, p->ocv_055_mv, p->ocv_060_mv, p->ocv_065_mv, p->ocv_070_mv,
    p->ocv_075_mv, p->ocv_080_mv, p->ocv_085_mv, p->ocv_090_mv, p->ocv_095_mv,
    p->ocv_100_mv
  };
  memcpy(mv, v, sizeof(v));
}

/** Os campos combinam entre si? (nao olha a faixa de cada um) */
static bool coherent(const bms_params_t *p)
{
  /* A curva OCV tem de ser crescente: o SOC sai dela ao contrario. Quem troca a
   * curva ponto a ponto manda os que sobem de cima para baixo e depois os que
   * descem de baixo para cima; assim nenhum passo intermediario e recusado. */
  uint16_t ocv[BMS_OCV_POINTS];
  bms_params_ocv(p, ocv);
  for (uint32_t k = 1u; k < BMS_OCV_POINTS; k++)
  {
    if (ocv[k] <= ocv[k - 1u]) { return false; }
  }

  /* Coerencia entre campos. */
  return (p->cell_uv_mv < p->cell_ov_mv) &&
         (p->cell_ot_clear_dc < p->cell_ot_dc) &&
         (p->cell_ut_clear_dc > p->cell_ut_dc) &&
         (p->board_resume_dc < p->board_cut_dc) &&
         (p->board_derate_start_dc <= p->board_derate_stop_dc) &&
         (p->bal_stop_mv < p->bal_start_mv);
}

/** Tabela inteira na faixa normal e coerente: so assim vai para a flash. */
static bool in_range(const bms_params_t *p)
{
#define X(id, name, type, def, min, max) \
  if (((int32_t)p->name < (int32_t)(min)) || ((int32_t)p->name > (int32_t)(max))) { return false; }
  BMS_PARAM_TABLE(X)
#undef X

  return coherent(p);
}

void bms_params_defaults(void)
{
#define X(id, name, type, def, min, max) bms.params.name = (type)(def);
  BMS_PARAM_TABLE(X)
#undef X
  s_revision++;
}

/* ==========================================================================
 * Flash
 * ========================================================================== */

static bool blob_valid(const params_blob_t *b)
{
  return (b->magic == CFG_PARAMS_MAGIC) &&
         (b->version == CFG_PARAMS_VERSION) &&
         (b->size == (uint16_t)sizeof(bms_params_t)) &&
         (b->mode == (uint32_t)BMS_MODE) &&
         (b->crc == crc32_calc(b, (uint32_t)offsetof(params_blob_t, crc))) &&
         in_range(&b->p);
}

void bms_params_init(void)
{
  bms_params_defaults();
  bms.sys.params_from_flash = 0u;

#if CFG_PARAMS_ENABLE
  const params_blob_t *a = (const params_blob_t *)CFG_PARAMS_ADDR_A;
  const params_blob_t *b = (const params_blob_t *)CFG_PARAMS_ADDR_B;
  const bool va = blob_valid(a);
  const bool vb = blob_valid(b);
  const params_blob_t *use = NULL;

  if (va && vb) { use = (a->seq >= b->seq) ? a : b; }
  else if (va)  { use = a; }
  else if (vb)  { use = b; }

  if (use != NULL)
  {
    bms.params        = use->p;
    s_seq             = use->seq;
    s_current_addr    = (uint32_t)use;
    bms.sys.params_from_flash = 1u;
    s_revision++;
  }
#endif
}

bool bms_params_save(void)
{
#if CFG_PARAMS_ENABLE
  if (!in_range(&bms.params))
  {
    return false;
  }

  params_blob_t blob;
  memset(&blob, 0xFF, sizeof(blob));
  blob.magic   = CFG_PARAMS_MAGIC;
  blob.version = CFG_PARAMS_VERSION;
  blob.size    = (uint16_t)sizeof(bms_params_t);
  blob.mode    = (uint32_t)BMS_MODE;
  blob.seq     = s_seq + 1u;
  blob.p       = bms.params;
  blob.crc     = crc32_calc(&blob, (uint32_t)offsetof(params_blob_t, crc));

  /* Sempre na OUTRA copia: um corte no meio deixa a atual intacta. */
  const uint32_t dst = (s_current_addr == CFG_PARAMS_ADDR_A) ? CFG_PARAMS_ADDR_B : CFG_PARAMS_ADDR_A;

  if (!port_flash_erase(dst, CFG_PARAMS_REGION_SIZE) ||
      !port_flash_write(dst, &blob, sizeof(blob)) ||
      !blob_valid((const params_blob_t *)dst))
  {
    return false;
  }

  s_seq          = blob.seq;
  s_current_addr = dst;
  bms.sys.params_from_flash = 1u;
  return true;
#else
  return false;
#endif
}

/* ==========================================================================
 * Acesso por ID
 * ========================================================================== */

bool bms_params_set(uint8_t id, int32_t value)
{
  bms_params_t p = bms.params;
  bool found = false;

#define X(pid, name, type, def, min, max) \
  if (id == (pid)) { if ((value < (int32_t)(min)) || (value > (int32_t)(max))) { return false; } \
                     p.name = (type)value; found = true; }
  BMS_PARAM_TABLE(X)
#undef X

  if (!found || !coherent(&p))   /* outro campo pode estar forcado: nao olha a faixa dele */
  {
    return false;
  }

  bms.params = p;
  s_revision++;
  return true;
}

bool bms_params_force(uint8_t id, int32_t value)
{
  bms_params_t p = bms.params;
  bool found = false;

#define X(pid, name, min, max) \
  if (id == (pid)) { if ((value < (int32_t)(min)) || (value > (int32_t)(max))) { return false; } \
                     p.name = (__typeof__(p.name))value; found = true; }
  BMS_PARAM_FORCE_TABLE(X)
#undef X

  if (!found || !coherent(&p))
  {
    return false;
  }

  bms.params = p;
  s_revision++;
  return true;
}

bool bms_params_get(uint8_t id, int32_t *value)
{
#define X(pid, name, type, def, min, max) \
  if (id == (pid)) { *value = (int32_t)bms.params.name; return true; }
  BMS_PARAM_TABLE(X)
#undef X
  return false;
}

uint32_t bms_params_revision(void)
{
  return s_revision;
}
