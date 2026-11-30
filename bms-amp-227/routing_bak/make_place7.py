"""place7 = place6 + IN/OUT simetricos ao transformador (centralizado) + pads de tomada 2x2 mm quadrados."""
import io, os
d = os.path.dirname(os.path.abspath(__file__))
s = io.open(os.path.join(d, "place6.py"), encoding="utf-8").read()


def rep(a, b_):
    global s
    assert a in s, a[:90]
    s = s.replace(a, b_, 1)


# pads de solda quadrados 2 x 2 mm
rep("PAD_D, PAD_H = 2.2, 1.1", "PAD_D, PAD_H = 2.0, 1.1")
rep("p.SetShape(pcbnew.F_Cu, pcbnew.PAD_SHAPE_RECT if k == 0 else pcbnew.PAD_SHAPE_CIRCLE)",
    "p.SetShape(pcbnew.F_Cu, pcbnew.PAD_SHAPE_RECT)")

# transformador no meio da altura; OUT acima (lado do CI) e IN abaixo (lado do cabo), a mesma distancia
rep('''put(fps["J6"], 8.0, 45.0, 0); occ["B"].append(rect_of(fps["J6"]))''',
    '''TRC = BH / 2                                  # centro do transformador
put(fps["J1"], 8.0, TRC, 180)
_tr = rect_of(fps["J1"])
put(fps["J6"], 8.0, 0, 0)                     # so para medir o conector
_j = rect_of(fps["J6"]); _jc = (_j[1] + _j[3]) / 2 - OY; _jh = _j[3] - _j[1]
occ["F"].pop()
DIO = max((TRC - (_tr[1] - OY)) + _jh / 2 + 0.4, ((_tr[3] - OY) - TRC) + _jh / 2 + 0.4)
put(fps["J6"], 8.0, TRC + DIO, 0); occ["B"].append(rect_of(fps["J6"]))''')
rep('''put(fps["J7"], 8.6, 12.8, 90); occ["B"].append(rect_of(fps["J7"]))''',
    '''put(fps["J7"], 8.0, TRC - DIO, 0); occ["B"].append(rect_of(fps["J7"]))''')
rep('''put(fps["J1"], 8.0, 26.5, 180)\n''', "")
rep('''put(fps["R43"], 8.0, 21.6, "H", "B")''', '''put(fps["R43"], 8.0, TRC - 7.8, "H", "B")     # R_N do lado do CI, sob os pinos 1-3''')
rep('''put(fps["R44"], 8.0, 38.2, "H")''', '''put(fps["R44"], 8.0, TRC + 7.8, "H", "B")     # R_N do lado do cabo, sob os pinos 4-6''')
rep('''text("IN", 8.0, 51.5, "F", 1.5, True)''', '''text("IN", 2.2, TRC + DIO, "F", 1.3, True, 90)''')
rep('''text("OUT", 14.3, 12.8, "F", 1.3, True, 90)''', '''text("OUT", 2.2, TRC - DIO, "F", 1.3, True, 90)''')
# texto da barreira mais para baixo (o IN agora fica na faixa de cima da regiao do cabo)
rep("tx.SetPosition(pcbnew.VECTOR2I(MM(OX + VX + BAR / 2), MM(OY + 46.5)))",
    "tx.SetPosition(pcbnew.VECTOR2I(MM(OX + VX + BAR / 2), MM(OY + (TRV + BAR / 2 + BH - 4.5) / 2 + 1.0)))")

io.open(os.path.join(d, "place7.py"), "w", encoding="utf-8").write(s)
print("ok")
