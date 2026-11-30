"""Junta vias de mesmo net coladas (hole_to_hole) e tira via/trilha solta apontadas pelo DRC."""
import sys, re, io, math
import pcbnew

pcb, rpt = sys.argv[1], sys.argv[2]
b = pcbnew.LoadBoard(pcb)
M, MM = pcbnew.ToMM, pcbnew.FromMM
txt = io.open(rpt, encoding="utf-8").read()

tracks = list(b.GetTracks())
vias = [t for t in tracks if t.GetClass() == "PCB_VIA"]
segs = [t for t in tracks if t.GetClass() != "PCB_VIA"]


def at(t, x, y, tol=0.002):
    p = t.GetStart()
    return abs(M(p.x) - x) < tol and abs(M(p.y) - y) < tol


kill = []
for blk in re.findall(r"\[hole_to_hole\]:.*?\n(?:    .*\n)+", txt):
    vs = re.findall(r"@\(([\d.]+) mm, ([\d.]+) mm\): Via \[([^\]]+)\]", blk)
    if len(vs) != 2 or vs[0][2] != vs[1][2]:
        continue
    # a via "da grade" (coordenada redonda, criada pelo mini roteador) sai; as trilhas dela vao ate a outra
    (x1, y1, n), (x2, y2, _) = [(float(a), float(c), d) for a, c, d in vs]
    grid1 = abs(x1 * 10 - round(x1 * 10)) < 1e-6 and abs(y1 * 10 - round(y1 * 10)) < 1e-6
    (gx, gy), (ox, oy) = ((x1, y1), (x2, y2)) if grid1 else ((x2, y2), (x1, y1))
    gv = [v for v in vias if v.GetNetname() == n and at(v, gx, gy)]
    if not gv:
        continue
    for s in segs:
        if s.GetNetname() != n:
            continue
        for end in ("start", "end"):
            p = s.GetStart() if end == "start" else s.GetEnd()
            if abs(M(p.x) - gx) < 0.002 and abs(M(p.y) - gy) < 0.002:
                t = pcbnew.PCB_TRACK(b)
                t.SetStart(pcbnew.VECTOR2I(MM(gx), MM(gy)))
                t.SetEnd(pcbnew.VECTOR2I(MM(ox), MM(oy)))
                t.SetWidth(s.GetWidth()); t.SetLayer(s.GetLayer()); t.SetNet(s.GetNet())
                b.Add(t)
    kill += gv

for blk in re.findall(r"\[via_dangling\]:.*?\n(?:    .*\n)+", txt):
    for x, y, n in re.findall(r"@\(([\d.]+) mm, ([\d.]+) mm\): Via \[([^\]]+)\]", blk):
        kill += [v for v in vias if v.GetNetname() == n and at(v, float(x), float(y))]
for blk in re.findall(r"\[track_dangling\]:.*?\n(?:    .*\n)+", txt):
    for x, y, n, L, ln in re.findall(r"@\(([\d.]+) mm, ([\d.]+) mm\): Track \[([^\]]+)\] on (.+?), length ([\d.]+) mm", blk):
        kill += [s for s in segs if s.GetNetname() == n and s.GetLayerName() == L and abs(M(s.GetLength()) - float(ln)) < 0.002]

seen = set()
for t in kill:
    if id(t) not in seen:
        seen.add(id(t)); b.Remove(t)
print("removidos:", len(seen))
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
pcbnew.SaveBoard(pcb, b)
