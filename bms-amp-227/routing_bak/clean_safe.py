"""Remove trilhas/vias que o DRC acusa como soltas (casamento exato: net, camada, comprimento e ponto)
e segue a cadeia de segmentos soltos a partir da outra ponta (no de grau 1, sem pad/via/zona)."""
import sys, re, io, pcbnew
from collections import defaultdict
pcb, rpt = sys.argv[1], sys.argv[2]
b = pcbnew.LoadBoard(pcb); M, MM = pcbnew.ToMM, pcbnew.FromMM
txt = io.open(rpt, encoding="utf-8").read()
want = []
for blk in re.findall(r"\[(?:track_dangling|via_dangling)\]:.*?\n(?:    .*\n)+", txt):
    for m in re.finditer(r"@\(([\d.]+) mm, ([\d.]+) mm\): (Track|Via) \[([^\]]*)\](?: on ([^,\n]+?))?(?:, length ([\d.]+) mm)?\n", blk):
        want.append(m.groups())
tracks = list(b.Tracks())
pads = defaultdict(list)
for f in b.GetFootprints():
    for p in f.Pads(): pads[p.GetNetname()].append(p)
zf = defaultdict(list)
for z in b.Zones():
    if z.GetIsRuleArea(): continue
    for L in z.GetLayerSet().Seq(): zf[(z.GetNetname(), L)].append(z.GetFilledPolysList(L))
ends = defaultdict(list)          # (net, layer, x, y) -> trilhas
vias = defaultdict(list)          # (net, x, y)
for t in tracks:
    if t.GetClass() == "PCB_VIA":
        vias[(t.GetNetname(), t.GetPosition().x, t.GetPosition().y)].append(t)
    else:
        for q in (t.GetStart(), t.GetEnd()):
            ends[(t.GetNetname(), t.GetLayer(), q.x, q.y)].append(t)
gone = set()
import math
def seg_d(t, q):
    s, e = t.GetStart(), t.GetEnd()
    dx, dy = e.x - s.x, e.y - s.y; L2 = dx * dx + dy * dy
    u = 0 if L2 == 0 else max(0, min(1, ((q.x - s.x) * dx + (q.y - s.y) * dy) / L2))
    return math.hypot(q.x - s.x - u * dx, q.y - s.y - u * dy)
def anchored(net, L, q, me):
    for t in tracks:
        if id(t) in gone or t is me or t.GetNetname() != net: continue
        if t.GetClass() == "PCB_VIA":
            if math.hypot(t.GetPosition().x - q.x, t.GetPosition().y - q.y) <= t.GetWidth(pcbnew.F_Cu) / 2 + MM(0.01): return True
        elif t.GetLayer() == L and seg_d(t, q) <= t.GetWidth() / 2 + MM(0.01):
            # outra trilha passando por aqui (juncao em T ou sobreposicao) conta como ancora, exceto o vizinho da cadeia
            if not (t.GetStart() == q or t.GetEnd() == q): return True
    if any(p.IsOnLayer(L) and p.HitTest(q, MM(0.01)) for p in pads[net]): return True
    if any(poly.Contains(q) for poly in zf.get((net, L), ())): return True
    return False
rejected = 0
def still_ok():
    b.BuildConnectivity(); c = b.GetConnectivity(); c.RecalculateRatsnest()
    return c.GetUnconnectedCount(False) == 0
def remove(t):
    """remove so se nenhuma ligacao abrir; devolve True se removeu"""
    global rejected
    if id(t) in gone: return False
    b.Remove(t)
    if not still_ok():
        b.Add(t); rejected += 1; return False
    gone.add(id(t)); keep.append(t); return True
keep = []
def peel(t):
    if not remove(t): return
    if t.GetClass() == "PCB_VIA": return
    net, L = t.GetNetname(), t.GetLayer()
    for q in (t.GetStart(), t.GetEnd()):
        nb = [u for u in ends[(net, L, q.x, q.y)] if id(u) not in gone]
        if len(nb) == 1 and not nb[0].IsLocked() and not anchored(net, L, q, t):
            peel(nb[0])
n0 = 0
for x, y, kind, net, layer, ln in want:
    X, Y = MM(float(x)), MM(float(y))
    for t in tracks:
        if id(t) in gone or t.GetNetname() != net: continue
        if kind == "Via":
            if t.GetClass() == "PCB_VIA" and not t.IsLocked() and abs(t.GetPosition().x - X) < 200 and abs(t.GetPosition().y - Y) < 200:
                remove(t); n0 += 1; break
        elif t.GetClass() != "PCB_VIA" and t.GetLayerName() == (layer or "").strip() and abs(M(t.GetLength()) - float(ln)) < 0.0006:
            s, e = t.GetStart(), t.GetEnd()
            if (abs(s.x - X) < 200 and abs(s.y - Y) < 200) or (abs(e.x - X) < 200 and abs(e.y - Y) < 200):
                peel(t); n0 += 1; break
pcbnew.SaveBoard(pcb, b); print(f"citados {len(want)}, casados {n0}, removidos {len(gone)}, recusados (abririam ligacao) {rejected}")
