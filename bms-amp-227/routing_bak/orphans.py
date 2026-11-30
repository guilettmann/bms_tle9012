"""Apaga trilhas/vias que nao chegam a nenhum pad (ilhas soltas), so em nets sem plano."""
import sys
import pcbnew
pcb = sys.argv[1]
b = pcbnew.LoadBoard(pcb); M = pcbnew.ToMM
zone_nets = {z.GetNetname() for z in b.Zones() if not z.GetIsRuleArea()}
b.BuildConnectivity()
conn = b.GetConnectivity()
kill = []
for t in list(b.GetTracks()):
    n = t.GetNetname()
    if not n or n in zone_nets:
        continue
    if len(conn.GetConnectedPads(t)) == 0:
        kill.append(t)
for t in kill:
    b.Remove(t)
print("ilhas soltas removidas:", len(kill), sorted({t.GetNetname() for t in kill}))
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
pcbnew.SaveBoard(pcb, b)
