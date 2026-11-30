import sys, pcbnew
b = pcbnew.LoadBoard(sys.argv[1]); MM, M = pcbnew.FromMM, pcbnew.ToMM
u = [f for f in b.GetFootprints() if f.GetReference() == "U1"][0]
pd = {p.GetNumber(): p for p in u.Pads()}
a, c = pd["12"].GetPosition(), pd["10"].GetPosition()
t = pcbnew.PCB_TRACK(b); t.SetStart(a); t.SetEnd(c); t.SetWidth(MM(0.25)); t.SetLayer(pcbnew.F_Cu)
t.SetNet(pd["12"].GetNet()); t.SetLocked(True); b.Add(t)
pcbnew.SaveBoard(sys.argv[1], b); print("U1 12-11-10 ligados", pd["12"].GetNetname(), pd["11"].GetNetname(), pd["10"].GetNetname())
