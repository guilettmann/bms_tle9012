"""Posicionamento da slave (155 x 65 mm, 4 camadas) em grade por CSC.

Coluna de cada CSC, de cima para baixo:
  NTC filter (15 x 0805)  |  TLE9012 (girado 180: pinos de celula para baixo)
  C_F + C_FB  |  R_F  |  PMOS  |  R_B  |  R_BAL (4 x 4 horizontais, NTC de placa no meio)
Conectores de tensao/NTC na borda de baixo; iso UART: entrada na esquerda, saida na direita.
"""
import sys, math, re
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


def overlaps(r, side):
    return any(r[0] < o[2] + GAP and r[2] + GAP > o[0] and r[1] < o[3] + GAP and r[3] + GAP > o[1] for o in occ[side])


def setpos(f, u, v, rot=None):
    if rot is not None:
        f.SetOrientationDegrees(rot)
    f.SetPosition(pcbnew.VECTOR2I(MM(OX + u), MM(OY + v)))


def pick_rot(f, rot):
    if rot not in ("V", "H"):
        return rot
    for r in (0, 90):
        f.SetOrientationDegrees(r)
        rc = rect_of(f)
        tall = (rc[3] - rc[1]) >= (rc[2] - rc[0])
        if tall == (rot == "V"):
            return r
    return 0


