"""Decodificacao das mensagens CAN do BMS (layout em firmware/bms_tle9012/Core/Inc/config/cfg_can.h).

As tabelas de falhas e de parametros sao lidas dos proprios headers do firmware (X-macros), entao
a interface acompanha o firmware sem precisar editar nada aqui. Se os headers nao forem achados,
usa a copia embutida abaixo.
"""
import os
import re
import struct
import threading
import time
from collections import deque

import numpy as np

# --- IDs (cfg_can.h) ---
ID_STATUS, ID_PACK, ID_TEMP, ID_FAULTS, ID_BALANCE, ID_CURRENT = 0x600, 0x601, 0x602, 0x603, 0x604, 0x605
ID_SOC, ID_RINT, ID_LINK = 0x606, 0x607, 0x608
ID_CELLS, ID_TEMPS, ID_BALMASK, ID_CELLR, ID_VERSION = 0x610, 0x611, 0x612, 0x613, 0x6FE
ID_CMD, ID_ACK = 0x6F0, 0x6F1

CMD_FAULT_RESET, CMD_INJECT, CMD_BAL_ENABLE, CMD_PARAM_SET, CMD_PARAM_SAVE = 0x01, 0x02, 0x03, 0x04, 0x05
CMD_PARAM_DEFAULTS, CMD_FORCE_OUT, CMD_FORCE_BAL, CMD_PARAM_GET, CMD_CURRENT_ZERO = 0x06, 0x07, 0x08, 0x09, 0x0A
CMD_SOC_RESTART, CMD_PARAM_FORCE = 0x0B, 0x0C

MODOS = {0: 'VEICULO', 1: 'BANCADA', 2: 'SIMULACAO'}
INVALIDO = -32768      # INT16_MIN: sensor sem leitura valida

__version__ = '1.3.0'

CFG_DIR = os.path.normpath(os.path.join(os.path.dirname(__file__), '..', 'bms_tle9012', 'Core', 'Inc', 'config'))

# Sem os headers do lado (executavel), usa a copia gerada por gerar_tabelas.py.
try:
    import tabelas as _T
except ImportError:
    _T = None


def _ler(nome):
    try:
        with open(os.path.join(CFG_DIR, nome), encoding='utf-8', errors='replace') as f:
            return f.read()
    except OSError:
        return None


def tabela_falhas():
    """[(nome, acao, descricao)] na ordem do fault_id_t."""
    s = _ler('cfg_fault.h')
    if s:
        r = re.findall(r'X\((\w+),\s*[^,]+,\s*[^,]+,\s*[^,]+,\s*[^,]+,\s*(FA_\w+),\s*"([^"]*)"\)', s)
        if r:
            return [(n, a[3:], d) for n, a, d in r]
    return list(_T.FALHAS) if _T else []


def tabela_parametros():
    """[(id, nome, tipo, default, min, max)]; default e o nome do macro (o valor vem do BMS)."""
    s = _ler('cfg_params.h')
    out = []
    if s:
        for m in re.finditer(r'X\((0x[0-9A-Fa-f]+)u?,\s*(\w+),\s*(\w+),\s*(\w+),\s*(-?\d+),\s*(-?\d+)\)', s):
            out.append((int(m.group(1), 16), m.group(2), m.group(3), m.group(4), int(m.group(5)), int(m.group(6))))
    return out or (list(_T.PARAMS) if _T else [])


def tabela_forcada():
    """{id: (min, max)}: faixa estendida, que o BMS so aceita com CMD_PARAM_FORCE (teste de protecao)."""
    s = _ler('cfg_params.h')
    out = {int(i, 16): (int(a), int(b)) for i, a, b in
           re.findall(r'X\((0x[0-9A-Fa-f]+)u?,\s*\w+,\s*(-?\d+),\s*(-?\d+)\)', s or '')}
    return out or dict(getattr(_T, 'FORCADOS', {}))


def unidade_parametro(nome):
    if nome.endswith('_mv'):
        return 'mV', 1
    if nome.endswith('_dc'):
        return '°C', 10        # decimos de grau
    if nome.endswith('_mw'):
        return 'mW', 1
    if nome.endswith('_a'):
        return 'A', 1
    if nome.endswith('_pct'):
        return '%', 1
    if nome.endswith('_mah'):
        return 'mAh', 1
    if nome.endswith('_uohm'):
        return 'mΩ', 1000
    if nome.endswith('_ds'):
        return 's', 10         # decimos de segundo
    return '', 1


FALHAS = tabela_falhas()
PARAMS = tabela_parametros()
FORCADOS = tabela_forcada()


