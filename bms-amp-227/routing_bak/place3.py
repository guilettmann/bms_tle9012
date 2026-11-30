"""Posicionamento v2 da slave (155 x 65 mm, 4 camadas), organizado em blocos.

TOP, por coluna de CSC:   rotulo + LED | TLE9012 (180 graus) | C_F/C_FB | R_F | PMOS | R_BAL 4x4 (+ NTC de placa)
BOTTOM, por coluna:       filtros NTC + pull-downs (grade 6x3) | iso UART + desacoplamento (5x3) | alimentacao | R_B
"""
import sys, re
import pcbnew

PCB = sys.argv[1]
b = pcbnew.LoadBoard(PCB)
MM, M = pcbnew.FromMM, pcbnew.ToMM
OX, OY, BW, BH = 50.0, 50.0, 155.0, 65.0
GAP = 0.3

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


def keepout(u1, v1, u2, v2, sides="FB"):
    for s in sides:
        occ[s].append([OX + u1, OY + v1, OX + u2, OY + v2])


def text(s, u, v, side="F", size=1.2, bold=False):
    t = pcbnew.PCB_TEXT(b)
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


X0, URIGHT = 16.0, 146.0
W = (URIGHT - X0) / 4
r2 = place_edge("J2", X0 + W * 0.5)        # T00-T14 sob a CSC0
r3 = place_edge("J3", X0 + W * 1.5)        # NTC1-8  sob a CSC1
r4 = place_edge("J4", X0 + W * 2.5)        # NTC9-16 sob a CSC2
r5 = place_edge("J5", X0 + W * 3.5)        # T15-T28 sob a CSC3
VB = min(r[1] for r in (r2, r3, r4, r5)) - OY - 0.4

# rotulos dos conectores (bottom, sob o corpo)
for r, s in ((r2, "T00-T14"), (r3, "NTC1-8"), (r4, "NTC9-16"), (r5, "T15-T28")):
    text(s, (r[0] + r[2]) / 2 - OX, BH - 3.2, "B", 1.2, True)

# ---------------------------------------------------------------- iso UART: IN (esquerda) e OUT (direita)
put(fps["J6"], 8.0, 45.0, 0); occ["B"].append(rect_of(fps["J6"]))
put(fps["J7"], BW - 4.6, 45.0, 0); occ["B"].append(rect_of(fps["J7"]))
put(fps["J1"], 8.0, 26.5, 180)
put(fps["R43"], 8.0, 15.0, "H")
put(fps["R44"], 8.0, 38.2, "H")
text("IN", 8.0, 51.5, "F", 1.5, True)
text("OUT", BW - 4.6, 51.5, "F", 1.5, True)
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

    ICU, ICV = x0 + W / 2, 12.0
    ic = take(lambda f, n, v: "TLE9012" in v)[0]
    put(ic, ICU, ICV, 180)
    text(f"CSC{k}", x0 + 4.0, 2.6, "F", 1.4, True)

    PITCH = (W - 2.0) / 7
    bx = lambda m: x0 + 1.0 + PITCH * (11 - m + 0.5)       # grupo 11 a esquerda, 5 a direita

    # ---------------- TOP
    for f in take(lambda f, n, v: v == "330nF" and len(unums(n)) == 2):
        put(f, bx(unums(N[f.GetReference()])[0]) - PITCH * 0.25, 19.3, "V")
    for f in take(lambda f, n, v: v == "1nF" and gnum(n)):
        put(f, bx(gnum(N[f.GetReference()])) + PITCH * 0.25, 19.3, "V")
    for f in take(lambda f, n, v: v == "10R" and len(unums(n)) == 1):
        m = unums(N[f.GetReference()])[0]
        put(f, x0 + 1.4 + (12 - m) * (W - 2.8) / 7, 23.6, "V")
    pm = take(lambda f, n, v: v.startswith("BSS215"))
    for f in pm:
        put(f, bx(gnum(N[f.GetReference()])), 28.2, 0)
    # R_BAL: grade 4 x 4, NTC de placa nos dois slots centrais da 2a fila
    V0 = 31.4
    CW, RH = W / 4, (VB - V0) / 4
    slots = [(x0 + CW * (c + 0.5), V0 + RH * (r + 0.5)) for c in range(4) for r in range(4) if not (r == 1 and c in (1, 2))]
    q_of = {[x for x in N[f.GetReference()] if x.startswith("Net")][0]: gnum(N[f.GetReference()]) for f in pm}
    rbal = take(lambda f, n, v: v == "18R")
    rbal.sort(key=lambda f: (-q_of[[x for x in N[f.GetReference()] if x.startswith("Net")][0]], f.GetReference()))
    for f, (u, v) in zip(rbal, slots):
        put(f, u, v, "H")
    put(take(lambda f, n, v: v == "NTC")[0], x0 + W / 2, V0 + RH * 1.5, "H")
    led = take(lambda f, n, v: v == "LED")[0]
    put(led, x0 + W - 4.0, 2.6, "H")

    # ---------------- BOTTOM
    for f in take(lambda f, n, v: v == "10k" and gnum(n)):              # R_B sob o PMOS
        put(f, bx(gnum(N[f.GetReference()])), 28.2, "V", "B")

    # filtros dos NTCs (canal por coluna: 4,7 nF / 100 R / 10 nF) + 33k, 33k, 680R
    pin_x = {}
    for p in ic.Pads():
        pin_x[p.GetNetname()] = M(p.GetPosition().x) - OX
    cols = []
    for j in range(5):
        t = f"TMP{j}{sfx}"
        r100 = take(lambda f, n, v, t=t: v == "100R" and t in n)[0]
        c10 = take(lambda f, n, v, t=t: v == "10nF" and t in n)[0]
        o = [x for x in N[r100.GetReference()] if x != t][0]
        c47 = take(lambda f, n, v, o=o: v == "4.7nF" and o in n)[0]
        cols.append((pin_x[t], [c47, r100, c10]))
    cols.sort(key=lambda c: c[0])
    pwm = take(lambda f, n, v: v == "33k")
    rled = take(lambda f, n, v: v == "680R")
    cols.append((99, pwm + rled))
    PX, PY = 3.8, 2.1
    for ci, (_, col) in enumerate(cols):
        for ri, f in enumerate(col):
            put(f, ICU + (ci - 2.5) * PX, 1.4 + 1.05 + ri * PY, "H", "B")

    # iso UART (4 colunas: 39R / 220pF / 1nF) + desacoplamento, a esquerda do CI
    zl0, zl1 = x0 + 0.6, ICU - 5.4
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
            put(f, zl0 + pxl * (ci + 0.5), 9.6 + ri * 3.6, "V", "B")

    # alimentacao (VS e U12P) a direita do CI
    vs1n = take(lambda f, n, v: v.startswith("1nF/100V") and f"VS{sfx}" in n)[0]
    r5vs = take(lambda f, n, v: v == "5R1" and f"VS{sfx}" in n)[0]
    r10 = take(lambda f, n, v: v == "10R")[0]
    c12 = take(lambda f, n, v: v.startswith("100nF/100V"))[0]
    r5u = take(lambda f, n, v: v == "5R1")[0]
    zr0 = ICU + 5.6
    for ci, f in enumerate([vs1n, r5vs, r10, c12, r5u]):
        put(f, zr0 + 1.4 + (ci % 3) * 3.4, 9.8 + (ci // 3) * 4.8, "V", "B")
    if left:
        print("sobrou na CSC", k, sorted(left))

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
