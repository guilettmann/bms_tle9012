import sys, pcbnew
b = pcbnew.LoadBoard(sys.argv[1]); MM, M = pcbnew.FromMM, pcbnew.ToMM
rip = 0
for t in list(b.GetTracks()):
    if t.GetNetname() == "TMP1_2" and not t.IsLocked():
        xs = (M(t.GetStart().x), M(t.GetEnd().x)); ys = (M(t.GetStart().y), M(t.GetEnd().y))
        if max(xs) > 79.5 and min(xs) < 88 and max(ys) > 74 and min(ys) < 86:
            b.Remove(t); rip += 1
ni = b.FindNet("NetQ4_3")
pts = [(84.2, 70.71), (86.3, 70.71), (86.3, 78.51), (84.2, 78.51)]
for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
    t = pcbnew.PCB_TRACK(b); t.SetStart(pcbnew.VECTOR2I(MM(x1), MM(y1))); t.SetEnd(pcbnew.VECTOR2I(MM(x2), MM(y2)))
    t.SetWidth(MM(0.3)); t.SetLayer(pcbnew.F_Cu); t.SetNet(ni); t.SetLocked(True); b.Add(t)
pcbnew.SaveBoard(sys.argv[1], b); print("TMP1_2 removidas:", rip, "| NetQ4_3 manual: 3 segmentos")
