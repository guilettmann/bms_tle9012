"""GND de cada CSC como plano na In1 (vai para o DSN como plano; o Freerouting liga os pads com via)."""
import sys
import pcbnew
pcb = sys.argv[1]
b = pcbnew.LoadBoard(pcb)
MM, M = pcbnew.FromMM, pcbnew.ToMM
OX, OY, BW, BH = 50.0, 50.0, 110.0, 85.0
XL, W, H, YB = 13.4, 41.69, 35.5, 71.0          # place14: CSCs 2 x 2, faixa de isolamento abaixo de YB
TRU, BAR, G = XL + W, 4.0, 0.4                  # transformador no meio; folga entre GNDs de CSCs diferentes
GNDS = ("T00", "T07", "T14", "T21")
POLY = {
    0: [(0.5, 0.5), (XL + W - G, 0.5), (XL + W - G, H - G), (0.5, H - G)],
    1: [(XL + W + G, 0.5), (BW - 0.5, 0.5), (BW - 0.5, H - G), (XL + W + G, H - G)],
    2: [(0.5, H + G), (XL + W - G, H + G), (XL + W - G, YB), (0.5, YB)],
    3: [(XL + W + G, H + G), (BW - 0.5, H + G), (BW - 0.5, BH - 0.5), (TRU + BAR / 2 + 0.6, BH - 0.5),
        (TRU + BAR / 2 + 0.6, YB), (XL + W + G, YB)],
}

for k, net in enumerate(GNDS):
    z = pcbnew.ZONE(b)
    z.SetLayer(pcbnew.In1_Cu)
    z.SetNet(b.FindNet(net))
    z.SetZoneName(f"PLANO_CSC{k}")
    z.SetLocalClearance(MM(0.3))
    z.SetMinThickness(MM(0.2))
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
    z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    ol = z.Outline(); ol.NewOutline()
    for (x, y) in POLY[k]:
        ol.Append(MM(OX + x), MM(OY + y))
    b.Add(z)
pcbnew.SaveBoard(pcb, b)
print("planos In1:", len(GNDS))
