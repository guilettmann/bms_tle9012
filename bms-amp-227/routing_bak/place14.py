"""Slave 110 x 85 mm, 4 camadas, CSCs em 2 x 2.

Bordas:  esquerda = tensao (J2 T00-T14 em cima, J5 T15-T28 embaixo), saindo para a esquerda
         direita  = NTC (J3 NTC1-8 em cima, J4 NTC9-16 embaixo), saindo para a direita
         baixo    = IN | transformador | OUT, com a barreira galvanica em volta do lado do cabo (esquerda)
CSCs:    CSC0 (cima, esq.)  CSC1 (cima, dir.)  CSC2 (baixo, esq.)  CSC3 (baixo, dir.)
Por CSC (top): rotulo + LED | TLE9012 (180 graus) | C_F/C_FB | R_F | PMOS | R_BAL deitados 5x3 (+ NTC de placa)
Por CSC (bottom): filtros NTC + pull-downs | iso UART + desacoplamento | alimentacao | R_B sob o PMOS
"""
import sys, re
import pcbnew

PCB = sys.argv[1]
b = pcbnew.LoadBoard(PCB)
MM, M = pcbnew.FromMM, pcbnew.ToMM
OX, OY, BW, BH = 50.0, 50.0, 110.0, 85.0
GAP = 0.2
OVH = 1.2                                   # corpo dos conectores de 90 graus para fora da borda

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
    return rr


def face(f, net, want):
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
for i, (u, v) in enumerate([(4, 4), (BW - 4, 4), (4, BH - 4), (BW - 4, BH - 4)]):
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


# ---------------------------------------------------------------- conectores laterais
def orient_side(f, side):
    for rot in (0, 90, 180, 270):
        f.SetOrientationDegrees(rot)
        pins = [p for p in f.Pads() if p.GetNumber().isdigit()]
        xs = [M(p.GetPosition().x) for p in pins]; ys = [M(p.GetPosition().y) for p in pins]
        r = rect_of(f); cx = sum(xs) / len(xs)
        along_y = (max(ys) - min(ys)) > (max(xs) - min(xs))
        body_out = (r[2] - cx) > (cx - r[0]) if side == "R" else (cx - r[0]) > (r[2] - cx)
        if along_y and body_out:
            return rot


def place_side(ref, side, v_top):
    f = fps[ref]
    setpos(f, 0, 0, orient_side(f, side))
    r = rect_of(f)
    du = (OX + BW + OVH - r[2]) if side == "R" else (OX - OVH - r[0])
    setpos(f, du, OY + v_top - r[1])
    rr = rect_of(f)
    occ["F"].append(rr); occ["B"].append(rr)
    return rr


r2 = place_side("J2", "L", 9.0)            # T00-T14, ao lado da fileira de cima
r5 = place_side("J5", "L", 42.6)           # T15-T28, ao lado da fileira de baixo
r3 = place_side("J3", "R", 9.0)            # NTC1-8
r4 = place_side("J4", "R", 41.6)           # NTC9-16
for r, s_ in ((r2, "T00-T14"), (r5, "T15-T28"), (r3, "NTC1-8"), (r4, "NTC9-16")):
    text(s_, (r[0] + r[2]) / 2 - OX, r[1] - OY - 0.75, "F", 1.0, True)      # rotulo em cima, no silk de cima

def pin_mark(ref, net, where):
    p = [q for q in fps[ref].Pads() if q.GetNetname() == net][0]
    u, v = M(p.GetPosition().x) - OX, M(p.GetPosition().y) - OY
    rad = M(p.GetSize(pcbnew.F_Cu).x) / 2
    du = -(rad + 1.75) if where == "L" else (rad + 1.75)
    text(net, u + du, v, "B", 0.9, True)


