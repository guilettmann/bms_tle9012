"""Roteador A* em grade para as ligacoes que o Freerouting deixou abertas.

Uso: python mini_router.py placa.kicad_pcb drc.rpt
Le as ligacoes abertas do relatorio do DRC (unconnected_items), roteia cada uma respeitando:
  - 0,2 mm entre nets diferentes; 0,6 mm entre nets com mais de 30 V nas camadas externas
  - areas de regra (barreira galvanica, areas termicas dos R_BAL)
  - 0,3 mm ate a borda
e grava trilhas e vias na placa.
"""
import sys, re, io, math, heapq, itertools
import pcbnew

pcb, rpt = sys.argv[1], sys.argv[2]
b = pcbnew.LoadBoard(pcb)
MM, M = pcbnew.FromMM, pcbnew.ToMM
G = 0.1                                   # passo da grade (mm)
LAYERS = [pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.In3_Cu, pcbnew.In4_Cu, pcbnew.B_Cu]
OUTER = {0, 5}
import os
VIA_D, VIA_H = float(os.environ.get("VIA_D", "0.45")), 0.3
EDGE = (50.0, 50.0, 160.0, 135.0)
VG, LIM = 4.2, 30.0

# ---------------------------------------------------------------- faixa de tensao (igual ao prep_fix)
drain_band = {}
for f in b.GetFootprints():
    if f.GetValue().startswith("BSS215"):
        d = {p.GetNumber(): p.GetNetname() for p in f.Pads()}
        j = int(d["2"][1:])
        drain_band[d["3"]] = (j - 1, j)
sheet_of = {}
for f in b.GetFootprints():
    for p in f.Pads():
        sheet_of.setdefault(p.GetNetname(), set()).add(f.GetSheetname())


def band(net):
    m = re.fullmatch(r"T(\d\d)", net)
    if m:
        return (int(m.group(1)),) * 2
    if net in drain_band:
        return drain_band[net]
    m = re.fullmatch(r".*_([0-3])", net)
    if m and not net.startswith("Net"):
        k = int(m.group(1)); return (7 * k, 7 * k + 7)
    m = re.fullmatch(r"NTC(\d+)", net)
    if m:
        k = (int(m.group(1)) - 1) // 4; return (7 * k, 7 * k + 7)
    for pre, bd in {"ISO01": (0, 14), "ISO12": (7, 21), "ISO23": (14, 28), "ISO_IN": (0, 7), "WIRE_OUT": (21, 28)}.items():
        if net.startswith(pre):
            return bd
    sh = {s for s in sheet_of.get(net, set()) if s.startswith("csc")}
    if len(sh) == 1:
        k = int(sh.pop()[3]); return (7 * k, 7 * k + 7)
    return None


def far(a, c):
    A, C = band(a), band(c)
    if A is None or C is None:
        return False
    if A[1] < C[0]:
        return (C[0] - A[1]) * VG > LIM
    if C[1] < A[0]:
        return (A[0] - C[1]) * VG > LIM
    return False


_clr_cache = {}


def clearance(n1, n2, li):
    if li not in OUTER:
        return 0.2
    k = (n1, n2)
    if k not in _clr_cache:
        _clr_cache[k] = 0.6 if far(n1, n2) else 0.2
    return _clr_cache[k]


def width(net):
    if net in ("T00", "T07", "T14", "T21"):
        return 0.25
    if re.fullmatch(r"T\d\d", net) or net in drain_band:
        return 0.3
    return 0.2

# ---------------------------------------------------------------- obstaculos por camada
# forma: ("r", x1, y1, x2, y2) retangulo | ("s", x1, y1, x2, y2, hw) segmento | ("c", x, y, r) circulo
BK = 2.0
buckets = [dict() for _ in LAYERS]


