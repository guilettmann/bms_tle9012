"""Aba Bateria: circuito equivalente clicavel, curva OCV e resposta a um pulso.

Na tela os valores sao de UMA celula, como saem do HPPC. O BMS usa o grupo em paralelo: a conversao
(capacidade x 3, resistencia / 3, tau igual) e feita aqui.
"""
import json
import re
import time

import numpy as np
import pyqtgraph as pg
from PySide6 import QtCore, QtGui, QtWidgets

import protocolo as P

PASSO_MS = 20                            # um comando por vez: o BMS responde cada um
NP = 3                                   # celulas em paralelo no grupo (P28A, 140S3P)
SOC21 = np.linspace(0, 100, 21)
NOMES_OCV = ['ocv_%03d_mv' % s for s in range(0, 101, 5)]
VERDE, AZUL, AZUL_ESC, CIANO, RISCO, ALERTA = '#3E8E5A', '#407E93', '#2F5F70', '#4FC3D6', '#A6413B', '#B3721E'
TEXTO, CINZA = '#373435', '#849196'


class Erro(Exception):
    """Mensagem pronta para mostrar."""


# =====================================================================================================
# Modelo
# =====================================================================================================
class Modelo:
    """Uma celula: resistencias em mohm, capacitores em F, capacidade em mAh, OCV em V (21 pontos)."""
    CAMPOS = ('cap', 'r0', 'r1', 'c1', 'r2', 'c2')
    FAIXA = {'cap': (334, 6666), 'r0': (1.5, 150), 'r1': (0, 150), 'r2': (0, 150), 'c1': (1, 1e6), 'c2': (1, 1e6)}

    def __init__(self):                  # os mesmos provisorios do cfg_soc.h (Zatta et al., Batteries 2024)
        self.cap, self.r0, self.r1, self.r2 = 2700.0, 17.31, 9.3, 10.2
        self.c1, self.c2 = 18.0 / 9.3e-3, 300.0 / 10.2e-3
        self.ocv = np.array([2540, 3183, 3324, 3426, 3488, 3531, 3572, 3615, 3653, 3689, 3725, 3783, 3834, 3878, 3919,
                             3968, 4025, 4065, 4084, 4105, 4172]) / 1000.0

    def tau(self, k):
        return getattr(self, 'r%d' % k) * 1e-3 * getattr(self, 'c%d' % k)

    def parametros(self):
        """{nome do parametro do BMS: valor bruto}, ja para o grupo."""
        p = {'soc_cap_mah': self.cap * NP, 'soc_r0_uohm': self.r0 * 1000 / NP}
        for k in (1, 2):
            p['soc_r%d_uohm' % k] = getattr(self, 'r%d' % k) * 1000 / NP
            p['soc_tau%d_ds' % k] = max(1, self.tau(k) * 10)
        p.update(zip(NOMES_OCV, self.ocv * 1000))
        return {n: int(round(v)) for n, v in p.items()}

    def de_parametros(self, v):
        self.cap, self.r0 = v['soc_cap_mah'] / NP, v['soc_r0_uohm'] * NP / 1000
        for k in (1, 2):
            r = v['soc_r%d_uohm' % k] * NP / 1000
            setattr(self, 'r%d' % k, r)
            if r > 0:
                setattr(self, 'c%d' % k, v['soc_tau%d_ds' % k] / 10 / (r * 1e-3))
        self.ocv = np.array([v[n] for n in NOMES_OCV]) / 1000.0

    def pulso(self, i, dur, soc, total):
        """Tensao da celula com i amperes por dur segundos, partindo do repouso. Solucao exata dos dois RC."""
        t = np.concatenate([[-0.05 * total, -1e-6], np.linspace(0, dur, 400), np.linspace(dur + 1e-6, total, 600)])
        on = (t >= 0) & (t <= dur)
        v = np.interp(soc - np.clip(t, 0, dur) * i / (self.cap * 3.6) * 100, SOC21, self.ocv) - on * i * self.r0 * 1e-3
        for k in (1, 2):
            r, tau = getattr(self, 'r%d' % k) * 1e-3, max(self.tau(k), 1e-3)
            sobe = i * r * (1 - np.exp(-np.clip(t, 0, dur) / tau))
            v -= sobe * np.exp(-np.clip(t - dur, 0, None) / tau)
        return t, v


def ordem_ocv(atual, novo):
    """Ordem de envio em que a curva continua crescente em todos os passos (o BMS recusa se nao for):
    primeiro os que sobem, de cima para baixo; depois os que descem, de baixo para cima."""
    n = len(novo)
    return [k for k in range(n - 1, -1, -1) if novo[k] > atual[k]] + [k for k in range(n) if novo[k] < atual[k]]


