"""Areas sob os R_BAL: bottom sem trilha em todas as CSCs; In1 sem trilha tambem, exceto um corredor
de CORR mm na ponta direita da CSC3, por onde os NTCs do J4 sobem. Vias liberadas."""
import sys
import pcbnew

pcb, dsn = sys.argv[1], sys.argv[2]
CORR = 5.0
b = pcbnew.LoadBoard(pcb)
MM, M = pcbnew.FromMM, pcbnew.ToMM
OX, OY = 50.0, 50.0


def area(name, layers, x1, y1, x2, y2):
    z = pcbnew.ZONE(b)
    z.SetIsRuleArea(True)
    ls = pcbnew.LSET()
    for L in layers:
        ls.AddLayer(L)
    z.SetLayerSet(ls)
    z.SetDoNotAllowTracks(True); z.SetDoNotAllowVias(False)
    z.SetDoNotAllowZoneFills(False); z.SetDoNotAllowPads(False); z.SetDoNotAllowFootprints(False)
    z.SetZoneName(name)
    ol = z.Outline(); ol.NewOutline()
    for (x, y) in ((x1, y1), (x2, y1), (x2, y2), (x1, y2)):
        ol.Append(MM(x), MM(y))
    b.Add(z)


for k in range(4):
    rs = [f for f in b.GetFootprints() if f.GetSheetname() == f"csc{k}" and f.GetValue() == "18R"]
    xs1 = min(M(f.GetBoundingBox(False).GetLeft()) for f in rs)
    xs2 = max(M(f.GetBoundingBox(False).GetRight()) for f in rs)
    ys1 = min(M(f.GetBoundingBox(False).GetTop()) for f in rs)
    ys2 = max(M(f.GetBoundingBox(False).GetBottom()) for f in rs)
    if k == 3:
        area(f"RBAL_TERMICO_CSC{k}", [pcbnew.B_Cu], xs1, ys1, xs2, ys2)
        area(f"RBAL_TERMICO_CSC{k}_IN1", [pcbnew.In1_Cu], xs1, ys1, xs2 - CORR, ys2)
        print(f"CSC{k}: corredor na In1 de x {xs2 - CORR - OX:.1f} a {xs2 - OX:.1f}")
    else:
        area(f"RBAL_TERMICO_CSC{k}", [pcbnew.In1_Cu, pcbnew.B_Cu], xs1, ys1, xs2, ys2)

pcbnew.SaveBoard(pcb, b)
print("DSN:", pcbnew.ExportSpecctraDSN(b, dsn))
