"""Remove, em ciclos, trilhas soltas (ponta que nao toca nada do mesmo net), vias ligadas a menos de 2 camadas
e trilhas duplicadas. Itens travados ficam. Geometria exata, sem depender do relatorio do DRC."""
import sys, math, pcbnew
from collections import defaultdict
pcb = sys.argv[1]
b = pcbnew.LoadBoard(pcb); M = pcbnew.ToMM
EPS = 0.002
pads = defaultdict(list)
for f in b.GetFootprints():
    for p in f.Pads():
        pads[p.GetNetname()].append(p)
zfill = defaultdict(list)            # (net, layer) -> polys
for z in b.Zones():
    if z.GetIsRuleArea(): continue
    for L in z.GetLayerSet().Seq():
        if z.IsOnLayer(L):
            zfill[(z.GetNetname(), L)].append(z.GetFilledPolysList(L))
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
    for poly in zfill.get((net, L), ()):
        if poly.Contains(v):
            return True
    return False
total = dup = 0
# duplicadas
seen = set(); dl = []
for t in list(b.GetTracks()):
    if t.GetClass() == "PCB_VIA" or t.IsLocked(): continue
    s, e = t.GetStart(), t.GetEnd()
    a, c = sorted([(s.x, s.y), (e.x, e.y)])
    k = (t.GetNetname(), t.GetLayer(), a, c)
    if k in seen: dl.append(t)
    else: seen.add(k)
removed = list(dl)              # mantem referencias vivas
for t in dl: b.Remove(t)
dup = len(dl)
for it in range(60):
    bynet = defaultdict(list)
    for t in list(b.Tracks()):
        bynet[t.GetNetname()].append(t)
    kill = []
    for net, items in bynet.items():
        for t in items:
            if t.IsLocked(): continue
            if t.GetClass() == "PCB_VIA":
                x, y = M(t.GetPosition().x), M(t.GetPosition().y)
                n = sum(1 for L in t.GetLayerSet().Seq() if touches(net, L, x, y, t))
                if n < 2: kill.append(t)
            else:
                L = t.GetLayer()
                for q in (t.GetStart(), t.GetEnd()):
                    if not touches(net, L, M(q.x), M(q.y), t):
                        kill.append(t); break
    if not kill: break
    for t in kill: b.Remove(t)
    removed += kill
    total += len(kill)
pcbnew.SaveBoard(pcb, b); print(f"duplicadas {dup}; soltas {total} em {it + 1} ciclos")
