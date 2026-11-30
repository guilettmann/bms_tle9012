import sys
import pcbnew
b = pcbnew.LoadBoard(sys.argv[1]); M = pcbnew.ToMM
G = 0.2
def r(f):
    cy = f.GetCourtyard(pcbnew.B_CrtYd if f.IsFlipped() else pcbnew.F_CrtYd)
    bb = cy.BBox() if cy.OutlineCount() else f.GetBoundingBox(False)
    return [M(bb.GetLeft()) - 50, M(bb.GetTop()) - 50, M(bb.GetRight()) - 50, M(bb.GetBottom()) - 50]
fs = list(b.GetFootprints())
seen = set()
for f in fs:
    a = r(f)
    for g in fs:
        if g is f or (id(g), id(f)) in seen:
            continue
        thru = any(p.GetAttribute() in (pcbnew.PAD_ATTRIB_PTH, pcbnew.PAD_ATTRIB_NPTH) for p in g.Pads()) or g.GetReference().startswith("H")
        if g.IsFlipped() != f.IsFlipped() and not thru:
            continue
        o = r(g)
        if a[0] < o[2] + G and a[2] + G > o[0] and a[1] < o[3] + G and a[3] + G > o[1]:
            seen.add((id(f), id(g)))
            print(f"{f.GetSheetname():5s} {f.GetReference():5s} {f.GetValue():12s} {'B' if f.IsFlipped() else 'F'} {[round(x,1) for x in a]}  x  {g.GetReference():5s} {g.GetValue():12s} {[round(x,1) for x in o]}")
for f in fs:
    a = r(f)
    if a[0] < 0.2 or a[1] < 0.2 or a[2] > 109.8 or a[3] > 84.8:
        print("fora/borda:", f.GetReference(), [round(x, 1) for x in a])