def put(f, u, v, rot, side="F"):
    """Coloca o CENTRO do courtyard em (u, v)."""
    rot = pick_rot(f, rot)
    placed_refs.add(f.GetReference())
    if side == "B" and not f.IsFlipped():
        f.Flip(f.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
    setpos(f, 0, 0, rot)
    r = rect_of(f)
    cu, cv = (r[0] + r[2]) / 2 - OX, (r[1] + r[3]) / 2 - OY
    setpos(f, u - cu, v - cv)
    rr = rect_of(f)
    clash = overlaps(rr, side)
    occ[side].append(rr)
    return clash


def keepout(u1, v1, u2, v2, sides="FB"):
    for s in sides:
        occ[s].append([OX + u1, OY + v1, OX + u2, OY + v2])


def inside(r, reg):
    return r[0] >= OX + reg[0] and r[1] >= OY + reg[1] and r[2] <= OX + reg[2] and r[3] <= OY + reg[3]


def place_near(f, u, v, rot, regions, side="F", maxr=12.0):
    rot = pick_rot(f, rot)
    placed_refs.add(f.GetReference())
    if side == "B" and not f.IsFlipped():
        f.Flip(f.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
    step = 0.25
    for ring in range(int(maxr / step)):
        r = ring * step
        n = 1 if ring == 0 else max(8, int(2 * math.pi * r / step))
        for i in range(n):
            du, dv = (r * math.cos(2 * math.pi * i / n), r * math.sin(2 * math.pi * i / n)) if ring else (0, 0)
            setpos(f, 0, 0, rot)
            rc = rect_of(f)
            cu, cv = (rc[0] + rc[2]) / 2 - OX, (rc[1] + rc[3]) / 2 - OY
            setpos(f, u + du - cu, v + dv - cv)
            rr = rect_of(f)
            if any(inside(rr, g) for g in regions) and not overlaps(rr, side):
                occ[side].append(rr)
                return True
    return False


clashes = []
placed_refs = set()

# ---------------------------------------------------------------- furos M3
lib = "C:/Program Files/KiCad/10.0/share/kicad/footprints/MountingHole.pretty"
for i, (u, v) in enumerate([(4, 4), (BW - 4, 4), (4, BH - 4), (BW - 4, BH - 4)]):
    h = pcbnew.FootprintLoad(lib, "MountingHole_3.2mm_M3")
    h.SetReference(f"H{i + 1}")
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


def place_edge(ref, u_left):
    f = fps[ref]
    rot = orient_edge(f)
    setpos(f, 0, 0, rot)
    r = rect_of(f)
    setpos(f, OX + u_left - r[0], OY + BH - 0.2 - r[3])
    rr = rect_of(f)
    occ["F"].append(rr); occ["B"].append(rr)
    return rr


r2 = place_edge("J2", 16.0)
r3 = place_edge("J3", r2[2] - OX + 2.0)
r4 = place_edge("J4", 81.0)
r5 = place_edge("J5", r4[2] - OX + 2.0)
VB = min(r[1] for r in (r2, r3, r4, r5)) - OY - 0.3
print("topo dos conectores v =", round(VB, 2), " J5 termina em u =", round(r5[2] - OX, 1))

# ---------------------------------------------------------------- iso UART: entrada e transformador
put(fps["J6"], 8.0, 45.0, 0); occ["B"].append(rect_of(fps["J6"]))
put(fps["J1"], 8.0, 27.0, 180)                # pinos 1-3 (lado do CI) para cima
put(fps["R43"], 8.0, 15.6, "H")                # R_N lado do CI
put(fps["R44"], 8.0, 38.4, "H")                # R_N lado do cabo
U_RIGHT = 146.0
put(fps["J7"], 150.5, 45.0, 0); occ["B"].append(rect_of(fps["J7"]))

# ---------------------------------------------------------------- CSCs
X0 = 16.0
W = (U_RIGHT - X0) / 4
gnd_of = {0: "T00", 1: "T07", 2: "T14", 3: "T21"}
print("largura por CSC =", W)

for k in range(4):
    sfx, x0, gnd = f"_{k}", X0 + k * W, gnd_of[k]
    parts = [f for f in b.GetFootprints() if f.GetSheetname() == f"csc{k}"]
    nets = {f.GetReference(): {p.GetNetname() for p in f.Pads()} for f in parts}
    by = lambda pred: [f for f in parts if pred(f, nets[f.GetReference()], f.GetValue())]
    done = set()

    ic = by(lambda f, n, v: "TLE9012" in v)[0]
    ICU, ICV = x0 + W / 2, 12.6
    clashes += [ic.GetReference()] if put(ic, ICU, ICV, 180) else []
    done.add(ic.GetReference())

    def padpos(net):
        for p in ic.Pads():
            if p.GetNetname() == net:
                q = p.GetPosition(); return M(q.x) - OX, M(q.y) - OY
        return None

    def gnum(n):
        g = [x for x in n if re.fullmatch(r"G\d\d" + sfx, x)]
        return int(g[0][1:3]) if g else None

    def unums(n):
        return sorted(int(x[1:3]) for x in n if re.fullmatch(r"U\d\d" + sfx, x))

    # x de cada grupo: grupo 11 a esquerda ... grupo 5 a direita (CI girado 180)
    PITCH = (W - 2.0) / 7
    bx = lambda m: x0 + 1.0 + PITCH * (11 - m + 0.5)

    # --- C_F e C_FB (mesma fila, colados nos pinos)
    for f in by(lambda f, n, v: v == "330nF" and len(unums(n)) == 2):
        m = unums(nets[f.GetReference()])[0]
        clashes += [f.GetReference()] if put(f, bx(m) - PITCH * 0.25, 19.8, "V") else []; done.add(f.GetReference())
    for f in by(lambda f, n, v: v == "1nF" and gnum(n)):
        m = gnum(nets[f.GetReference()])
        clashes += [f.GetReference()] if put(f, bx(m) + PITCH * 0.25, 19.8, "V") else []; done.add(f.GetReference())
    # --- R_F (8): U12 na esquerda ... U05 na direita
    rfs = by(lambda f, n, v: v == "10R" and len(unums(n)) == 1)
    for f in rfs:
        m = unums(nets[f.GetReference()])[0]
        u = x0 + 1.4 + (12 - m) * (W - 2.8) / 7
        clashes += [f.GetReference()] if put(f, u, 24.0, "V") else []; done.add(f.GetReference())
    # --- PMOS e R_B
    for f in by(lambda f, n, v: v.startswith("BSS215")):
        clashes += [f.GetReference()] if put(f, bx(gnum(nets[f.GetReference()])), 28.6, 0) else []; done.add(f.GetReference())
    for f in by(lambda f, n, v: v == "10k" and gnum(n)):
        clashes += [f.GetReference()] if put(f, bx(gnum(nets[f.GetReference()])), 32.6, "V") else []; done.add(f.GetReference())
    # --- R_BAL em grade 4 x 4, NTC de placa nos dois slots do centro de cima
    slots = []
    CW, RH = W / 4, (VB - 34.6) / 4
    for c in range(4):
        for r in range(4):
            if r == 1 and c in (1, 2):
                continue
            slots.append((x0 + CW * (c + 0.5), 34.6 + RH * (r + 0.5)))
    q_of = {}
    for f in by(lambda f, n, v: v.startswith("BSS215")):
        d = [x for x in nets[f.GetReference()] if x.startswith("Net")][0]
        q_of[d] = gnum(nets[f.GetReference()])
    rbal = by(lambda f, n, v: v == "18R")
    rbal.sort(key=lambda f: (-q_of[[x for x in nets[f.GetReference()] if x.startswith("Net")][0]], f.GetReference()))
    for f, (u, v) in zip(rbal, slots):
        clashes += [f.GetReference()] if put(f, u, v, "H") else []; done.add(f.GetReference())
    ntc = by(lambda f, n, v: v == "NTC")[0]
    clashes += [ntc.GetReference()] if put(ntc, x0 + W / 2, 34.6 + RH * 1.5, "H") else []; done.add(ntc.GetReference())

    # --- filtros dos NTCs numa fila em cima do CI, na ordem dos pinos TMP
    chans = []
    for j in range(5):
        tnet = f"TMP{j}{sfx}"
        r100 = by(lambda f, n, v, t=tnet: v == "100R" and t in n)[0]
        c10 = by(lambda f, n, v, t=tnet: v == "10nF" and t in n)[0]
        other = [x for x in nets[r100.GetReference()] if x != tnet][0]
        c47 = by(lambda f, n, v, o=other: v == "4.7nF" and o in n)[0]
        chans.append((padpos(tnet)[0], [c47, r100, c10]))
    chans.sort(key=lambda t: t[0])
    seq = [p for _, ps in chans for p in ps]
    step = (W - 1.0) / len(seq)
    for i, f in enumerate(seq):
        clashes += [f.GetReference()] if put(f, x0 + 0.5 + step * (i + 0.5), 2.6, "V") else []; done.add(f.GetReference())

    # --- resto (iso UART, alimentacao, LED, pull-downs): perto do pino, dos lados do CI
    left = (x0 + 0.15, 4.55, ICU - 5.55, 17.85)
    right = (ICU + 5.55, 4.55, x0 + W - 0.15, 17.85)
    slots_side, used = [], set()
    for (u1, v1, u2, v2) in (left, right):
        nc = int((u2 - u1) // (1.5 + GAP + 0.05)); nr = int((v2 - v1) // (3.2 + GAP + 0.05))
        pu = (u2 - u1) / nc; pv = (v2 - v1) / nr
        slots_side += [(u1 + pu * (i + 0.5), v1 + pv * (j + 0.5)) for i in range(nc) for j in range(nr)]
    for f in sorted([f for f in parts if f.GetReference() not in done and f.GetReference() not in placed_refs], key=lambda f: f.GetReference()):
        n = nets[f.GetReference()] - {gnd, ""}
        tgt = [padpos(x) for x in n if padpos(x)]
        if not tgt:          # sem pino direto: perto de quem ja foi posicionado no mesmo net
            for x in n:
                for g in parts:
                    if g.GetReference() in done and x in nets[g.GetReference()]:
                        q = g.GetPosition(); tgt.append((M(q.x) - OX, M(q.y) - OY))
        if not tgt:
            tgt = [(ICU - 8, 10)]
        u = sum(t[0] for t in tgt) / len(tgt); v = sum(t[1] for t in tgt) / len(tgt)
        best = min((sl for sl in slots_side if sl not in used), key=lambda sl: (sl[0] - u) ** 2 + (sl[1] - v) ** 2, default=None)
        if best is None:
            clashes.append("SEM LUGAR " + f.GetReference()); continue
        used.add(best)
        if put(f, best[0], best[1], "V"):
            clashes.append(f.GetReference())
        done.add(f.GetReference())

# ---------------------------------------------------------------- correcoes de footprint vindas do Altium
n_npth = n_paste = 0
for f in b.GetFootprints():
    for p in f.Pads():
        if p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH and not p.GetNumber().isdigit() and not p.GetNetname():
            sz = p.GetSize(pcbnew.F_Cu); dr = p.GetDrillSize()
            if sz.x <= dr.x + 1000:          # furo do tamanho do pad: pino de fixacao sem cobre
                p.SetAttribute(pcbnew.PAD_ATTRIB_NPTH); n_npth += 1
        if "TLE9012" in f.GetValue() and p.GetNumber() != "49":
            try:
                p.SetLocalSolderPasteMargin(0); n_paste += 1
            except Exception as e:
                print("paste:", e); break
print("pinos de fixacao -> NPTH:", n_npth, " pads do TLE9012 com pasta corrigida:", n_paste)

print("sobreposicoes/sem lugar:", clashes)
print("no bottom:", sum(1 for f in b.GetFootprints() if f.IsFlipped()))
pcbnew.SaveBoard(PCB, b)
print("salvo")
