"""So importa o .ses e salva (separado: depois do import o SWIG do KiCad 10 quebra ZONE.Outline)."""
import sys
import pcbnew
pcb, ses = sys.argv[1], sys.argv[2]
b = pcbnew.LoadBoard(pcb)
print("SES importado:", pcbnew.ImportSpecctraSES(b, ses))
lay = {}
for t in b.GetTracks():
    lay[t.GetLayerName()] = lay.get(t.GetLayerName(), 0) + 1
print("itens por camada:", lay)
pcbnew.SaveBoard(pcb, b)
