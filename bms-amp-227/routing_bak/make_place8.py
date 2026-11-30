"""place8 = place7 com os Micro-Fit de tensao (J2, J5) de volta na borda de baixo."""
import io, os, re
d = os.path.dirname(os.path.abspath(__file__))
s = io.open(os.path.join(d, "place7.py"), encoding="utf-8").read()
a = s.index("# ---------------------------------------------------------------- tomadas: 29 pads de solda")
b_ = s.index("VB = r2[1] - OY - 4.6") + len("VB = r2[1] - OY - 4.6")
s = s[:a] + '''r2 = place_edge("J2", 33.0)                # T00-T14
r5 = place_edge("J5", 118.0)               # T15-T28 (termina antes do furo da direita)
VB = min(r[1] for r in (r2, r5)) - OY - 0.4
for r, s_ in ((r2, "T00-T14"), (r5, "T15-T28")):
    text(s_, (r[0] + r[2]) / 2 - OX, VB - 1.2, "F", 1.2, True)''' + s[b_:]
io.open(os.path.join(d, "place8.py"), "w", encoding="utf-8").write(s)
print("ok")