pin_mark("J2", "T00", "L"); pin_mark("J2", "T14", "R")      # T00 = pino 1 (comeco), T14 = pino 13 (fim)
pin_mark("J5", "T15", "L"); pin_mark("J5", "T28", "R")      # T15 = pino 1, T28 = pino 8
XL = max(r2[2], r5[2]) - OX + 0.3            # inicio da area das CSCs
XR = min(r3[0], r4[0]) - OX - 0.3            # fim
W = (XR - XL) / 2
YB = 71.0                                    # fim das CSCs (comeca a faixa de baixo)
H = YB / 2
print(f"CSC: {W:.2f} x {H:.2f} mm (x {XL:.1f}..{XR:.1f})")

# ---------------------------------------------------------------- faixa de baixo: IN | transformador | OUT
TRU, TRV = (XL + XR) / 2, 79.5
tr = fps["J1"]
for rot in (90, 270):                         # pinos 4-6 (cabo) para a esquerda
    tr.SetOrientationDegrees(rot)
    pz = {p.GetNumber(): M(p.GetPosition().x) for p in tr.Pads()}
    if pz["4"] < pz["1"]:
        break
put(tr, TRU, TRV, rot)
UIO = 13.45                                   # IN e OUT encostados nos furos de baixo
put(fps["J6"], UIO, 80.2, "H"); occ["B"].append(rect_of(fps["J6"]))           # IN  (lado do cabo)
put(fps["J7"], BW - UIO, 80.2, "H"); occ["B"].append(rect_of(fps["J7"]))      # OUT (lado do CI)
put(fps["R44"], TRU - 7.8, TRV, "V", "B")      # R_N do lado do cabo
put(fps["R43"], TRU + 7.8, TRV, "V", "B")      # R_N do lado do CI
text("IN", UIO + 6.0, 80.2, "F", 1.3, True, 90)
text("OUT", BW - UIO - 6.0, 80.2, "F", 1.3, True, 90)
text("BMS AMP 227 - SLAVE", XL + W * 1.5, YB - 6.0, "B", 1.6, True)
text("4 x TLE9012 - 28S - V1", XL + W * 1.5, YB - 3.6, "B", 1.0, False)

# ---------------------------------------------------------------- CSCs
gnd_of = {0: "T00", 1: "T07", 2: "T14", 3: "T21"}
origin = {0: (XL, 0.0), 1: (XL + W, 0.0), 2: (XL, H), 3: (XL + W, H)}
fixed = {"J1", "J2", "J3", "J4", "J5", "J6", "J7", "R43", "R44"}

