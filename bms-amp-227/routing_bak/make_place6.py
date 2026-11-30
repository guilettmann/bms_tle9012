"""place6 = place5 + tomadas em 29 pads de solda (no lugar de J2/J5) + IN e OUT na esquerda."""
import io, os
d = os.path.dirname(os.path.abspath(__file__))
s = io.open(os.path.join(d, "place5.py"), encoding="utf-8").read()


def rep(a, b_):
    global s
    assert a in s, a[:90]
    s = s.replace(a, b_, 1)


WIRE = '''
# ---------------------------------------------------------------- tomadas: 29 pads de solda (fio AWG22)
PAD_D, PAD_H = 2.2, 1.1
U_FIRST, U_LAST, V_PADS = 18.1, 129.9, 61.8
PITCH_W = (U_LAST - U_FIRST) / 28
LIBDIR = os.path.join(os.path.dirname(os.path.abspath(PCB)), "bms-amp-227-import-fps.pretty")


def wire_fp(ref, first_tap):
    old = fps[ref]
    by_net = {p.GetNetname(): p.GetNumber() for p in old.Pads() if p.GetNetname()}
    taps = sorted((int(n[1:]), n) for n in by_net if re.fullmatch(r"T\\d\\d", n))
    name = f"WIRE_PADS_{taps[0][1]}_{taps[-1][1]}"
    fp = pcbnew.FOOTPRINT(b)
    fp.SetFPID(pcbnew.LIB_ID("bms-amp-227-import-fps", name))
    fp.SetReference(ref); fp.SetValue(name)
    fp.SetPath(old.GetPath()); fp.SetSheetname(old.GetSheetname()); fp.SetSheetfile(old.GetSheetfile())
    for k, (i, net) in enumerate(taps):
        p = pcbnew.PAD(fp)
        p.SetNumber(by_net[net])
        p.SetAttribute(pcbnew.PAD_ATTRIB_PTH)
        p.SetLayerSet(pcbnew.PAD.PTHMask())
        p.SetShape(pcbnew.F_Cu, pcbnew.PAD_SHAPE_RECT if k == 0 else pcbnew.PAD_SHAPE_CIRCLE)
        p.SetSize(pcbnew.F_Cu, pcbnew.VECTOR2I(MM(PAD_D), MM(PAD_D)))
        p.SetDrillSize(pcbnew.VECTOR2I(MM(PAD_H), MM(PAD_H)))
        p.SetPosition(pcbnew.VECTOR2I(MM((i - taps[0][0]) * PITCH_W), 0))
        fp.Add(p)
    L = (len(taps) - 1) * PITCH_W
    for lay, mg in ((pcbnew.F_CrtYd, 0.25), (pcbnew.B_CrtYd, 0.25)):
        r = pcbnew.PCB_SHAPE(fp); r.SetShape(pcbnew.SHAPE_T_RECT); r.SetLayer(lay); r.SetWidth(MM(0.05))
        r.SetStart(pcbnew.VECTOR2I(MM(-PAD_D / 2 - mg), MM(-PAD_D / 2 - mg)))
        r.SetEnd(pcbnew.VECTOR2I(MM(L + PAD_D / 2 + mg), MM(PAD_D / 2 + mg)))
        fp.Add(r)
    try:
        pcbnew.FootprintSave(LIBDIR, fp)
    except Exception as e:
        print("biblioteca:", e)
    nets = {p.GetNumber(): p.GetNet() for p in old.Pads()}
    b.Remove(old)
    b.Add(fp)
    for p in fp.Pads():
        p.SetNet(nets[p.GetNumber()])
    fp.SetPosition(pcbnew.VECTOR2I(MM(OX + U_FIRST + taps[0][0] * PITCH_W), MM(OY + V_PADS)))
    fps[ref] = fp
    rr = rect_of(fp)
    occ["F"].append(rr); occ["B"].append(rr)
    for i, net in taps:
        text(net, U_FIRST + i * PITCH_W, V_PADS - 3.3, "F", 0.8, False, 90)
    return rr


r2 = wire_fp("J2", 0)
r5 = wire_fp("J5", 15)
VB = r2[1] - OY - 4.6
'''

rep('''r2 = place_edge("J2", 33.0)                # T00-T14
r5 = place_edge("J5", 118.0)               # T15-T28 (termina antes do furo da direita)
VB = min(r[1] for r in (r2, r5)) - OY - 0.4''', WIRE)
rep('''for r, s_ in ((r2, "T00-T14"), (r5, "T15-T28")):
    text(s_, (r[0] + r[2]) / 2 - OX, VB - 1.2, "F", 1.2, True)
''', "")
rep("import sys, re\n", "import sys, re, os\n")

# IN e OUT na esquerda: OUT em cima (lado do CI), IN embaixo (lado do cabo)
rep('''put(fps["J7"], 77.0, 59.2, 0); occ["B"].append(rect_of(fps["J7"]))''',
    '''put(fps["J7"], 8.6, 12.8, 90); occ["B"].append(rect_of(fps["J7"]))''')
rep('''text("OUT", 77.0 + 6.5, 59.2, "F", 1.5, True)''', '''text("OUT", 14.3, 12.8, "F", 1.3, True, 90)''')
rep('''put(fps["R43"], 8.0, 15.0, "H")''', '''put(fps["R43"], 8.0, 21.6, "H", "B")''')

io.open(os.path.join(d, "place6.py"), "w", encoding="utf-8").write(s)
print("ok")