# (menor, maior, pode ser igual): o BMS recusa um valor que quebre uma destas (coherent(), bms_params.c)
REGRAS = (('cell_uv_mv', 'cell_ov_mv', False), ('cell_ot_clear_dc', 'cell_ot_dc', False), ('cell_ut_dc', 'cell_ut_clear_dc', False),
          ('board_resume_dc', 'board_cut_dc', False), ('board_derate_start_dc', 'board_derate_stop_dc', True),
          ('bal_stop_mv', 'bal_start_mv', False))


def regra_quebrada(vals):
    """Primeira regra que {id: valor} nao cumpre, como (id menor, id maior); None se estiver tudo certo."""
    ids = {p[1]: p[0] for p in PARAMS}
    for a, b, igual in REGRAS:
        x, y = vals.get(ids.get(a)), vals.get(ids.get(b))
        if x is not None and y is not None and not (x < y or (igual and x == y)):
            return ids[a], ids[b]
    return None


class EstadoBMS:
    """Tudo que chegou do BMS, mais o historico para os graficos."""

    HIST_S = 600           # 10 min de historico

    def __init__(self):
        self.lock = threading.Lock()     # historico: escrito pela thread do barramento, lido pela janela
        self.reset()

    def reset(self):
        self.nos = 0
        self.cel_por_no = 0
        self.temp_por_no = 0
        self.canal_placa = 0          # canal TMP do NTC de placa (0xFF = nenhum)
        self.versao = None
        self.modo = None
        self.cel = np.full(0, np.nan)
        self.temp = np.full(0, np.nan)
        self.bal_mask = {}
        self.status = {}
        self.pack = {}
        self.temps_res = {}
        self.falhas_ativas = 0
        self.falhas_travadas = 0
        self.balanco = {}
        self.corrente = {}
        self.soc = {}
        self.rint = {}
        self.link = {}
        self.r_cel = np.full(0, np.nan)     # mohm, por grupo
        self.ultimo = {}              # id -> instante do ultimo quadro
        self.quadros = 0
        self.vida_anterior = None
        self.vida_perdidos = 0
        self.ack = deque(maxlen=50)
        self.hist = {k: deque(maxlen=self.HIST_S * 10) for k in
                     ('t', 'pack_v', 'corrente_a', 'min_v', 'max_v', 'tmax', 'tmin', 'tplaca', 'soc_min', 'soc_medio')}
        self._t_hist = 0.0

    # --- geometria do pack ---
    def _dimensiona(self, nos, cpn, tpn, placa):
        if (nos, cpn, tpn, placa) == (self.nos, self.cel_por_no, self.temp_por_no, self.canal_placa) and self.cel.size:
            return
        self.nos, self.cel_por_no, self.temp_por_no, self.canal_placa = nos, cpn, tpn, placa
        self.cel = np.full(nos * cpn, np.nan)
        self.temp = np.full(nos * tpn, np.nan)
        self.r_cel = np.full(nos * cpn, np.nan)
        self.bal_mask = {}

    def eh_placa(self, g):
        """O sensor de temperatura de indice global g e NTC de placa?"""
        return self.temp_por_no > 0 and (g % self.temp_por_no) == self.canal_placa

    def online(self, timeout=1.5):
        t = self.ultimo.get(ID_STATUS)
        return t is not None and (time.time() - t) < timeout

    # --- decodificacao ---
    def processa(self, can_id, d, t=None):
        t = t or time.time()
        self.quadros += 1
        self.ultimo[can_id] = t
        d = bytes(d) + bytes(8 - len(d))
        if can_id == ID_STATUS:
            f = d[0]
            self.status = dict(falha=bool(f & 1), travada=bool(f & 2), balanceando=bool(f & 4), cadeia_ok=bool(f & 8),
                               dados_validos=bool(f & 16), teste=bool(f & 32), bal_hab=bool(f & 64), sdc=bool(f & 128),
                               top=d[1], top_no=d[2], top_idx=d[3], modo=d[4], vida=d[5],
                               n_ativas=struct.unpack_from('<H', d, 6)[0])
            self.modo = d[4]
            if self.vida_anterior is not None:
                self.vida_perdidos += (d[5] - self.vida_anterior - 1) & 0xFF
            self.vida_anterior = d[5]
        elif can_id == ID_PACK:
            v, mn, mx = struct.unpack_from('<HHH', d, 0)
            self.pack = dict(pack_v=v / 10.0, min_v=mn / 1000.0, max_v=mx / 1000.0, min_idx=d[6], max_idx=d[7])
        elif can_id == ID_TEMP:
            tmax, tmin, tpl = struct.unpack_from('<hhh', d, 0)
            self.temps_res = dict(tmax=tmax / 10.0, tmin=tmin / 10.0, tplaca=tpl / 10.0, tmax_idx=d[6], validos=d[7])
        elif can_id == ID_FAULTS:
            self.falhas_ativas, self.falhas_travadas = struct.unpack_from('<II', d, 0)
        elif can_id == ID_BALANCE:
            alvo, pot = struct.unpack_from('<HH', d, 2)
            self.balanco = dict(grupos=d[0], pwm=d[1], alvo_v=alvo / 1000.0, potencia_w=pot / 10.0)
        elif can_id == ID_CURRENT:
            i, ii, mv = struct.unpack_from('<hhH', d, 0)
            self.corrente = dict(i_a=i / 10.0, i_inst_a=ii / 10.0, sensor_mv=mv, valida=bool(d[6] & 1), zerada=bool(d[6] & 2))
        elif can_id == ID_SOC:
            mn, med, mx = struct.unpack_from('<HHH', d, 0)
            self.soc = dict(min=mn / 10.0, medio=med / 10.0, max=mx / 10.0, duvida=d[6] / 2.0, valido=bool(d[7] & 1), r_medida=bool(d[7] & 2))
        elif can_id == ID_RINT:
            med, mx = struct.unpack_from('<HH', d, 0)
            self.rint = dict(media=med / 1000.0, maior=mx / 1000.0, maior_idx=d[4], degraus=struct.unpack_from('<H', d, 5)[0], soc_min_idx=d[7])
        elif can_id == ID_LINK:
            self.link = dict(relacao=struct.unpack_from('<H', d, 0)[0], idx=d[2], limite=d[3])
        elif can_id == ID_CELLR and self.r_cel.size:
            for j in range(3):
                g = 3 * d[0] + j
                if g < self.r_cel.size:
                    self.r_cel[g] = struct.unpack_from('<H', d, 1 + 2 * j)[0] / 1000.0
        elif can_id == ID_VERSION:
            self.versao = '%d.%d.%d' % (d[0], d[1], d[2])
            self.modo = d[3]
            tpn = d[6] if d[6] else (5 if d[4] >= 20 else 1)     # firmware antigo nao manda b6
            placa = d[7] if d[6] else (0 if tpn == 5 else 0xFF)
            if d[4] and d[5]:
                self._dimensiona(d[4], d[5], tpn, placa)
        elif can_id == ID_CELLS and self.cel.size:
            k = d[0]
            for j in range(3):
                g = 3 * k + j
                if g < self.cel.size:
                    mv = struct.unpack_from('<H', d, 1 + 2 * j)[0]
                    self.cel[g] = mv / 1000.0 if mv else np.nan
        elif can_id == ID_TEMPS and self.temp.size:
            k = d[0]
            for j in range(3):
                g = 3 * k + j
                if g < self.temp.size:
                    dc = struct.unpack_from('<h', d, 1 + 2 * j)[0]
                    self.temp[g] = np.nan if dc == INVALIDO else dc / 10.0
        elif can_id == ID_BALMASK:
            self.bal_mask[d[0]] = struct.unpack_from('<H', d, 1)[0]
        elif can_id == ID_ACK:
            self.ack.append((t, d[0], d[1], bytes(d)))
        # historico a 10 Hz
        if t - self._t_hist >= 0.1 and self.pack:
            self._t_hist = t
            with self.lock:
                self._grava_hist(t)

    def _grava_hist(self, t):
        h = self.hist
        h['t'].append(t)
        h['pack_v'].append(self.pack.get('pack_v', np.nan))
        h['corrente_a'].append(self.corrente.get('i_a', np.nan))
        h['min_v'].append(self.pack.get('min_v', np.nan))
        h['max_v'].append(self.pack.get('max_v', np.nan))
        h['tmax'].append(self.temps_res.get('tmax', np.nan))
        h['tmin'].append(self.temps_res.get('tmin', np.nan))
        h['tplaca'].append(self.temps_res.get('tplaca', np.nan))
        ok = self.soc.get('valido', False)
        h['soc_min'].append(self.soc['min'] if ok else np.nan)
        h['soc_medio'].append(self.soc['medio'] if ok else np.nan)

    def copia_hist(self):
        with self.lock:
            return {k: np.array(v, dtype=float) for k, v in self.hist.items()}

    def nomes_falhas(self, mascara):
        return [FALHAS[i][0] if i < len(FALHAS) else 'FALHA_%d' % i for i in range(32) if mascara >> i & 1]

    def bal_celula(self, g):
        """A celula de indice global g esta balanceando? (precisa do quadro 0x612)"""
        if not self.cel_por_no:
            return False
        no, k = divmod(g, self.cel_por_no)
        return bool(self.bal_mask.get(no, 0) >> k & 1)


