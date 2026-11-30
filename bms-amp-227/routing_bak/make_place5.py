import io, os
d = os.path.dirname(os.path.abspath(__file__))
s = io.open(os.path.join(d, "place4.py"), encoding="utf-8").read()


def rep(a, b_, n=1):
    global s
    assert a in s, a[:80]
    s = s.replace(a, b_, n)


rep("GAP = 0.3\n", "GAP = 0.25\n")

# texto com angulo
rep('''def text(s, u, v, side="F", size=1.2, bold=False):
    t = pcbnew.PCB_TEXT(b)''', '''def text(s, u, v, side="F", size=1.2, bold=False, ang=0):
    t = pcbnew.PCB_TEXT(b)
    if ang:
        t.SetTextAngleDegrees(ang)''')

# furos da direita para dentro (a borda direita fica com os conectores de NTC)
rep("for i, (u, v) in enumerate([(4, 4), (BW - 4, 4), (4, BH - 4), (BW - 4, BH - 4)]):",
    "for i, (u, v) in enumerate([(4, 4), (136.0, 4), (4, BH - 4), (136.0, BH - 4)]):")

# conectores: tensao embaixo, NTC na borda direita, OUT embaixo
a = s.index("X0, URIGHT = 16.0, 146.0")
b_ = s.index("# ---------------------------------------------------------------- iso UART: IN (esquerda) e OUT (direita)")
s = s[:a] + '''def orient_right(f):
    for rot in (0, 90, 180, 270):
        f.SetOrientationDegrees(rot)
        pins = [p for p in f.Pads() if p.GetNumber().isdigit()]
        xs = [M(p.GetPosition().x) for p in pins]; ys = [M(p.GetPosition().y) for p in pins]
        r = rect_of(f); cx = sum(xs) / len(xs)
        if (max(ys) - min(ys)) > (max(xs) - min(xs)) and (r[2] - cx) > (cx - r[0]):
            return rot


def place_right(ref, v_center):
    f = fps[ref]
    setpos(f, 0, 0, orient_right(f))
    r = rect_of(f)
    setpos(f, OX + BW - 0.2 - r[2], OY + v_center - (r[1] + r[3]) / 2)
    rr = rect_of(f)
    occ["F"].append(rr); occ["B"].append(rr)
    return rr


r3 = place_right("J3", 16.5)               # NTC1-8  (CSC0 e CSC1), saida pela direita
r4 = place_right("J4", 48.5)               # NTC9-16 (CSC2 e CSC3)
X0, URIGHT = 16.0, r3[0] - OX - 0.3
W = (URIGHT - X0) / 4
r2 = place_edge("J2", 33.0)                # T00-T14
r5 = place_edge("J5", 118.0)               # T15-T28 (termina antes do furo da direita)
VB = min(r[1] for r in (r2, r5)) - OY - 0.4
print("conectores NTC em u =", round(r3[0] - OX, 1), "..", round(r3[2] - OX, 1), " largura por CSC =", round(W, 2))

for r, s_ in ((r2, "T00-T14"), (r5, "T15-T28")):
    text(s_, (r[0] + r[2]) / 2 - OX, VB - 1.2, "F", 1.2, True)
for r, s_ in ((r3, "NTC1-8"), (r4, "NTC9-16")):
    text(s_, (r[0] + r[2]) / 2 - OX, (r[1] + r[3]) / 2 - OY, "B", 1.2, True, 90)

''' + s[b_:]

rep('''put(fps["J7"], BW - 4.6, 45.0, 0); occ["B"].append(rect_of(fps["J7"]))''',
    '''put(fps["J7"], 77.0, 59.2, 0); occ["B"].append(rect_of(fps["J7"]))''')
rep('''text("OUT", BW - 4.6, 51.5, "F", 1.5, True)''', '''text("OUT", 77.0 + 6.5, 59.2, "F", 1.5, True)''')

# rotulo e LED a esquerda do CI (o canto de cima a direita da CSC3 tem furo)
rep('text(f"CSC{k}", x0 + 4.0, 2.6, "F", 1.4, True)', 'text(f"CSC{k}", x0 + 3.2, 2.6, "F", 1.4, True)')
rep("put(led, x0 + W - 4.0, 2.6, \"H\")", "put(led, x0 + 8.0, 2.6, \"H\")")

# orientacao: pad do net indicado virado para cima ou para baixo
rep('''def keepout(u1, v1, u2, v2, sides="FB"):''', '''def face(f, net, want):
    """Gira 180 graus se o pad do net nao estiver do lado pedido ('up' = menor y)."""
    ps = [p for p in f.Pads() if p.GetNumber().isdigit()]
    mine = [p for p in ps if p.GetNetname() == net]
    other = [p for p in ps if p.GetNetname() != net]
    if not mine or not other:
        return
    ym, yo = M(mine[0].GetPosition().y), M(other[0].GetPosition().y)
    if (want == "up") != (ym < yo):
        r = rect_of(f)
        c = pcbnew.VECTOR2I(MM((r[0] + r[2]) / 2), MM((r[1] + r[3]) / 2))
        f.Rotate(c, pcbnew.EDA_ANGLE(180, pcbnew.DEGREES_T))


def keepout(u1, v1, u2, v2, sides="FB"):''')

# R_F: pad do pino U para cima (lado do CI), tomada para baixo
rep('''        put(f, x0 + 1.4 + (12 - m) * (W - 2.8) / 7, 20.0, "V")''',
    '''        put(f, x0 + 1.4 + (12 - m) * (W - 2.8) / 7, 20.0, "V")
        face(f, f"U{m:02d}{sfx}", "up")''')

# filtro dos NTCs: 4,7 nF / 100 R / 10 nF com os pads em sequencia (NTC -> 100 R -> TMP)
rep('''    for ci, (_, col) in enumerate(cols):
        for ri, f in enumerate(col):
            put(f, zr0 + pxr * (ci + 0.5), 3.0 + ri * 3.7, "V", "B")''',
    '''    v0 = 10.6 if k == 3 else 3.0                  # CSC3: abaixo do furo do canto
    for ci, (_, col) in enumerate(cols):
        for ri, f in enumerate(col):
            put(f, zr0 + pxr * (ci + 0.5), v0 + ri * 3.7, "V", "B")
        if ci < 5:
            c47, r100, c10 = col
            t = [x for x in N[c10.GetReference()] if x.startswith("TMP")][0]
            o = [x for x in N[r100.GetReference()] if x != t][0]
            face(c47, o, "down"); face(r100, o, "up"); face(c10, t, "up")''')
rep('    zr0, zr1 = ICU + 3.6, x0 + W - 0.5\n', '    zr0, zr1 = ICU + 3.6, x0 + W - 0.4\n')

io.open(os.path.join(d, "place5.py"), "w", encoding="utf-8").write(s)
print("ok")
