"""Fanout fixo dos 4 TLE9012: limpa as trilhas soltas em volta do CI, sinal sai reto 1 mm para fora,
GND vai reto ate o pad exposto. Lado dos pinos 13-24 (sem saida para fora) fica para o roteador, por dentro."""
import sys, math, pcbnew
pcb = sys.argv[1]
b = pcbnew.LoadBoard(pcb)
MM, M = pcbnew.FromMM, pcbnew.ToMM
fp = {f.GetReference(): f for f in b.GetFootprints()}
regions = []
for r in ("U1", "U2", "U3", "U4"):
    cx, cy = M(fp[r].GetPosition().x), M(fp[r].GetPosition().y)
    regions.append((cx - 6.6, cy - 5.6, cx + 6.6, cy + 6.6))
def inside(x, y):
    return any(x1 <= x <= x2 and y1 <= y <= y2 for x1, y1, x2, y2 in regions)
rip = []
for t in b.GetTracks():
    if t.IsLocked():
        continue
    s, e = t.GetStart(), t.GetEnd()
    if any(inside(x, y) for x, y in ((M(s.x), M(s.y)), (M(e.x), M(e.y)), ((M(s.x) + M(e.x)) / 2, (M(s.y) + M(e.y)) / 2))):
        rip.append(t)
for t in rip:
    b.Remove(t)
def track(x1, y1, x2, y2, w, net):
    t = pcbnew.PCB_TRACK(b)
    t.SetStart(pcbnew.VECTOR2I(MM(x1), MM(y1))); t.SetEnd(pcbnew.VECTOR2I(MM(x2), MM(y2)))
    t.SetWidth(MM(w)); t.SetLayer(pcbnew.F_Cu); t.SetNet(net); t.SetLocked(True); b.Add(t)
n_sig = n_gnd = 0
toppads = [q for f in b.GetFootprints() if f.GetReference() not in ("U1", "U2", "U3", "U4") for q in f.Pads() if q.IsOnLayer(pcbnew.F_Cu)]
def dist_pad(q, x, y):
    bb = q.GetBoundingBox()
    dx = max(M(bb.GetLeft()) - x, 0, x - M(bb.GetRight())); dy = max(M(bb.GetTop()) - y, 0, y - M(bb.GetBottom()))
    return math.hypot(dx, dy)
for r in ("U1", "U2", "U3", "U4"):
    u = fp[r]; cx, cy = M(u.GetPosition().x), M(u.GetPosition().y)
    ep = [p for p in u.Pads() if p.GetNumber() == "49"][0]
    gnd = ep.GetNetname()
    # tocos fixos ja existentes (GND do lado 13-24) ficam
    have = set()
    for t in b.GetTracks():
        if t.IsLocked() and t.GetNetname() == gnd:
            have.add((round(M(t.GetStart().x), 2), round(M(t.GetStart().y), 2)))
    for p in u.Pads():
        if not p.GetNumber().isdigit() or int(p.GetNumber()) > 48 or p.GetNetname() == "":
            continue
        x, y = M(p.GetPosition().x), M(p.GetPosition().y)
        dx, dy = x - cx, y - cy
        if abs(dx) > abs(dy):            # lado esquerdo/direito
            ux, uy = (1 if dx > 0 else -1), 0
        else:
            ux, uy = 0, (1 if dy > 0 else -1)
        side_up = uy == -1               # pinos 13-24 (voltados para cima): sem saida para fora
        if p.GetNetname() == gnd:
            if (round(x, 2), round(y, 2)) in have:
                continue
            # ate a borda do pad exposto (2,5 mm do centro) + 0,4 mm para dentro
            if ux:
                ex = cx + ux * 2.1; ey = y
                if abs(y - cy) > 2.2:
                    continue
            else:
                ey = cy + uy * 2.1; ex = x
                if abs(x - cx) > 2.2:
                    continue
            track(x, y, ex, ey, 0.25, ep.GetNet()); n_gnd += 1
        elif not side_up:
            half = 0.675
            L = 1.0
            while L > 0.05:
                ex, ey = x + ux * (half + L), y + uy * (half + L)
                if all(dist_pad(q, ex, ey) >= 0.1 + 0.25 for q in toppads if q.GetNetname() != p.GetNetname()):
                    break
                L -= 0.1
            if L > 0.05:
                track(x, y, ex, ey, 0.2, p.GetNet()); n_sig += 1
pcbnew.SaveBoard(pcb, b)
print(f"removidos {len(rip)}; tocos de sinal {n_sig}; GND->EP {n_gnd}")
