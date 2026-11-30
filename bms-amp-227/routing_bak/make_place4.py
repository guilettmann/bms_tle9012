import io, os
os.chdir(os.path.dirname(os.path.abspath(__file__)))
s = io.open("place3.py", encoding="utf-8").read()


def rep(a, b_):
    global s
    assert a in s, a[:70]
    s = s.replace(a, b_, 1)


# rotulos dos conectores em cima
rep('''for r, s in ((r2, "T00-T14"), (r3, "NTC1-8"), (r4, "NTC9-16"), (r5, "T15-T28")):
    text(s, (r[0] + r[2]) / 2 - OX, BH - 3.2, "B", 1.2, True)''',
    '''for r, s in ((r2, "T00-T14"), (r3, "NTC1-8"), (r4, "NTC9-16"), (r5, "T15-T28")):
    text(s, (r[0] + r[2]) / 2 - OX, VB - 1.2, "F", 1.2, True)''')

# CI mais para cima e filas mais espacadas
rep("ICU, ICV = x0 + W / 2, 12.0", "ICU, ICV = x0 + W / 2, 7.0")
rep('put(f, bx(unums(N[f.GetReference()])[0]) - PITCH * 0.25, 19.3, "V")', 'put(f, bx(unums(N[f.GetReference()])[0]) - PITCH * 0.25, 15.0, "V")')
rep('put(f, bx(gnum(N[f.GetReference()])) + PITCH * 0.25, 19.3, "V")', 'put(f, bx(gnum(N[f.GetReference()])) + PITCH * 0.25, 15.0, "V")')
rep('put(f, x0 + 1.4 + (12 - m) * (W - 2.8) / 7, 23.6, "V")', 'put(f, x0 + 1.4 + (12 - m) * (W - 2.8) / 7, 20.0, "V")')
rep("put(f, bx(gnum(N[f.GetReference()])), 28.2, 0)", "put(f, bx(gnum(N[f.GetReference()])), 25.4, 0)")
rep('put(f, bx(gnum(N[f.GetReference()])), 28.2, "V", "B")', 'put(f, bx(gnum(N[f.GetReference()])), 25.4, "V", "B")')

# R_BAL em pe
a = s.index("    # R_BAL: grade 4 x 4")
b_ = s.index("    led = take(")
s = s[:a] + '''    # R_BAL em pe: o par de cada grupo na coluna do seu PMOS; NTC de placa entre as filas, no grupo 8
    q_of = {[x for x in N[f.GetReference()] if x.startswith("Net")][0]: gnum(N[f.GetReference()]) for f in pm}
    rbal = take(lambda f, n, v: v == "18R")
    seen = {}
    for f in sorted(rbal, key=lambda f: f.GetReference()):
        m = q_of[[x for x in N[f.GetReference()] if x.startswith("Net")][0]]
        row = seen.get(m, 0); seen[m] = row + 1
        put(f, bx(m), 32.8 if row == 0 else 42.6, "V")
    put(take(lambda f, n, v: v == "NTC")[0], bx(8), 37.7, "H")
''' + s[b_:]

# BOTTOM
a = s.index("    # filtros dos NTCs (canal por coluna")
b_ = s.index('    if left:\n        print("sobrou na CSC"')
s = s[:a] + '''    # filtros dos NTCs: um canal por coluna (4,7 nF / 100 R / 10 nF) + coluna 33k, 33k, 680R -> a direita do CI
    pin_x = {p.GetNetname(): M(p.GetPosition().x) - OX for p in ic.Pads()}
    cols = []
    for j in range(5):
        t = f"TMP{j}{sfx}"
        r100 = take(lambda f, n, v, t=t: v == "100R" and t in n)[0]
        c10 = take(lambda f, n, v, t=t: v == "10nF" and t in n)[0]
        o = [x for x in N[r100.GetReference()] if x != t][0]
        c47 = take(lambda f, n, v, o=o: v == "4.7nF" and o in n)[0]
        cols.append((pin_x[t], [c47, r100, c10]))
    cols.sort(key=lambda c: c[0])
    cols.append((99, take(lambda f, n, v: v == "33k") + take(lambda f, n, v: v == "680R")))
    zr0, zr1 = ICU + 3.6, x0 + W - 0.5
    pxr = (zr1 - zr0) / 6
    for ci, (_, col) in enumerate(cols):
        for ri, f in enumerate(col):
            put(f, zr0 + pxr * (ci + 0.5), 3.0 + ri * 3.7, "V", "B")

    # iso UART (colunas 39R / 220pF / 1nF) + desacoplamento (VDDC, VREGOUT, VS) -> a esquerda do CI
    zl0, zl1 = x0 + 0.5, ICU - 3.6
    pxl = (zl1 - zl0) / 5
    iso_cols = []
    for line in ("IFH_L", "IFH_H", "IFL_L", "IFL_H"):
        net = f"{line}{sfx}"
        r39 = take(lambda f, n, v, t=net: v == "39R" and t in n)[0]
        node = [x for x in N[r39.GetReference()] if x != net][0]
        c220 = take(lambda f, n, v, o=node: v.startswith("220pF") and o in n)[0]
        c1n = take(lambda f, n, v, o=node: v.startswith("1nF/100V") and o in n)[0]
        iso_cols.append([r39, c220, c1n])
    vddc = take(lambda f, n, v: v == "330nF")[0]
    vreg = take(lambda f, n, v: v == "100nF")[0]
    vs100 = take(lambda f, n, v: v.startswith("100nF/100V") and f"VS{sfx}" in n)[0]
    iso_cols.append([vddc, vreg, vs100])
    for ci, col in enumerate(iso_cols):
        for ri, f in enumerate(col):
            put(f, zl0 + pxl * (ci + 0.5), 3.0 + ri * 3.7, "V", "B")

    # alimentacao (VS e U12P): fila embaixo do bloco da iso UART
    vs1n = take(lambda f, n, v: v.startswith("1nF/100V") and f"VS{sfx}" in n)[0]
    r5vs = take(lambda f, n, v: v == "5R1" and f"VS{sfx}" in n)[0]
    r10 = take(lambda f, n, v: v == "10R")[0]
    c12 = take(lambda f, n, v: v.startswith("100nF/100V"))[0]
    r5u = take(lambda f, n, v: v == "5R1")[0]
    for ci, f in enumerate([vs1n, r5vs, r10, c12, r5u]):
        put(f, zl0 + 1.2 + ci * 2.5, 15.6, "V", "B")
''' + s[b_:]

