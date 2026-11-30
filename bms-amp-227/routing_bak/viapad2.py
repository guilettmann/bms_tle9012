"""Via-in-pad 0,45/0,3 nos pinos que ficaram sem saida. Pinos vizinhos com via ficam em pontas opostas do pad.
Uso: viapad2.py placa REF:PINO ..."""
import sys, math, pcbnew
pcb = sys.argv[1]
want = [a.split(":") for a in sys.argv[2:]]
b = pcbnew.LoadBoard(pcb)
MM, M = pcbnew.FromMM, pcbnew.ToMM
fp = {f.GetReference(): f for f in b.GetFootprints()}
D, H = 0.45, 0.3
def seg_dist(t, x, y):
    s, e = t.GetStart(), t.GetEnd()
    sx, sy, ex, ey = M(s.x), M(s.y), M(e.x), M(e.y)
    dx, dy = ex - sx, ey - sy; L2 = dx * dx + dy * dy
    u = 0 if L2 == 0 else max(0, min(1, ((x - sx) * dx + (y - sy) * dy) / L2))
    return math.hypot(x - sx - u * dx, y - sy - u * dy)
def pad(ref, num):
    return [p for p in fp[ref].Pads() if p.GetNumber() == num][0]
def pad_via(ref, num):
    p = pad(ref, num); q = p.GetPosition()
    for t in b.GetTracks():
        if t.GetClass() == "PCB_VIA" and t.IsLocked() and t.GetNetname() == p.GetNetname() and math.hypot(M(t.GetPosition().x - q.x), M(t.GetPosition().y - q.y)) < 0.6:
            return t
    return None
def axis(ref, p):
    c = fp[ref].GetPosition(); q = p.GetPosition()
    dx, dy = M(q.x - c.x), M(q.y - c.y)
    return ((1 if dx > 0 else -1), 0) if abs(dx) > abs(dy) else (0, (1 if dy > 0 else -1))
OFF = 0.45                                  # deslocamento do centro do pad para a ponta (pad de 1,35 mm)
targets = {(r, n) for r, n in want}
# vizinhos: o pino com numero par fica na ponta de fora, o impar na de dentro (passo 0,5 mm -> 1 mm entre vias)
moved = placed = rip = 0
for r, n in sorted(targets):
    p = pad(r, n); ux, uy = axis(r, p); q = p.GetPosition()
    k = int(n)
    neigh = [str(k - 1), str(k + 1)]
    has_neigh = any((r, m) in targets or pad_via(r, m) for m in neigh if m.isdigit())
    s = (1 if k % 2 == 0 else -1) if has_neigh else 0
    x, y = M(q.x) + ux * OFF * s, M(q.y) + uy * OFF * s
    # vizinhos que ja tem via no centro do pad: empurra para a ponta oposta
    for m in neigh:
        v = pad_via(r, m)
        if v is not None:
            pm = pad(r, m); qm = pm.GetPosition(); sm = -s if s else (1 if int(m) % 2 == 0 else -1)
            v.SetPosition(pcbnew.VECTOR2I(MM(M(qm.x) + ux * OFF * sm), MM(M(qm.y) + uy * OFF * sm))); moved += 1
    net = p.GetNetname()
    for t in list(b.GetTracks()):
        if t.GetNetname() == net or t.IsLocked():
            continue
        w = M(t.GetWidth(pcbnew.F_Cu)) if t.GetClass() == "PCB_VIA" else M(t.GetWidth())
        if seg_dist(t, x, y) < D / 2 + w / 2 + 0.15:
            b.Remove(t); rip += 1
    v = pcbnew.PCB_VIA(b)
    v.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y)))
    v.SetWidth(MM(D)); v.SetDrill(MM(H)); v.SetNet(p.GetNet()); v.SetLocked(True)
    b.Add(v); placed += 1
    print(r, n, net, "via em", round(x, 3), round(y, 3))
pcbnew.SaveBoard(pcb, b)
print(f"vias novas {placed}; vias movidas {moved}; trilhas removidas {rip}")