for k in range(4):
    sfx, gnd = f"_{k}", gnd_of[k]
    x0, y0 = origin[k]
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

    ICU, ICV = x0 + W / 2, y0 + 5.6
    ic = take(lambda f, n, v: "TLE9012" in v)[0]
    put(ic, ICU, ICV, 180)
    text(f"CSC{k}", x0 + 3.4, y0 + 2.4, "F", 1.4, True)
    led = take(lambda f, n, v: v == "LED")[0]
    put(led, x0 + 8.6, y0 + 2.4, "H")

    # 7 colunas por CSC (uma por grupo de balanceamento, 11 -> 5); tomadas U nas divisas das colunas
    PITCH = (W - 1.0) / 7
    bx = lambda m: x0 + 0.5 + PITCH * (11 - m + 0.5)
    ux = lambda m: x0 + 0.5 + PITCH * (12 - m)          # divisa entre colunas (tomada U)
    ux = lambda m, _u=ux: min(max(_u(m), x0 + 1.3), x0 + W - 1.3)

    # ---------------- TOP: R_F (divisas) | PMOS (centros) | R_BAL em pe, 2 por coluna
    for f in take(lambda f, n, v: v == "10R" and len(unums(n)) == 1):
        m = unums(N[f.GetReference()])[0]
        put(f, ux(m), y0 + 13.3, "V")
        face(f, f"U{m:02d}{sfx}", "up")
    pm = take(lambda f, n, v: v.startswith("BSS215"))
    for f in pm:
        put(f, bx(gnum(N[f.GetReference()])), y0 + 17.8, 0)
    put(take(lambda f, n, v: v == "NTC")[0], x0 + 0.5 + PITCH * 4, y0 + 17.8, "V")   # NTC de placa entre os PMOS, colado nos R_BAL
    q_of = {[x for x in N[f.GetReference()] if x.startswith("Net")][0]: gnum(N[f.GetReference()]) for f in pm}
    rbal = take(lambda f, n, v: v == "18R")
    rbal.sort(key=lambda f: (-q_of[[x for x in N[f.GetReference()] if x.startswith("Net")][0]], f.GetReference()))
    for i, f in enumerate(rbal):
        g = q_of[[x for x in N[f.GetReference()] if x.startswith("Net")][0]]
        put(f, bx(g), y0 + (23.9 if i % 2 == 0 else 31.7), "V")

    # ---------------- BOTTOM: sob R_F/PMOS, por coluna C_F | R_B | C_FB; nada sob os R_BAL (cobre para o calor)
    for f in take(lambda f, n, v: v == "330nF" and len(unums(n)) == 2):
        put(f, bx(unums(N[f.GetReference()])[0]) - 1.75, y0 + 13.3, "V", "B")
    for f in take(lambda f, n, v: v == "10k" and gnum(n)):
        put(f, bx(gnum(N[f.GetReference()])), y0 + 13.3, "V", "B")
    for f in take(lambda f, n, v: v == "1nF" and gnum(n)):
        put(f, bx(gnum(N[f.GetReference()])) + 1.75, y0 + 13.3, "V", "B")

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
    for ci, (_, col) in enumerate(cols):
        for ri, f in enumerate(col):
            put(f, zr0 + pxr * (ci + 0.5), y0 + 2.4 + ri * 3.6, "V", "B")
        if ci < 5:
            c47, r100, c10 = col
            t = [x for x in N[c10.GetReference()] if x.startswith("TMP")][0]
            o = [x for x in N[r100.GetReference()] if x != t][0]
            face(c47, o, "down"); face(r100, o, "up"); face(c10, t, "up")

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
            put(f, zl0 + pxl * (ci + 0.5), y0 + 2.4 + ri * 3.6, "V", "B")

    vs1n = take(lambda f, n, v: v.startswith("1nF/100V") and f"VS{sfx}" in n)[0]
    r5vs = take(lambda f, n, v: v == "5R1" and f"VS{sfx}" in n)[0]
    r10 = take(lambda f, n, v: v == "10R")[0]
    c12 = take(lambda f, n, v: v.startswith("100nF/100V"))[0]
    r5u = take(lambda f, n, v: v == "5R1")[0]
    for ci, f in enumerate([vs1n, r5vs, r10, c12, r5u]):
        put(f, ICU - 7.0 + ci * 3.5, y0 + 17.8, "V", "B")                   # alimentacao sob a fila dos PMOS
    if left:
        print("sobrou na CSC", k, sorted(left))

# ---------------------------------------------------------------- barreira galvanica (lado do cabo = esquerda, embaixo)
BAR = 4.0
band = [(0, YB + 0.4), (TRU + BAR / 2, YB + 0.4), (TRU + BAR / 2, BH), (TRU - BAR / 2, BH),
        (TRU - BAR / 2, YB + 0.4 + BAR), (0, YB + 0.4 + BAR)]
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


trr = rect_of(tr)
TU1, TV1, TU2, TV2 = trr[0] - OX - 0.4, trr[1] - OY - 0.4, trr[2] - OX + 0.4, trr[3] - OY + 0.4
for lay in (pcbnew.F_SilkS, pcbnew.B_SilkS):
    dashed(TU1, TV1, TU2, TV1, lay); dashed(TU2, TV1, TU2, TV2, lay)
    dashed(TU2, TV2, TU1, TV2, lay); dashed(TU1, TV2, TU1, TV1, lay)
    dashed(0.6, YB + 0.4, TRU + BAR / 2, YB + 0.4, lay)
    dashed(TRU + BAR / 2, YB + 0.4, TRU + BAR / 2, BH - 0.6, lay)
    dashed(0.6, YB + 0.4 + BAR, TRU - BAR / 2, YB + 0.4 + BAR, lay)
    dashed(TRU - BAR / 2, YB + 0.4 + BAR, TRU - BAR / 2, BH - 0.6, lay)
