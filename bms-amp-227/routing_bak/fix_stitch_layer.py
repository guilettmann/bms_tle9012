import sys, pcbnew
b = pcbnew.LoadBoard(sys.argv[1]); M = pcbnew.ToMM
n = 0
for ref in ("C36", "R182", "C27", "C59", "C64"):
    p = [q for f in b.GetFootprints() if f.GetReference() == ref for q in f.Pads() if q.GetNumber() == "1"][0]
    real = pcbnew.B_Cu if p.IsOnLayer(pcbnew.B_Cu) and not p.IsOnLayer(pcbnew.F_Cu) else pcbnew.F_Cu
    for t in b.Tracks():
        if t.GetClass() != "PCB_VIA" and t.GetNetname() == p.GetNetname() and t.GetStart() == p.GetPosition() and t.GetLayer() != real:
            t.SetLayer(real); n += 1
pcbnew.SaveBoard(sys.argv[1], b); print("tocos corrigidos para a camada do pad:", n)
