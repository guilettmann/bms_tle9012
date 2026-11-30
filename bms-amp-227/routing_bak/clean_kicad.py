"""Remove trilhas/vias soltas usando o proprio teste do KiCad (TestTrackEndpointDangling), em ciclos,
e trilhas duplicadas. Itens travados ficam."""
import sys, pcbnew
pcb = sys.argv[1]
b = pcbnew.LoadBoard(pcb)
keep = []
import math
from collections import defaultdict
M = pcbnew.ToMM
EPS = 0.002
pads = defaultdict(list)
for f in b.GetFootprints():
    for p in f.Pads():
        pads[p.GetNetname()].append(p)
zfill2 = defaultdict(list)            # (net, layer) -> polys
for z in b.Zones():
    if z.GetIsRuleArea(): continue
    for L in z.GetLayerSet().Seq():
        if z.IsOnLayer(L):
            zfill2[(z.GetNetname(), L)].append(z.GetFilledPolysList(L))
def on_seg(t, x, y, tol):
    s, e = t.GetStart(), t.GetEnd()
    sx, sy, ex, ey = M(s.x), M(s.y), M(e.x), M(e.y)
    dx, dy = ex - sx, ey - sy; L2 = dx * dx + dy * dy
    u = 0 if L2 == 0 else max(0, min(1, ((x - sx) * dx + (y - sy) * dy) / L2))
    return math.hypot(x - sx - u * dx, y - sy - u * dy) <= tol
def touches(net, L, x, y, me):
    v = pcbnew.VECTOR2I(pcbnew.FromMM(x), pcbnew.FromMM(y))
    for p in pads[net]:
        if p.IsOnLayer(L) and p.HitTest(v, pcbnew.FromMM(EPS)):
            return True
    for t in bynet[net]:
        if t is me: continue
        if t.GetClass() == "PCB_VIA":
            if math.hypot(M(t.GetPosition().x) - x, M(t.GetPosition().y) - y) <= M(t.GetWidth(pcbnew.F_Cu)) / 2 + EPS:
                return True
        elif t.GetLayer() == L and on_seg(t, x, y, M(t.GetWidth()) / 2 + EPS):
            return True
    for poly in zfill2.get((net, L), ()):
        if poly.Contains(v):
            return True
    return False
seen = set(); dl = []
for t in list(b.Tracks()):
    if t.GetClass() == "PCB_VIA" or t.IsLocked(): continue
    s, e = t.GetStart(), t.GetEnd()
    a, c = sorted([(s.x, s.y), (e.x, e.y)])
    k = (t.GetNetname(), t.GetLayer(), a, c)
    if k in seen: dl.append(t)
    else: seen.add(k)
for t in dl: b.Remove(t)
keep += dl
total = 0
from collections import defaultdict
zf = defaultdict(list)
for z in b.Zones():
    if z.GetIsRuleArea(): continue
    for L in z.GetLayerSet().Seq():
        zf[(z.GetNetname(), L)].append(z.GetFilledPolysList(L))
def in_zone(t):
    if t.GetClass() == "PCB_VIA":
        pts = [(t.GetPosition(), L) for L in t.GetLayerSet().Seq()]
    else:
        pts = [(t.GetStart(), t.GetLayer()), (t.GetEnd(), t.GetLayer())]
    return any(poly.Contains(q) for q, L in pts for poly in zf.get((t.GetNetname(), L), ()))
for it in range(80):
    b.BuildConnectivity()
    conn = b.GetConnectivity()
    bynet = defaultdict(list)
    for t in list(b.Tracks()):
        bynet[t.GetNetname()].append(t)
    def geo_dangling(t):
        net = t.GetNetname()
        if t.GetClass() == "PCB_VIA":
            x, y = M(t.GetPosition().x), M(t.GetPosition().y)
            return sum(1 for L in t.GetLayerSet().Seq() if touches(net, L, x, y, t)) < 2
        return any(not touches(net, t.GetLayer(), M(q.x), M(q.y), t) for q in (t.GetStart(), t.GetEnd()))
    globals()["bynet"] = bynet
    kill = [t for t in list(b.Tracks()) if not t.IsLocked() and conn.TestTrackEndpointDangling(t, False) and not in_zone(t) and geo_dangling(t)]
    if not kill: break
    for t in kill: b.Remove(t)
    keep += kill; total += len(kill)
pcbnew.SaveBoard(pcb, b); print(f"duplicadas {len(dl)}; soltas {total} em {it + 1} ciclos")
