"""Arranca trilhas/vias citadas em [clearance] e [items_not_allowed] do relatorio do DRC."""
import sys, re, io
import pcbnew
pcb, rpt = sys.argv[1], sys.argv[2]
b = pcbnew.LoadBoard(pcb); M = pcbnew.ToMM
txt = io.open(rpt, encoding="utf-8").read()
items = []
for blk in re.findall(r"\[(?:clearance|items_not_allowed|hole_clearance|shorting_items)\]:.*?\n(?:    .*\n)+", txt):
    for m in re.finditer(r"@\(([\d.]+) mm, ([\d.]+) mm\): (Track|Via) \[([^\]]+)\](?: on ([^,\n]+?))?(?:, length ([\d.]+) mm)?\n", blk):
        items.append(m.groups())
info = []
for t in list(b.GetTracks()):
    v = t.GetClass() == "PCB_VIA"; st = t.GetStart()
    info.append((t, v, t.GetNetname(), t.GetLayerName(), M(st.x), M(st.y), 0.0 if v else M(t.GetLength())))
kill = {}
for x, y, kind, net, layer, ln in items:
    x, y = float(x), float(y)
    for t, v, n, ly, sx, sy, L in info:
        if n != net or t.IsLocked(): continue
        if kind == "Via" and v and abs(sx - x) < 0.01 and abs(sy - y) < 0.01: kill[id(t)] = t; break
        if kind == "Track" and not v and layer and ly == layer.strip() and ln and abs(L - float(ln)) < 0.002: kill[id(t)] = t; break
for t in kill.values(): b.Remove(t)
print("arrancados:", len(kill))
pcbnew.SaveBoard(pcb, b)
