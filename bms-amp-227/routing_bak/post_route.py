"""Importa o .ses, cria o GND de cada CSC como preenchimento nas camadas internas e preenche."""
import sys
import pcbnew

pcb, ses = sys.argv[1], sys.argv[2]
b = pcbnew.LoadBoard(pcb)
MM, M = pcbnew.FromMM, pcbnew.ToMM
OX, OY, BW, BH = 50.0, 50.0, 155.0, 65.0
X0, W = 16.0, 32.5

print("SES importado:", pcbnew.ImportSpecctraSES(b, ses))
tracks = list(b.GetTracks())
vias = [t for t in tracks if t.GetClass() == "PCB_VIA"]
lay = {}
for t in tracks:
    if t.GetClass() != "PCB_VIA":
        lay[t.GetLayerName()] = lay.get(t.GetLayerName(), 0) + 1
print("trilhas por camada:", lay, " vias:", len(vias))

for z in list(b.Zones()):
    if not z.GetIsRuleArea():
        b.Remove(z)

for layer in (pcbnew.In1_Cu, pcbnew.In2_Cu):
    for k, net in enumerate(("T00", "T07", "T14", "T21")):
        x1 = OX + X0 + k * W + 0.2
        x2 = OX + X0 + (k + 1) * W - 0.2
        if k == 0:
            x1 = OX + X0 + 0.6
        if k == 3:
            x2 = OX + BW - 0.5
        z = pcbnew.ZONE(b)
        z.SetLayer(layer)
        z.SetNet(b.FindNet(net))
        z.SetZoneName(f"GND_CSC{k}_{b.GetLayerName(layer)}")
        z.SetLocalClearance(MM(0.3))
        z.SetMinThickness(MM(0.2))
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
        z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
        ol = z.Outline(); ol.NewOutline()
        for (x, y) in ((x1, OY + 0.5), (x2, OY + 0.5), (x2, OY + BH - 0.5), (x1, OY + BH - 0.5)):
            ol.Append(MM(x), MM(y))
        b.Add(z)

pcbnew.ZONE_FILLER(b).Fill(b.Zones())
pcbnew.SaveBoard(pcb, b)
print("salvo")
