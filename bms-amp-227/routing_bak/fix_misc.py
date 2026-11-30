"""Acabamento: alarga trilhas estreitas apontadas pelo DRC, liga GND interno direto (sem alivio),
tira trilha solta. Uso: python fix_misc.py placa drc.rpt [revert.txt]"""
import sys, re, io
import pcbnew

pcb, rpt = sys.argv[1], sys.argv[2]
revert = set(io.open(sys.argv[3]).read().split()) if len(sys.argv) > 3 else set()
b = pcbnew.LoadBoard(pcb)
M, MM = pcbnew.ToMM, pcbnew.FromMM
txt = io.open(rpt, encoding="utf-8").read()
segs = [t for t in b.GetTracks() if t.GetClass() != "PCB_VIA"]

widened = []
for blk in re.findall(r"\[track_width\]:.*?\n(?:    .*\n)+", txt):
    mn = re.search(r"m[ií]n ([\d,]+) mm", blk)
    for x, y, n, L, ln in re.findall(r"@\(([\d.]+) mm, ([\d.]+) mm\): Track \[([^\]]+)\] on (.+?), length ([\d.]+) mm", blk):
        key = f"{n}|{L}|{ln}"
        if key in revert:
            continue
        for s in segs:
            if s.GetNetname() == n and s.GetLayerName() == L and abs(M(s.GetLength()) - float(ln)) < 0.002:
                s.SetWidth(MM(float(mn.group(1).replace(",", "."))))
                widened.append(key)
for blk in re.findall(r"\[track_dangling\]:.*?\n(?:    .*\n)+", txt):
    for x, y, n, L, ln in re.findall(r"@\(([\d.]+) mm, ([\d.]+) mm\): Track \[([^\]]+)\] on (.+?), length ([\d.]+) mm", blk):
        for s in segs:
            if s.GetNetname() == n and s.GetLayerName() == L and abs(M(s.GetLength()) - float(ln)) < 0.002:
                b.Remove(s); break

# GND nas camadas internas: ligacao direta (nao ha solda ali); no bottom, alivio termico
for z in list(b.Zones()):
    if not z.GetIsRuleArea() and z.GetLayer() in (pcbnew.In1_Cu, pcbnew.In2_Cu):
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
for f in b.GetFootprints():
    if f.GetReference() in ("R103", "C63"):
        for p in f.Pads():
            if p.GetNetname() in ("T07", "T14"):
                p.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
pcbnew.SaveBoard(pcb, b)
io.open(pcb + ".widened.txt", "w").write("\n".join(widened))
print("alargadas:", len(widened))