def ordena_envio(envios, lidos):
    """[(linha, id, valor)] da aba Parametros na ordem que o BMS aceita: nenhum passo quebra uma regra."""
    vals, falta, ordem = dict(lidos), _ordena_ocv(envios, lidos), []
    while falta:
        e = next((e for e in falta if P.regra_quebrada({**vals, e[1]: e[2]}) is None), falta[0])
        falta.remove(e)
        ordem.append(e)
        vals[e[1]] = e[2]
    return ordem


def _ordena_ocv(envios, lidos):
    ids = [p[0] for p in P.PARAMS if p[1] in NOMES_OCV]
    if any(i not in lidos for i in ids):
        return list(envios)
    por_id = {e[1]: e for e in envios}
    atual = [lidos[i] for i in ids]
    ordem = ordem_ocv(atual, [por_id[i][2] if i in por_id else a for i, a in zip(ids, atual)])
    return [e for e in envios if e[1] not in ids] + [por_id[ids[k]] for k in ordem]


# =====================================================================================================
# Arquivos
# =====================================================================================================
def _numero(s):
    try:
        return float(s.strip().replace(',', '.'))
    except ValueError:
        return None


def le_tabela(caminho):
    """(nomes das colunas em minusculas, matriz). Aceita ; tab ou virgula, e virgula decimal."""
    with open(caminho, 'rb') as f:
        b = f.read()
    try:
        txt = b.decode('utf-8-sig')
    except UnicodeDecodeError:
        txt = b.decode('cp1252', 'replace')
    linhas = [l for l in txt.splitlines() if l.strip() and not l.startswith('#')]
    if len(linhas) < 2:
        raise Erro('O arquivo está vazio.')
    sep = ';' if ';' in linhas[0] else '\t' if '\t' in linhas[0] else ','
    cel = [[c.strip().strip('"') for c in l.split(sep)] for l in linhas]
    cab = []
    if any(_numero(c) is None for c in cel[0]):
        cab = [c.lower() for c in cel.pop(0)]
    n = len(cab) or len(cel[0])
    dados = [[_numero(c) for c in l[:n]] for l in cel if len(l) >= n]
    dados = [l for l in dados if all(x is not None for x in l)]
    if len(dados) < 2:
        raise Erro('Não achei linhas com números. Use um CSV com uma coluna de SOC e as outras do lado.')
    return cab, np.array(dados, dtype=float)


def _coluna(cab, *padroes):
    for p in padroes:
        for k, c in enumerate(cab):
            if re.search(p, c):
                return k
    return None


def _soc_pct(x):
    return x * 100 if x.max() <= 1.5 else x


def curva_ocv(soc, v, base):
    """21 pontos a partir da curva medida. Devolve (ocv em V, aviso). base completa as pontas que faltarem."""
    soc, v = _soc_pct(soc), v / 1000 if np.median(v) > 100 else v
    if soc.min() < -1 or soc.max() > 101 or v.min() < 2.0 or v.max() > 4.5:
        raise Erro('Valores fora do esperado: o SOC tem de ir de 0 a 100 % e a tensão de 2,0 a 4,5 V, por célula.')
    u = np.unique(soc)
    if len(u) < 5:
        raise Erro('A curva tem só %d pontos de SOC. Preciso de pelo menos 5.' % len(u))
    m = np.array([v[soc == x].mean() for x in u])
    mv = np.interp(SOC21, u, m) * 1000
    aviso = ''
    lo, hi = u[0], u[-1]
    if lo > 0.5 or hi < 99.5:
        b = np.asarray(base) * 1000
        baixo, cima = SOC21 < lo, SOC21 > hi
        mv[baixo] = (b + m[0] * 1000 - np.interp(lo, SOC21, b))[baixo]
        mv[cima] = (b + m[-1] * 1000 - np.interp(hi, SOC21, b))[cima]
        aviso = 'O arquivo vai de %.0f a %.0f %%. Completei o resto com a forma da curva que estava na tela.' % (lo, hi)
    mv = np.clip(np.round(mv), 2000, 4500)
    certo = mv.copy()
    for k in range(1, 21):
        certo[k] = max(certo[k], certo[k - 1] + 1)
    if np.abs(certo - mv).max() > 5 or certo[-1] > 4500:
        k = int(np.abs(certo - mv).argmax())
        raise Erro('A tensão cai quando o SOC sobe, perto de %.0f %%. Confira o arquivo: a curva tem de ser crescente.' % SOC21[k])
    return certo / 1000, aviso


