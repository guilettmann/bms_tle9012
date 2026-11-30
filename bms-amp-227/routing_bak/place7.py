"""Posicionamento v2 da slave (155 x 65 mm, 4 camadas), organizado em blocos.

TOP, por coluna de CSC:   rotulo + LED | TLE9012 (180 graus) | C_F/C_FB | R_F | PMOS | R_BAL 4x4 (+ NTC de placa)
BOTTOM, por coluna:       filtros NTC + pull-downs (grade 6x3) | iso UART + desacoplamento (5x3) | alimentacao | R_B
"""
import sys, re, os
import pcbnew

PCB = sys.argv[1]
b = pcbnew.LoadBoard(PCB)
MM, M = pcbnew.FromMM, pcbnew.ToMM
OX, OY, BW, BH = 50.0, 50.0, 155.0, 65.0
GAP = 0.25

b.SetCopperLayerCount(4)
b.GetDesignSettings().SetBoardThickness(MM(1.6))
fps = {f.GetReference(): f for f in b.GetFootprints()}
edges = [d for d in b.GetDrawings() if d.GetLayer() == pcbnew.Edge_Cuts]
pts = [(0, 0), (BW, 0), (BW, BH), (0, BH)]
for i, s_ in enumerate(edges):
    (x1, y1), (x2, y2) = pts[i], pts[(i + 1) % 4]
    s_.SetStart(pcbnew.VECTOR2I(MM(OX + x1), MM(OY + y1)))
    s_.SetEnd(pcbnew.VECTOR2I(MM(OX + x2), MM(OY + y2)))


def rect_of(f):
    cy = f.GetCourtyard(pcbnew.B_CrtYd if f.IsFlipped() else pcbnew.F_CrtYd)
    bb = cy.BBox() if cy.OutlineCount() > 0 else f.GetBoundingBox(False)
    return [M(bb.GetLeft()), M(bb.GetTop()), M(bb.GetRight()), M(bb.GetBottom())]


occ = {"F": [], "B": []}
clashes = []


def overlaps(r, side):
    return [o for o in occ[side] if r[0] < o[2] + GAP and r[2] + GAP > o[0] and r[1] < o[3] + GAP and r[3] + GAP > o[1]]


def setpos(f, u, v, rot=None):
    if rot is not None:
        f.SetOrientationDegrees(rot)
    f.SetPosition(pcbnew.VECTOR2I(MM(OX + u), MM(OY + v)))


def pick_rot(f, rot):
    if rot not in ("V", "H"):
        return rot
    for r in (0, 90, 180, 270):
        f.SetOrientationDegrees(r)
        rc = rect_of(f)
        if ((rc[3] - rc[1]) >= (rc[2] - rc[0])) == (rot == "V"):
            return r
    return 0


