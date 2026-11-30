"""Copia da placa roteada sem preenchimentos e sem vias de costura, para a passada de acabamento."""
import sys
import pcbnew

src, dst = sys.argv[1], sys.argv[2]
b = pcbnew.LoadBoard(src)
M = pcbnew.ToMM
zones = list(b.Zones())
areas = []
fills = []
for z in zones:
    if z.GetIsRuleArea():
        if z.GetZoneName().startswith("RBAL_TERMICO"):
            z.SetDoNotAllowVias(True)
            bb = z.GetBoundingBox()
            areas.append((M(bb.GetLeft()), M(bb.GetTop()), M(bb.GetRight()), M(bb.GetBottom())))
    else:
        fills.append(z)
for z in fills:
    b.Remove(z)
kill = []
for t in list(b.GetTracks()):
    if t.GetClass() == "PCB_VIA" and t.GetNetname() in ("T00", "T07", "T14", "T21"):
        p = t.GetStart()
        x, y = M(p.x), M(p.y)
        if any(a[0] <= x <= a[2] and a[1] <= y <= a[3] for a in areas):
            kill.append(t)
for t in kill:
    b.Remove(t)
print("preenchimentos tirados:", len(fills), " vias de costura tiradas:", len(kill))
pcbnew.SaveBoard(dst, b)
