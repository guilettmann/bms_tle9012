"""Primeira passada de posicionamento da slave (155 x 65 mm, 4 camadas)."""
import sys, math, re
import pcbnew

PCB = sys.argv[1]
b = pcbnew.LoadBoard(PCB)
MM = pcbnew.FromMM
M = pcbnew.ToMM
OX, OY = 50.0, 50.0           # canto superior esquerdo da placa
BW, BH = 155.0, 65.0
GAP = 0.25                    # folga entre courtyards

b.SetCopperLayerCount(4)
b.GetDesignSettings().SetBoardThickness(MM(1.6))

# ------------------------------------------------------------------ placa
fps = {f.GetReference(): f for f in b.GetFootprints()}
edges = [d for d in b.GetDrawings() if d.GetLayer() == pcbnew.Edge_Cuts]
assert len(edges) == 4, len(edges)
pts = [(0, 0), (BW, 0), (BW, BH), (0, BH)]
for i, s_ in enumerate(edges):
    (x1, y1), (x2, y2) = pts[i], pts[(i + 1) % 4]
    s_.SetStart(pcbnew.VECTOR2I(MM(OX + x1), MM(OY + y1)))
    s_.SetEnd(pcbnew.VECTOR2I(MM(OX + x2), MM(OY + y2)))

fps = {f.GetReference(): f for f in b.GetFootprints()}

# ------------------------------------------------------------------ geometria
def rect_of(f):
    cy = f.GetCourtyard(pcbnew.B_CrtYd if f.IsFlipped() else pcbnew.F_CrtYd)
    if cy.OutlineCount() > 0:
        bb = cy.BBox()
        return [M(bb.GetLeft()), M(bb.GetTop()), M(bb.GetRight()), M(bb.GetBottom())]
    bb = f.GetBoundingBox(False)
    return [M(bb.GetLeft()), M(bb.GetTop()), M(bb.GetRight()), M(bb.GetBottom())]


occ = {"F": [], "B": []}


def overlaps(r, side):
    for o in occ[side]:
        if r[0] < o[2] + GAP and r[2] + GAP > o[0] and r[1] < o[3] + GAP and r[3] + GAP > o[1]:
            return True
    return False


def setpos(f, u, v, rot=None):
    if rot is not None:
        f.SetOrientationDegrees(rot)
    f.SetPosition(pcbnew.VECTOR2I(MM(OX + u), MM(OY + v)))


def commit(f):
    occ["B" if f.IsFlipped() else "F"].append(rect_of(f))


def keepout(u1, v1, u2, v2, side="F"):
    occ[side].append([OX + u1, OY + v1, OX + u2, OY + v2])


def inside(r, region):
    u1, v1, u2, v2 = region
    return r[0] >= OX + u1 and r[1] >= OY + v1 and r[2] <= OX + u2 and r[3] <= OY + v2