def put(f, u, v, rot, side="F"):
    """Centro do courtyard em (u, v), no lado pedido."""
    if (side == "B") != f.IsFlipped():
        f.Flip(f.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
    rot = pick_rot(f, rot)
    setpos(f, 0, 0, rot)
    r = rect_of(f)
    setpos(f, u - ((r[0] + r[2]) / 2 - OX), v - ((r[1] + r[3]) / 2 - OY))
    rr = rect_of(f)
    if overlaps(rr, side):
        clashes.append(f.GetReference())
    occ[side].append(rr)


def face(f, net, want):
    """Gira 180 graus se o pad do net nao estiver do lado pedido ('up' = menor y)."""
    ps = [p for p in f.Pads() if p.GetNumber().isdigit()]
    mine = [p for p in ps if p.GetNetname() == net]
    other = [p for p in ps if p.GetNetname() != net]
    if not mine or not other:
        return
    ym, yo = M(mine[0].GetPosition().y), M(other[0].GetPosition().y)
    if (want == "up") != (ym < yo):
        r = rect_of(f)
        c = pcbnew.VECTOR2I(MM((r[0] + r[2]) / 2), MM((r[1] + r[3]) / 2))
        f.Rotate(c, pcbnew.EDA_ANGLE(180, pcbnew.DEGREES_T))


def keepout(u1, v1, u2, v2, sides="FB"):
    for s in sides:
        occ[s].append([OX + u1, OY + v1, OX + u2, OY + v2])


def text(s, u, v, side="F", size=1.2, bold=False, ang=0):
    t = pcbnew.PCB_TEXT(b)
    if ang:
        t.SetTextAngleDegrees(ang)
    t.SetText(s)
    t.SetLayer(pcbnew.F_SilkS if side == "F" else pcbnew.B_SilkS)
    t.SetTextSize(pcbnew.VECTOR2I(MM(size), MM(size)))
    t.SetTextThickness(MM(size * 0.15))
    t.SetBold(bold)
    if side == "B":
        t.SetMirrored(True)
    t.SetPosition(pcbnew.VECTOR2I(MM(OX + u), MM(OY + v)))
    b.Add(t)


# ---------------------------------------------------------------- furos M3
lib = "C:/Program Files/KiCad/10.0/share/kicad/footprints/MountingHole.pretty"
for i, (u, v) in enumerate([(4, 4), (136.0, 4), (4, BH - 4), (136.0, BH - 4)]):
    h = pcbnew.FootprintLoad(lib, "MountingHole_3.2mm_M3")
    h.SetReference(f"H{i + 1}")
    h.Reference().SetVisible(False)
    h.Value().SetVisible(False)
    try:
        h.SetBoardOnly(True)
    except Exception:
        pass
    b.Add(h)
    setpos(h, u, v)
    keepout(u - 4.6, v - 4.6, u + 4.6, v + 4.6)

# ---------------------------------------------------------------- conectores da borda de baixo
def orient_edge(f):
    for rot in (0, 90, 180, 270):
        f.SetOrientationDegrees(rot)
        pins = [p for p in f.Pads() if p.GetNumber().isdigit()]
        xs = [M(p.GetPosition().x) for p in pins]; ys = [M(p.GetPosition().y) for p in pins]
        r = rect_of(f); cy = sum(ys) / len(ys)
        if (max(xs) - min(xs)) > (max(ys) - min(ys)) and (r[3] - cy) > (cy - r[1]):
            return rot


def place_edge(ref, u_center):
    f = fps[ref]
    setpos(f, 0, 0, orient_edge(f))
    r = rect_of(f)
    setpos(f, OX + u_center - (r[0] + r[2]) / 2, OY + BH - 0.2 - r[3])
    rr = rect_of(f)
    occ["F"].append(rr); occ["B"].append(rr)
    return rr


def orient_right(f):
    for rot in (0, 90, 180, 270):
        f.SetOrientationDegrees(rot)
        pins = [p for p in f.Pads() if p.GetNumber().isdigit()]
        xs = [M(p.GetPosition().x) for p in pins]; ys = [M(p.GetPosition().y) for p in pins]
        r = rect_of(f); cx = sum(xs) / len(xs)
        if (max(ys) - min(ys)) > (max(xs) - min(xs)) and (r[2] - cx) > (cx - r[0]):
            return rot


def place_right(ref, v_center):
    f = fps[ref]
    setpos(f, 0, 0, orient_right(f))
    r = rect_of(f)
    setpos(f, OX + BW - 0.2 - r[2], OY + v_center - (r[1] + r[3]) / 2)
    rr = rect_of(f)
    occ["F"].append(rr); occ["B"].append(rr)
    return rr


r3 = place_right("J3", 16.5)               # NTC1-8  (CSC0 e CSC1), saida pela direita
r4 = place_right("J4", 48.5)               # NTC9-16 (CSC2 e CSC3)
X0, URIGHT = 16.0, r3[0] - OX - 0.3
W = (URIGHT - X0) / 4

# ---------------------------------------------------------------- tomadas: 29 pads de solda (fio AWG22)
PAD_D, PAD_H = 2.0, 1.1
U_FIRST, U_LAST, V_PADS = 18.1, 129.9, 61.8
PITCH_W = (U_LAST - U_FIRST) / 28
LIBDIR = os.path.join(os.path.dirname(os.path.abspath(PCB)), "bms-amp-227-import-fps.pretty")


def wire_fp(ref, first_tap):
    old = fps[ref]
    by_net = {p.GetNetname(): p.GetNumber() for p in old.Pads() if p.GetNetname()}
    taps = sorted((int(n[1:]), n) for n in by_net if re.fullmatch(r"T\d\d", n))
    name = f"WIRE_PADS_{taps[0][1]}_{taps[-1][1]}"
    fp = pcbnew.FOOTPRINT(b)
    fp.SetFPID(pcbnew.LIB_ID("bms-amp-227-import-fps", name))
    fp.SetReference(ref); fp.SetValue(name)
    fp.SetPath(old.GetPath()); fp.SetSheetname(old.GetSheetname()); fp.SetSheetfile(old.GetSheetfile())
    for k, (i, net) in enumerate(taps):
        p = pcbnew.PAD(fp)
        p.SetNumber(by_net[net])
        p.SetAttribute(pcbnew.PAD_ATTRIB_PTH)
        p.SetLayerSet(pcbnew.PAD.PTHMask())
        p.SetShape(pcbnew.F_Cu, pcbnew.PAD_SHAPE_RECT)
        p.SetSize(pcbnew.F_Cu, pcbnew.VECTOR2I(MM(PAD_D), MM(PAD_D)))
        p.SetDrillSize(pcbnew.VECTOR2I(MM(PAD_H), MM(PAD_H)))
        p.SetPosition(pcbnew.VECTOR2I(MM((i - taps[0][0]) * PITCH_W), 0))
        fp.Add(p)
    L = (len(taps) - 1) * PITCH_W
    for lay, mg in ((pcbnew.F_CrtYd, 0.25), (pcbnew.B_CrtYd, 0.25)):
        r = pcbnew.PCB_SHAPE(fp); r.SetShape(pcbnew.SHAPE_T_RECT); r.SetLayer(lay); r.SetWidth(MM(0.05))
        r.SetStart(pcbnew.VECTOR2I(MM(-PAD_D / 2 - mg), MM(-PAD_D / 2 - mg)))
        r.SetEnd(pcbnew.VECTOR2I(MM(L + PAD_D / 2 + mg), MM(PAD_D / 2 + mg)))
        fp.Add(r)
    try:
        pcbnew.FootprintSave(LIBDIR, fp)
    except Exception as e:
        print("biblioteca:", e)
    nets = {p.GetNumber(): p.GetNet() for p in old.Pads()}
    b.Remove(old)
    b.Add(fp)
    for p in fp.Pads():
        p.SetNet(nets[p.GetNumber()])
    fp.SetPosition(pcbnew.VECTOR2I(MM(OX + U_FIRST + taps[0][0] * PITCH_W), MM(OY + V_PADS)))
    fps[ref] = fp
    rr = rect_of(fp)
    occ["F"].append(rr); occ["B"].append(rr)
    for i, net in taps:
        text(net, U_FIRST + i * PITCH_W, V_PADS - 3.3, "F", 0.8, False, 90)
    return rr


r2 = wire_fp("J2", 0)
r5 = wire_fp("J5", 15)
VB = r2[1] - OY - 4.6

print("conectores NTC em u =", round(r3[0] - OX, 1), "..", round(r3[2] - OX, 1), " largura por CSC =", round(W, 2))

for r, s_ in ((r3, "NTC1-8"), (r4, "NTC9-16")):
    text(s_, (r[0] + r[2]) / 2 - OX, (r[1] + r[3]) / 2 - OY, "B", 1.2, True, 90)

# ---------------------------------------------------------------- iso UART: IN (esquerda) e OUT (direita)
TRC = BH / 2                                  # centro do transformador
put(fps["J1"], 8.0, TRC, 180)
_tr = rect_of(fps["J1"])
put(fps["J6"], 8.0, 0, 0)                     # so para medir o conector
_j = rect_of(fps["J6"]); _jc = (_j[1] + _j[3]) / 2 - OY; _jh = _j[3] - _j[1]
occ["F"].pop()
DIO = max((TRC - (_tr[1] - OY)) + _jh / 2 + 0.4, ((_tr[3] - OY) - TRC) + _jh / 2 + 0.4)
put(fps["J6"], 8.0, TRC + DIO, 0); occ["B"].append(rect_of(fps["J6"]))
put(fps["J7"], 8.0, TRC - DIO, 0); occ["B"].append(rect_of(fps["J7"]))
put(fps["R43"], 8.0, TRC - 7.8, "H", "B")     # R_N do lado do CI, sob os pinos 1-3
put(fps["R44"], 8.0, TRC + 7.8, "H", "B")     # R_N do lado do cabo, sob os pinos 4-6
text("IN", 2.2, TRC + DIO, "F", 1.3, True, 90)
text("OUT", 2.2, TRC - DIO, "F", 1.3, True, 90)
text("BMS AMP 227 - SLAVE", BW / 2, 40.0, "B", 2.0, True)
text("4 x TLE9012 - 28S - V1", BW / 2, 43.5, "B", 1.2, False)

# ---------------------------------------------------------------- CSCs
gnd_of = {0: "T00", 1: "T07", 2: "T14", 3: "T21"}
fixed = {"J1", "J2", "J3", "J4", "J5", "J6", "J7", "R43", "R44"}

for k in range(4):
    sfx, x0, gnd = f"_{k}", X0 + k * W, gnd_of[k]
    parts = [f for f in b.GetFootprints() if f.GetSheetname() == f"csc{k}" and f.GetReference() not in fixed]
    N = {f.GetReference(): {p.GetNetname() for p in f.Pads()} for f in parts}
    left = set(f.GetReference() for f in parts)

    def take(pred):
        out = [f for f in parts if f.GetReference() in left and pred(f, N[f.GetReference()], f.GetValue())]
        for f in out:
            left.discard(f.GetReference())
        return out

    def gnum(n):
        g = [x for x in n if re.fullmatch(r"G\d\d" + sfx, x)]
        return int(g[0][1:3]) if g else None

    def unums(n):
        return sorted(int(x[1:3]) for x in n if re.fullmatch(r"U\d\d" + sfx, x))

    ICU, ICV = x0 + W / 2, 7.0
    ic = take(lambda f, n, v: "TLE9012" in v)[0]
    put(ic, ICU, ICV, 180)
    text(f"CSC{k}", x0 + 3.2, 2.6, "F", 1.4, True)

    PITCH = (W - 2.0) / 7
    bx = lambda m: x0 + 1.0 + PITCH * (11 - m + 0.5)       # grupo 11 a esquerda, 5 a direita

    # ---------------- TOP
    for f in take(lambda f, n, v: v == "330nF" and len(unums(n)) == 2):
        put(f, bx(unums(N[f.GetReference()])[0]) - PITCH * 0.25, 15.0, "V")
    for f in take(lambda f, n, v: v == "1nF" and gnum(n)):
        put(f, bx(gnum(N[f.GetReference()])) + PITCH * 0.25, 15.0, "V")
    for f in take(lambda f, n, v: v == "10R" and len(unums(n)) == 1):
        m = unums(N[f.GetReference()])[0]
        put(f, x0 + 1.4 + (12 - m) * (W - 2.8) / 7, 20.0, "V")
        face(f, f"U{m:02d}{sfx}", "up")
    pm = take(lambda f, n, v: v.startswith("BSS215"))
    for f in pm:
        put(f, bx(gnum(N[f.GetReference()])), 25.4, 0)
    # R_BAL em pe: o par de cada grupo na coluna do seu PMOS; NTC de placa entre as filas, no grupo 8
    q_of = {[x for x in N[f.GetReference()] if x.startswith("Net")][0]: gnum(N[f.GetReference()]) for f in pm}
    rbal = take(lambda f, n, v: v == "18R")
    seen = {}
    for f in sorted(rbal, key=lambda f: f.GetReference()):
        m = q_of[[x for x in N[f.GetReference()] if x.startswith("Net")][0]]
        row = seen.get(m, 0); seen[m] = row + 1
        put(f, bx(m), 32.8 if row == 0 else 42.6, "V")
    put(take(lambda f, n, v: v == "NTC")[0], bx(8), 37.7, "H")
    led = take(lambda f, n, v: v == "LED")[0]
    put(led, x0 + 8.0, 2.6, "H")

    # ---------------- BOTTOM
    for f in take(lambda f, n, v: v == "10k" and gnum(n)):              # R_B sob o PMOS
        put(f, bx(gnum(N[f.GetReference()])), 25.4, "V", "B")

    # filtros dos NTCs: um canal por coluna (4,7 nF / 100 R / 10 nF) + coluna 33k, 33k, 680R -> a direita do CI
    pin_x = {p.GetNetname(): M(p.GetPosition().x) - OX for p in ic.Pads()}
    cols = []
    for j in range(5):
        t = f"TMP{j}{sfx}"
        r100 = take(lambda f, n, v, t=t: v == "100R" and t in n)[0]
        c10 = take(lambda f, n, v, t=t: v == "10nF" and t in n)[0]
        o = [x for x in N[r100.GetReference()] if x != t][0]
        c47 = take(lambda f, n, v, o=o: v == "4.7nF" and o in n)[0]
        cols.append((pin_x[t], [c47, r100, c10]))
    cols.sort(key=lambda c: c[0])
    cols.append((99, take(lambda f, n, v: v == "33k") + take(lambda f, n, v: v == "680R")))
    zr0, zr1 = ICU + 3.6, x0 + W - 0.4
    pxr = (zr1 - zr0) / 6
    v0 = 10.6 if k == 3 else 3.0                  # CSC3: abaixo do furo do canto
    for ci, (_, col) in enumerate(cols):
        for ri, f in enumerate(col):
            put(f, zr0 + pxr * (ci + 0.5), v0 + ri * 3.7, "V", "B")
        if ci < 5:
            c47, r100, c10 = col
            t = [x for x in N[c10.GetReference()] if x.startswith("TMP")][0]
            o = [x for x in N[r100.GetReference()] if x != t][0]
            face(c47, o, "down"); face(r100, o, "up"); face(c10, t, "up")

    # iso UART (colunas 39R / 220pF / 1nF) + desacoplamento (VDDC, VREGOUT, VS) -> a esquerda do CI
    zl0, zl1 = x0 + 0.5, ICU - 3.6
    pxl = (zl1 - zl0) / 5
    iso_cols = []
    for line in ("IFH_L", "IFH_H", "IFL_L", "IFL_H"):
        net = f"{line}{sfx}"
        r39 = take(lambda f, n, v, t=net: v == "39R" and t in n)[0]
        node = [x for x in N[r39.GetReference()] if x != net][0]
        c220 = take(lambda f, n, v, o=node: v.startswith("220pF") and o in n)[0]
        c1n = take(lambda f, n, v, o=node: v.startswith("1nF/100V") and o in n)[0]
        iso_cols.append([r39, c220, c1n])
    vddc = take(lambda f, n, v: v == "330nF")[0]
    vreg = take(lambda f, n, v: v == "100nF")[0]
    vs100 = take(lambda f, n, v: v.startswith("100nF/100V") and f"VS{sfx}" in n)[0]
    iso_cols.append([vddc, vreg, vs100])
    for ci, col in enumerate(iso_cols):
        for ri, f in enumerate(col):
            put(f, zl0 + pxl * (ci + 0.5), 3.0 + ri * 3.7, "V", "B")

    # alimentacao (VS e U12P): fila embaixo do bloco da iso UART
    vs1n = take(lambda f, n, v: v.startswith("1nF/100V") and f"VS{sfx}" in n)[0]
    r5vs = take(lambda f, n, v: v == "5R1" and f"VS{sfx}" in n)[0]
    r10 = take(lambda f, n, v: v == "10R")[0]
    c12 = take(lambda f, n, v: v.startswith("100nF/100V"))[0]
    r5u = take(lambda f, n, v: v == "5R1")[0]
    for ci, f in enumerate([vs1n, r5vs, r10, c12, r5u]):
        put(f, zl0 + 1.2 + ci * 2.5, 15.6, "V", "B")
    if left:
        print("sobrou na CSC", k, sorted(left))

# ---------------------------------------------------------------- barreira galvanica (lado do cabo do HM2108NL)
BAR = 4.0                                  # EV.7.5.7, 300-600 V, sob verniz: creepage 4,0 mm
tr = fps["J1"]
TRV = M(tr.GetPosition().y) - OY           # meio do transformador, entre os pinos 1-3 e 4-6
VX = 12.5                                  # faixa vertical entre J6 e J2
band = [(0, TRV - BAR / 2), (VX + BAR, TRV - BAR / 2), (VX + BAR, BH), (VX, BH), (VX, TRV + BAR / 2), (0, TRV + BAR / 2)]
z = pcbnew.ZONE(b)
z.SetIsRuleArea(True)
z.SetLayerSet(pcbnew.LSET.AllCuMask())
z.SetDoNotAllowTracks(True); z.SetDoNotAllowVias(True); z.SetDoNotAllowZoneFills(True)
z.SetDoNotAllowPads(False); z.SetDoNotAllowFootprints(False)
z.SetZoneName("BARREIRA_GALVANICA")
ol = z.Outline(); ol.NewOutline()
for (u, v) in band:
    ol.Append(MM(OX + u), MM(OY + v))
b.Add(z)


def dashed(u1, v1, u2, v2, layer, dash=1.0, gap=0.7):
    L = ((u2 - u1) ** 2 + (v2 - v1) ** 2) ** 0.5
    t = 0.0
    while t < L:
        e = min(t + dash, L)
        sg = pcbnew.PCB_SHAPE(b); sg.SetShape(pcbnew.SHAPE_T_SEGMENT); sg.SetLayer(layer); sg.SetWidth(MM(0.15))
        sg.SetStart(pcbnew.VECTOR2I(MM(OX + u1 + (u2 - u1) * t / L), MM(OY + v1 + (v2 - v1) * t / L)))
        sg.SetEnd(pcbnew.VECTOR2I(MM(OX + u1 + (u2 - u1) * e / L), MM(OY + v1 + (v2 - v1) * e / L)))
        b.Add(sg)
        t = e + gap


# contorno do transformador (componente da barreira) e as duas bordas da faixa, continuas
trr = rect_of(tr)
TU1, TV1, TU2, TV2 = trr[0] - OX - 0.4, trr[1] - OY - 0.4, trr[2] - OX + 0.4, trr[3] - OY + 0.4
VX_ = max(VX, TU2)
for lay in (pcbnew.F_SilkS, pcbnew.B_SilkS):
    # retangulo em volta do HM2108NL
    dashed(TU1, TV1, TU2, TV1, lay); dashed(TU2, TV1, TU2, TV2, lay)
    dashed(TU2, TV2, TU1, TV2, lay); dashed(TU1, TV2, TU1, TV1, lay)
    # borda de cima da faixa (lado do CI): da borda esquerda ate a faixa vertical, e desce ate a borda de baixo
    dashed(0.6, TRV - BAR / 2, VX + BAR, TRV - BAR / 2, lay)
    dashed(VX + BAR, TRV - BAR / 2, VX + BAR, BH - 1.0, lay)
    # borda de baixo da faixa (lado do cabo)
    dashed(0.6, TRV + BAR / 2, VX, TRV + BAR / 2, lay)
    dashed(VX, TRV + BAR / 2, VX, BH - 1.0, lay)

# rotulos: lado do cabo e lado do CI
for s_, vv in (("LADO CI", TRV - 5.6), ("LADO CABO", TRV + 6.2)):
    t2 = pcbnew.PCB_TEXT(b); t2.SetText(s_); t2.SetLayer(pcbnew.F_SilkS)
    t2.SetTextSize(pcbnew.VECTOR2I(MM(0.8), MM(0.8))); t2.SetTextThickness(MM(0.12))
    t2.SetTextAngleDegrees(90)
    t2.SetPosition(pcbnew.VECTOR2I(MM(OX + 1.0), MM(OY + vv)))
    b.Add(t2)

tx = pcbnew.PCB_TEXT(b)
tx.SetText("BARREIRA GALV. >= 4,0 mm (EV.7.5.7)")
tx.SetLayer(pcbnew.F_SilkS)
tx.SetTextSize(pcbnew.VECTOR2I(MM(0.8), MM(0.8))); tx.SetTextThickness(MM(0.12))
tx.SetTextAngleDegrees(90)
tx.SetPosition(pcbnew.VECTOR2I(MM(OX + VX + BAR / 2), MM(OY + (TRV + BAR / 2 + BH - 4.5) / 2 + 1.0)))
b.Add(tx)


def dim(u1, v1, u2, v2, h, prec=pcbnew.DIM_PRECISION_X_X):
    d = pcbnew.PCB_DIM_ALIGNED(b, pcbnew.PCB_DIM_ALIGNED_T)
    d.SetLayer(pcbnew.F_SilkS)
    d.SetStart(pcbnew.VECTOR2I(MM(OX + u1), MM(OY + v1)))
    d.SetEnd(pcbnew.VECTOR2I(MM(OX + u2), MM(OY + v2)))
    d.SetHeight(MM(h))
    d.SetUnits(pcbnew.EDA_UNITS_MM)
    d.SetPrecision(prec)
    d.SetTextSize(pcbnew.VECTOR2I(MM(0.8), MM(0.8)))
    d.SetLineThickness(MM(0.1))
    b.Add(d)


# faixa horizontal (4,0 mm), a esquerda do transformador
dim(2.7, TRV - BAR / 2, 2.7, TRV + BAR / 2, 0.0)
# faixa vertical (4,0 mm), perto da borda de baixo
dim(VX, BH - 3.2, VX + BAR, BH - 3.2, 0.0)
# distancia real atraves do transformador: borda do pad do lado do CI ate a do lado do cabo
pads = [q for q in tr.Pads() if q.GetNumber() in ("1", "6")]
pv = sorted(M(q.GetPosition().y) - OY for q in pads)
ph = M(pads[0].GetSize(pcbnew.F_Cu).y) / 2
dim(TU2 + 1.9, pv[0] + ph, TU2 + 1.9, pv[1] - ph, 0.0, pcbnew.DIM_PRECISION_X_X)

# ---------------------------------------------------------------- designadores na camada Fab
for f in b.GetFootprints():
    if f.GetReference().startswith("H"):
        continue
    ref = f.Reference()
    ref.SetLayer(pcbnew.B_Fab if f.IsFlipped() else pcbnew.F_Fab)
    ref.SetTextSize(pcbnew.VECTOR2I(MM(0.6), MM(0.6)))
    ref.SetTextThickness(MM(0.09))
    ref.SetPosition(f.GetPosition())

# ---------------------------------------------------------------- correcoes vindas do Altium
for f in b.GetFootprints():
    for p in f.Pads():
        if p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH and not p.GetNumber().isdigit() and not p.GetNetname():
            if p.GetSize(pcbnew.F_Cu).x <= p.GetDrillSize().x + 1000:
                p.SetAttribute(pcbnew.PAD_ATTRIB_NPTH)
        if "TLE9012" in f.GetValue():
            p.SetLocalSolderPasteMargin(MM(-0.5) if p.GetNumber() == "49" else 0)

print("sobreposicoes:", clashes)
print("top:", sum(1 for f in b.GetFootprints() if not f.IsFlipped()), " bottom:", sum(1 for f in b.GetFootprints() if f.IsFlipped()))
pcbnew.SaveBoard(PCB, b)
print("salvo")
