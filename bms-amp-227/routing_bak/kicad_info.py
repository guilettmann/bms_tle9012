import sys, collections, re
import pcbnew

b = pcbnew.LoadBoard(sys.argv[1])
fps = list(b.GetFootprints())
print("footprints:", len(fps))
bb = b.GetBoardEdgesBoundingBox()
print("edge bbox mm:", pcbnew.ToMM(bb.GetX()), pcbnew.ToMM(bb.GetY()), pcbnew.ToMM(bb.GetWidth()), pcbnew.ToMM(bb.GetHeight()))
print("tracks:", len(b.GetTracks()), "zones:", b.GetAreaCount())
print("copper layers:", b.GetCopperLayerCount())

byfp = collections.Counter()
for f in fps:
    byfp[(f.GetFPIDAsString(), f.GetValue())] += 1
for k, v in sorted(byfp.items(), key=lambda x: -x[1]):
    print(f"{v:4d}  {k[0]:55s} {k[1]}")

nets = [n for n in b.GetNetsByName().keys()]
names = sorted(str(n) for n in nets)
print("nets:", len(names))
print(", ".join(names))

# sheet of each footprint
sheets = collections.Counter(f.GetSheetname() for f in fps)
print(sheets)
# positions spread
xs = [pcbnew.ToMM(f.GetPosition().x) for f in fps]; ys = [pcbnew.ToMM(f.GetPosition().y) for f in fps]
print("pos x", min(xs), max(xs), "y", min(ys), max(ys))
# missing footprints?
for f in fps:
    if f.GetPadCount() == 0:
        print("no pads:", f.GetReference(), f.GetFPIDAsString())
