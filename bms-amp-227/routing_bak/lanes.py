"""Pre-roteamento das ligacoes que atravessam quadrantes (placa 110 x 85, 6 camadas, place14).

In2: tomadas da CSC vizinha (J2 -> CSC1: T07..T14; J5 -> CSC3: T21..T28), barramento sob a faixa dos R_BAL.
In3: NTCs da CSC do outro lado (J3 -> CSC0: NTC1..4; J4 -> CSC2: NTC9..12).
In4: retorno dos NTCs (J3 T00 -> plano da CSC0; J4 T14 -> plano da CSC2) e J2.13 (T14) -> plano da CSC2.
Cada ligacao termina numa via; o Freerouting fecha o resto. Tudo travado (locked).
Ordem das curvas escolhida para as trilhas nao se cruzarem (pino mais baixo vira primeiro).
"""
import sys
import pcbnew

PCB = sys.argv[1]
b = pcbnew.LoadBoard(PCB)
MM, M = pcbnew.FromMM, pcbnew.ToMM
OX, OY = 50.0, 50.0
fp = {f.GetReference(): f for f in b.GetFootprints()}
CLS = {"BAL": (0.4, 0.8, 0.4), "GND": (0.25, 0.6, 0.3), "SIG": (0.2, 0.6, 0.3)}
GNDS = {"T00", "T07", "T14", "T21"}


def kind(net):
    if net in GNDS:
        return "GND"
    return "BAL" if net.startswith("T") else "SIG"


def pin(ref, net=None, num=None):
    for p in fp[ref].Pads():
        if (net and p.GetNetname() == net) or (num and p.GetNumber() == num):
            return (M(p.GetPosition().x) - OX, M(p.GetPosition().y) - OY)
    raise KeyError((ref, net, num))


def rbal_x(net, top_half):
    xs = [(M(p.GetPosition().y) - OY, M(p.GetPosition().x) - OX)
          for f in b.GetFootprints() if f.GetValue() == "18R"
          for p in f.Pads() if p.GetNetname() == net]
    return min(xs)[1]                     # pad da tomada no R_BAL de cima


n_trk = n_via = 0


def path(net, pts, layer, via=True):
    global n_trk, n_via
    w, vd, vh = CLS[kind(net)]
    ni = b.FindNet(net)
    for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
        if abs(x1 - x2) < 1e-6 and abs(y1 - y2) < 1e-6:
            continue
        t = pcbnew.PCB_TRACK(b)
        t.SetStart(pcbnew.VECTOR2I(MM(OX + x1), MM(OY + y1)))
        t.SetEnd(pcbnew.VECTOR2I(MM(OX + x2), MM(OY + y2)))
        t.SetWidth(MM(w)); t.SetLayer(layer); t.SetNet(ni); t.SetLocked(True)
        b.Add(t); n_trk += 1
    if via:
        x, y = pts[-1]
        v = pcbnew.PCB_VIA(b)
        v.SetPosition(pcbnew.VECTOR2I(MM(OX + x), MM(OY + y)))
        v.SetWidth(MM(vd)); v.SetDrill(MM(vh)); v.SetNet(ni); v.SetLocked(True)
        b.Add(v); n_via += 1


GAP = 2.905                    # meio do vao entre colunas de R_BAL (passo 5,81 / 2)
P = 0.85                       # passo do barramento


def taps(conn, nets_band, turns, dest, y0):
    """nets_band: nets na ordem do barramento (de cima para baixo); turns: x da curva de cada net."""
    for i, net in enumerate(nets_band):
        yb = y0 + i * P
        px, py = pin(conn, net)
        pts = [(px, py)]
        if px < 10:                                   # fileira de fora: passa entre os pinos de dentro
            py2 = py + 1.5
            pts += [(px + 1.5, py2)]
            py = py2
        pts += [(turns[net], py), (turns[net], yb), (dest[net], yb)]
        path(net, pts, pcbnew.In2_Cu)


def ntcs(conn, items, layer=pcbnew.In3_Cu):
    """items: (net, turn x ou None, y do barramento, (x, y) da via de destino)."""
    for net, tx, yb, (dx, dy) in items:
        px, py = pin(conn, net)
        ex = (px - 1.5, py - 1.5)                    # sai entre os pinos de retorno
        pts = [(px, py), ex]
        if tx is not None:
            pts += [(tx, ex[1]), (tx, yb)]
        pts += [(dx, yb), (dx, dy)]
        path(net, pts, layer)


def ref_return(conn, net, nums, y_lane, via_xy):
    ys = sorted(pin(conn, num=n)[1] for n in nums)
    x = pin(conn, num=nums[0])[0]
    path(net, [(x, ys[-1]), (x, ys[0])], pcbnew.In4_Cu, via=False)          # une os pinos de retorno
    path(net, [(x, ys[0]), (x - 1.5, ys[0] - 1.5), (x - 1.5, y_lane), via_xy], pcbnew.In4_Cu)


# ------------------------------------------------------------ metade de cima
band = ["T09", "T10", "T11", "T12", "T13", "T14", "T07", "T08"]
turns = {"T14": 13.0, "T13": 13.8, "T12": 14.6, "T11": 15.4, "T10": 16.2, "T09": 17.0, "T07": 13.0, "T08": 13.8}
dest = {n: rbal_x(n, True) + GAP for n in ("T08", "T09", "T10", "T11", "T12", "T13")}
dest.update({"T14": 55.3, "T07": 56.2})
taps("J2", band, turns, dest, 27.8)

ntcs("J3", [("NTC1", 95.0, 26.0, (pin("R39", "NTC1")[0] + 1.4, 4.2)),
            ("NTC2", 95.8, 25.2, (pin("R40", "NTC2")[0] + 1.4, 4.2)),
            ("NTC3", 96.6, 24.4, (pin("R41", "NTC3")[0] + 1.4, 4.2)),
            ("NTC4", None, 23.5, (pin("R42", "NTC4")[0] + 1.4, 4.2))])
ref_return("J3", "T00", ["13", "14", "15", "16"], 21.5, (54.2, 21.5))
# J2.13 (T14) desce por fora dos pinos sem net ate o plano da CSC2
x, y = pin("J2", "T14")
path("T14", [(x, y), (x + 1.35, y + 1.35), (x + 1.35, 39.2), (x + 1.9, 39.2)], pcbnew.In4_Cu)

# ------------------------------------------------------------ metade de baixo
band = ["T22", "T23", "T24", "T25", "T26", "T27", "T28", "T21"]
turns = {"T21": 13.0, "T28": 13.8, "T27": 14.6, "T26": 15.4, "T25": 16.2, "T24": 17.0, "T23": 17.8, "T22": 18.6}
dest = {n: rbal_x(n, False) + GAP for n in ("T22", "T23", "T24", "T25", "T26", "T27")}
dest.update({"T28": 55.3, "T21": 56.2})
taps("J5", band, turns, dest, 63.3)

ntcs("J4", [("NTC9", 95.0, 58.5, (pin("R129", "NTC9")[0] + 1.4, 39.7)),
            ("NTC10", 95.8, 57.7, (pin("R130", "NTC10")[0] + 1.4, 39.7)),
            ("NTC11", 96.6, 56.9, (pin("R131", "NTC11")[0] + 1.4, 39.7)),
            ("NTC12", None, 56.1, (pin("R132", "NTC12")[0] + 1.4, 39.7))])
ref_return("J4", "T14", ["13", "14", "15", "16"], 54.5, (54.2, 54.5))

pcbnew.SaveBoard(PCB, b)
print(f"pre-roteamento: {n_trk} trilhas, {n_via} vias (travadas)")
