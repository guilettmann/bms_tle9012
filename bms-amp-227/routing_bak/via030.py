import sys, pcbnew
b = pcbnew.LoadBoard(sys.argv[1]); MM, M = pcbnew.FromMM, pcbnew.ToMM
n = 0
for t in b.Tracks():
    if t.GetClass() == "PCB_VIA" and t.IsLocked() and abs(M(t.GetWidth(pcbnew.F_Cu)) - 0.45) < 0.001:
        t.SetWidth(MM(0.30)); t.SetDrill(MM(0.15)); n += 1
pcbnew.SaveBoard(sys.argv[1], b); print("vias-in-pad trocadas para 0,30/0,15:", n)
