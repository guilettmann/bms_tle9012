"""Para cada via-in-pad 0,30: trilhas do mesmo net com ponta a ate 0,25 mm do centro (que encostavam na via antiga
de 0,45) ganham um segmento ate o centro da via, na mesma camada e largura."""
import sys, math, pcbnew
b = pcbnew.LoadBoard(sys.argv[1]); M, MM = pcbnew.ToMM, pcbnew.FromMM
n = 0
vias = [t for t in b.Tracks() if t.GetClass() == "PCB_VIA" and t.IsLocked() and abs(M(t.GetWidth(pcbnew.F_Cu)) - 0.30) < 0.001]
for v in vias:
    c = v.GetPosition()
    for t in list(b.Tracks()):
        if t.GetClass() == "PCB_VIA" or t.GetNetname() != v.GetNetname(): continue
        for q in (t.GetStart(), t.GetEnd()):
            d = M(math.hypot(q.x - c.x, q.y - c.y))
            if 0.001 < d < 0.25:
                s = pcbnew.PCB_TRACK(b); s.SetStart(q); s.SetEnd(c); s.SetWidth(t.GetWidth()); s.SetLayer(t.GetLayer()); s.SetNet(t.GetNet()); b.Add(s); n += 1
pcbnew.SaveBoard(sys.argv[1], b); print("pontas levadas ao centro da via:", n)
