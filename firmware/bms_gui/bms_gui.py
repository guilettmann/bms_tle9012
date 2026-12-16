"""Interface do BMS AMP 227 (AMPERA): dados ao vivo pela CAN (Ixxat ou simulador), falhas,
balanceamento, parametros e comandos.

Uso:  python bms_gui.py          (ou  python bms_gui.py --sim  para abrir ja no simulador)
Fonte: coloque os arquivos da Gotham (.otf/.ttf) na pasta fontes/ (do lado do .exe, no executavel).
Sem eles, usa Segoe UI.
"""
import csv
import glob
import os
import queue
import sys
import threading
import time

import numpy as np
import can
import pyqtgraph as pg
from PySide6 import QtCore, QtGui, QtWidgets

import bateria as B
import gravador as G
import protocolo as P

# No executavel (PyInstaller) os arquivos embutidos ficam em sys._MEIPASS; a pasta fontes/
# pode ficar do lado do .exe (a Gotham e paga e nao vai embutida).
CONGELADO = getattr(sys, 'frozen', False)
AQUI = getattr(sys, '_MEIPASS', os.path.dirname(os.path.abspath(__file__)))
PASTA_EXE = os.path.dirname(sys.executable) if CONGELADO else AQUI

# --- identidade AMPERA (mesmas cores do padrao de relatorio e do logo) ---
AZUL, AZUL_ESC, CIANO = '#407E93', '#2F5F70', '#4FC3D6'
OK, RISCO, ALERTA = '#3E8E5A', '#A6413B', '#B3721E'
TEXTO, CINZA, LINHA, FUNDO = '#373435', '#849196', '#DDE3E6', '#F4F7F8'
ROXO = '#7B4FA0'          # balanceando (destaque, fora da paleta de estado)

pg.setConfigOptions(antialias=True, background='w', foreground=TEXTO)

INTERFACES = [('Ixxat', 'ixxat', '0'), ('Simulador (sem placa)', 'simulador', 'bms_sim'),
              ('PCAN', 'pcan', 'PCAN_USBBUS1'), ('Kvaser', 'kvaser', '0'), ('slcan / CANable', 'slcan', 'COM3')]


def carrega_fonte():
    """Gotham se estiver em fontes/, senao Segoe UI."""
    familias = []
    arquivos = glob.glob(os.path.join(AQUI, 'fontes', '*.[ot]tf')) + glob.glob(os.path.join(PASTA_EXE, 'fontes', '*.[ot]tf'))
    for f in sorted(set(arquivos)):
        fid = QtGui.QFontDatabase.addApplicationFont(f)
        familias += QtGui.QFontDatabase.applicationFontFamilies(fid)
    got = [f for f in familias if 'gotham' in f.lower()]
    return (sorted(got, key=len)[0] if got else 'Segoe UI'), bool(got)


ESTILO = """
QWidget { color: %(TEXTO)s; font-family: "%(FONTE)s"; font-size: 10pt; }
QMainWindow, QTabWidget::pane { background: white; }
QTabWidget::pane { border: 1px solid %(LINHA)s; border-top: 3px solid %(AZUL)s; }
QTabBar::tab { background: %(FUNDO)s; border: 1px solid %(LINHA)s; padding: 7px 16px; margin-right: 2px; color: %(AZUL_ESC)s; }
QTabBar::tab:selected { background: %(AZUL)s; color: white; border-color: %(AZUL)s; font-weight: 600; }
QPushButton { background: %(AZUL)s; color: white; border: none; border-radius: 4px; padding: 7px 14px; font-weight: 600; }
QPushButton:hover { background: %(AZUL_ESC)s; }
QPushButton:checked { background: %(RISCO)s; }
QPushButton:disabled { background: %(LINHA)s; color: %(CINZA)s; }
QComboBox, QLineEdit { border: 1px solid %(LINHA)s; border-radius: 3px; padding: 4px 6px; background: white; }
QHeaderView::section { background: %(AZUL)s; color: white; padding: 5px; border: none; border-right: 1px solid %(AZUL_ESC)s; font-weight: 600; }
QTableWidget { gridline-color: %(LINHA)s; border: 1px solid %(LINHA)s; alternate-background-color: %(FUNDO)s; }
QPlainTextEdit { border: 1px solid %(LINHA)s; }
QLabel#titulo_secao { color: %(AZUL_ESC)s; font-weight: 700; font-size: 11pt; padding-top: 6px; }
QStatusBar { background: %(FUNDO)s; color: %(CINZA)s; }
"""


# =====================================================================================================
# Leitura do barramento numa thread
# =====================================================================================================
class Leitor(threading.Thread):
    def __init__(self, bus, estado):
        super().__init__(daemon=True)
        self.bus, self.estado = bus, estado
        self.parar = threading.Event()
        self.erro = None          # fatal: a leitura parou
        self.linha = (0.0, '')    # ultimo erro de barramento (instante, texto): a leitura continua
        self._t_rearme = 0.0
        self.uds = queue.Queue()  # respostas do bootloader (gravacao)

    # Textos do python-can para erro de LINHA (fio solto, sem terminacao, baud rate errado).
    # O driver da Ixxat levanta excecao neles, mas o adaptador continua funcionando.
    LINHA = ('Error warning limit', 'Bus off', 'Bus coupling', 'Data overrun')

    def _rearma(self):
        """Bus-off: o controlador do Ixxat fica parado ate ser reiniciado. No maximo 1 vez por segundo."""
        if time.time() - self._t_rearme < 1.0 or self.bus.state != can.BusState.ERROR:
            return
        self._t_rearme = time.time()
        interno = getattr(self.bus, 'bus', self.bus)
        h = getattr(interno, '_control_handle', None)
        if h is not None:
            lib = sys.modules[type(interno).__module__]._canlib
            lib.canControlStart(h, 0)
            lib.canControlStart(h, 1)

    def run(self):
        while not self.parar.is_set():
            try:
                m = self.bus.recv(timeout=0.05)
            except Exception as e:
                if str(e).startswith(self.LINHA):
                    self.linha = (time.time(), str(e))
                    try:
                        self._rearma()
                    except Exception as e2:
                        self.erro = str(e2)
                        return
                    continue
                self.erro = str(e)          # adaptador arrancado, driver caiu...
                return
            if m is None or m.is_error_frame or m.is_extended_id:
                continue
            if m.arbitration_id == G.ID_RESP:
                if len(m.data) == 8:
                    self.uds.put(bytes(m.data))
            else:
                self.estado.processa(m.arbitration_id, m.data, time.time())


# =====================================================================================================
# Widgets pequenos
# =====================================================================================================
def secao(txt):
    lb = QtWidgets.QLabel(txt)
    lb.setObjectName('titulo_secao')
    return lb


class Cartao(QtWidgets.QFrame):
    """Numero grande com titulo e faixa azul na esquerda."""

    def __init__(self, titulo, unidade=''):
        super().__init__()
        self.setStyleSheet('QFrame{background:%s;border:none;border-left:4px solid %s;border-radius:0}' % (FUNDO, AZUL))
        lay = QtWidgets.QVBoxLayout(self)
        lay.setContentsMargins(12, 6, 10, 6)
        self.t = QtWidgets.QLabel(titulo.upper())
        self.t.setStyleSheet('color:%s;font-size:8pt;font-weight:600;border:none;letter-spacing:1px' % CINZA)
        self.v = QtWidgets.QLabel('—')
        self.sub = QtWidgets.QLabel('')
        self.sub.setStyleSheet('color:%s;font-size:8pt;border:none' % CINZA)
        self.unidade = unidade
        for w in (self.t, self.v, self.sub):
            lay.addWidget(w)
        self.set(None)

    def set(self, valor, fmt='%.2f', cor=None, sub=''):
        if valor is None or (isinstance(valor, float) and np.isnan(valor)):
            self.v.setText('—')
        elif isinstance(valor, str):
            self.v.setText(valor)
        else:
            self.v.setText((fmt % valor) + (' ' + self.unidade if self.unidade else ''))
        self.v.setStyleSheet('font-size:20pt;font-weight:700;border:none;color:%s' % (cor or AZUL_ESC))
        self.sub.setText(sub)


class Lampada(QtWidgets.QLabel):
    def __init__(self, texto):
        super().__init__(texto)
        self.setAlignment(QtCore.Qt.AlignCenter)
        self.setMinimumWidth(110)
        self.set(None)

    def set(self, ok, texto=None, cor=None):
        if texto:
            self.setText(texto)
        c = cor or (CINZA if ok is None else (OK if ok else RISCO))
        self.setStyleSheet('background:%s;color:white;font-weight:700;border-radius:3px;padding:7px;font-size:9pt' % c)


