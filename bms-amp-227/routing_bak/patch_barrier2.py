import io, os
p = os.path.join(os.path.dirname(os.path.abspath(__file__)), "place4.py")
s = io.open(p, encoding="utf-8").read()


def rep(a, b_):
    global s
    assert a in s, a[:70]
    s = s.replace(a, b_, 1)


rep('''for s_, vv in (("LADO CI", TRV - BAR / 2 - 1.2), ("LADO CABO", TRV + BAR / 2 + 1.2)):
    t2 = pcbnew.PCB_TEXT(b); t2.SetText(s_); t2.SetLayer(pcbnew.F_SilkS)
    t2.SetTextSize(pcbnew.VECTOR2I(MM(0.8), MM(0.8))); t2.SetTextThickness(MM(0.12))
    t2.SetPosition(pcbnew.VECTOR2I(MM(OX + 2.0), MM(OY + vv)))
    t2.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_LEFT)
    b.Add(t2)''',
'''for s_, vv in (("LADO CI", TRV - 5.6), ("LADO CABO", TRV + 6.2)):
    t2 = pcbnew.PCB_TEXT(b); t2.SetText(s_); t2.SetLayer(pcbnew.F_SilkS)
    t2.SetTextSize(pcbnew.VECTOR2I(MM(0.8), MM(0.8))); t2.SetTextThickness(MM(0.12))
    t2.SetTextAngleDegrees(90)
    t2.SetPosition(pcbnew.VECTOR2I(MM(OX + 1.0), MM(OY + vv)))
    b.Add(t2)''')
rep("tx.SetPosition(pcbnew.VECTOR2I(MM(OX + VX + BAR / 2), MM(OY + (TV2 + 1.5 + BH - 5.0) / 2)))",
    "tx.SetPosition(pcbnew.VECTOR2I(MM(OX + VX + BAR / 2), MM(OY + 46.5)))")
rep("dim(1.5, TRV - BAR / 2, 1.5, TRV + BAR / 2, -0.6)", "dim(2.7, TRV - BAR / 2, 2.7, TRV + BAR / 2, 0.0)")
rep("dim(TU2 + 1.3, pv[0] + ph, TU2 + 1.3, pv[1] - ph, 0.0, pcbnew.DIM_PRECISION_X_X)",
    "dim(TU2 + 1.9, pv[0] + ph, TU2 + 1.9, pv[1] - ph, 0.0, pcbnew.DIM_PRECISION_X_X)")
io.open(p, "w", encoding="utf-8").write(s)
print("ok")