def place_near(f, u, v, rot, region, side="F", maxr=20.0):
    if side == "B" and not f.IsFlipped():
        f.Flip(f.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
    step = 0.25
    for ring in range(0, int(maxr / step)):
        cand = [(0, 0)] if ring == 0 else []
        if ring:
            r = ring * step
            n = max(8, int(2 * math.pi * r / step))
            cand = [(r * math.cos(2 * math.pi * i / n), r * math.sin(2 * math.pi * i / n)) for i in range(n)]
        for du, dv in cand:
            setpos(f, u + du, v + dv, rot)
            rr = rect_of(f)
            if inside(rr, region) and not overlaps(rr, side):
                commit(f)
                return True
    return False


# ------------------------------------------------------------------ furos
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
    keepout(u - 4.6, v - 4.6, u + 4.6, v + 4.6)       # 3 mm de cobre livre + raio
    keepout(u - 4.6, v - 4.6, u + 4.6, v + 4.6, "B")

# ------------------------------------------------------------------ conectores na borda de baixo
def orient_edge(f):
    """Gira o conector para os pinos correrem em x e o corpo ficar para +y (borda)."""
    best = None
    for rot in (0, 90, 180, 270):
        f.SetOrientationDegrees(rot)
        pins = [p for p in f.Pads() if p.GetNumber().isdigit()]
        pegs = [p for p in f.Pads() if not p.GetNumber().isdigit()]
        xs = [M(p.GetPosition().x) for p in pins]; ys = [M(p.GetPosition().y) for p in pins]
        along_x = (max(xs) - min(xs)) > (max(ys) - min(ys))
        r = rect_of(f)
        cy = sum(ys) / len(ys)
        body_down = (r[3] - cy) > (cy - r[1])
        if along_x and body_down:
            best = rot
    f.SetOrientationDegrees(best)
    return best


def place_edge(ref, u_left):
    f = fps[ref]
    orient_edge(f)
    setpos(f, 0, 0)
    r = rect_of(f)
    setpos(f, OX + u_left - r[0], OY + BH - 0.2 - r[3])
    commit(f)
    rr = rect_of(f)
    occ["B"].append(rr)                 # THT: bloqueia os dois lados
    return rr


rJ2 = place_edge("J2", 15.0)
rJ3 = place_edge("J3", rJ2[2] - OX + 1.5)
rJ4 = place_edge("J4", 80.0)
rJ5 = place_edge("J5", rJ4[2] - OX + 1.5)
print("conectores de baixo:", [round(x - OX, 1) for x in (rJ2[0], rJ3[2], rJ4[0], rJ5[2])], "topo", round(rJ2[1] - OY, 1))
V_BOT = min(rJ2[1], rJ3[1], rJ4[1], rJ5[1]) - OY - 0.3

# ------------------------------------------------------------------ iso UART: entrada (esq.) e saida (dir.)
J6, J7, TR = fps["J6"], fps["J7"], fps["J1"]
setpos(J6, 8.0, 14.0, 0); commit(J6); occ["B"].append(rect_of(J6))
setpos(J7, BW - 8.0, 14.0, 0); commit(J7); occ["B"].append(rect_of(J7))
setpos(TR, 8.0, 31.0, 0)            # pinos 4-6 (cabo) para cima, 1-3 (CI) para baixo
commit(TR)
reg_left = (0.5, 0.5, 15.5, V_BOT)
place_near(fps["R44"], 8.0, 21.5, 0, reg_left)      # R_N lado do cabo
place_near(fps["R43"], 8.0, 41.5, 0, reg_left)      # R_N lado do CI

# ------------------------------------------------------------------ CSCs
X0, W = 16.0, (BW - 16.0 - 14.0) / 4
print("largura por CSC", round(W, 2))


def net_pads(net):
    return [p for f in b.GetFootprints() for p in f.Pads() if p.GetNetname() == net]


def other_nets(f, exclude):
    return [p.GetNetname() for p in f.Pads() if p.GetNetname() and p.GetNetname() not in exclude]


placed = set(["J1", "J2", "J3", "J4", "J5", "J6", "J7", "R43", "R44"])
failed = []
sheet_of = {f.GetReference(): f.GetSheetname() for f in b.GetFootprints()}
gnd_of = {0: "T00", 1: "T07", 2: "T14", 3: "T21"}

for k in range(4):
    sfx = f"_{k}"
    x0 = X0 + k * W
    region = (x0, 0.5, x0 + W, V_BOT)
    gnd = gnd_of[k]
    parts = [f for f in b.GetFootprints() if f.GetSheetname() == f"csc{k}" and f.GetReference() not in placed]
    ic = [f for f in parts if "TLE9012" in f.GetValue()][0]
    icu, icv = x0 + W / 2, 15.0
    setpos(ic, icu, icv, 180)
    commit(ic)
    placed.add(ic.GetReference())

    def bx(m):              # x do bloco do grupo m (5..11); 11 a esquerda, 5 a direita
        return x0 + 2.4 + (11 - m) * (W - 4.8) / 6

    def nets(f):
        return {p.GetNetname() for p in f.Pads()}

    plan = []
    for f in parts:
        n = nets(f)
        v = f.GetValue()
        gates = [x for x in n if re.fullmatch(r"G(\d\d)" + sfx, x)]
        us = sorted(int(x[1:3]) for x in n if re.fullmatch(r"U(\d\d)" + sfx, x))
        if v.startswith("BSS215"):
            plan.append((1, f, bx(int(gates[0][1:3])), 33.5, 0))
        elif v == "10k":
            plan.append((2, f, bx(int(gates[0][1:3])), 30.2, 90))
        elif v == "1nF" and gates:
            plan.append((2, f, bx(int(gates[0][1:3])) + 0.0, 27.4, 90))
        elif v == "330nF" and len(us) == 2:
            plan.append((0, f, bx(us[0]) - (W - 4.8) / 12, 21.6, 90))
        elif v == "10R" and len(us) == 1:
            m = us[0]
            plan.append((0, f, x0 + 1.6 + (12 - m) * (W - 3.2) / 7, 24.8, 90))
        elif v == "18R":
            qnet = [x for x in n if x.startswith("NetQ")][0]
            q = [g for g in parts if g.GetValue().startswith("BSS215") and qnet in nets(g)][0]
            m = int([x for x in nets(q) if re.fullmatch(r"G(\d\d)" + sfx, x)][0][1:3])
            first = not any(p[1].GetValue() == "18R" and p[5] == m for p in plan if len(p) > 5)
            plan.append((3, f, bx(m), 40.2 if first else 47.0, 90, m))
    for p in sorted(plan, key=lambda t: t[0]):
        f, u, v, rot = p[1], p[2], p[3], p[4]
        if place_near(f, u, v, rot, region, maxr=6):
            placed.add(f.GetReference())
        elif place_near(f, u, v, rot, region, side="B", maxr=6):
            placed.add(f.GetReference()); print("  bottom:", f.GetReference(), f.GetValue())
        else:
            failed.append(f.GetReference())
    # NTC de placa no meio dos R_BAL
    ntc = [f for f in parts if f.GetValue() == "NTC"][0]
    if place_near(ntc, x0 + W / 2, 43.6, 0, region, maxr=8):
        placed.add(ntc.GetReference())
    else:
        place_near(ntc, x0 + W / 2, 43.6, 0, region, side="B", maxr=8); print("  NTC no bottom")
        placed.add(ntc.GetReference())

    # resto: perto dos pads ja posicionados com que dividem net (exceto GND local)
    rest = [f for f in parts if f.GetReference() not in placed]
    for _ in range(3):
        left = []
        for f in sorted(rest, key=lambda f: f.GetReference()):
            pts = []
            for n in other_nets(f, {gnd, ""}):
                for p in net_pads(n):
                    if p.GetParentFootprint().GetReference() in placed and p.GetParentFootprint().GetReference() != f.GetReference():
                        q = p.GetPosition(); pts.append((M(q.x) - OX, M(q.y) - OY))
            if not pts:
                left.append(f); continue
            u = sum(p[0] for p in pts) / len(pts); v = sum(p[1] for p in pts) / len(pts)
            if place_near(f, u, v, 90, region, maxr=10):
                placed.add(f.GetReference())
            elif place_near(f, u, v, 90, region, side="B", maxr=10):
                placed.add(f.GetReference()); print("  bottom:", f.GetReference(), f.GetValue())
            else:
                failed.append(f.GetReference())
        rest = left
    failed += [f.GetReference() for f in rest]

others = [f for f in b.GetFootprints() if f.GetReference() not in placed and not f.GetReference().startswith("H")]
print("sem lugar:", failed, [f.GetReference() for f in others])
n_bot = sum(1 for f in b.GetFootprints() if f.IsFlipped())
print("no bottom:", n_bot)
pcbnew.SaveBoard(PCB, b)
print("salvo")