class GraficoBarras(pg.PlotWidget):
    """Barras com cor por valor, separadores por slave e leitura ao passar o mouse."""

    def __init__(self, unidade):
        super().__init__()
        self.unidade = unidade
        self.showGrid(y=True, alpha=0.2)
        self.setMouseEnabled(x=False, y=False)
        self.hideButtons()
        self.barras = pg.BarGraphItem(x=[], height=[], width=0.8, brushes=[])
        self.addItem(self.barras)
        self.linhas, self.separadores = [], []
        self.dica = pg.TextItem(anchor=(0, 1), color=TEXTO, fill=pg.mkBrush(255, 255, 255, 230), border=pg.mkPen(LINHA))
        self.addItem(self.dica)
        self.dica.hide()
        self.rotulos, self.valores = [], np.zeros(0)
        self._geo = None
        self._lims = None
        self.scene().sigMouseMoved.connect(self._mouse)

    def set_limites(self, lims):
        if lims == self._lims:
            return
        self._lims = lims
        for l in self.linhas:
            self.removeItem(l)
        self.linhas = []
        for y, cor, txt in lims:
            ln = pg.InfiniteLine(pos=y, angle=0, pen=pg.mkPen(cor, width=1, style=QtCore.Qt.DashLine),
                                 label=txt, labelOpts={'position': 0.02, 'color': cor, 'anchors': [(0, 1), (0, 1)]})
            self.addItem(ln)
            self.linhas.append(ln)

    def set_grupos(self, chave, tamanho, n, nomes):
        if chave == self._geo:
            return
        self._geo = chave
        for s in self.separadores:
            self.removeItem(s)
        self.separadores = []
        if tamanho <= 0:
            return
        for k in range(tamanho, n, tamanho):
            s = pg.InfiniteLine(pos=k - 0.5, angle=90, pen=pg.mkPen(CINZA, width=1))
            self.addItem(s)
            self.separadores.append(s)
        self.getAxis('bottom').setTicks([[((k + 0.5) * tamanho - 0.5, nm) for k, nm in enumerate(nomes)], []])

    def atualiza(self, valores, cores, rotulos, y0, faixa, contorno=None):
        self.valores, self.rotulos = valores, rotulos
        alt = np.where(np.isnan(valores), (faixa[0] - y0) + 0.08 * (faixa[1] - faixa[0]), valores - y0)
        pens = [pg.mkPen(c, width=3) if c else pg.mkPen(None) for c in (contorno or [None] * len(valores))]
        self.barras.setOpts(x=np.arange(len(valores)), height=alt, y0=y0, width=0.8,
                            brushes=[pg.mkBrush(c) for c in cores], pens=pens)
        self.setXRange(-0.7, len(valores) - 0.3, padding=0)
        self.setYRange(*faixa, padding=0)

    def _mouse(self, pos):
        if not len(self.valores) or not self.sceneBoundingRect().contains(pos):
            self.dica.hide()
            return
        p = self.plotItem.vb.mapSceneToView(pos)
        i = int(round(p.x()))
        if 0 <= i < len(self.valores):
            v = self.valores[i]
            val = 'sem leitura' if np.isnan(v) else ('%.3f V' % v if self.unidade == 'V' else '%.2f mΩ' % v if self.unidade == 'mΩ' else '%.1f %s' % (v, self.unidade))
            self.dica.setText('%s\n%s' % (self.rotulos[i] if i < len(self.rotulos) else '#%d' % i, val))
            self.dica.setPos(p.x(), p.y())
            self.dica.show()
        else:
            self.dica.hide()


def item(txt, cor=None, fundo=None, negrito=False, centro=False):
    it = QtWidgets.QTableWidgetItem(txt)
    it.setFlags(it.flags() & ~QtCore.Qt.ItemIsEditable)
    if cor:
        it.setForeground(QtGui.QColor(cor))
    if fundo:
        it.setBackground(QtGui.QColor(fundo))
    if negrito:
        f = it.font()
        f.setBold(True)
        it.setFont(f)
    if centro:
        it.setTextAlignment(QtCore.Qt.AlignCenter)
    return it


def tabela(colunas, estica=None):
    t = QtWidgets.QTableWidget(0, len(colunas))
    t.setHorizontalHeaderLabels(colunas)
    t.verticalHeader().setVisible(False)
    t.setAlternatingRowColors(True)
    t.setSelectionMode(QtWidgets.QAbstractItemView.NoSelection)
    if estica is not None:
        t.horizontalHeader().setSectionResizeMode(estica, QtWidgets.QHeaderView.Stretch)
    return t


