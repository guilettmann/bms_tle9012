"""Limpa a faixa entre os pinos 13-24 e o pad exposto dos 4 TLE9012 e liga os pinos de GND ao pad exposto."""
import sys, pcbnew
pcb = sys.argv[1]
b = pcbnew.LoadBoard(pcb)
MM, M = pcbnew.FromMM, pcbnew.ToMM
fp = {f.GetReference(): f for f in b.GetFootprints()}
rip = []
regions = []
for r in ("U1", "U2", "U3", "U4"):
    u = fp[r]; cx, cy = M(u.GetPosition().x), M(u.GetPosition().y)
    # pinos 13-24 ficam em y = cy - 4,725 (CI girado 180); pad exposto 5x5
    regions.append((cx - 3.4, cy - 5.6, cx + 3.4, cy - 2.5))
def inside(x, y):
    return any(x1 <= x <= x2 and y1 <= y <= y2 for x1, y1, x2, y2 in regions)
for t in b.GetTracks():
    if t.IsLocked():
        continue
    s, e = t.GetStart(), t.GetEnd()
    pts = [(M(s.x), M(s.y)), (M(e.x), M(e.y)), ((M(s.x) + M(e.x)) / 2, (M(s.y) + M(e.y)) / 2)]
    if any(inside(x, y) for x, y in pts):
        rip.append(t)
for t in rip:
    b.Remove(t)
n_gnd = 0
for r in ("U1", "U2", "U3", "U4"):
    u = fp[r]
    ep = [p for p in u.Pads() if p.GetNumber() == "49"][0]
    gnd = ep.GetNet()
    ep_top = M(ep.GetPosition().y) - 2.5
    for p in u.Pads():
        if p.GetNumber() in ("15", "19", "22"):
            x, y = M(p.GetPosition().x), M(p.GetPosition().y)
            t = pcbnew.PCB_TRACK(b)
            t.SetStart(pcbnew.VECTOR2I(MM(x), MM(y)))
            t.SetEnd(pcbnew.VECTOR2I(MM(x), MM(ep_top + 0.4)))
            t.SetWidth(MM(0.25)); t.SetLayer(pcbnew.F_Cu); t.SetNet(gnd); t.SetLocked(True)
            b.Add(t); n_gnd += 1
pcbnew.SaveBoard(pcb, b)
print(f"removidos {len(rip)}, GND->pad exposto {n_gnd}")