def tabela_rc(cab, d):
    """Tabela do HPPC -> {valor: coluna}, R em mohm e tau em s; None se o arquivo nao for uma."""
    ir0, ir1, ir2 = _coluna(cab, r'^r0', r'^rs', r'^ri\b'), _coluna(cab, r'^r1'), _coluna(cab, r'^r2')
    if ir0 is None:
        return None

    def em_mohm(k):
        c = cab[k]
        return d[:, k] * (1000 if 'mohm' not in c and 'mω' not in c and np.median(d[:, k]) < 0.5 else 1)
    val = {'r0': em_mohm(ir0)}
    for k, ir in ((1, ir1), (2, ir2)):
        if ir is None:
            continue
        r = val['r%d' % k] = em_mohm(ir)
        it, ic = _coluna(cab, r'^tau_?%d' % k, r'^τ%d' % k), _coluna(cab, r'^c%d' % k)
        if it is not None:
            val['tau%d' % k] = d[:, it]
        elif ic is not None:
            val['tau%d' % k] = r * 1e-3 * d[:, ic]
    return val


def temperaturas(cab, d):
    """Coluna de temperatura do ensaio e os valores dela. Com muitos valores e a medida do sensor, nao o ensaio: ignora."""
    it = _coluna(cab, r'^t_?°?c\b', r'^temp(?!o)', r'^t$') if cab else None
    vals = [] if it is None else sorted(set(d[:, it].tolist()))
    return (it, vals) if 1 <= len(vals) <= 8 else (None, [])


# =====================================================================================================
# Circuito clicavel
# =====================================================================================================
AJUDA = {
    'ocv': ('Curva OCV', 'Tensão da célula em repouso, para cada SOC. Clique para carregar o arquivo do ensaio.'),
    'cap': ('Capacidade', 'Quanta carga cabe na célula. Sai da descarga completa, em corrente baixa.'),
    'r0': ('R0', 'Queda na hora em que a corrente passa. No pulso: degrau de tensão ÷ corrente.'),
    'r1': ('R1', 'Queda que aparece em dezenas de segundos (ramo rápido).'),
    'c1': ('C1', 'Com o R1, diz quanto tempo essa queda leva: τ1 = R1 × C1.'),
    'r2': ('R2', 'Queda que leva minutos para aparecer e sumir (ramo lento).'),
    'c2': ('C2', 'Com o R2, diz quanto tempo essa queda leva: τ2 = R2 × C2.'),
}