# =====================================================================================================
# Janela principal
# =====================================================================================================
class Janela(QtWidgets.QMainWindow):
    grav_texto = QtCore.Signal(str)           # da thread de gravacao para a tela
    grav_progresso = QtCore.Signal(float)
    grav_fim = QtCore.Signal(str)             # '' = gravou; senao, o erro

    def __init__(self, fonte_ok=True):
        super().__init__()
        self.setWindowTitle('AMPERA — BMS AMP 227   (interface %s)' % P.__version__)
        self.setWindowIcon(QtGui.QIcon(os.path.join(AQUI, 'img', 'logo_ampera.png')))
        self.resize(1440, 900)
        self.estado = P.EstadoBMS()
        self.bus = self.leitor = self.sim = self.csv = None
        self.params_val = {}
        self.gravando, self.fw, self._t_gravado = False, None, 0.0
        self.limites = dict(ov=4.19, uv=2.55, ot=55.0, ut=-20.0, placa_corte=90.0, placa_derate=75.0)
        self._quadros_ant, self._t_ant = 0, time.time()

        central = QtWidgets.QWidget()
        self.setCentralWidget(central)
        v = QtWidgets.QVBoxLayout(central)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(0)
        v.addWidget(self._cabecalho())
        corpo = QtWidgets.QWidget()
        vc = QtWidgets.QVBoxLayout(corpo)
        vc.setContentsMargins(10, 8, 10, 4)
        self.abas = QtWidgets.QTabWidget()
        vc.addWidget(self.abas)
        v.addWidget(corpo)
        for nome, fn in (('Visão geral', self._aba_geral), ('Células', self._aba_celulas), ('SOC e resistência', self._aba_soc), ('Bateria', self._aba_bateria), ('Temperaturas', self._aba_temps),
                         ('Balanceamento', self._aba_bal), ('Falhas', self._aba_falhas), ('Histórico', self._aba_hist),
                         ('Parâmetros', self._aba_param), ('Comandos', self._aba_cmd), ('Gravar firmware', self._aba_gravar)):
            self.abas.addTab(fn(), nome)
        self.status = self.statusBar()
        if not fonte_ok:
            self.status.showMessage('Fonte Gotham não encontrada em fontes/: usando Segoe UI', 10000)

        self.timer = QtCore.QTimer(self)
        self.timer.timeout.connect(self.atualiza)
        self.timer.start(200)

    # ------------------------------------------------------------------ cabecalho e conexao
    def _cabecalho(self):
        w = QtWidgets.QWidget()
        v = QtWidgets.QVBoxLayout(w)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(0)
        topo = QtWidgets.QWidget()
        topo.setObjectName('topo')                      # so o fundo dele, sem vazar para os botoes
        topo.setAttribute(QtCore.Qt.WA_StyledBackground, True)
        topo.setStyleSheet('#topo{background:white}')
        h = QtWidgets.QHBoxLayout(topo)
        h.setContentsMargins(16, 10, 16, 10)
        logo = QtWidgets.QLabel()
        pm = QtGui.QPixmap(os.path.join(AQUI, 'img', 'logo_ampera.png'))
        if not pm.isNull():
            logo.setPixmap(pm.scaledToHeight(46, QtCore.Qt.SmoothTransformation))
        h.addWidget(logo)
        h.addSpacing(18)
        tit = QtWidgets.QLabel('BMS AMP 227')
        tit.setStyleSheet('font-size:17pt;font-weight:700;color:%s' % AZUL_ESC)
        h.addWidget(tit)
        h.addStretch()
        self.cb_if = QtWidgets.QComboBox()
        for nome, _, _ in INTERFACES:
            self.cb_if.addItem(nome)
        self.ed_canal = QtWidgets.QLineEdit(INTERFACES[0][2])
        self.ed_canal.setMaximumWidth(110)
        self.cb_if.currentIndexChanged.connect(lambda i: self.ed_canal.setText(INTERFACES[i][2]))
        self.cb_br = QtWidgets.QComboBox()
        self.cb_br.addItems(['500000', '250000', '1000000', '125000'])
        self.bt_con = QtWidgets.QPushButton('Conectar')
        self.bt_con.clicked.connect(self.conectar)
        self.bt_csv = QtWidgets.QPushButton('Gravar CSV')
        self.bt_csv.setCheckable(True)
        self.bt_csv.toggled.connect(self.csv_toggle)
        for w_ in (QtWidgets.QLabel('Interface'), self.cb_if, QtWidgets.QLabel('Canal'), self.ed_canal,
                   QtWidgets.QLabel('bit/s'), self.cb_br, self.bt_con, self.bt_csv):
            h.addWidget(w_)
        v.addWidget(topo)
        faixa = QtWidgets.QWidget()
        faixa.setObjectName('faixa')
        faixa.setAttribute(QtCore.Qt.WA_StyledBackground, True)
        faixa.setStyleSheet('#faixa{background:%s}' % AZUL)
        hf = QtWidgets.QHBoxLayout(faixa)
        hf.setContentsMargins(16, 6, 16, 6)
        self.lb_on = Lampada('DESCONECTADO')
        self.lb_info = QtWidgets.QLabel('')
        self.lb_info.setStyleSheet('color:white;font-weight:600')
        self.lb_info.setMinimumWidth(900)
        hf.addWidget(self.lb_on)
        hf.addSpacing(12)
        hf.addWidget(self.lb_info)
        hf.addStretch()
        v.addWidget(faixa)
        return w

    def conectar(self):
        if self.bus is not None:
            self.desconectar()
            return
        _, iface, _ = INTERFACES[self.cb_if.currentIndex()]
        canal = self.ed_canal.text().strip()
        try:
            if iface == 'simulador':
                from simulador import SimuladorBMS
                self.sim = SimuladorBMS(canal)
                self.sim.start()
                self.bus = can.Bus(interface='virtual', channel=canal, receive_own_messages=False)
            else:
                ch = int(canal) if canal.isdigit() else canal
                self.bus = can.Bus(interface=iface, channel=ch, bitrate=int(self.cb_br.currentText()))
        except Exception as e:
            self.bus = None
            if self.sim:
                self.sim.parar.set()
                self.sim = None
            msg = str(e)
            if iface == 'ixxat':
                msg += '\n\nConfira se o driver VCI 4 da HMS/Ixxat está instalado e o adaptador ligado.'
            QtWidgets.QMessageBox.critical(self, 'Não conectou', msg)
            return
        self.estado.reset()
        self.params_val = {}
        self.leitor = Leitor(self.bus, self.estado)
        self.leitor.start()
        self.bt_con.setText('Desconectar')
        for w_ in (self.cb_if, self.ed_canal, self.cb_br):
            w_.setEnabled(False)
        QtCore.QTimer.singleShot(1500, self.ler_parametros)

    def desconectar(self):
        if self.leitor:
            self.leitor.parar.set()
            self.leitor.join(1)
        if self.bus:
            try:
                self.bus.shutdown()
            except Exception:
                pass
        if self.sim:
            self.sim.parar.set()
        self.bus = self.leitor = self.sim = None
        self.bt_con.setText('Conectar')
        for w_ in (self.cb_if, self.ed_canal, self.cb_br):
            w_.setEnabled(True)

    def envia(self, d):
        if self.bus is None:
            self.status.showMessage('Desconectado', 3000)
            return False
        if self.gravando:
            self.status.showMessage('Gravando o firmware: aguarde', 3000)
            return False
        try:
            self.bus.send(can.Message(arbitration_id=P.ID_CMD, data=d, is_extended_id=False))
            return True
        except can.CanError as e:
            self.status.showMessage('Falha ao enviar: %s' % e, 5000)
            return False

    # ------------------------------------------------------------------ CSV
    def csv_toggle(self, on):
        if on:
            if self.bus is None or not self.estado.online() or not self.estado.cel.size:
                self.bt_csv.setChecked(False)
                QtWidgets.QMessageBox.information(self, 'Gravar CSV', 'Conecte primeiro e espere aparecer BMS ONLINE.')
                return
            nome, _ = QtWidgets.QFileDialog.getSaveFileName(self, 'Gravar CSV', time.strftime('bms_%Y%m%d_%H%M%S.csv'), 'CSV (*.csv)')
            if not nome:
                self.bt_csv.setChecked(False)
                return
            f = open(nome, 'w', newline='', encoding='utf-8')
            w = csv.writer(f, delimiter=';')
            e = self.estado
            w.writerow(['t_s', 'pack_V', 'corrente_A', 'min_V', 'max_V', 'tmax_C', 'tplaca_C', 'falhas_ativas', 'falhas_travadas',
                        'soc_min_pct', 'soc_medio_pct', 'r_media_mohm', 'r_maior_mohm'] +
                       ['cel%d_V' % (k + 1) for k in range(e.cel.size)] + ['temp%d_C' % (k + 1) for k in range(e.temp.size)])
            self.csv = (f, w, time.time(), e.cel.size, e.temp.size)
            self.bt_csv.setText('Parar CSV')
            self._t_csv = 0
        else:
            if self.csv:
                self.csv[0].close()
            self.csv = None
            self.bt_csv.setText('Gravar CSV')

    def _grava_csv(self):
        if not self.csv or time.time() - self._t_csv < 1.0:
            return
        f, w, t0, nc, nt = self.csv
        e = self.estado
        self._t_csv = time.time()
        t = round(self._t_csv - t0, 1)
        if not e.online() or not e.cel.size:          # sem CAN: so o tempo, o resto vazio
            self._linha_csv(w, f, [t] + [None] * (12 + nc + nt))
            return
        if e.cel.size != nc or e.temp.size != nt:
            self.bt_csv.setChecked(False)
            self.status.showMessage('CSV encerrado: o BMS ligado agora tem outro número de células.', 10000)
            return
        r = [t, e.pack.get('pack_v'), e.corrente.get('i_a'), e.pack.get('min_v'), e.pack.get('max_v'),
             e.temps_res.get('tmax'), e.temps_res.get('tplaca'), '|'.join(e.nomes_falhas(e.falhas_ativas)),
             '|'.join(e.nomes_falhas(e.falhas_travadas)), e.soc.get('min'), e.soc.get('medio'), e.rint.get('media'), e.rint.get('maior')]
        r += [None if np.isnan(x) else round(float(x), 3) for x in e.cel] + [None if np.isnan(x) else round(float(x), 1) for x in e.temp]
        self._linha_csv(w, f, r)

    @staticmethod
    def _linha_csv(w, f, valores):
        """Virgula decimal, para o Excel em portugues. No pandas: read_csv(arq, sep=';', decimal=',')."""
        w.writerow(['' if x is None else str(x).replace('.', ',') if isinstance(x, float) else x for x in valores])
        f.flush()

    # ------------------------------------------------------------------ abas
    def _aba_geral(self):
        w = QtWidgets.QWidget()
        g = QtWidgets.QGridLayout(w)
        g.setSpacing(10)
        self.c_pack = Cartao('Tensão do pack', 'V')
        self.c_cor = Cartao('Corrente (+ = descarga)', 'A')
        self.c_min = Cartao('Menor célula', 'V')
        self.c_max = Cartao('Maior célula', 'V')
        self.c_delta = Cartao('Diferença máx − mín', 'mV')
        self.c_tmax = Cartao('Maior temperatura de célula', '°C')
        self.c_tplaca = Cartao('Maior temperatura de placa', '°C')
        self.c_bal = Cartao('Balanceamento', 'W')
        self.c_soc = Cartao('SOC (menor célula)', '%')
        self.c_socm = Cartao('SOC médio', '%')
        self.c_r = Cartao('Resistência média do grupo', 'mΩ')
        self.c_rmax = Cartao('Maior resistência', 'mΩ')
        for k, c in enumerate((self.c_pack, self.c_cor, self.c_min, self.c_max, self.c_delta, self.c_tmax, self.c_tplaca, self.c_bal,
                               self.c_soc, self.c_socm, self.c_r, self.c_rmax)):
            g.addWidget(c, k // 4, k % 4)
        h = QtWidgets.QHBoxLayout()
        self.l_ok, self.l_sdc, self.l_cad, self.l_dados = Lampada('BMS_OK'), Lampada('SDC'), Lampada('CADEIA'), Lampada('DADOS')
        self.l_bal, self.l_trav, self.l_teste = Lampada('BALANCEAMENTO'), Lampada('TRAVA'), Lampada('TESTE')
        for l in (self.l_ok, self.l_sdc, self.l_cad, self.l_dados, self.l_bal, self.l_trav, self.l_teste):
            h.addWidget(l)
        g.addLayout(h, 3, 0, 1, 4)
        g.addWidget(secao('Falhas presentes (lista completa na aba Falhas)'), 4, 0, 1, 4)
        self.tab_falhas_g = tabela(['Falha', 'Estado', 'Ação', 'Descrição'], 3)
        g.addWidget(self.tab_falhas_g, 5, 0, 1, 4)
        g.setRowStretch(5, 1)
        return w

    def _aba_celulas(self):
        w = QtWidgets.QWidget()
        v = QtWidgets.QVBoxLayout(w)
        v.addWidget(QtWidgets.QLabel('Passe o mouse sobre uma barra para ver a célula.   Contorno roxo = balanceando.   Cinza = sem leitura.'))
        self.g_cel = GraficoBarras('V')
        self.g_cel.setLabel('left', 'Tensão', 'V')
        v.addWidget(self.g_cel)
        return w

    def _aba_soc(self):
        w = QtWidgets.QWidget()
        g = QtWidgets.QGridLayout(w)
        g.setSpacing(10)
        self.s_min = Cartao('SOC (menor célula)', '%')
        self.s_med = Cartao('SOC médio', '%')
        self.s_max = Cartao('SOC (maior célula)', '%')
        self.s_link = Cartao('Pior grupo (fusible link)', '% de resistência')
        for k, c in enumerate((self.s_min, self.s_med, self.s_max, self.s_link)):
            g.addWidget(c, 0, k)
        g.addWidget(secao('Resistência interna por grupo em paralelo (inclui solda e barramento)'), 1, 0, 1, 4)
        self.g_r = GraficoBarras('mΩ')
        self.g_r.setLabel('left', 'Resistência (mΩ)')
        g.addWidget(self.g_r, 2, 0, 1, 4)
        self.p_soc = pg.PlotWidget(title='SOC')
        self.p_soc.setLabel('left', 'SOC (%)')
        self.p_soc.setLabel('bottom', 'Tempo', 's')
        self.p_soc.showGrid(x=True, y=True, alpha=0.2)
        self.p_soc.addLegend(offset=(10, 10))
        self.cv_smin = self.p_soc.plot(pen=pg.mkPen(RISCO, width=2), name='Menor célula')
        self.cv_smed = self.p_soc.plot(pen=pg.mkPen(AZUL, width=2), name='Médio')
        g.addWidget(self.p_soc, 3, 0, 1, 4)
        g.setRowStretch(2, 3)
        g.setRowStretch(3, 2)
        return w

    def _aba_temps(self):
        w = QtWidgets.QWidget()
        v = QtWidgets.QVBoxLayout(w)
        v.addWidget(secao('NTCs de célula'))
        self.g_tc = GraficoBarras('°C')
        self.g_tc.setLabel('left', 'Temperatura', '°C')
        v.addWidget(self.g_tc, 3)
        v.addWidget(secao('NTCs de placa (resistores de balanceamento)'))
        self.g_tp = GraficoBarras('°C')
        self.g_tp.setLabel('left', 'Temperatura', '°C')
        v.addWidget(self.g_tp, 2)
        return w

    def _aba_bal(self):
        w = QtWidgets.QWidget()
        g = QtWidgets.QGridLayout(w)
        g.setSpacing(10)
        self.cb_estado = Cartao('Estado')
        self.cb_grupos = Cartao('Grupos balanceando')
        self.cb_pot = Cartao('Potência total estimada', 'W')
        self.cb_alvo = Cartao('Alvo (menor célula)', 'V')
        self.cb_pwm = Cartao('PWM da CSC mais limitada')
        for k, c in enumerate((self.cb_estado, self.cb_grupos, self.cb_pot, self.cb_alvo, self.cb_pwm)):
            g.addWidget(c, 0, k)
        g.addWidget(secao('Por CSC: tensão de cada grupo (roxo = balanceando) e temperatura da placa'), 1, 0, 1, 5)
        self.tab_bal = tabela(['Slave', 'CSC', 'NTC placa', 'Situação'] + ['G%d' % k for k in range(1, 13)])
        g.addWidget(self.tab_bal, 2, 0, 1, 5)
        g.addWidget(secao('Temperatura das placas'), 3, 0, 1, 5)
        self.g_tpb = GraficoBarras('°C')
        self.g_tpb.setLabel('left', 'Temperatura', '°C')
        self.g_tpb.setMaximumHeight(220)
        g.addWidget(self.g_tpb, 4, 0, 1, 5)
        g.setRowStretch(2, 1)
        return w

    def _aba_falhas(self):
        w = QtWidgets.QWidget()
        v = QtWidgets.QVBoxLayout(w)
        self.lb_falhas = QtWidgets.QLabel('')
        v.addWidget(self.lb_falhas)
        self.tab_todas = tabela(['#', 'Falha', 'Estado', 'Ação', 'Descrição'])
        self.tab_todas.setRowCount(len(P.FALHAS))
        acao_txt = {'TRIP': 'abre o SDC', 'BAL_OFF': 'corta balanceamento', 'WARN': 'só aviso'}
        for r, (nome, acao, desc) in enumerate(P.FALHAS):
            self.tab_todas.setItem(r, 0, item(str(r), cor=CINZA, centro=True))
            self.tab_todas.setItem(r, 1, item(nome, negrito=True))
            self.tab_todas.setItem(r, 2, item('—', centro=True))
            self.tab_todas.setItem(r, 3, item(acao_txt.get(acao, acao), cor=RISCO if acao == 'TRIP' else (ALERTA if acao == 'BAL_OFF' else CINZA)))
            self.tab_todas.setItem(r, 4, item(desc))
        self.tab_todas.resizeColumnsToContents()
        self.tab_todas.setColumnWidth(2, 170)
        self.tab_todas.horizontalHeader().setSectionResizeMode(4, QtWidgets.QHeaderView.Stretch)
        v.addWidget(self.tab_todas)
        h = QtWidgets.QHBoxLayout()
        b = QtWidgets.QPushButton('Reset de falhas travadas')
        b.clicked.connect(lambda: self.envia(P.cmd(P.CMD_FAULT_RESET)))
        h.addWidget(b)
        h.addStretch()
        v.addLayout(h)
        return w

    def _aba_hist(self):
        w = pg.GraphicsLayoutWidget()
        self.p_pack = w.addPlot(row=0, col=0, title='Pack')
        self.p_pack.setLabel('left', 'Tensão', 'V')
        self.p_pack.showGrid(x=True, y=True, alpha=0.2)
        self.cv_pack = self.p_pack.plot(pen=pg.mkPen(AZUL, width=2))
        self.p_pack_i = pg.ViewBox()
        self.p_pack.showAxis('right')
        self.p_pack.scene().addItem(self.p_pack_i)
        self.p_pack.getAxis('right').linkToView(self.p_pack_i)
        self.p_pack_i.setXLink(self.p_pack)
        self.p_pack.getAxis('right').setLabel('Corrente', 'A', color=ALERTA)
        self.cv_i = pg.PlotCurveItem(pen=pg.mkPen(ALERTA, width=1.5))
        self.p_pack_i.addItem(self.cv_i)
        self.p_pack.vb.sigResized.connect(lambda: self.p_pack_i.setGeometry(self.p_pack.vb.sceneBoundingRect()))
        self.p_cel = w.addPlot(row=1, col=0, title='Menor e maior célula')
        self.p_cel.setLabel('left', 'Tensão', 'V')
        self.p_cel.showGrid(x=True, y=True, alpha=0.2)
        self.p_cel.addLegend(offset=(10, 10))
        self.cv_min = self.p_cel.plot(pen=pg.mkPen(RISCO, width=2), name='Menor')
        self.cv_max = self.p_cel.plot(pen=pg.mkPen(AZUL, width=2), name='Maior')
        self.p_cel.setXLink(self.p_pack)
        self.p_t = w.addPlot(row=2, col=0, title='Temperaturas')
        self.p_t.setLabel('left', 'Temperatura', '°C')
        self.p_t.setLabel('bottom', 'Tempo', 's')
        self.p_t.showGrid(x=True, y=True, alpha=0.2)
        self.p_t.addLegend(offset=(10, 10))
        self.cv_tmax = self.p_t.plot(pen=pg.mkPen(RISCO, width=2), name='Célula máx.')
        self.cv_tmin = self.p_t.plot(pen=pg.mkPen(CIANO, width=2), name='Célula mín.')
        self.cv_tpl = self.p_t.plot(pen=pg.mkPen(ROXO, width=2), name='Placa máx.')
        self.p_t.setXLink(self.p_pack)
        return w

    def _aba_bateria(self):
        self.bat = B.AbaBateria(self)
        return self.bat

    def _aba_param(self):
        w = QtWidgets.QWidget()
        v = QtWidgets.QVBoxLayout(w)
        v.addWidget(QtWidgets.QLabel('Digite em "Novo valor" e clique em Enviar. O BMS usa na hora, mas só guarda depois de '
                                     '"Salvar na flash". Fora da faixa, a interface pede confirmação (para testar uma proteção).'))
        self.tab_par = tabela(['Grupo', 'Parâmetro', 'O que faz', 'Valor no BMS', 'Novo valor', 'Unidade', 'Faixa', 'ID'])
        self.par_linhas = []
        grupos = {}
        for p in P.PARAMS:
            grupos.setdefault(P.DESC_PARAM.get(p[1], ('Outros', ''))[0], []).append(p)
        for gnome, lista in grupos.items():
            for p in lista:
                r = self.tab_par.rowCount()
                self.tab_par.insertRow(r)
                pid, nome, tipo, dflt, mn, mx = p
                un, esc = P.unidade_parametro(nome)
                self.tab_par.setItem(r, 0, item(gnome, cor=AZUL_ESC, negrito=True))
                self.tab_par.setItem(r, 1, item(nome, cor=CINZA))
                self.tab_par.setItem(r, 2, item(P.DESC_PARAM.get(nome, ('', ''))[1]))
                self.tab_par.setItem(r, 3, item('', negrito=True, centro=True))
                novo = QtWidgets.QTableWidgetItem('')
                novo.setBackground(QtGui.QColor('#FCF7EE'))
                novo.setTextAlignment(QtCore.Qt.AlignCenter)
                self.tab_par.setItem(r, 4, novo)
                self.tab_par.setItem(r, 5, item(un, centro=True))
                self.tab_par.setItem(r, 6, item('%g … %g' % (mn / esc, mx / esc), cor=CINZA, centro=True))
                self.tab_par.setItem(r, 7, item('0x%02X' % pid, cor=CINZA, centro=True))
                self.par_linhas.append(p)
        self.tab_par.resizeColumnsToContents()
        self.tab_par.setColumnWidth(3, 110)
        self.tab_par.setColumnWidth(4, 110)
        self.tab_par.horizontalHeader().setSectionResizeMode(2, QtWidgets.QHeaderView.Stretch)
        v.addWidget(self.tab_par)
        hb = QtWidgets.QHBoxLayout()
        for txt, fn in (('Ler todos do BMS', self.ler_parametros), ('Enviar novos valores', self.enviar_parametros),
                        ('Salvar na flash', self.salvar_parametros), ('Voltar aos defaults', self.defaults_parametros),
                        ('Exportar para arquivo', self.exportar_parametros), ('Importar de arquivo', self.importar_parametros)):
            b = QtWidgets.QPushButton(txt)
            b.clicked.connect(fn)
            hb.addWidget(b)
        v.addLayout(hb)
        return w

    def _aba_cmd(self):
        w = QtWidgets.QWidget()
        h = QtWidgets.QHBoxLayout(w)
        esq = QtWidgets.QVBoxLayout()
        esq.addWidget(secao('Comandos'))
        for txt, fn in (('Reset de falhas travadas', lambda: self.envia(P.cmd(P.CMD_FAULT_RESET))),
                        ('Ligar balanceamento', lambda: self.envia(P.cmd(P.CMD_BAL_ENABLE, 1))),
                        ('Desligar balanceamento', lambda: self.envia(P.cmd(P.CMD_BAL_ENABLE, 0))),
                        ('Zerar sensor de corrente (só com corrente zero!)', self.zerar_corrente)):
            b = QtWidgets.QPushButton(txt)
            b.clicked.connect(fn)
            esq.addWidget(b)
        esq.addStretch()
        h.addLayout(esq, 1)
        dir_ = QtWidgets.QVBoxLayout()
        dir_.addWidget(secao('Respostas do BMS'))
        self.log_ack = QtWidgets.QPlainTextEdit()
        self.log_ack.setReadOnly(True)
        dir_.addWidget(self.log_ack)
        h.addLayout(dir_, 2)
        return w

    def _aba_gravar(self):
        w = QtWidgets.QWidget()
        v = QtWidgets.QVBoxLayout(w)
        v.addWidget(secao('Gravar firmware pela CAN'))
        v.addWidget(QtWidgets.QLabel('Escolha o .elf que o CubeIDE gera na pasta Debug e clique em Gravar. Durante a gravação o BMS fica em '
                                     'falha (SDC aberto). Se cair no meio, é só gravar de novo.'))
        hb = QtWidgets.QHBoxLayout()
        self.bt_fw = QtWidgets.QPushButton('Escolher arquivo...')
        self.bt_fw.clicked.connect(self.escolher_fw)
        self.bt_gravar = QtWidgets.QPushButton('Gravar')
        self.bt_gravar.setEnabled(False)
        self.bt_gravar.clicked.connect(self.gravar_fw)
        self.lb_fw = QtWidgets.QLabel('Nenhum arquivo escolhido')
        hb.addWidget(self.bt_fw)
        hb.addWidget(self.bt_gravar)
        hb.addSpacing(12)
        hb.addWidget(self.lb_fw, 1)
        v.addLayout(hb)
        self.pb_fw = QtWidgets.QProgressBar()
        self.pb_fw.setRange(0, 1000)
        self.pb_fw.setFormat('%p %')
        self.pb_fw.setStyleSheet('QProgressBar{border:1px solid %s;border-radius:4px;text-align:center;height:24px;background:%s}'
                                 'QProgressBar::chunk{background:%s}' % (LINHA, FUNDO, CIANO))
        v.addWidget(self.pb_fw)
        self.log_fw = QtWidgets.QPlainTextEdit()
        self.log_fw.setReadOnly(True)
        v.addWidget(self.log_fw, 1)
        self.grav_texto.connect(self._diz_fw)
        self.grav_progresso.connect(lambda f: self.pb_fw.setValue(int(f * 1000)))
        self.grav_fim.connect(self._fim_gravacao)
        return w

    def _diz_fw(self, txt):
        self.log_fw.appendPlainText('%s  %s' % (time.strftime('%H:%M:%S'), txt))

    def escolher_fw(self):
        nome, _ = QtWidgets.QFileDialog.getOpenFileName(self, 'Firmware do BMS', '', 'Firmware (*.elf *.bin)')
        if nome:
            self.carregar_fw(nome)

    def carregar_fw(self, nome):
        self.fw_nome, self.fw = nome, None
        try:
            self.fw = G.Firmware(nome)
            self.lb_fw.setText('<b>%s</b> &nbsp; versão %s, modo %s, placa %s, %.1f KB' % (
                os.path.basename(nome), self.fw.versao, self.fw.modo, self.fw.placa, len(self.fw.dados) / 1024))
        except (OSError, G.Erro) as e:
            self.lb_fw.setText('Nenhum arquivo escolhido')
            QtWidgets.QMessageBox.warning(self, 'Arquivo não serve', str(e))
        self.bt_gravar.setEnabled(self.fw is not None)

    def gravar_fw(self):
        if self.bus is None or self.sim:
            QtWidgets.QMessageBox.information(self, 'Gravar', 'Conecte na placa primeiro (o simulador não grava).')
            return
        self.carregar_fw(self.fw_nome)           # o CubeIDE pode ter compilado de novo
        if self.fw is None:
            return
        if QtWidgets.QMessageBox.question(self, 'Gravar firmware', 'Gravar a versão %s (%s) na placa?\n\nO BMS para e o SDC abre até terminar.' % (
                self.fw.versao, self.fw.placa)) != QtWidgets.QMessageBox.Yes:
            return
        self._trava_gravacao(True)
        self.pb_fw.setValue(0)
        bus, fw = self.bus, self.fw
        u = G.Uds(lambda d: bus.send(can.Message(arbitration_id=G.ID_REQ, data=d, is_extended_id=False), timeout=1.0), self.leitor.uds)

        def roda():
            try:
                G.grava(u, fw, self.grav_texto.emit, self.grav_progresso.emit)
                self.grav_fim.emit('')
            except Exception as e:
                self.grav_fim.emit(str(e) or repr(e))
        threading.Thread(target=roda, daemon=True).start()

    def _trava_gravacao(self, on):
        self.gravando = on
        for b in (self.bt_fw, self.bt_gravar, self.bt_con):
            b.setEnabled(not on)

    def _fim_gravacao(self, erro):
        self._trava_gravacao(False)
        if erro:
            self._diz_fw('ERRO: ' + erro)
            QtWidgets.QMessageBox.critical(self, 'Não gravou', erro)
            return
        self.estado.versao = ''
        self._t_gravado = time.time()

    def _confere_gravado(self):
        """Depois de gravar: so vale quando o firmware novo volta a falar."""
        if not self._t_gravado:
            return
        if self.estado.versao:
            self._diz_fw('BMS no ar com a versão %s' % self.estado.versao)
            self._t_gravado = 0.0
            self.ler_parametros()
        elif time.time() - self._t_gravado > 5:
            self._diz_fw('ERRO: gravou, mas o firmware não voltou a falar. Grave outra versão.')
            self._t_gravado = 0.0

    # ------------------------------------------------------------------ comandos e parametros
    def zerar_corrente(self):
        if QtWidgets.QMessageBox.question(self, 'Zerar corrente', 'O pack está sem corrente nenhuma agora?') == QtWidgets.QMessageBox.Yes:
            self.envia(P.cmd(P.CMD_CURRENT_ZERO))

    def ler_parametros(self):
        if self.bus is None:
            return
        for k, p in enumerate(P.PARAMS):         # espaca os pedidos: o BMS responde um por vez
            QtCore.QTimer.singleShot(15 * k, lambda pid=p[0]: self.envia(P.cmd_param_get(pid)))

    def enviar_parametros(self):
        envios, fora = [], []
        for r, (pid, nome, tipo, dflt, mn, mx) in enumerate(self.par_linhas):
            txt = self.tab_par.item(r, 4).text().strip()
            if not txt:
                continue
            un, esc = P.unidade_parametro(nome)
            try:
                bruto = int(round(float(txt.replace(',', '.')) * esc))
            except ValueError:
                QtWidgets.QMessageBox.warning(self, 'Valor inválido', '%s: "%s"' % (nome, txt))
                return
            if not mn <= bruto <= mx:
                fmn, fmx = P.FORCADOS.get(pid, (mn, mx))
                if not fmn <= bruto <= fmx:
                    QtWidgets.QMessageBox.warning(self, 'Fora da faixa', '%s: o BMS não aceita %g %s, nem com confirmação.\n\nO limite é de %g a %g %s.' % (
                        nome, bruto / esc, un, fmn / esc, fmx / esc, un))
                    return
                fora.append((pid, '%s = %g %s   (normal: %g a %g)' % (nome, bruto / esc, un, mn / esc, mx / esc)))
            envios.append((r, pid, bruto))
        if not envios or self.bus is None:
            return
        ruim = P.regra_quebrada({**self.params_val, **{pid: v for _, pid, v in envios}})
        if ruim:
            a, b = (next(p for p in P.PARAMS if p[0] == i) for i in ruim)
            alvo = {**self.params_val, **{pid: v for _, pid, v in envios}}
            x, y = ('%g %s' % (alvo[p[0]] / P.unidade_parametro(p[1])[1], P.unidade_parametro(p[1])[0]) for p in (a, b))
            QtWidgets.QMessageBox.warning(self, 'Valores não combinam', '%s (%s) tem de ficar abaixo de %s (%s).\n\nMude os dois e envie juntos.' % (a[1], x, b[1], y))
            return
        if fora:
            v = tuple(int(x) for x in (self.estado.versao or '0.0.0').split('.'))
            if v < (2, 4, 0):
                QtWidgets.QMessageBox.warning(self, 'Fora da faixa', 'O firmware da placa (%s) não aceita valor fora da faixa. Grave o 2.4.0 ou mais novo.' % (self.estado.versao or '?'))
                return
            if QtWidgets.QMessageBox.warning(self, 'Fora da faixa normal', 'Fora da faixa normal:\n\n%s\n\nIsto pode disparar a proteção e abrir o SDC. '
                    'Vale só até desligar o BMS: não dá para salvar na flash.\n\nQuer mudar mesmo assim?' % '\n'.join(t for _, t in fora),
                    QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.No, QtWidgets.QMessageBox.No) != QtWidgets.QMessageBox.Yes:
                return
        forcar = {pid for pid, _ in fora}
        envios = B.ordena_envio(envios, self.params_val)
        for n, (r, pid, bruto) in enumerate(envios):
            quadro = (P.cmd_param_force if pid in forcar else P.cmd_param_set)(pid, bruto)
            QtCore.QTimer.singleShot(15 * n, lambda q=quadro: self.envia(q))
            self.tab_par.item(r, 4).setText('')
        QtCore.QTimer.singleShot(15 * len(envios) + 150, self.ler_parametros)
        self.status.showMessage('%d parâmetro(s) enviados (ainda não salvos na flash)' % len(envios), 6000)

    def salvar_parametros(self):
        fora = [p[1] for p in P.PARAMS if not p[4] <= self.params_val.get(p[0], p[4]) <= p[5]]
        if fora:
            QtWidgets.QMessageBox.warning(self, 'Salvar na flash', 'O BMS não salva com valor fora da faixa normal:\n\n%s\n\n'
                'Volte o valor (ou use "Voltar aos defaults") e salve depois.' % '\n'.join(fora))
            return
        if QtWidgets.QMessageBox.question(self, 'Salvar na flash', 'Gravar a tabela atual de parâmetros na flash do BMS?') == QtWidgets.QMessageBox.Yes:
            self.envia(P.cmd(P.CMD_PARAM_SAVE))

    def defaults_parametros(self):
        if QtWidgets.QMessageBox.question(self, 'Defaults', 'Voltar todos os parâmetros aos valores do firmware (sem gravar na flash)?') == QtWidgets.QMessageBox.Yes:
            self.envia(P.cmd(P.CMD_PARAM_DEFAULTS))
            QtCore.QTimer.singleShot(200, self.ler_parametros)

    def exportar_parametros(self):
        if not self.params_val:
            QtWidgets.QMessageBox.information(self, 'Exportar', 'Leia os parâmetros do BMS primeiro.')
            return
        nome, _ = QtWidgets.QFileDialog.getSaveFileName(self, 'Exportar parâmetros', time.strftime('parametros_%Y%m%d.csv'), 'CSV (*.csv)')
        if nome:
            with open(nome, 'w', newline='', encoding='utf-8') as f:
                w = csv.writer(f, delimiter=';')
                w.writerow(['id', 'parametro', 'valor', 'unidade'])
                for pid, nm, *_ in self.par_linhas:
                    if pid in self.params_val:
                        un, esc = P.unidade_parametro(nm)
                        w.writerow(['0x%02X' % pid, nm, '%g' % (self.params_val[pid] / esc), un])

    def importar_parametros(self):
        nome, _ = QtWidgets.QFileDialog.getOpenFileName(self, 'Importar parâmetros', '', 'CSV (*.csv)')
        if not nome:
            return
        with open(nome, encoding='utf-8') as f:
            vals = {r['parametro']: r['valor'] for r in csv.DictReader(f, delimiter=';')}
        n = 0
        for r, p in enumerate(self.par_linhas):
            if p[1] in vals:
                self.tab_par.item(r, 4).setText(vals[p[1]])
                n += 1
        self.status.showMessage('%d valores carregados em "Novo valor": confira e clique em Enviar' % n, 8000)

    # ------------------------------------------------------------------ atualizacao periodica
    def _rotulo_no(self, no):
        return 'Slave %d CSC%d' % (no // 4 + 1, no % 4) if self.estado.nos >= 20 else 'CSC%d' % no

    def _nomes_grupos(self):
        e = self.estado
        return ['Slave %d' % (k + 1) for k in range(e.nos // 4)] if e.nos >= 20 else ['CSC%d' % k for k in range(e.nos)]

    def _acks(self):
        e = self.estado
        nomes = {P.CMD_FAULT_RESET: 'reset de falhas', P.CMD_BAL_ENABLE: 'balanceamento', P.CMD_PARAM_SET: 'parâmetro',
                 P.CMD_PARAM_SAVE: 'salvar na flash', P.CMD_PARAM_DEFAULTS: 'defaults', P.CMD_PARAM_GET: 'ler parâmetro',
                 P.CMD_CURRENT_ZERO: 'zerar corrente', P.CMD_SOC_RESTART: 'recomeçar SOC', P.CMD_PARAM_FORCE: 'parâmetro fora da faixa'}
        while len(e.ack):
            t, c, r, d = e.ack.popleft()
            if c == P.CMD_PARAM_GET and r == 0:
                pid, val = d[2], int.from_bytes(d[3:7], 'little', signed=True)
                self.params_val[pid] = val
                self._mostra_param(pid, val)
                continue
            res = {0: 'ok', 1: 'recusado', 0xFE: 'quadro curto', 0xFF: 'comando desconhecido ou bloqueado'}.get(r, '0x%02X' % r)
            self.log_ack.appendPlainText('%s  %s: %s' % (time.strftime('%H:%M:%S', time.localtime(t)), nomes.get(c, '0x%02X' % c), res))
            if c in (P.CMD_PARAM_SET, P.CMD_PARAM_FORCE, P.CMD_PARAM_SAVE, P.CMD_SOC_RESTART) and r != 0:
                self.status.showMessage('O BMS recusou: %s' % nomes.get(c), 8000)
            elif c in (P.CMD_PARAM_SAVE, P.CMD_SOC_RESTART):
                self.status.showMessage('BMS: %s, ok' % nomes[c], 8000)

    def _mostra_param(self, pid, val):
        for r, p in enumerate(self.par_linhas):
            if p[0] == pid:
                un, esc = P.unidade_parametro(p[1])
                self.tab_par.item(r, 3).setText('%g' % (val / esc))
                self.tab_par.item(r, 3).setForeground(QtGui.QColor(TEXTO if p[4] <= val <= p[5] else RISCO))
                lim = {'cell_ov_mv': ('ov', 1000), 'cell_uv_mv': ('uv', 1000), 'cell_ot_dc': ('ot', 10), 'cell_ut_dc': ('ut', 10),
                       'board_cut_dc': ('placa_corte', 10), 'board_derate_start_dc': ('placa_derate', 10)}.get(p[1])
                if lim:
                    self.limites[lim[0]] = val / lim[1]

    def atualiza(self):
        e = self.estado
        self._acks()
        self._confere_gravado()
        if self.leitor and self.leitor.erro:
            err = self.leitor.erro
            self.desconectar()
            QtWidgets.QMessageBox.critical(self, 'Conexão caiu', err)
        agora = time.time()
        fps = (e.quadros - self._quadros_ant) / max(1e-3, agora - self._t_ant)
        self._quadros_ant, self._t_ant = e.quadros, agora
        if self.bus is None:
            self.lb_on.set(None, 'DESCONECTADO')
        elif self.gravando:
            self.lb_on.set(True, 'GRAVANDO FIRMWARE')
        elif e.online():
            self.lb_on.set(True, 'BMS ONLINE')
        elif self.leitor and agora - self.leitor.linha[0] < 1.5:
            self.lb_on.set(False, 'ERRO NA LINHA CAN')
        else:
            self.lb_on.set(False, 'SEM RESPOSTA')
        self.lb_info.setText('firmware %s   |   modo %s   |   %d CSCs × %d células   |   %.0f quadros/s   |   perdidos %d' % (
            e.versao or '?', P.MODOS.get(e.modo, '?'), e.nos, e.cel_por_no, fps, e.vida_perdidos))
        self._grava_csv()
        self.bat.atualiza()
        if not e.ultimo:
            return
        self._geral()
        self._celulas()
        self._soc()
        self._temps()
        self._balanceamento()
        self._falhas()
        self._historico()

    def _geral(self):
        e, L = self.estado, self.limites
        p, s = e.pack, e.status
        self.c_pack.set(p.get('pack_v'), '%.1f')
        self.c_cor.set(e.corrente.get('i_a'), '%.1f', sub='' if e.corrente.get('valida', True) else 'sensor inválido')
        mn, mx = p.get('min_v'), p.get('max_v')
        self.c_min.set(mn, '%.3f', cor=RISCO if mn is not None and mn <= L['uv'] else None, sub='célula %d' % (p['min_idx'] + 1) if p else '')
        self.c_max.set(mx, '%.3f', cor=RISCO if mx is not None and mx >= L['ov'] else None, sub='célula %d' % (p['max_idx'] + 1) if p else '')
        if mn is not None and mx is not None:
            d = (mx - mn) * 1000
            self.c_delta.set(d, '%.0f', cor=ALERTA if d > 100 else None)
        t = e.temps_res
        self.c_tmax.set(t.get('tmax'), '%.1f', cor=RISCO if t.get('tmax', 0) >= L['ot'] else None, sub='%d sensores válidos' % t['validos'] if t else '')
        self.c_tplaca.set(t.get('tplaca'), '%.1f', cor=ALERTA if t.get('tplaca', 0) >= L['placa_derate'] else None)
        b = e.balanco
        self.c_bal.set(b.get('potencia_w'), '%.1f', sub='%d grupos, PWM %d/8' % (b['grupos'], b['pwm']) if b else '')
        z, r = e.soc, e.rint
        ok = z.get('valido', False)
        sem = 'sem dados válidos' if z else ''
        self.c_soc.set(z.get('min') if ok else None, '%.1f', sub='célula %d' % (r['soc_min_idx'] + 1) if ok and r else sem)
        self.c_socm.set(z.get('medio') if ok else None, '%.1f', sub='± %.1f' % z['duvida'] if ok else sem)
        medida = ok and z.get('r_medida')
        self.c_r.set(r.get('media') if medida else None, '%.2f', sub='%d degraus de corrente' % r['degraus'] if medida and r else 'esperando degrau de corrente' if ok else sem)
        self.c_rmax.set(r.get('maior') if medida else None, '%.2f', cor=ALERTA if medida and r and r['maior'] > 1.3 * r['media'] else None,
                        sub='célula %d' % (r['maior_idx'] + 1) if medida and r else '')
        if s:
            self.l_ok.set(not s['falha'], 'BMS_OK' if not s['falha'] else 'FALHA')
            self.l_sdc.set(s['sdc'], 'SDC FECHADO' if s['sdc'] else 'SDC ABERTO')
            self.l_cad.set(s['cadeia_ok'], 'CADEIA OK' if s['cadeia_ok'] else 'CADEIA')
            self.l_dados.set(s['dados_validos'], 'DADOS OK' if s['dados_validos'] else 'DADOS')
            self.l_bal.set(None, 'BALANCEANDO' if s['balanceando'] else ('BAL. LIGADO' if s['bal_hab'] else 'BAL. DESLIGADO'),
                           cor=ROXO if s['balanceando'] else (AZUL if s['bal_hab'] else CINZA))
            self.l_trav.set(not s['travada'], 'TRAVADA' if s['travada'] else 'SEM TRAVA')
            self.l_teste.set(not s['teste'], 'TESTE ATIVO' if s['teste'] else 'SEM TESTE')
        linhas = []
        for k in range(32):
            a, tr = e.falhas_ativas >> k & 1, e.falhas_travadas >> k & 1
            if a or tr:
                nome, acao, desc = P.FALHAS[k] if k < len(P.FALHAS) else ('FALHA_%d' % k, '', '')
                linhas.append((nome, ('ATIVA' + (' + TRAVADA' if tr else '')) if a else 'TRAVADA', acao, desc))
        self.tab_falhas_g.setRowCount(len(linhas))
        for r, ln in enumerate(linhas):
            for c, txt in enumerate(ln):
                self.tab_falhas_g.setItem(r, c, item(txt, cor=(RISCO if 'ATIVA' in txt else ALERTA) if c == 1 else None, negrito=c == 1))

    def _falhas(self):
        e = self.estado
        n_at = n_tr = 0
        for k in range(len(P.FALHAS)):
            a, tr = e.falhas_ativas >> k & 1, e.falhas_travadas >> k & 1
            n_at += a
            n_tr += tr
            if a and tr:
                txt, cor = 'ATIVA + TRAVADA', RISCO
            elif a:
                txt, cor = 'ATIVA', RISCO if P.FALHAS[k][1] == 'TRIP' else ALERTA
            elif tr:
                txt, cor = 'TRAVADA', ALERTA
            else:
                txt, cor = 'OK', OK
            self.tab_todas.setItem(k, 2, item(txt, cor='white', fundo=cor, negrito=True, centro=True))
        if n_at or n_tr:
            self.lb_falhas.setText('%d falha(s) ativa(s), %d travada(s)' % (n_at, n_tr))
            cor = RISCO
        else:
            self.lb_falhas.setText('Todas as %d falhas OK' % len(P.FALHAS))
            cor = OK
        self.lb_falhas.setStyleSheet('font-size:13pt;font-weight:700;color:white;background:%s;padding:8px;border-radius:3px' % cor)

    def _celulas(self):
        e, L = self.estado, self.limites
        if not e.cel.size:
            return
        v = e.cel.copy()
        cores, contorno = [], [ROXO if e.bal_celula(g) else None for g in range(len(v))]
        for x in v:
            if np.isnan(x):
                cores.append(CINZA)
            elif x >= L['ov'] or x <= L['uv']:
                cores.append(RISCO)
            elif x >= L['ov'] - 0.05 or x <= L['uv'] + 0.1:
                cores.append(ALERTA)
            else:
                cores.append(AZUL)
        cpn = e.cel_por_no
        rot = ['Célula %d — %s, grupo %d' % (g + 1, self._rotulo_no(g // cpn), g % cpn + 1) for g in range(len(v))]
        if e.soc.get('r_medida') and e.r_cel.size == len(v):
            rot = [t if np.isnan(r) else '%s — %.2f mΩ' % (t, r) for t, r in zip(rot, e.r_cel)]
        ok = v[~np.isnan(v)]
        lo, hi = (ok.min(), ok.max()) if ok.size else (3.0, 4.2)
        faixa = (min(lo, L['uv']) - 0.05 if lo - L['uv'] < 0.15 else lo - 0.05, max(hi, L['ov']) + 0.03 if L['ov'] - hi < 0.1 else hi + 0.05)
        nomes = self._nomes_grupos()
        self.g_cel.set_grupos((e.nos, cpn), len(v) // max(1, len(nomes)), len(v), nomes)
        self.g_cel.set_limites([(L['ov'], RISCO, 'OV %.2f V' % L['ov']), (L['uv'], RISCO, 'UV %.2f V' % L['uv'])])
        self.g_cel.atualiza(v, cores, rot, faixa[0] - 1.0, faixa, contorno)

    def _soc(self):
        e = self.estado
        z, r, k = e.soc, e.rint, e.link
        ok = z.get('valido', False)
        medida = ok and bool(z.get('r_medida'))
        sem = '' if ok or not z else 'sem dados válidos'
        self.s_min.set(z.get('min') if ok else None, '%.1f', sub='célula %d' % (r['soc_min_idx'] + 1) if ok and r else sem)
        self.s_med.set(z.get('medio') if ok else None, '%.1f', sub='± %.1f' % z['duvida'] if ok else sem)
        self.s_max.set(z.get('max') if ok else None, '%.1f', sub=sem)
        aberto = bool(medida and k and k['relacao'] >= k['limite'])
        self.s_link.set(k['relacao'] - 100 if medida and k else None, '%+.0f', cor=RISCO if aberto else None,
                        sub=('%sgrupo %d, abre o SDC em %+d %%' % ('LINK ABERTO? ' if aberto else '', k['idx'] + 1, k['limite'] - 100)) if medida and k else
                        'esperando degrau de corrente' if ok else sem)
        if not self.p_soc.isVisible():
            return
        h = e.copia_hist()
        if len(h['t']):
            t = h['t'] - h['t'][-1]
            self.cv_smin.setData(t, h['soc_min'], connect='finite')
            self.cv_smed.setData(t, h['soc_medio'], connect='finite')
        if not e.r_cel.size:
            return
        v = e.r_cel.copy() if medida else np.full(e.r_cel.size, np.nan)
        v[v == 0] = np.nan
        boas = v[~np.isnan(v)]
        media = boas.mean() if boas.size else 6.0
        lim = media * k.get('limite', 125) / 100.0
        cores = [CINZA if np.isnan(x) else RISCO if x >= lim else ALERTA if x >= media * 1.15 else AZUL for x in v]
        cpn = e.cel_por_no
        rot = ['Célula %d — %s, grupo %d (%.0f %% da média)' % (g + 1, self._rotulo_no(g // cpn), g % cpn + 1, 100 * x / media if x == x else 0) for g, x in enumerate(v)]
        nomes = self._nomes_grupos()
        self.g_r.set_grupos((e.nos, cpn), len(v) // max(1, len(nomes)), len(v), nomes)
        self.g_r.set_limites([(round(lim, 2), RISCO, 'fusible link')] if boas.size else [])
        self.g_r.atualiza(v, cores, rot, 0.0, (0.0, max(lim, boas.max() if boas.size else 0) * 1.15))

    def _barras_temp(self, graf, idx, lim, nm):
        e = self.estado
        if not idx:
            graf.atualiza(np.zeros(0), [], [], 0, (0, 1))
            return
        v = e.temp[idx]
        normal = CIANO if nm == 'placa' else AZUL
        cores = [CINZA if np.isnan(x) else (RISCO if x >= lim[-1][0] else (ALERTA if x >= lim[0][0] - 5 else normal)) for x in v]
        rot = ['%s, TMP%d (%s)' % (self._rotulo_no(g // e.temp_por_no), g % e.temp_por_no, nm) for g in idx]
        graf.set_limites(lim)
        nomes = self._nomes_grupos()
        graf.set_grupos((e.nos, len(idx)), len(idx) // max(1, len(nomes)), len(idx), nomes)
        ok = v[~np.isnan(v)]
        graf.atualiza(v, cores, rot, 0.0, (0, max(ok.max() if ok.size else 30, lim[-1][0]) + 10))

    def _temps(self):
        e, L = self.estado, self.limites
        if not e.temp.size:
            return
        idx_c = [g for g in range(e.temp.size) if not e.eh_placa(g)]
        idx_p = [g for g in range(e.temp.size) if e.eh_placa(g)]
        self._barras_temp(self.g_tc, idx_c, [(L['ot'], RISCO, 'OT %.0f °C' % L['ot'])], 'célula')
        lim_p = [(L['placa_derate'], ALERTA, 'derating %.0f °C' % L['placa_derate']), (L['placa_corte'], RISCO, 'corte %.0f °C' % L['placa_corte'])]
        self._barras_temp(self.g_tp, idx_p, lim_p, 'placa')
        self._barras_temp(self.g_tpb, idx_p, lim_p, 'placa')

    def _balanceamento(self):
        e, L = self.estado, self.limites
        b, s = e.balanco, e.status
        if s:
            self.cb_estado.set('BALANCEANDO' if s['balanceando'] else ('LIGADO' if s['bal_hab'] else 'DESLIGADO'),
                               cor=ROXO if s['balanceando'] else (AZUL if s['bal_hab'] else CINZA))
        if b:
            self.cb_grupos.set(b['grupos'], '%d')
            self.cb_pot.set(b['potencia_w'], '%.1f')
            self.cb_alvo.set(b['alvo_v'], '%.3f')
            lim = b['grupos'] and b['pwm'] < 8
            self.cb_pwm.set(b['pwm'], '%d/8', cor=ALERTA if lim else None, sub='reduzido (temperatura ou orçamento)' if lim else '')
        if not e.nos or not e.cel.size:
            return
        cpn = e.cel_por_no
        if self.tab_bal.rowCount() != e.nos:
            self.tab_bal.setRowCount(e.nos)
            for k in range(12):
                self.tab_bal.setColumnHidden(4 + k, k >= cpn)
            for c, wd in ((0, 60), (1, 70), (2, 100), (3, 130)):
                self.tab_bal.setColumnWidth(c, wd)
            for k in range(cpn):
                self.tab_bal.horizontalHeader().setSectionResizeMode(4 + k, QtWidgets.QHeaderView.Stretch)
        for no in range(e.nos):
            if e.nos >= 20:
                self.tab_bal.setItem(no, 0, item('%d' % (no // 4 + 1), centro=True, negrito=True, cor=AZUL_ESC))
                self.tab_bal.setItem(no, 1, item('CSC%d' % (no % 4), centro=True))
            else:
                self.tab_bal.setItem(no, 0, item('—', centro=True))
                self.tab_bal.setItem(no, 1, item('CSC%d' % no, centro=True))
            tp = np.nan
            if e.temp_por_no and e.canal_placa != 0xFF:
                g = no * e.temp_por_no + e.canal_placa
                tp = e.temp[g] if g < e.temp.size else np.nan
            if np.isnan(tp):
                self.tab_bal.setItem(no, 2, item('—', cor=CINZA, centro=True))
            else:
                cor = RISCO if tp >= L['placa_corte'] else (ALERTA if tp >= L['placa_derate'] else None)
                self.tab_bal.setItem(no, 2, item('%.1f °C' % tp, cor=cor, negrito=bool(cor), centro=True))
            n = 0
            for k in range(cpn):
                g = no * cpn + k
                v = e.cel[g] if g < e.cel.size else np.nan
                bal = e.bal_celula(g)
                n += bal
                self.tab_bal.setItem(no, 4 + k, item('—' if np.isnan(v) else '%.3f' % v, cor='white' if bal else None,
                                                     fundo=ROXO if bal else None, negrito=bal, centro=True))
            self.tab_bal.setItem(no, 3, item('%d balanceando' % n if n else 'parada', cor=ROXO if n else CINZA, negrito=bool(n), centro=True))

    def _historico(self):
        h = self.estado.copia_hist()
        if len(h['t']) < 2:
            return
        t = h['t'] - h['t'][-1]
        self.cv_pack.setData(t, h['pack_v'])
        self.cv_i.setData(t, h['corrente_a'])
        self.p_pack_i.enableAutoRange(axis='y')
        self.cv_min.setData(t, h['min_v'])
        self.cv_max.setData(t, h['max_v'])
        self.cv_tmax.setData(t, h['tmax'])
        self.cv_tmin.setData(t, h['tmin'])
        self.cv_tpl.setData(t, h['tplaca'])

    def closeEvent(self, ev):
        if self.gravando and QtWidgets.QMessageBox.question(
                self, 'Gravando', 'A gravação está no meio. Fechar mesmo assim? A placa fica esperando outra gravação.') != QtWidgets.QMessageBox.Yes:
            ev.ignore()
            return
        if self.csv:
            self.csv[0].close()
        self.desconectar()
        super().closeEvent(ev)


def prepara_app(argv):
    app = QtWidgets.QApplication(argv)
    app.setStyle('Fusion')
    fonte, ok = carrega_fonte()
    app.setFont(QtGui.QFont(fonte, 10))
    app.setStyleSheet(ESTILO % dict(globals(), FONTE=fonte))
    return app, ok


def main():
    app, ok = prepara_app(sys.argv)
    j = Janela(ok)
    j.show()
    if '--sim' in sys.argv:
        j.cb_if.setCurrentIndex(1)
        j.conectar()
    if '--captura' in sys.argv:      # teste: salva uma imagem de cada aba e fecha
        pasta = sys.argv[sys.argv.index('--captura') + 1]

        def captura():
            for k in range(j.abas.count()):
                j.abas.setCurrentIndex(k)
                app.processEvents()
                j.grab().save(os.path.join(pasta, 'aba%d.png' % k))
            j.close()
        QtCore.QTimer.singleShot(6000, captura)
    sys.exit(app.exec())


if __name__ == '__main__':
    main()
