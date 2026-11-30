"""Importa o .ses do Freerouting, preenche os planos e salva."""
import sys
import pcbnew

pcb, ses = sys.argv[1], sys.argv[2]
b = pcbnew.LoadBoard(pcb)
ok = pcbnew.ImportSpecctraSES(b, ses)
print("SES importado:", ok)
tracks = list(b.GetTracks())
vias = [t for t in tracks if t.GetClass() == "PCB_VIA"]
print("trilhas:", len(tracks) - len(vias), " vias:", len(vias))
by_layer = {}
for t in tracks:
    if t.GetClass() != "PCB_VIA":
        by_layer[t.GetLayerName()] = by_layer.get(t.GetLayerName(), 0) + 1
print("por camada:", by_layer)
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
pcbnew.SaveBoard(pcb, b)
print("salvo")
