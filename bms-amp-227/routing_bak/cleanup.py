"""Limpa a placa depois do mini roteador:
 - remove vias soltas (ligadas a uma camada so) e vias duplicadas no mesmo lugar
 - remove os itens que o mini roteador criou para os nets listados (para refazer)
Uso: python cleanup.py placa.kicad_pcb referencia_sem_mini.kicad_pcb drc.rpt NET1,NET2
"""
import sys, re, io
import pcbnew

pcb, ref, rpt, redo = sys.argv[1], sys.argv[2], sys.argv[3], set(filter(None, sys.argv[4].split(",")))
b = pcbnew.LoadBoard(pcb)
r = pcbnew.LoadBoard(ref)
M = pcbnew.ToMM


def key(t):
    s, e = t.GetStart(), t.GetEnd()
    return (t.GetNetname(), t.GetLayerName() if t.GetClass() != "PCB_VIA" else "via",
            round(M(s.x), 3), round(M(s.y), 3), round(M(e.x), 3), round(M(e.y), 3))


old = {key(t) for t in r.GetTracks()}
txt = io.open(rpt, encoding="utf-8").read()
dang = set()
for blk in re.findall(r"\[via_dangling\]:.*?\n(?:    .*\n)+", txt):
    for x, y, n in re.findall(r"@\(([\d.]+) mm, ([\d.]+) mm\): Via \[([^\]]+)\]", blk):
        dang.add((n, round(float(x), 3), round(float(y), 3)))

kill, seen = [], set()
for t in list(b.GetTracks()):
    k = key(t)
    if t.GetClass() == "PCB_VIA":
        pos = (t.GetNetname(), k[2], k[3])
        if pos in dang or pos in seen:
            kill.append(t); continue
        seen.add(pos)
    if t.GetNetname() in redo and k not in old:
        kill.append(t)
for t in kill:
    b.Remove(t)
print("removidos:", len(kill))
pcbnew.SaveBoard(pcb, b)
