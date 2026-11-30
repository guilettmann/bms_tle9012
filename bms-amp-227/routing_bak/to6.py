"""Passa a placa para 6 camadas (top, In1..In4, bottom) e refaz o stackup padrao de 1,6 mm."""
import sys, pcbnew
b = pcbnew.LoadBoard(sys.argv[1])
b.SetCopperLayerCount(6)
ds = b.GetDesignSettings()
ls = b.GetEnabledLayers()
for L in (pcbnew.In3_Cu, pcbnew.In4_Cu):
    ls.AddLayer(L)
b.SetEnabledLayers(ls)
ds.SetBoardThickness(pcbnew.FromMM(1.6))
print("camadas de cobre:", b.GetCopperLayerCount(), [b.GetLayerName(L) for L in (pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.In3_Cu, pcbnew.In4_Cu, pcbnew.B_Cu)])
pcbnew.SaveBoard(sys.argv[1], b)
