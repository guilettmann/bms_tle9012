"""Fechamento manual das 2 ultimas ligacoes:
 - T14: pino 22 do U3 (GND) ligado direto ao pad exposto (mesmo net), trilha reta no top
 - VS_3: C117 (100 nF do VS da CSC3) sai do bottom (sem saida) e vai para o top, colado no pino 34 do U4
"""
import sys
import pcbnew
pcb = sys.argv[1]
b = pcbnew.LoadBoard(pcb)
MM, M = pcbnew.FromMM, pcbnew.ToMM
fp = {f.GetReference(): f for f in b.GetFootprints()}


def track(x1, y1, x2, y2, w, layer, net):
    t = pcbnew.PCB_TRACK(b)
    t.SetStart(pcbnew.VECTOR2I(MM(x1), MM(y1))); t.SetEnd(pcbnew.VECTOR2I(MM(x2), MM(y2)))
    t.SetWidth(MM(w)); t.SetLayer(layer); t.SetNet(b.FindNet(net)); b.Add(t)


# --- T14: pino 22 -> pad exposto
p22 = [p for p in fp["U3"].Pads() if p.GetNumber() == "22"][0]
ep = [p for p in fp["U3"].Pads() if p.GetNumber() == "49"][0]
x = M(p22.GetPosition().x); y0 = M(p22.GetPosition().y)
yep = M(ep.GetPosition().y) - 2.0
track(x, y0, x, yep, 0.25, pcbnew.F_Cu, "T14")

# --- VS_3: C117 para o top, horizontal, a esquerda do pino 34
c = fp["C117"]
p34 = [p for p in fp["U4"].Pads() if p.GetNumber() == "34"][0]
px, py = M(p34.GetPosition().x), M(p34.GetPosition().y)
pin_left = px - M(p34.GetSize(pcbnew.F_Cu).x) / 2
# remove as trilhas que chegavam nos pads antigos do C117 no bottom
pads_old = [(M(p.GetPosition().x), M(p.GetPosition().y), p.GetNetname()) for p in c.Pads()]
for t in list(b.GetTracks()):
    if t.GetClass() == "PCB_VIA":
        continue
    for (qx, qy, n) in pads_old:
        if t.GetNetname() == n and t.GetLayer() == pcbnew.B_Cu:
            for e in (t.GetStart(), t.GetEnd()):
                if abs(M(e.x) - qx) < 0.05 and abs(M(e.y) - qy) < 0.05:
                    b.Remove(t); break
c.Flip(c.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
c.SetOrientationDegrees(0)
c.SetPosition(pcbnew.VECTOR2I(MM(pin_left - 2.3), MM(py)))
pads = {p.GetNetname(): p for p in c.Pads()}
pv = pads["VS_3"]; pg = [p for n, p in pads.items() if n != "VS_3"][0]
if M(pv.GetPosition().x) < M(pg.GetPosition().x):        # pad do VS virado para o pino
    c.SetOrientationDegrees(180)
pv = pads["VS_3"]; pg = [p for n, p in pads.items() if n != "VS_3"][0]
track(M(pv.GetPosition().x), py, px, py, 0.2, pcbnew.F_Cu, "VS_3")
# GND do capacitor: via logo a esquerda, ligada ao plano interno
gx, gy = M(pg.GetPosition().x), M(pg.GetPosition().y)
v = pcbnew.PCB_VIA(b)
v.SetPosition(pcbnew.VECTOR2I(MM(gx - 1.1), MM(gy))); v.SetWidth(MM(0.6)); v.SetDrill(MM(0.3))
v.SetNet(pg.GetNet()); b.Add(v)
track(gx, gy, gx - 1.1, gy, 0.25, pcbnew.F_Cu, pg.GetNetname())
c.Reference().SetLayer(pcbnew.F_Fab)
print("C117 no top em", round(pin_left - 2.3 - 50, 2), round(py - 50, 2), " GND:", pg.GetNetname())
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
pcbnew.SaveBoard(pcb, b)