class Circuito(QtWidgets.QWidget):
    clicado = QtCore.Signal(str)
    W, H = 900.0, 300.0
    # centro x, centro y, largura, altura da area clicavel
    AREAS = {'ocv': (95, 150, 110, 70), 'cap': (180, 232, 150, 48), 'r0': (265, 78, 130, 72), 'r1': (455, 40, 130, 60),
             'c1': (455, 150, 130, 76), 'r2': (665, 40, 130, 60), 'c2': (665, 150, 130, 76)}

    def __init__(self, modelo):
        super().__init__()
        self.m, self.sobre = modelo, None
        self.setMouseTracking(True)
        self.setMinimumHeight(250)

    def _escala(self):
        e = min(self.width() / self.W, self.height() / self.H)
        return e, (self.width() - self.W * e) / 2, (self.height() - self.H * e) / 2

    def _em(self, pos):
        e, dx, dy = self._escala()
        x, y = (pos.x() - dx) / e, (pos.y() - dy) / e
        for n, (cx, cy, w, h) in self.AREAS.items():
            if abs(x - cx) <= w / 2 and abs(y - cy) <= h / 2:
                return n
        return None

    def mouseMoveEvent(self, ev):
        n = self._em(ev.position())
        if n != self.sobre:
            self.sobre = n
            self.setCursor(QtCore.Qt.PointingHandCursor if n else QtCore.Qt.ArrowCursor)
            self.setToolTip('%s: %s' % AJUDA[n] if n else '')
            self.update()

    def leaveEvent(self, ev):
        self.sobre = None
        self.update()

    def mouseReleaseEvent(self, ev):
        n = self._em(ev.position())
        if n and ev.button() == QtCore.Qt.LeftButton:
            self.clicado.emit(n)

    def paintEvent(self, ev):
        m, q = self.m, QtGui.QPainter(self)
        q.setRenderHint(QtGui.QPainter.Antialiasing)
        e, dx, dy = self._escala()
        q.translate(dx, dy)
        q.scale(e, e)
        branco, contorno = QtGui.QColor('white'), QtGui.QPen(QtGui.QColor(AZUL_ESC), 2.2)
        fio = QtGui.QPen(QtGui.QColor(TEXTO), 2.2)
        f1, f2 = QtGui.QFont(self.font()), QtGui.QFont(self.font())
        f1.setPixelSize(15)
        f1.setBold(True)
        f2.setPixelSize(15)

        def linha(*p):
            q.setPen(fio)
            q.drawPolyline(QtGui.QPolygonF([QtCore.QPointF(*x) for x in p]))

        def texto(x, y, s, fonte, cor):
            q.setFont(fonte)
            q.setPen(QtGui.QColor(cor))
            q.drawText(QtCore.QRectF(x - 90, y - 11, 180, 22), QtCore.Qt.AlignCenter, s)

        def resistor(cx, cy, nome):
            q.setPen(contorno)
            q.setBrush(branco)
            q.drawRect(QtCore.QRectF(cx - 34, cy - 10, 68, 20))
            texto(cx, cy, nome.upper(), f1, AZUL_ESC)

        if self.sobre:
            cx, cy, w, h = self.AREAS[self.sobre]
            q.setPen(QtGui.QPen(QtGui.QColor(CIANO), 1.5))
            q.setBrush(QtGui.QColor(79, 195, 214, 40))
            q.drawRoundedRect(QtCore.QRectF(cx - w / 2, cy - h / 2, w, h), 6, 6)

        # fio de cima (y = 80), com cada RC em paralelo entre y = 50 e y = 130; volta por baixo (y = 285)
        linha((95, 117), (95, 80), (231, 80))
        linha((299, 80), (385, 80))
        linha((525, 80), (595, 80))
        linha((735, 80), (850, 80))
        linha((95, 183), (95, 285), (850, 285))
        for x0 in (455, 665):
            linha((x0 - 34, 50), (x0 - 70, 50), (x0 - 70, 130), (x0 - 6, 130))
            linha((x0 + 34, 50), (x0 + 70, 50), (x0 + 70, 130), (x0 + 6, 130))
            q.setPen(QtGui.QPen(QtGui.QColor(AZUL_ESC), 3.5))
            for s in (-6, 6):
                q.drawLine(QtCore.QPointF(x0 + s, 115), QtCore.QPointF(x0 + s, 145))
        resistor(265, 80, 'r0')
        resistor(455, 50, 'r1')
        resistor(665, 50, 'r2')
        q.setPen(contorno)
        q.setBrush(branco)
        q.drawEllipse(QtCore.QPointF(95, 150), 33, 33)
        texto(95, 150, 'OCV', f1, AZUL_ESC)
        q.setPen(fio)
        q.setBrush(branco)
        for y in (80, 285):
            q.drawEllipse(QtCore.QPointF(856, y), 6, 6)
        texto(880, 80, '+', f1, TEXTO)
        texto(880, 285, '−', f1, TEXTO)
        texto(845, 182, 'V da célula', f2, CINZA)
        # valores
        texto(265, 104, '%.2f mΩ' % m.r0, f2, TEXTO)
        for k, x in ((1, 455), (2, 665)):
            texto(x, 24, '%.2f mΩ' % getattr(m, 'r%d' % k), f2, TEXTO)
            texto(x, 158, 'C%d' % k, f1, AZUL_ESC)
            texto(x, 177, '%.0f F' % getattr(m, 'c%d' % k), f2, TEXTO)
            texto(x, 206, 'τ%d = %.1f s' % (k, m.tau(k)), f2, CINZA)
        texto(180, 222, 'Capacidade', f1, AZUL_ESC)
        texto(180, 242, '%.0f mAh' % m.cap, f2, TEXTO)
        q.end()


def _spin(v, mn, mx, dec, un):
    s = QtWidgets.QDoubleSpinBox()
    s.setDecimals(dec)
    s.setRange(mn, mx)
    s.setSuffix(' ' + un)
    s.setValue(v)
    return s


def _sem_eco(s, v):
    s.blockSignals(True)
    s.setValue(v)
    s.blockSignals(False)