def cmd(b0, *args):
    """Monta o quadro de comando 0x6F0."""
    return bytes([b0, *args]) + bytes(max(0, 8 - 1 - len(args)))


def cmd_param_set(pid, valor):
    return bytes([CMD_PARAM_SET, pid]) + struct.pack('<i', int(valor)) + b'\x00\x00'


def cmd_param_force(pid, valor):
    return bytes([CMD_PARAM_FORCE, pid]) + struct.pack('<i', int(valor)) + b'\x00\x00'


def cmd_param_get(pid):
    return bytes([CMD_PARAM_GET, pid]) + bytes(6)


# --- descricao dos parametros para a aba de parametrizacao: (grupo, texto) ---
DESC_PARAM = {
    'cell_ov_mv': ('Células', 'Sobretensão de célula: abre o SDC acima disto'),
    'cell_uv_mv': ('Células', 'Subtensão de célula: abre o SDC abaixo disto'),
    'cell_hyst_mv': ('Células', 'Histerese para a falha de tensão voltar'),
    'ol_min_mv': ('Células', 'Fio aberto: queda mínima esperada no teste de carga'),
    'ol_max_mv': ('Células', 'Fio aberto: queda máxima esperada no teste de carga'),
    'delta_warn_mv': ('Células', 'Aviso de desbalanceamento (máx − mín)'),
    'cell_ot_dc': ('Temperatura de célula', 'Sobretemperatura de célula: abre o SDC'),
    'cell_ot_clear_dc': ('Temperatura de célula', 'Sobretemperatura volta abaixo disto'),
    'cell_ut_enable': ('Temperatura de célula', 'Liga a proteção de subtemperatura (0/1)'),
    'cell_ut_dc': ('Temperatura de célula', 'Subtemperatura de célula'),
    'cell_ut_clear_dc': ('Temperatura de célula', 'Subtemperatura volta acima disto'),
    'board_derate_start_dc': ('Placa (balanceamento)', 'Começa a reduzir o balanceamento'),
    'board_derate_stop_dc': ('Placa (balanceamento)', 'Balanceamento chega a 0 %'),
    'board_cut_dc': ('Placa (balanceamento)', 'Corta o balanceamento da CSC'),
    'board_resume_dc': ('Placa (balanceamento)', 'Religa o balanceamento abaixo disto'),
    'bal_enable': ('Balanceamento', 'Balanceamento habilitado (0/1)'),
    'bal_start_mv': ('Balanceamento', 'Começa a balancear a célula acima de mín + isto'),
    'bal_stop_mv': ('Balanceamento', 'Para de balancear abaixo de mín + isto'),
    'bal_min_cell_mv': ('Balanceamento', 'Não balanceia se a menor célula estiver abaixo disto'),
    'bal_budget_mw': ('Balanceamento', 'Potência máxima de balanceamento por CSC'),
    'bal_max_groups': ('Balanceamento', 'Máximo de grupos balanceando ao mesmo tempo por CSC'),
    'cur_dis_max_a': ('Corrente', 'Corrente máxima de descarga'),
    'cur_chg_max_a': ('Corrente', 'Corrente máxima de carga'),
    'soc_cap_mah': ('SOC', 'Capacidade do grupo em paralelo (medida no ensaio)'),
    'soc_r0_uohm': ('SOC', 'Resistência de partida do grupo, a 25 °C'),
    'link_pct': ('Células', 'Fusible link aberto: resistência do grupo ÷ média que abre o SDC'),
    'soc_r1_uohm': ('SOC', 'R1 do grupo (queda rápida)'),
    'soc_tau1_ds': ('SOC', 'Tempo da queda rápida: τ1 = R1 × C1'),
    'soc_r2_uohm': ('SOC', 'R2 do grupo (queda lenta)'),
    'soc_tau2_ds': ('SOC', 'Tempo da queda lenta: τ2 = R2 × C2'),
}
DESC_PARAM.update({'ocv_%03d_mv' % s: ('Curva OCV', 'Tensão em repouso com %d %% de SOC (mais fácil pela aba Bateria)' % s)
                   for s in range(0, 101, 5)})

