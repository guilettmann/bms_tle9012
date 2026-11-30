"""Liga um pad ao plano interno do mesmo net: toco curto na camada do pad + via 0,5/0,3 no primeiro ponto livre.
Uso: stitch_pad.py placa REF PINO"""
import sys, math, pcbnew
pcb, ref, num = sys.argv[1:4]
b = pcbnew.LoadBoard(pcb); MM, M = pcbnew.FromMM, pcbnew.ToMM
p = [q for f in b.GetFootprints() if f.GetReference() == ref for q in f.Pads() if q.GetNumber() == num][0]
net = p.GetNetname(); L = p.GetLayer()
px, py = M(p.GetPosition().x), M(p.GetPosition().y)
VD, VH, CL, W = 0.5, 0.3, 0.25, 0.25
shapes = []          # (layer ou None=todas, tipo, dados)
for f in b.GetFootprints():
    for q in f.Pads():
        if q.GetNetname() == net: continue
        bb = q.GetBoundingBox()
        lay = None if q.GetDrillSize().x > 0 else q.GetLayer()
        shapes.append((lay, "r", (M(bb.GetLeft()), M(bb.GetTop()), M(bb.GetRight()), M(bb.GetBottom()))))
for t in b.GetTracks():
    if t.GetNetname() == net: continue
    if t.GetClass() == "PCB_VIA":
        shapes.append((None, "c", (M(t.GetPosition().x), M(t.GetPosition().y), M(t.GetWidth(pcbnew.F_Cu)) / 2)))
    else:
        shapes.append((t.GetLayer(), "s", (M(t.GetStart().x), M(t.GetStart().y), M(t.GetEnd().x), M(t.GetEnd().y), M(t.GetWidth()) / 2)))
def d_pt(kind, g, x, y):
    if kind == "r":
        dx = max(g[0] - x, 0, x - g[2]); dy = max(g[1] - y, 0, y - g[3]); return math.hypot(dx, dy)
    if kind == "c":
        return math.hypot(x - g[0], y - g[1]) - g[2]
    x1, y1, x2, y2, hw = g; dx, dy = x2 - x1, y2 - y1; L2 = dx * dx + dy * dy
    u = 0 if L2 == 0 else max(0, min(1, ((x - x1) * dx + (y - y1) * dy) / L2))
    return math.hypot(x - x1 - u * dx, y - y1 - u * dy) - hw
def free(x, y, r, layer):
    if not (50.0 + 0.3 + r <= x <= 160.0 - 0.3 - r and 50.0 + 0.3 + r <= y <= 135.0 - 0.3 - r): return False
    return all(d_pt(k, g, x, y) >= CL + r for lay, k, g in shapes if layer is None or lay is None or lay == layer)
def seg_free(x1, y1, x2, y2):
    n = max(2, int(math.hypot(x2 - x1, y2 - y1) / 0.05))
    return all(free(x1 + (x2 - x1) * i / n, y1 + (y2 - y1) * i / n, W / 2, L) for i in range(n + 1))
best = None
for R in [0.6 + 0.1 * k for k in range(25)]:
    for a in range(0, 360, 10):
        x = px + R * math.cos(math.radians(a)); y = py + R * math.sin(math.radians(a))
        x, y = round(x, 2), round(y, 2)
        if free(x, y, VD / 2, None) and seg_free(px, py, x, y):
            best = (x, y); break
    if best: break
if not best:
    sys.exit("sem ponto livre")
x, y = best
t = pcbnew.PCB_TRACK(b); t.SetStart(p.GetPosition()); t.SetEnd(pcbnew.VECTOR2I(MM(x), MM(y)))
t.SetWidth(MM(W)); t.SetLayer(L); t.SetNet(p.GetNet()); b.Add(t)
v = pcbnew.PCB_VIA(b); v.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y))); v.SetWidth(MM(VD)); v.SetDrill(MM(VH)); v.SetNet(p.GetNet()); b.Add(v)
pcbnew.SaveBoard(pcb, b); print(f"{ref}.{num} ({net}) -> via em ({x}, {y}), {math.hypot(x - px, y - py):.2f} mm")