class DialogoValor(QtWidgets.QDialog):
    """Valor de um componente. Nos capacitores, da para digitar o C ou o tau."""

    def __init__(self, pai, m, nome):
        super().__init__(pai)
        tit, ajuda = AJUDA[nome]
        self.setWindowTitle(tit)
        f = QtWidgets.QFormLayout(self)
        lb = QtWidgets.QLabel(ajuda)
        lb.setWordWrap(True)
        lb.setMinimumWidth(340)
        f.addRow(lb)
        un, dec = ('mAh', 0) if nome == 'cap' else ('F', 0) if nome[0] == 'c' else ('mΩ', 2)
        self.sp = _spin(getattr(m, nome), *Modelo.FAIXA[nome], dec, un)
        f.addRow('Uma célula', self.sp)
        if nome in ('c1', 'c2'):
            r = getattr(m, 'r' + nome[1]) * 1e-3
            if r > 0:
                self.tau = _spin(getattr(m, nome) * r, 0.1, 6000 if nome == 'c2' else 600, 1, 's')
                f.addRow('ou o tempo τ%s' % nome[1], self.tau)
                self.tau.valueChanged.connect(lambda x: _sem_eco(self.sp, x / r))
                self.sp.valueChanged.connect(lambda x: _sem_eco(self.tau, x * r))
        else:
            grupo = QtWidgets.QLabel()
            grupo.setStyleSheet('color:%s' % CINZA)

            def mostra(x):
                grupo.setText('No grupo de %d em paralelo: %s' % (
                    NP, '%.0f mAh' % (x * NP) if nome == 'cap' else '%.2f mΩ' % (x / NP)))
            self.sp.valueChanged.connect(mostra)
            mostra(self.sp.value())
            f.addRow(grupo)
        bt = QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.Ok | QtWidgets.QDialogButtonBox.Cancel)
        bt.button(QtWidgets.QDialogButtonBox.Cancel).setText('Cancelar')
        bt.accepted.connect(self.accept)
        bt.rejected.connect(self.reject)
        f.addRow(bt)
        self.sp.selectAll()