def add(li, shape, net):
    if shape[0] == "r":
        xs, ys = (shape[1], shape[3]), (shape[2], shape[4])
        pad = 0
    elif shape[0] == "s":
        xs, ys = (shape[1], shape[3]), (shape[2], shape[4])
        pad = shape[5]
    else:
        xs, ys = (shape[1], shape[1]), (shape[2], shape[2])
        pad = shape[3]
    x1, x2 = min(xs) - pad - 1, max(xs) + pad + 1
    y1, y2 = min(ys) - pad - 1, max(ys) + pad + 1
    for bx in range(int(x1 // BK), int(x2 // BK) + 1):
        for by in range(int(y1 // BK), int(y2 // BK) + 1):
            buckets[li].setdefault((bx, by), []).append((shape, net))


def load_obstacles():
    for bk in buckets:
        bk.clear()
    for f in b.GetFootprints():
        for p in f.Pads():
            for li, L in enumerate(LAYERS):
                if p.IsOnLayer(L):
                    bb = p.GetBoundingBox()
                    add(li, ("r", M(bb.GetLeft()), M(bb.GetTop()), M(bb.GetRight()), M(bb.GetBottom())), p.GetNetname())
    for t in b.GetTracks():
        n = t.GetNetname()
        s, e = t.GetStart(), t.GetEnd()
        if t.GetClass() == "PCB_VIA":
            r = M(t.GetWidth(pcbnew.F_Cu)) / 2
            for li in range(len(LAYERS)):
                add(li, ("c", M(s.x), M(s.y), r), n)
        else:
            li = LAYERS.index(t.GetLayer()) if t.GetLayer() in LAYERS else None
            if li is not None:
                add(li, ("s", M(s.x), M(s.y), M(e.x), M(e.y), M(t.GetWidth()) / 2), n)


load_obstacles()

holes = []          # (x, y, raio do furo)
for t in b.GetTracks():
    if t.GetClass() == "PCB_VIA":
        holes.append((M(t.GetStart().x), M(t.GetStart().y), VIA_H / 2 if t.GetDrillValue() <= 0 else M(t.GetDrillValue()) / 2))
for f in b.GetFootprints():
    for p in f.Pads():
        if p.GetDrillSize().x > 0:
            q = p.GetPosition(); holes.append((M(q.x), M(q.y), M(p.GetDrillSize().x) / 2))

# areas de regra (sem trilha / sem via) por camada
rule_polys = []
for z in b.Zones():
    if not z.GetIsRuleArea():
        continue
    ol = z.Outline()
    pts = [(M(ol.CVertex(i).x), M(ol.CVertex(i).y)) for i in range(ol.TotalVertices())]
    lays = [li for li, L in enumerate(LAYERS) if z.IsOnLayer(L)]
    rule_polys.append((pts, lays, z.GetDoNotAllowTracks(), z.GetDoNotAllowVias()))


def in_poly(x, y, pts):
    c = False
    j = len(pts) - 1
    for i in range(len(pts)):
        xi, yi = pts[i]; xj, yj = pts[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi + 1e-12) + xi:
            c = not c
        j = i
    return c


def dist(shape, x, y):
    if shape[0] == "r":
        dx = max(shape[1] - x, 0, x - shape[3]); dy = max(shape[2] - y, 0, y - shape[4])
        return math.hypot(dx, dy)
    if shape[0] == "s":
        _, x1, y1, x2, y2, hw = shape
        dx, dy = x2 - x1, y2 - y1
        L2 = dx * dx + dy * dy
        t = 0 if L2 == 0 else max(0, min(1, ((x - x1) * dx + (y - y1) * dy) / L2))
        return math.hypot(x - x1 - t * dx, y - y1 - t * dy) - hw
    return math.hypot(x - shape[1], y - shape[2]) - shape[3]


def free_point(li, x, y, r, net, is_via=False):
    """r = meia largura da trilha (ou raio da via)."""
    if not (EDGE[0] + 0.3 + r <= x <= EDGE[2] - 0.3 - r and EDGE[1] + 0.3 + r <= y <= EDGE[3] - 0.3 - r):
        return False
    rr = r + 0.05
    for pts, lays, no_tr, no_via in rule_polys:
        if li in lays and ((no_tr and not is_via) or (no_via and is_via)):
            for dx, dy in ((0, 0), (rr, 0), (-rr, 0), (0, rr), (0, -rr), (rr * .7, rr * .7), (-rr * .7, rr * .7), (rr * .7, -rr * .7), (-rr * .7, -rr * .7)):
                if in_poly(x + dx, y + dy, pts):
                    return False
    for shape, n in buckets[li].get((int(x // BK), int(y // BK)), ()):
        if n == net and net != "":
            continue
        if dist(shape, x, y) < clearance(net, n, li) + r + 0.005:
            return False
    return True


def via_ok(x, y, net):
    for hx, hy, hr in holes:
        if abs(hx - x) < 2 and abs(hy - y) < 2 and math.hypot(hx - x, hy - y) < hr + VIA_H / 2 + 0.3:
            return False
    for li in range(len(LAYERS)):
        # via de mesmo net tambem precisa de folga de cobre (nao encostar em outra via)
        for shape, n in buckets[li].get((int(x // BK), int(y // BK)), ()):
            if shape[0] == "c" and dist(shape, x, y) < VIA_D / 2 + 0.2:
                return False
    return all(free_point(li, x, y, VIA_D / 2, net, True) for li in range(len(LAYERS)))

# ---------------------------------------------------------------- ligacoes abertas
txt = io.open(rpt, encoding="utf-8").read()
pairs = []
for blk in re.findall(r"\[unconnected_items\]:.*?\n(?:    .*\n)+", txt):
    its = re.findall(r"@\(([\d.]+) mm, ([\d.]+) mm\): (.*)", blk)
    if len(its) == 2:
        pairs.append(its)


def item_targets(x, y, desc):
    """Pontos-alvo (li, gx, gy) dentro do cobre do item."""
    x, y = float(x), float(y)
    net = re.search(r"\[([^\]]+)\]", desc).group(1)
    out = []
    m = re.match(r"(?:PTH )?[Pp]ad (\S+) \[[^\]]+\] of (\S+)", desc)
    if m:
        num, ref = m.groups()
        for f in b.GetFootprints():
            if f.GetReference() != ref:
                continue
            for p in f.Pads():
                if p.GetNumber() == num and p.GetNetname() == net:
                    bb = p.GetBoundingBox()
                    for li, L in enumerate(LAYERS):
                        if p.IsOnLayer(L):
                            gx1, gx2 = M(bb.GetLeft()), M(bb.GetRight())
                            gy1, gy2 = M(bb.GetTop()), M(bb.GetBottom())
                            for gx in frange(gx1 + 0.1, gx2 - 0.1):
                                for gy in frange(gy1 + 0.1, gy2 - 0.1):
                                    out.append((li, round(gx / G), round(gy / G)))
        return net, out
    m = re.match(r"Track \[[^\]]+\] on (.+?), length", desc)
    if m:
        L = m.group(1)
        for t in b.GetTracks():
            if t.GetClass() != "PCB_VIA" and t.GetNetname() == net and t.GetLayerName() == L:
                s, e = t.GetStart(), t.GetEnd()
                if min(math.hypot(M(s.x) - x, M(s.y) - y), math.hypot(M(e.x) - x, M(e.y) - y)) < 0.05 or True:
                    pass
        # usa a posicao informada e os dois extremos da trilha mais proxima
        best = None
        for t in b.GetTracks():
            if t.GetClass() != "PCB_VIA" and t.GetNetname() == net and t.GetLayerName() == L:
                s, e = t.GetStart(), t.GetEnd()
                d = min(math.hypot(M(s.x) - x, M(s.y) - y), math.hypot(M(e.x) - x, M(e.y) - y))
                if best is None or d < best[0]:
                    best = (d, t)
        t = best[1]
        li = LAYERS.index(t.GetLayer())
        s, e = t.GetStart(), t.GetEnd()
        n = max(2, int(M(t.GetLength()) / G))
        for i in range(n + 1):
            px = M(s.x) + (M(e.x) - M(s.x)) * i / n
            py = M(s.y) + (M(e.y) - M(s.y)) * i / n
            out.append((li, round(px / G), round(py / G)))
        return net, out
    m = re.match(r"Via \[[^\]]+\]", desc)
    if m:
        return net, [(li, round(x / G), round(y / G)) for li in range(len(LAYERS))]
    return net, out



def frange(a, c):
    v = a
    while v <= c + 1e-9:
        yield v
        v += G


DIRS = [(1, 0, 1.0), (-1, 0, 1.0), (0, 1, 1.0), (0, -1, 1.0), (1, 1, 1.414), (1, -1, 1.414), (-1, 1, 1.414), (-1, -1, 1.414)]
VIA_COST = 20.0
import os, time
LIMIT = int(os.environ.get("LIMIT", "400000"))
CG = 0.5                                   # grade grossa da heuristica (mm)
NX, NY = int(115 / CG), int(90 / CG)


def coarse_h(goal_pts):
    """Dijkstra multi-origem numa grade de 0,5 mm (sem obstaculos): distancia ate o alvo mais proximo."""
    D = {}
    q = []
    for x, y in goal_pts:
        k = (int((x - 50) / CG), int((y - 50) / CG))
        if k not in D:
            D[k] = 0.0; q.append((0.0, k))
    heapq.heapify(q)
    while q:
        d, (i, j) = heapq.heappop(q)
        if d > D.get((i, j), 1e18):
            continue
        for di, dj, c in DIRS:
            n = (i + di, j + dj)
            if 0 <= n[0] <= NX and 0 <= n[1] <= NY:
                nd = d + c * CG
                if nd < D.get(n, 1e18):
                    D[n] = nd; heapq.heappush(q, (nd, n))
    return D


def route(net, starts, goalset, zgoal, D):
    w = width(net)
    def h(n):
        d = D.get((int((n[1] * G - 50) / CG), int((n[2] * G - 50) / CG)), 0.0)
        return max(0.0, d - 0.75) / G * 0.95
    openq, came, cost = [], {}, {}
    ok_cache = {}

    def ok(li, i, j):
        k = (li, i, j)
        if k not in ok_cache:
            ok_cache[k] = free_point(li, i * G, j * G, w / 2, net)
        return ok_cache[k]

    def is_goal(c):
        return c in goalset or (zgoal is not None and zgoal(c))

    cnt = itertools.count()
    for s in starts:
        cost[s] = 0.0
        heapq.heappush(openq, (h(s), next(cnt), s))
    expanded = 0
    while openq:
        _, _, cur = heapq.heappop(openq)
        if is_goal(cur) and cur not in starts_set:
            path = [cur]
            while cur in came:
                cur = came[cur]; path.append(cur)
            return path[::-1]
        expanded += 1
        if expanded > LIMIT:
            return None
        li, i, j = cur
        for di, dj, c in DIRS:
            nb = (li, i + di, j + dj)
            if not (0 <= nb[1] * G - 50 <= 110 and 0 <= nb[2] * G - 50 <= 85):
                continue
            if nb not in goalset and not ok(*nb):
                continue
            nc = cost[cur] + c
            if nc < cost.get(nb, 1e18):
                cost[nb] = nc; came[nb] = cur
                heapq.heappush(openq, (nc + h(nb), next(cnt), nb))
        if via_ok(i * G, j * G, net):
            for lj in range(len(LAYERS)):
                if lj == li:
                    continue
                nb = (lj, i, j)
                nc = cost[cur] + VIA_COST
                if nc < cost.get(nb, 1e18):
                    cost[nb] = nc; came[nb] = cur
                    heapq.heappush(openq, (nc + h(nb), next(cnt), nb))
    return None
def commit(net, path):
    w = width(net)
    ni = b.FindNet(net)
    segs = 0
    vias = 0
    run = [path[0]]
    for p in path[1:]:
        if p[0] != run[-1][0]:                       # troca de camada = via
            emit(run, w, ni); segs += 1
            v = pcbnew.PCB_VIA(b)
            v.SetPosition(pcbnew.VECTOR2I(MM(p[1] * G), MM(p[2] * G)))
            v.SetWidth(MM(VIA_D)); v.SetDrill(MM(VIA_H)); v.SetNet(ni)
            b.Add(v); vias += 1
            add_shape_all(("c", p[1] * G, p[2] * G, VIA_D / 2), net)
            holes.append((p[1] * G, p[2] * G, VIA_H / 2))
            run = [p]
        else:
            run.append(p)
    emit(run, w, ni); segs += 1
    return segs, vias


def emit(run, w, ni):
    if len(run) < 2:
        return
    li = run[0][0]
    pts = [run[0]]
    for k in range(1, len(run) - 1):
        d1 = (run[k][1] - pts[-1][1], run[k][2] - pts[-1][2])
        d2 = (run[k + 1][1] - run[k][1], run[k + 1][2] - run[k][2])
        if d1[0] * d2[1] - d1[1] * d2[0] != 0:
            pts.append(run[k])
    pts.append(run[-1])
    for a, c in zip(pts, pts[1:]):
        t = pcbnew.PCB_TRACK(b)
        t.SetStart(pcbnew.VECTOR2I(MM(a[1] * G), MM(a[2] * G)))
        t.SetEnd(pcbnew.VECTOR2I(MM(c[1] * G), MM(c[2] * G)))
        t.SetWidth(MM(w)); t.SetLayer(LAYERS[li]); t.SetNet(ni)
        b.Add(t)
        add(li, ("s", a[1] * G, a[2] * G, c[1] * G, c[2] * G, w / 2), ni.GetNetname())


def add_shape_all(shape, net):
    for li in range(len(LAYERS)):
        add(li, shape, net)




# ---------------------------------------------------------------- conectividade real
ZONES = {}
for z in b.Zones():
    if not z.GetIsRuleArea():
        ZONES.setdefault(z.GetNetname(), []).append(z)


def uid(it):
    return it.m_Uuid.AsString()


def island(conn, it):
    seen = {uid(it): it}; todo = [it]
    while todo:
        x = todo.pop()
        for y in conn.GetConnectedItems(x):
            k = uid(y)
            if k not in seen:
                seen[k] = y; todo.append(y)
    return seen


def find_item(x, y, desc):
    x, y = float(x), float(y)
    net = re.search(r"\[([^\]]+)\]", desc).group(1)
    m = re.match(r"(?:PTH )?[Pp]ad (\S+) \[[^\]]+\] of (\S+)", desc)
    if m:
        num, ref = m.groups()
        for f in b.GetFootprints():
            if f.GetReference() == ref:
                for p in f.Pads():
                    if p.GetNumber() == num and p.GetNetname() == net:
                        return net, p
    m = re.match(r"Zone '([^']+)'", desc)
    if m:
        for z in ZONES.get(net, []):
            if z.GetZoneName() == m.group(1):
                return net, z
    best = None
    want_via = desc.startswith("Via")
    for t in b.GetTracks():
        if t.GetNetname() != net or (t.GetClass() == "PCB_VIA") != want_via:
            continue
        s, e = t.GetStart(), t.GetEnd()
        if want_via:
            d = math.hypot(M(s.x) - x, M(s.y) - y)
        else:
            sx, sy, ex, ey = M(s.x), M(s.y), M(e.x), M(e.y)
            dx, dy = ex - sx, ey - sy; L2 = dx * dx + dy * dy
            tt = 0 if L2 == 0 else max(0, min(1, ((x - sx) * dx + (y - sy) * dy) / L2))
            d = math.hypot(x - sx - tt * dx, y - sy - tt * dy)
        if best is None or d < best[0]:
            best = (d, t)
    return net, (best[1] if best else None)


def cells(it):
    out = []
    if isinstance(it, pcbnew.PAD):
        bb = it.GetBoundingBox()
        for li, L in enumerate(LAYERS):
            if it.IsOnLayer(L):
                for gx in frange(M(bb.GetLeft()) + 0.1, M(bb.GetRight()) - 0.1):
                    for gy in frange(M(bb.GetTop()) + 0.1, M(bb.GetBottom()) - 0.1):
                        c = (li, round(gx / G), round(gy / G))
                        # forma real do pad (redondo/oval), nao a caixa
                        if it.HitTest(pcbnew.VECTOR2I(MM(c[1] * G), MM(c[2] * G)), -MM(0.05)):
                            out.append(c)
    elif it.GetClass() == "PCB_VIA":
        p = it.GetPosition()
        out = [(li, round(M(p.x) / G), round(M(p.y) / G)) for li in range(len(LAYERS))]
    elif it.GetClass() in ("PCB_TRACK", "PCB_ARC") and it.GetLayer() in LAYERS:
        li = LAYERS.index(it.GetLayer())
        s, e = it.GetStart(), it.GetEnd()
        n = max(2, int(M(it.GetLength()) / G))
        for i in range(n + 1):
            out.append((li, round((M(s.x) + (M(e.x) - M(s.x)) * i / n) / G), round((M(s.y) + (M(e.y) - M(s.y)) * i / n) / G)))
    return out


def net_items(net):
    for f in b.GetFootprints():
        for p in f.Pads():
            if p.GetNetname() == net:
                yield p
    for t in b.GetTracks():
        if t.GetNetname() == net:
            yield t


t0 = time.time()
done = 0
starts_set = set()
IC = re.compile(r" of U[1-4]")
pairs.sort(key=lambda pr: 0 if any(IC.search(d) for _, _, d in pr) else 1)
for (xa, ya, da), (xb, yb, db) in pairs:
    net, A = find_item(xa, ya, da)
    net2, B = find_item(xb, yb, db)
    if A is None or B is None or net != net2:
        print("pulei:", da, "|", db, flush=True); continue
    b.BuildConnectivity()
    conn = b.GetConnectivity()
    if isinstance(A, pcbnew.ZONE) and not isinstance(B, pcbnew.ZONE):
        A, B = B, A
        xa, ya, da, xb, yb, db = xb, yb, db, xa, ya, da
    if isinstance(A, pcbnew.ZONE):
        # pedaco solto de plano: parte do ponto indicado, alvo = resto do net em outras camadas
        ln = re.search(r" on (.+?), priority", da).group(1)
        li = [k for k, L in enumerate(LAYERS) if b.GetLayerName(L) == ln][0]
        start = [(li, round(float(xa) / G), round(float(ya) / G))]
        excl = set()
        zexcl = {(uid(A), li)}
    else:
        isl = island(conn, A)
        if uid(B) in isl:
            print("ja ligado:", net, flush=True); continue
        start = []
        for it in isl.values():
            if not isinstance(it, pcbnew.ZONE):
                start += cells(it)
        excl = set(isl)
        zexcl = {(uid(it), li) for it in isl.values() if isinstance(it, pcbnew.ZONE)
                 for li, L in enumerate(LAYERS) if it.IsOnLayer(L)}
    if not start:
        print("pulei (sem celulas):", da, flush=True); continue
    goalset, gpts = set(), []
    for it in net_items(net):
        if uid(it) in excl:
            continue
        for c in cells(it):
            goalset.add(c); gpts.append((c[1] * G, c[2] * G))
    zl = []
    for z in ZONES.get(net, []):
        for li, L in enumerate(LAYERS):
            if z.IsOnLayer(L) and (uid(z), li) not in zexcl:
                fp_ = z.GetFilledPolysList(L)
                if fp_.OutlineCount():
                    zl.append((li, fp_))
                    bb = fp_.BBox()
                    for gx in frange(M(bb.GetLeft()), M(bb.GetRight())):
                        pass
    zl_by = {}
    for li, poly in zl:
        zl_by.setdefault(li, []).append(poly)
    zcache = {}

    def zgoal(c):
        if c[0] not in zl_by:
            return False
        if c not in zcache:
            v = pcbnew.VECTOR2I(MM(c[1] * G), MM(c[2] * G))
            zcache[c] = any(p.Contains(v, -1, MM(0.15)) for p in zl_by[c[0]])
        return zcache[c]
    # pontos dos planos para a heuristica (amostra a cada 0,5 mm)
    for li, polys in zl_by.items():
        for poly in polys:
            bb = poly.BBox()
            x = M(bb.GetLeft())
            while x <= M(bb.GetRight()):
                y = M(bb.GetTop())
                while y <= M(bb.GetBottom()):
                    if poly.Contains(pcbnew.VECTOR2I(MM(x), MM(y))):
                        gpts.append((x, y))
                    y += CG
                x += CG
    if not goalset and not zl_by:
        print("pulei (sem alvo):", net, da, flush=True); continue
    D = coarse_h(gpts)
    starts_set = set(start)
    goalset -= starts_set
    path = route(net, start, goalset, zgoal if zl_by else None, D)
    if not path:
        print("SEM CAMINHO:", net, da, "->", db, f"{time.time()-t0:.0f}s", flush=True); continue
    s, v = commit(net, path)
    done += 1
    print(f"ok {net}: {len(path)} passos, {v} vias  {time.time()-t0:.0f}s", flush=True)
    if done % 5 == 0:
        pcbnew.SaveBoard(pcb, b)
print("roteadas:", done, "de", len(pairs))
pcbnew.SaveBoard(pcb, b)