BARRIER = '''# ---------------------------------------------------------------- barreira galvanica (lado do cabo do HM2108NL)
BAR = 4.0                                  # EV.7.5.7, 300-600 V, sob verniz: creepage 4,0 mm
tr = fps["J1"]
TRV = M(tr.GetPosition().y) - OY           # meio do transformador, entre os pinos 1-3 e 4-6
VX = 12.0                                  # faixa vertical entre J6 e J2
band = [(0, TRV - BAR / 2), (VX + BAR, TRV - BAR / 2), (VX + BAR, BH), (VX, BH), (VX, TRV + BAR / 2), (0, TRV + BAR / 2)]
z = pcbnew.ZONE(b)
z.SetIsRuleArea(True)
z.SetLayerSet(pcbnew.LSET.AllCuMask())
z.SetDoNotAllowTracks(True); z.SetDoNotAllowVias(True); z.SetDoNotAllowZoneFills(True)
z.SetDoNotAllowPads(False); z.SetDoNotAllowFootprints(False)
z.SetZoneName("BARREIRA_GALVANICA")
ol = z.Outline(); ol.NewOutline()
for (u, v) in band:
    ol.Append(MM(OX + u), MM(OY + v))
b.Add(z)


def dashed(u1, v1, u2, v2, layer, dash=1.0, gap=0.7):
    L = ((u2 - u1) ** 2 + (v2 - v1) ** 2) ** 0.5
    t = 0.0
    while t < L:
        e = min(t + dash, L)
        sg = pcbnew.PCB_SHAPE(b); sg.SetShape(pcbnew.SHAPE_T_SEGMENT); sg.SetLayer(layer); sg.SetWidth(MM(0.15))
        sg.SetStart(pcbnew.VECTOR2I(MM(OX + u1 + (u2 - u1) * t / L), MM(OY + v1 + (v2 - v1) * t / L)))
        sg.SetEnd(pcbnew.VECTOR2I(MM(OX + u1 + (u2 - u1) * e / L), MM(OY + v1 + (v2 - v1) * e / L)))
        b.Add(sg)
        t = e + gap


for lay in (pcbnew.F_SilkS, pcbnew.B_SilkS):
    dashed(0.3, TRV - BAR / 2, VX + BAR, TRV - BAR / 2, lay)
    dashed(VX + BAR, TRV - BAR / 2, VX + BAR, BH - 0.3, lay)
    dashed(0.3, TRV + BAR / 2, VX, TRV + BAR / 2, lay)
    dashed(VX, TRV + BAR / 2, VX, BH - 0.3, lay)
tx = pcbnew.PCB_TEXT(b)
tx.SetText("BARREIRA GALVANICA  >= 4,0 mm  (FSAE EV.7.5.7)")
tx.SetLayer(pcbnew.F_SilkS)
tx.SetTextSize(pcbnew.VECTOR2I(MM(1.0), MM(1.0))); tx.SetTextThickness(MM(0.15))
tx.SetTextAngleDegrees(90)
tx.SetPosition(pcbnew.VECTOR2I(MM(OX + VX + BAR / 2), MM(OY + (TRV + BAR / 2 + BH) / 2)))
b.Add(tx)
dm = pcbnew.PCB_DIM_ALIGNED(b, pcbnew.PCB_DIM_ALIGNED_T)
dm.SetLayer(pcbnew.F_SilkS)
dm.SetStart(pcbnew.VECTOR2I(MM(OX + 1.5), MM(OY + TRV - BAR / 2)))
dm.SetEnd(pcbnew.VECTOR2I(MM(OX + 1.5), MM(OY + TRV + BAR / 2)))
dm.SetHeight(MM(-1.2))
b.Add(dm)

# ---------------------------------------------------------------- designadores na camada Fab'''
rep("# ---------------------------------------------------------------- designadores na camada Fab", BARRIER)
io.open("place4.py", "w", encoding="utf-8").write(s)
print("ok")
