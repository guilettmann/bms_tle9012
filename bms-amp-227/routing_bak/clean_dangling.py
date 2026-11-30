"""Remove trilhas e vias soltas (citadas como track_dangling/via_dangling no DRC) e trilhas duplicadas. Nao mexe em itens travados."""
import sys, re, io, pcbnew
pcb, rpt = sys.argv[1], sys.argv[2]
b = pcbnew.LoadBoard(pcb); M = pcbnew.ToMM
txt = io.open(rpt, encoding="utf-8").read()
want = []
for blk in re.findall(r"\[(?:track_dangling|via_dangling)\]:.*?\n(?:    .*\n)+", txt):
    for m in re.finditer(r"@\(([\d.]+) mm, ([\d.]+) mm\): (Track|Via) \[([^\]]*)\](?: on ([^,\n]+?))?(?:, length ([\d.]+) mm)?\n", blk):
        want.append(m.groups())
kill = {}
tracks = list(b.GetTracks())
for x, y, kind, net, layer, ln in want:
    x, y = float(x), float(y)
    best = None
    for t in tracks:
        if t.GetNetname() != net or t.IsLocked(): continue
        v = t.GetClass() == "PCB_VIA"
        if kind == "Via" and v:
            d = abs(M(t.GetPosition().x) - x) + abs(M(t.GetPosition().y) - y)
        elif kind == "Track" and not v and layer and t.GetLayerName() == layer.strip() and ln and abs(M(t.GetLength()) - float(ln)) < 0.002:
            s, e = t.GetStart(), t.GetEnd()
            d = min(abs(M(s.x) - x) + abs(M(s.y) - y), abs(M(e.x) - x) + abs(M(e.y) - y), abs((M(s.x) + M(e.x)) / 2 - x) + abs((M(s.y) + M(e.y)) / 2 - y))
        else:
            continue
        if best is None or d < best[0]: best = (d, t)
    if best and best[0] < 3: kill[id(best[1])] = best[1]
# duplicadas: mesma net, camada, largura e extremos
seen = {}
dup = 0
for t in tracks:
    if t.GetClass() == "PCB_VIA" or t.IsLocked() or id(t) in kill: continue
    s, e = t.GetStart(), t.GetEnd()
    a, c = sorted([(s.x, s.y), (e.x, e.y)])
    k = (t.GetNetname(), t.GetLayer(), t.GetWidth(), a, c)
    if k in seen: kill[id(t)] = t; dup += 1
    else: seen[k] = t
for t in kill.values(): b.Remove(t)
pcbnew.SaveBoard(pcb, b); print(f"removidos {len(kill)} (duplicadas {dup})")
