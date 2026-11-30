import io, os
p = os.path.join(os.path.dirname(os.path.abspath(__file__)), "place4.py")
s = io.open(p, encoding="utf-8").read()
a = s.index("for lay in (pcbnew.F_SilkS, pcbnew.B_SilkS):\n    for vv in (TRV - BAR / 2, TRV + BAR / 2):")
b_ = s.index("# ---------------------------------------------------------------- designadores na camada Fab")
new = '''# contorno do transformador (componente da barreira) e as duas bordas da faixa, continuas
trr = rect_of(tr)
TU1, TV1, TU2, TV2 = trr[0] - OX - 0.4, trr[1] - OY - 0.4, trr[2] - OX + 0.4, trr[3] - OY + 0.4
VX_ = max(VX, TU2)
for lay in (pcbnew.F_SilkS, pcbnew.B_SilkS):
    # retangulo em volta do HM2108NL
    dashed(TU1, TV1, TU2, TV1, lay); dashed(TU2, TV1, TU2, TV2, lay)
    dashed(TU2, TV2, TU1, TV2, lay); dashed(TU1, TV2, TU1, TV1, lay)
    # borda de cima da faixa (lado do CI): da borda esquerda ate a faixa vertical, e desce ate a borda de baixo
    dashed(0.6, TRV - BAR / 2, VX + BAR, TRV - BAR / 2, lay)
    dashed(VX + BAR, TRV - BAR / 2, VX + BAR, BH - 1.0, lay)
    # borda de baixo da faixa (lado do cabo)
    dashed(0.6, TRV + BAR / 2, VX, TRV + BAR / 2, lay)
    dashed(VX, TRV + BAR / 2, VX, BH - 1.0, lay)

# rotulos: lado do cabo e lado do CI
for s_, vv in (("LADO CI", TRV - BAR / 2 - 1.2), ("LADO CABO", TRV + BAR / 2 + 1.2)):
    t2 = pcbnew.PCB_TEXT(b); t2.SetText(s_); t2.SetLayer(pcbnew.F_SilkS)
    t2.SetTextSize(pcbnew.VECTOR2I(MM(0.7), MM(0.7))); t2.SetTextThickness(MM(0.11))
    t2.SetPosition(pcbnew.VECTOR2I(MM(OX + 2.0), MM(OY + vv)))
    t2.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_LEFT)
    b.Add(t2)

tx = pcbnew.PCB_TEXT(b)
tx.SetText("BARREIRA GALV. >= 4,0 mm (EV.7.5.7)")
tx.SetLayer(pcbnew.F_SilkS)
tx.SetTextSize(pcbnew.VECTOR2I(MM(0.8), MM(0.8))); tx.SetTextThickness(MM(0.12))
tx.SetTextAngleDegrees(90)
tx.SetPosition(pcbnew.VECTOR2I(MM(OX + VX + BAR / 2), MM(OY + (TV2 + 1.5 + BH - 5.0) / 2)))
b.Add(tx)


def dim(u1, v1, u2, v2, h, prec=pcbnew.DIM_PRECISION_X_X):
    d = pcbnew.PCB_DIM_ALIGNED(b, pcbnew.PCB_DIM_ALIGNED_T)
    d.SetLayer(pcbnew.F_SilkS)
    d.SetStart(pcbnew.VECTOR2I(MM(OX + u1), MM(OY + v1)))
    d.SetEnd(pcbnew.VECTOR2I(MM(OX + u2), MM(OY + v2)))
    d.SetHeight(MM(h))
    d.SetUnits(pcbnew.EDA_UNITS_MM)
    d.SetPrecision(prec)
    d.SetTextSize(pcbnew.VECTOR2I(MM(0.7), MM(0.7)))
    d.SetLineThickness(MM(0.1))
    b.Add(d)


# faixa horizontal (4,0 mm), a esquerda do transformador
dim(1.5, TRV - BAR / 2, 1.5, TRV + BAR / 2, -0.6)
# faixa vertical (4,0 mm), perto da borda de baixo
dim(VX, BH - 3.2, VX + BAR, BH - 3.2, 0.0)
# distancia real atraves do transformador: borda do pad do lado do CI ate a do lado do cabo
pads = [q for q in tr.Pads() if q.GetNumber() in ("1", "6")]
pv = sorted(M(q.GetPosition().y) - OY for q in pads)
ph = M(pads[0].GetSize(pcbnew.F_Cu).y) / 2
dim(TU2 + 1.3, pv[0] + ph, TU2 + 1.3, pv[1] - ph, 0.0, pcbnew.DIM_PRECISION_X_X)

'''
s = s[:a] + new + s[b_:]
io.open(p, "w", encoding="utf-8").write(s)
print("ok")
