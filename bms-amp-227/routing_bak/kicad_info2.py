import sys
import pcbnew

b = pcbnew.LoadBoard(sys.argv[1])
want = ("LED", "680R", "NTC", "MicroFit", "HM2108", "TLE9012", "100nF", "1k")
for f in sorted(b.GetFootprints(), key=lambda f: (f.GetSheetname(), f.GetReference())):
    v = f.GetValue()
    if any(w in v for w in want):
        pads = ", ".join(f"{p.GetNumber()}:{p.GetNetname()}" for p in f.Pads())
        if "TLE9012" in v:
            pads = f"{f.GetPadCount()} pads; EP nets: " + ", ".join(sorted({p.GetNetname() for p in f.Pads() if p.GetNumber() in ('49', 'EP', '')}))
        bb = f.GetBoundingBox(False)
        print(f"{f.GetSheetname():5s} {f.GetReference():6s} {v:18s} {pcbnew.ToMM(bb.GetWidth()):5.1f}x{pcbnew.ToMM(bb.GetHeight()):5.1f}  {pads}")

print("--- edge cuts")
for d in b.GetDrawings():
    if d.GetLayer() == pcbnew.Edge_Cuts:
        print(d.GetClass(), d.GetShapeStr() if hasattr(d, 'GetShapeStr') else '', pcbnew.ToMM(d.GetStart().x), pcbnew.ToMM(d.GetStart().y), pcbnew.ToMM(d.GetEnd().x), pcbnew.ToMM(d.GetEnd().y))
ds = b.GetDesignSettings()
print("min clearance", pcbnew.ToMM(ds.m_MinClearance), "track", pcbnew.ToMM(ds.m_TrackMinWidth))
print("thickness", pcbnew.ToMM(ds.GetBoardThickness()))
for name, nc in b.GetAllNetClasses().items():
    print("netclass", name, pcbnew.ToMM(nc.GetClearance()), pcbnew.ToMM(nc.GetTrackWidth()))
