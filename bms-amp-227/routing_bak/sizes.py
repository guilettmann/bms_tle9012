import sys, pcbnew, collections
b = pcbnew.LoadBoard(sys.argv[1]); M = pcbnew.ToMM
c = collections.defaultdict(list)
for f in b.GetFootprints():
    if f.GetSheetname() != "csc0": continue
    o = f.GetOrientationDegrees(); f.SetOrientationDegrees(0)
    cy = f.GetCourtyard(pcbnew.B_CrtYd if f.IsFlipped() else pcbnew.F_CrtYd)
    bb = cy.BBox() if cy.OutlineCount() else f.GetBoundingBox(False)
    c[(f.GetValue(), f.GetFPID().GetLibItemName().wx_str(), round(M(bb.GetWidth()),2), round(M(bb.GetHeight()),2))].append(f.GetReference())
for k, v in sorted(c.items()): print(k, len(v))