# =====================================================================================================
# A aba
# =====================================================================================================
class AbaBateria(QtWidgets.QWidget):
    """janela: a Janela principal (envia, params_val, bus, gravando, ler_parametros, salvar_parametros)."""

    def __init__(self, janela):
        super().__init__()
        self.j, self.m = janela, Modelo()
        self.medidos = None                        # pontos do arquivo carregado
        self.tocado = False                        # o usuario mexeu: nao sobrescrever com o que vier do BMS
        self._envio = None
        self.ids = {p[1]: p[0] for p in P.PARAMS}
        v = QtWidgets.QVBoxLayout(self)
        v.addWidget(QtWidgets.QLabel('Modelo de <b>uma célula</b>. Clique num componente para mudar o valor, ou carregue '
                                     'os arquivos do ensaio.'))
        self.circ = Circuito(self.m)
        self.circ.clicado.connect(self.clique)
        v.addWidget(self.circ, 5)
        h = QtWidgets.QHBoxLayout()
        self.g_ocv = self._grafico('Curva OCV', 'SOC (%)', 'Tensão (V)')
        self.g_ocv.addLegend(offset=(-10, -10))
        self.c_bms = self.g_ocv.plot(pen=pg.mkPen(CINZA, width=2, style=QtCore.Qt.DashLine), name='No BMS')
        self.c_med = self.g_ocv.plot(pen=None, symbol='o', symbolSize=6, symbolBrush=ALERTA, symbolPen=None, name='Arquivo')
        self.c_ocv = self.g_ocv.plot(pen=pg.mkPen(AZUL, width=2), name='Na tela')
        h.addWidget(self.g_ocv, 1)
        dir_ = QtWidgets.QVBoxLayout()
        self.g_pul = self._grafico('Resposta a um pulso de descarga', 'Tempo (s)', 'Tensão (V)')
        self.c_pul = self.g_pul.plot(pen=pg.mkPen(RISCO, width=2))
        dir_.addWidget(self.g_pul, 1)
        hp = QtWidgets.QHBoxLayout()
        self.sp_i = _spin(10, 0.5, 35, 1, 'A')
        self.sp_t = _spin(10, 0.1, 600, 1, 's')
        self.sp_s = _spin(50, 1, 100, 0, '%')
        for tx, s in (('Corrente', self.sp_i), ('Duração', self.sp_t), ('SOC', self.sp_s)):
            hp.addWidget(QtWidgets.QLabel(tx))
            hp.addWidget(s)
            s.valueChanged.connect(self.desenha)
        hp.addStretch()
        dir_.addLayout(hp)
        h.addLayout(dir_, 1)
        v.addLayout(h, 6)
        self.lb = QtWidgets.QLabel()
        self.lb.setWordWrap(True)
        v.addWidget(self.lb)
        hb = QtWidgets.QHBoxLayout()
        for txt, fn in (('Carregar arquivo do ensaio', self.carregar), ('Abrir modelo', self.abrir), ('Salvar modelo', self.salvar),
                        ('Ler do BMS', self.ler), ('Enviar ao BMS', self.enviar), ('Salvar na flash', janela.salvar_parametros),
                        ('Recomeçar SOC', self.recomecar)):
            b = QtWidgets.QPushButton(txt)
            b.clicked.connect(lambda _=False, fn=fn: fn())
            hb.addWidget(b)
        v.addLayout(hb)
        self.desenha()

    @staticmethod
    def _grafico(tit, x, y):
        g = pg.PlotWidget(title=tit)
        g.setLabel('bottom', x)
        g.setLabel('left', y)
        g.showGrid(x=True, y=True, alpha=0.2)
        return g

    # ------------------------------------------------------------------ tela
    def desenha(self, *_):
        self.circ.update()
        self.c_ocv.setData(SOC21, self.m.ocv)
        self.c_med.setData(*(self.medidos if self.medidos is not None else ([], [])))
        dur = self.sp_t.value()
        self.c_pul.setData(*self.m.pulso(self.sp_i.value(), dur, self.sp_s.value(), dur + max(60.0, 3 * dur)))
        self.compara()

    def no_bms(self):
        """Parametros do modelo lidos do BMS, ou None se faltar algum (nao leu, ou firmware antigo)."""
        v = {n: self.j.params_val.get(self.ids[n]) for n in self.m.parametros()}
        return None if any(x is None for x in v.values()) else v

    def diferentes(self, v):
        """R e tau do grupo sao arredondados na conversao: 1 unidade nao conta como diferenca."""
        return [n for n, x in self.m.parametros().items() if abs(x - v[n]) > (1 if n.endswith(('_uohm', '_ds')) else 0)]

    def compara(self):
        if self._envio:
            return
        v = self.no_bms() if self.j.bus is not None else None
        if self.j.bus is None:
            txt, cor = 'Desconectado: dá para montar o modelo, salvar num arquivo e enviar ao BMS depois.', CINZA
        elif v is None:
            txt, cor = 'O BMS ainda não mandou o modelo dele. Clique em "Ler do BMS". Precisa do firmware 2.3.0 ou mais novo.', ALERTA
        else:
            n = len(self.diferentes(v))
            txt, cor = ('O BMS está usando o modelo da tela.', VERDE) if n == 0 else (
                'O modelo da tela é diferente do que está no BMS (valores diferentes: %d). Clique em "Enviar ao BMS".' % n, ALERTA)
        if v:
            self.c_bms.setData(SOC21, np.array([v[n] for n in NOMES_OCV]) / 1000.0)
        else:
            self.c_bms.setData([], [])
        self._diz(txt, cor)

    def _diz(self, txt, cor):
        self.lb.setText(txt)
        self.lb.setStyleSheet('color:%s;font-weight:600' % cor)

    def atualiza(self):
        """Chamado pela janela a cada 200 ms."""
        if self._envio:
            return
        if not self.tocado and self.j.bus is not None:
            v = self.no_bms()
            if v and self.diferentes(v):
                self.m.de_parametros(v)
                self.desenha()
        if self.isVisible():
            self.compara()

    def showEvent(self, ev):
        super().showEvent(ev)
        self.compara()

    def mudou(self):
        self.tocado = True
        self.desenha()

    # ------------------------------------------------------------------ edicao
    def clique(self, nome):
        if self._envio:
            return
        if nome == 'ocv':
            self.carregar()
            return
        d = DialogoValor(self, self.m, nome)
        if d.exec() == QtWidgets.QDialog.Accepted:
            setattr(self.m, nome, d.sp.value())
            self.mudou()

    def _falha(self, tit, e):
        QtWidgets.QMessageBox.warning(self, tit, str(e))

    def carregar(self):
        nome, _ = QtWidgets.QFileDialog.getOpenFileName(self, 'Arquivo do ensaio (curva OCV ou tabela do HPPC)', '', 'Tabelas (*.csv *.txt)')
        if nome:
            try:
                msg = self.carrega_arquivo(nome)
            except (OSError, Erro) as e:
                self._falha('Não deu para usar o arquivo', e)
                return
            QtWidgets.QMessageBox.information(self, 'Arquivo carregado', msg + '\n\nConfira na tela antes de enviar ao BMS.')

    def _qual_temperatura(self, temps):
        perto = int(np.argmin([abs(t - 25) for t in temps]))
        op = ['%g °C' % t for t in temps]
        s, ok = QtWidgets.QInputDialog.getItem(self, 'Temperatura', 'O arquivo tem mais de uma temperatura. Usar qual?', op, perto, False)
        if not ok:
            raise Erro('Nada foi mudado.')
        return temps[op.index(s)]

    def carrega_arquivo(self, nome):
        cab, d = le_tabela(nome)
        if d.shape[1] < 2:
            raise Erro('O arquivo só tem uma coluna.')
        rc = tabela_rc(cab, d) if cab else None
        iocv = (_coluna(cab, r'ocv') if rc else _coluna(cab, r'ocv', r'^v', r'tens')) if cab else 1
        if rc is None and iocv is None:
            raise Erro('Não reconheci as colunas. Curva: SOC e OCV. HPPC: SOC, R0 (ou Rs), R1, C1 (ou tau1), R2, C2 (ou tau2).')
        partes, t, val, novo, linhas = [], None, {}, None, np.ones(len(d), bool)
        it, temps = temperaturas(cab, d)
        if temps:
            t = self._qual_temperatura(temps) if len(temps) > 1 else temps[0]
            linhas = d[:, it] == t
        if rc:
            val, n = {c: float(x[linhas].mean()) for c, x in rc.items()}, int(linhas.sum())
            for c, x in val.items():
                mn, mx = Modelo.FAIXA.get(c, (0.1, 600 if c == 'tau1' else 6000))
                if not mn <= x <= mx:
                    raise Erro('%s deu %.3g %s, fora de %g a %g. Confira a unidade da coluna.' % (
                        c.upper(), x, 's' if c.startswith('tau') else 'mΩ', mn, mx))
        if iocv is not None:
            isoc = _coluna(cab, r'soc') if cab else 0
            if isoc is None:
                raise Erro('Não achei a coluna de SOC.')
            s, v = d[linhas, isoc], d[linhas, iocv]
            novo, aviso = curva_ocv(s, v, self.m.ocv)
            partes.append('Curva OCV com %d pontos.%s' % (len(s), ' ' + aviso if aviso else ''))
        # so muda a tela depois de conferir tudo
        if novo is not None:
            self.m.ocv = novo
            self.medidos = (_soc_pct(s), v / 1000 if np.median(v) > 100 else v)
        if val:
            for r in ('r0', 'r1', 'r2'):
                if r in val:
                    setattr(self.m, r, val[r])
            for k in (1, 2):
                if 'tau%d' % k in val and getattr(self.m, 'r%d' % k) > 0:
                    setattr(self.m, 'c%d' % k, val['tau%d' % k] / (getattr(self.m, 'r%d' % k) * 1e-3))
            partes.append('R e C: média de %d pontos de SOC%s.' % (n, '' if t is None else ' a %g °C' % t))
        self.mudou()
        return '\n'.join(partes)

    def salvar(self):
        nome, _ = QtWidgets.QFileDialog.getSaveFileName(self, 'Salvar modelo', time.strftime('modelo_celula_%Y%m%d.json'), 'Modelo (*.json)')
        if nome:
            d = {c: getattr(self.m, c) for c in Modelo.CAMPOS}
            d.update(unidades='uma celula: mAh, mohm, F, V', soc_pct=SOC21.tolist(), ocv=[round(float(x), 4) for x in self.m.ocv])
            try:
                with open(nome, 'w', encoding='utf-8') as f:
                    json.dump(d, f, indent=1)
            except OSError as e:
                self._falha('Não deu para salvar', e)

    def abrir(self):
        nome, _ = QtWidgets.QFileDialog.getOpenFileName(self, 'Abrir modelo', '', 'Modelo (*.json)')
        if not nome:
            return
        try:
            with open(nome, encoding='utf-8') as f:
                d = json.load(f)
            val = {c: float(d[c]) for c in Modelo.CAMPOS}
            for c, x in val.items():
                if not Modelo.FAIXA[c][0] <= x <= Modelo.FAIXA[c][1]:
                    raise Erro('%s = %g está fora da faixa.' % (c.upper(), x))
            ocv, _ = curva_ocv(np.array(d['soc_pct'], float), np.array(d['ocv'], float), self.m.ocv)
        except (OSError, ValueError, KeyError, TypeError, Erro) as e:
            self._falha('Não deu para abrir o modelo', e if isinstance(e, Erro) else 'O arquivo não é um modelo salvo por esta tela.')
            return
        for c, x in val.items():
            setattr(self.m, c, x)
        self.m.ocv, self.medidos = ocv, None
        self.mudou()

    # ------------------------------------------------------------------ BMS
    def ler(self):
        if self.j.bus is None or self.j.gravando or self._envio:
            self._falha('Ler do BMS', 'Conecte ao BMS primeiro.' if self.j.bus is None else 'Espere terminar o que está em andamento.')
            return
        self.tocado, self.medidos = False, None
        self.j.ler_parametros()

    def enviar(self):
        if self._envio:
            return
        if self.j.bus is None or self.j.gravando:
            self._falha('Enviar ao BMS', 'Conecte ao BMS primeiro.')
            return
        if self.no_bms() is None:
            self._falha('Enviar ao BMS', 'Ainda não li o modelo que está no BMS. Clique em "Ler do BMS" e tente de novo.\n\n'
                        'Se continuar, o firmware da placa é antigo: precisa do 2.3.0 ou mais novo.')
            return
        faixa = {p[1]: (p[4], p[5]) for p in P.PARAMS}
        alvo = self.m.parametros()
        for n, x in alvo.items():
            mn, mx = faixa[n]
            if not mn <= x <= mx:
                un, esc = P.unidade_parametro(n)
                self._falha('Enviar ao BMS', '%s: no grupo ficou %g %s, e o BMS aceita de %g a %g.' % (
                    P.DESC_PARAM.get(n, ('', n))[1], x / esc, un, mn / esc, mx / esc))
                return
        self._envio = dict(tentativa=0, alvo=alvo)
        self._diz('Enviando ao BMS...', AZUL)
        self._pede(alvo, 0)                        # le de novo: a placa pode ter reiniciado desde a ultima leitura

    def _pede(self, nomes, ini):
        """Esquece e le de novo estes parametros a partir de ini ms; depois chama _rodada."""
        for k, n in enumerate(nomes):
            self.j.params_val.pop(self.ids[n], None)
            QtCore.QTimer.singleShot(ini + PASSO_MS * k, lambda i=self.ids[n]: self.j.envia(P.cmd_param_get(i)))
        QtCore.QTimer.singleShot(ini + PASSO_MS * len(nomes) + 500, self._rodada)

    def _rodada(self):
        """Manda o que falta, le de volta e confere. Quadro perdido: repete, ate 4 vezes."""
        e = self._envio
        if self.j.bus is None:
            self._envio = None
            self._diz('A conexão caiu no meio do envio. Conecte e envie de novo.', RISCO)
            return
        v = {n: self.j.params_val.get(self.ids[n]) for n in e['alvo']}
        mudos = [n for n in v if v[n] is None]
        falta = [n for n, x in e['alvo'].items() if v[n] != x]
        if not falta:
            self._envio, self.tocado = None, False
            self.compara()
            QtWidgets.QMessageBox.information(self, 'Enviar ao BMS', 'O BMS recebeu o modelo e já está usando.\n\n'
                'Falta "Salvar na flash", senão ele esquece ao desligar. Com o pack parado, use também "Recomeçar SOC".')
            return
        if e['tentativa'] == 5:
            self._envio = None
            QtWidgets.QMessageBox.warning(self, 'Enviar ao BMS', 'O BMS não confirmou todos os valores (faltam %d), então ele '
                'pode estar com uma mistura do modelo antigo e do novo. Envie de novo antes de salvar na flash.' % len(falta))
            return
        e['tentativa'] += 1
        if mudos:                                  # sem saber a curva atual nao da para ordenar
            self._pede(mudos, 0)
            return
        self._diz('Enviando ao BMS (faltam %d valores)...' % len(falta), AZUL)
        ordem = [n for n in falta if n not in NOMES_OCV]
        ordem += [NOMES_OCV[k] for k in ordem_ocv([v[n] for n in NOMES_OCV], [e['alvo'][n] for n in NOMES_OCV])]
        for k, n in enumerate(ordem):
            QtCore.QTimer.singleShot(PASSO_MS * k, lambda i=self.ids[n], x=e['alvo'][n]: self.j.envia(P.cmd_param_set(i, x)))
        self._pede(falta, PASSO_MS * len(ordem) + 50)

    def recomecar(self):
        if self.j.bus is None:
            self._falha('Recomeçar SOC', 'Conecte ao BMS primeiro.')
        elif QtWidgets.QMessageBox.question(self, 'Recomeçar SOC', 'O BMS vai calcular o SOC de novo pela tensão. Só dá certo com o pack '
                                            'parado há pelo menos 30 minutos.\n\nRecomeçar?') == QtWidgets.QMessageBox.Yes:
            self.j.envia(P.cmd(P.CMD_SOC_RESTART))
