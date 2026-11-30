import sys
import pcbnew
b = pcbnew.LoadBoard(sys.argv[1])
M = pcbnew.ToMM
for f in b.GetFootprints():
    r = f.GetReference()
    if r in ("U1", "J1", "J2", "J3", "J5", "J6", "Q1", "R46", "D1") or f.GetValue() == "18R" and r in ("R1", "R2"):
        p0 = f.GetPosition()
        print(r, f.GetValue(), "rot", f.GetOrientationDegrees(), "layer", f.GetLayerName())
        cy = f.GetCourtyard(pcbnew.F_CrtYd)
        bb = f.GetBoundingBox(False)
        print("   bbox rel", M(bb.GetLeft() - p0.x), M(bb.GetTop() - p0.y), M(bb.GetRight() - p0.x), M(bb.GetBottom() - p0.y))
        for p in f.Pads():
            n = p.GetNumber()
            if r == "U1" and n not in ("1", "12", "13", "24", "25", "36", "37", "48", "49"):
                continue
            q = p.GetPosition()
            print(f"   pad {n:3s} {M(q.x - p0.x):7.2f} {M(q.y - p0.y):7.2f}  size {M(p.GetSize(pcbnew.F_Cu).x):.2f}x{M(p.GetSize(pcbnew.F_Cu).y):.2f} {p.GetNetname()}")
        # silk / fab lines extents for connectors (to find mating side)
