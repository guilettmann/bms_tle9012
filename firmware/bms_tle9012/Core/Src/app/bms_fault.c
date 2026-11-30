/**
 * @file    bms_fault.c
 * @brief   Debounce, trava, prioridade e acao das falhas (tabela em cfg_fault.h).
 */

#include "app/bms_fault.h"

typedef struct
{
  uint8_t     enabled;
  uint16_t    set_ms;
  uint16_t    clr_ms;
  uint8_t     latch;
  uint8_t     action;
  const char *text;
} fault_def_t;

static const fault_def_t s_def[FAULT_COUNT] =
{
#define X(id, en, set_ms, clr_ms, latch, action, text) \
  { (en), (set_ms), (clr_ms), (latch), (action), (text) },
  BMS_FAULT_TABLE(X)
#undef X
};

/** Nome curto de cada falha, gerado do ID da tabela ("CELL_OV"). */
static const char *const s_name[FAULT_COUNT] =
{
#define X(id, en, set_ms, clr_ms, latch, action, text) #id,
  BMS_FAULT_TABLE(X)
#undef X
};

static uint8_t s_prev_cond[FAULT_COUNT];

void bms_fault_set(fault_id_t id, bool cond, uint8_t node, uint8_t index)
{
  if (id >= FAULT_COUNT)
  {
    return;
  }

  bms.fault.cond[id] = cond ? 1u : 0u;

  /* Contexto da primeira ocorrencia enquanto a condicao dura. */
  if (cond && (s_prev_cond[id] == 0u))
  {
    bms.fault.node[id]  = node;
    bms.fault.index[id] = index;
  }
}

void bms_fault_request_reset(void)
{
  bms.fault.reset_request = 1u;
}

const char *bms_fault_text(fault_id_t id)
{
  return (id < FAULT_COUNT) ? s_def[id].text : "";
}

const char *bms_fault_name(fault_id_t id)
{
  return (id < FAULT_COUNT) ? s_name[id] : "NONE";
}

/** Acrescenta um nome a lista de ativas, sem passar do tamanho. */
static void list_add(char *list, uint32_t *len, const char *name)
{
  if (*len != 0u)
  {
    if ((*len + 2u) >= BMS_FAULT_LIST_LEN) { return; }
    list[(*len)++] = ',';
    list[(*len)++] = ' ';
  }
  while ((*name != '\0') && ((*len + 1u) < BMS_FAULT_LIST_LEN))
  {
    list[(*len)++] = *name++;
  }
  list[*len] = '\0';
}

uint8_t bms_fault_action(fault_id_t id)
{
  return (id < FAULT_COUNT) ? s_def[id].action : FA_WARN;
}

void bms_fault_update(uint32_t now_ms)
{
  bms_fault_state_t *f = &bms.fault;

  const bool reset = (f->reset_request != 0u);
  f->reset_request = 0u;
  f->reset_applied = reset ? 1u : 0u;   /* a saida de falha olha isto (bms_output) */

  /* Antes do sistema ficar pronto (cadeia subindo, sem dado ainda), nada trava:
   * a saida fica em falha, mas solta sozinha quando tudo fica bem. */
  const bool may_latch = (bms.sys.ready != 0u) || (CFG_FAULT_NO_LATCH_BEFORE_READY == 0u);

  f->active_mask  = 0u;
  f->latched_mask = 0u;
  f->n_active     = 0u;
  f->trip         = 0u;
  f->bal_inhibit  = 0u;
  f->top          = (uint8_t)FAULT_NONE;

  uint32_t list_len = 0u;
  f->active_list[0] = '\0';

  for (uint8_t id = 0u; id < (uint8_t)FAULT_COUNT; id++)
  {
    const fault_def_t *d    = &s_def[id];
    const uint8_t      cond = f->cond[id];

    if (cond != s_prev_cond[id])
    {
      f->cond_ms[id]   = now_ms;   /* inicio do estado atual da condicao */
      s_prev_cond[id]  = cond;
    }

    if (d->enabled == 0u)
    {
      f->active[id]  = 0u;
      f->latched[id] = 0u;
      continue;
    }

    const uint32_t held = now_ms - f->cond_ms[id];

    if (cond != 0u)
    {
      if ((f->active[id] == 0u) && (held >= d->set_ms))
      {
        f->active[id] = 1u;
        f->count[id]++;
      }
      if ((f->active[id] != 0u) && (d->latch != 0u) && may_latch)
      {
        f->latched[id] = 1u;
      }
    }
    else
    {
      /* Reset so solta o que nao esta mais presente. */
      if (reset)
      {
        f->latched[id] = 0u;
      }
      if ((f->active[id] != 0u) && (f->latched[id] == 0u) && (held >= d->clr_ms))
      {
        f->active[id] = 0u;
      }
    }

    if (f->active[id] == 0u)
    {
      continue;
    }

    f->active_mask |= (1uL << id);
    if (f->latched[id] != 0u)
    {
      f->latched_mask |= (1uL << id);
    }
    f->n_active++;
    list_add(f->active_list, &list_len, s_name[id]);

    if (f->top == (uint8_t)FAULT_NONE)   /* ordem da tabela = prioridade */
    {
      f->top       = id;
      f->top_node  = f->node[id];
      f->top_index = f->index[id];
    }

    if (d->action == FA_TRIP)
    {
      f->trip        = 1u;
      f->bal_inhibit = 1u;
    }
    else if (d->action == FA_BAL_OFF)
    {
      f->bal_inhibit = 1u;
    }
    else
    {
      /* FA_WARN: so aparece nas mascaras e na CAN */
    }
  }

  f->top_name = bms_fault_name((fault_id_t)f->top);
  f->top_text = (f->top < (uint8_t)FAULT_COUNT) ? s_def[f->top].text : "Sem falha";
  if (list_len == 0u)
  {
    list_add(f->active_list, &list_len, "Nenhuma");
  }
}
