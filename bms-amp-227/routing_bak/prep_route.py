"""Planos de GND por CSC na In1 e exportacao DSN para o Freerouting."""
import sys
import pcbnew

pcb, dsn = sys.argv[1], sys.argv[2]
b = pcbnew.LoadBoard(pcb)
MM, M = pcbnew.FromMM, pcbnew.ToMM
OX, OY, BW, BH = 50.0, 50.0, 155.0, 65.0
X0, W = 16.0, 32.5
print("classes:", [str(k) for k in b.GetAllNetClasses().keys()])
for n in ("T03", "T07", "NetQ1_3", "U05_0"):
    ni = b.FindNet(n)
    print(" ", n, "->", ni.GetNetClassName() if ni else None)

# remove planos antigos (se rodar de novo)
for z in list(b.Zones()):
    if not z.GetIsRuleArea() and z.GetZoneName().startswith("GND_CSC"):
        b.Remove(z)

b.SetLayerType(pcbnew.In1_Cu, pcbnew.LT_POWER)
for k, net in enumerate(("T00", "T07", "T14", "T21")):
    x1 = OX + X0 + k * W + 0.2
    x2 = OX + X0 + (k + 1) * W - 0.2
    if k == 0:
        x1 = OX + X0 + 0.6            # fica fora da faixa da barreira
    if k == 3:
        x2 = OX + BW - 0.5
    z = pcbnew.ZONE(b)
    z.SetLayer(pcbnew.In1_Cu)
    z.SetNet(b.FindNet(net))
    z.SetZoneName(f"GND_CSC{k}")
    z.SetLocalClearance(MM(0.3))
    z.SetMinThickness(MM(0.2))
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
    z.SetAssignedPriority(1)
    ol = z.Outline(); ol.NewOutline()
    for (x, y) in ((x1, OY + 0.5), (x2, OY + 0.5), (x2, OY + BH - 0.5), (x1, OY + BH - 0.5)):
        ol.Append(MM(x), MM(y))
    b.Add(z)

filler = pcbnew.ZONE_FILLER(b)
filler.Fill(b.Zones())
pcbnew.SaveBoard(pcb, b)
ok = pcbnew.ExportSpecctraDSN(b, dsn)
print("DSN:", ok)
