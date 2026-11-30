"""Area sem trilha e sem via sob os R_BAL (In1 e bottom), uma por CSC; exporta o DSN."""
import sys
import pcbnew

pcb, dsn = sys.argv[1], sys.argv[2]
b = pcbnew.LoadBoard(pcb)
MM, M = pcbnew.FromMM, pcbnew.ToMM
OX, OY = 50.0, 50.0
X0, W = 16.0, 32.5

# regiao dos R_BAL tirada das proprias pecas (18R) de cada CSC
for k in range(4):
    rs = [f for f in b.GetFootprints() if f.GetSheetname() == f"csc{k}" and f.GetValue() == "18R"]
    bb = [M(rs[0].GetBoundingBox(False).GetLeft())] * 4
    xs1 = min(M(f.GetBoundingBox(False).GetLeft()) for f in rs)
    xs2 = max(M(f.GetBoundingBox(False).GetRight()) for f in rs)
    ys1 = min(M(f.GetBoundingBox(False).GetTop()) for f in rs)
    ys2 = max(M(f.GetBoundingBox(False).GetBottom()) for f in rs)
    z = pcbnew.ZONE(b)
    z.SetIsRuleArea(True)
    ls = pcbnew.LSET()
    ls.AddLayer(pcbnew.In1_Cu); ls.AddLayer(pcbnew.B_Cu)
    z.SetLayerSet(ls)
    z.SetDoNotAllowTracks(True); z.SetDoNotAllowVias(False)
    z.SetDoNotAllowZoneFills(False); z.SetDoNotAllowPads(False); z.SetDoNotAllowFootprints(False)
    z.SetZoneName(f"RBAL_TERMICO_CSC{k}")
    ol = z.Outline(); ol.NewOutline()
    for (x, y) in ((xs1, ys1), (xs2, ys1), (xs2, ys2), (xs1, ys2)):
        ol.Append(MM(x), MM(y))
    b.Add(z)
    print(f"CSC{k}: x {xs1 - OX:.1f}..{xs2 - OX:.1f}  y {ys1 - OY:.1f}..{ys2 - OY:.1f}")

pcbnew.SaveBoard(pcb, b)
print("DSN:", pcbnew.ExportSpecctraDSN(b, dsn))
