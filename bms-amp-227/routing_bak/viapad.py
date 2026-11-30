"""Via-in-pad 0,45/0,3 nos pinos 17 (TMP1) e 21 (PWM0) dos 4 TLE9012 (epoxy filled & capped).
Remove trilhas soltas de outras nets que passem por baixo do ponto, em qualquer camada."""
import sys, math, pcbnew
pcb = sys.argv[1]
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
n = rip = 0
for r in ("U1", "U2", "U3", "U4"):
    for p in fp[r].Pads():
        if p.GetNumber() not in ("17", "21"):
            continue
        x, y = M(p.GetPosition().x), M(p.GetPosition().y)
        net = p.GetNetname()
        for t in list(b.GetTracks()):
            if t.GetNetname() == net:
                continue
            w = M(t.GetWidth(pcbnew.F_Cu)) if t.GetClass() == "PCB_VIA" else M(t.GetWidth())
            if seg_dist(t, x, y) < D / 2 + w / 2 + 0.2:
                if t.IsLocked():
                    print("AVISO: item travado no caminho:", r, p.GetNumber(), t.GetNetname())
                    continue
                b.Remove(t); rip += 1
        v = pcbnew.PCB_VIA(b)
        v.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y)))
        v.SetWidth(MM(D)); v.SetDrill(MM(H)); v.SetNet(p.GetNet()); v.SetLocked(True)
        b.Add(v); n += 1
pcbnew.SaveBoard(pcb, b)
print(f"vias no pad: {n}; trilhas removidas: {rip}")
