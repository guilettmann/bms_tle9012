import sys, re
import pcbnew
b = pcbnew.LoadBoard(sys.argv[1]); M = pcbnew.ToMM
OX, OY = 50, 50
k = 0
sfx = "_0"
want_nets = {"U11_0", "U12_0", "G11_0", "T06", "T07", "U10_0", "G10_0"}
for f in sorted(b.GetFootprints(), key=lambda f: f.GetReference()):
    if f.GetSheetname() != "csc0":
        continue
    pads = [(p.GetNumber(), round(M(p.GetPosition().x) - OX, 3), round(M(p.GetPosition().y) - OY, 3),
             round(M(p.GetSize(pcbnew.F_Cu).x), 2), round(M(p.GetSize(pcbnew.F_Cu).y), 2), p.GetNetname()) for p in f.Pads()]
    if "TLE9012" in f.GetValue():
        for pd in pads:
            if pd[5] in want_nets or pd[0] in ("36", "37", "38", "39", "48", "1", "2", "49", "35", "34"):
                print("U", pd)
        continue
    nets = {p[5] for p in pads}
    if nets & want_nets or any(n.startswith("NetQ") for n in nets):
        side = "B" if f.IsFlipped() else "F"
        print(f.GetReference(), f.GetValue(), side, "rot", f.GetOrientationDegrees(), pads)