for s_, du in (("CABLE SIDE", -4.6), ("IC SIDE", 4.6)):
    t2 = pcbnew.PCB_TEXT(b); t2.SetText(s_); t2.SetLayer(pcbnew.F_SilkS)
    t2.SetTextSize(pcbnew.VECTOR2I(MM(0.8), MM(0.8))); t2.SetTextThickness(MM(0.12))
    t2.SetTextAngleDegrees(90)
    t2.SetPosition(pcbnew.VECTOR2I(MM(OX + TRU + du), MM(OY + TRV)))
    b.Add(t2)
tx = pcbnew.PCB_TEXT(b)
tx.SetText("ISOLATION >= 4.0 mm (EV.7.5.7)")
tx.SetLayer(pcbnew.F_SilkS)
tx.SetTextSize(pcbnew.VECTOR2I(MM(0.8), MM(0.8))); tx.SetTextThickness(MM(0.12))
tx.SetPosition(pcbnew.VECTOR2I(MM(OX + (TU1 + 2.0) / 2 + 6.0), MM(OY + YB + 0.4 + BAR / 2)))
b.Add(tx)


def dim(u1, v1, u2, v2, h):
    d = pcbnew.PCB_DIM_ALIGNED(b, pcbnew.PCB_DIM_ALIGNED_T)
    d.SetLayer(pcbnew.F_SilkS)
    d.SetStart(pcbnew.VECTOR2I(MM(OX + u1), MM(OY + v1)))
    d.SetEnd(pcbnew.VECTOR2I(MM(OX + u2), MM(OY + v2)))
    d.SetHeight(MM(h))
    d.SetUnits(pcbnew.EDA_UNITS_MM)
    d.SetPrecision(pcbnew.DIM_PRECISION_X_X)
    d.SetTextSize(pcbnew.VECTOR2I(MM(0.8), MM(0.8)))
    d.SetLineThickness(MM(0.1))
    d.SetUnitsFormat(pcbnew.DIM_UNITS_FORMAT_NO_SUFFIX)
    L = ((u2 - u1) ** 2 + (v2 - v1) ** 2) ** 0.5
    d.SetOverrideTextEnabled(True)
    d.SetOverrideText(f"{L:.1f} mm")
    b.Add(d)
    return d


dim(2.5, YB + 0.4, 2.5, YB + 0.4 + BAR, 0.0)                     # largura da faixa
pads = [q for q in tr.Pads() if q.GetNumber() in ("1", "6")]
pu = sorted(M(q.GetPosition().x) - OX for q in pads)
ph = M(pads[0].GetSize(pcbnew.F_Cu).y) / 2
dd = dim(pu[0] + ph, TRV + 2.2, pu[1] - ph, TRV + 2.2, 0.0)       # isolacao do transformador, dentro do corpo
dd.SetKeepTextAligned(False)
dd.SetTextPositionMode(pcbnew.DIM_TEXT_POSITION_MANUAL)
dd.SetTextAngleDegrees(90)
dd.SetTextPos(pcbnew.VECTOR2I(MM(OX + TRU), MM(OY + TRV - 1.2)))

# ---------------------------------------------------------------- designadores na Fab e correcoes do Altium
for f in b.GetFootprints():
    if f.GetReference().startswith("H"):
        continue
    ref = f.Reference()
    ref.SetLayer(pcbnew.B_Fab if f.IsFlipped() else pcbnew.F_Fab)
    ref.SetTextSize(pcbnew.VECTOR2I(MM(0.6), MM(0.6)))
    ref.SetTextThickness(MM(0.09))
    ref.SetPosition(f.GetPosition())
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
