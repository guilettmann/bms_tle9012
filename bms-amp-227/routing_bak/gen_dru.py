"""Gera o .kicad_dru com isolamento pela diferenca de tensao real entre nets do modulo."""
import io, sys

out = sys.argv[1]
VG = 4.2            # V por grupo
LIM = 30.0          # acima disso: 0,6 mm (IPC-2221B B2, 31-100 V, externo sem verniz)

def tap(i):
    return f"T{i:02d}"

L = ["(version 1)", "",
     "# Regras da slave do BMS AMP 227 (4 x TLE9012, 28S). Geradas por gen_dru.py.",
     "# Isolamento por diferenca de tensao: tomadas Ti e Tj ficam a |i - j| x 4,2 V.",
     "# Ate 30 V vale o padrao (0,2 mm); acima de 30 V, 0,6 mm (IPC-2221B, Tab. 6-1, B2,",
     "# 31 a 100 V, externo sem verniz; valor de memoria, conferir na norma). Camadas internas:",
     "# B1 (interno) pede 0,1 mm nessa faixa, entao o padrao de 0,2 mm basta.",
     "# Nets locais de cada CSC (sufixo _k) ficam entre T(7k) e T(7k+7).", ""]

L += ["(rule \"fanout TLE9012\"",
      "    (constraint clearance (min 0.2mm))",
      "    (condition \"A.memberOfFootprint('U?') && B.memberOfFootprint('U?')\"))", ""]

# cada net vira uma faixa de tomadas [lo, hi]
nets = {tap(i): (i, i) for i in range(29)}
for k in range(4):
    nets[f"*_{k}"] = (7 * k, 7 * k + 7)

def cond(name, side):
    if name.startswith("*_"):
        return f"({side}.NetName == '{name}' && {side}.NetName != 'Net*')"
    return f"{side}.NetName == '{name}'"

def mindiff(a, b):
    (a1, a2), (b1, b2) = a, b
    if a2 < b1:
        return (b1 - a2) * VG
    if b2 < a1:
        return (a1 - b2) * VG
    return 0.0

names = list(nets)
for i, a in enumerate(names):
    far = [b for b in names[i + 1:] if mindiff(nets[a], nets[b]) > LIM]
    if not far:
        continue
    cb = " || ".join(cond(b, "B") for b in far)
    L += [f"(rule \"isolamento {a.replace('*', 'CSC')} > 30 V\"",
          "    (layer outer)",
          "    (constraint clearance (min 0.6mm))",
          f"    (condition \"{cond(a, 'A')} && ({cb})\"))", ""]

L += ["# Lado do cabo do transformador: potencial do modulo vizinho (ate 588 V em falha).",
      "# FSAE EV.7.5.7, 300-600 V, sob verniz: 4,0 mm (a slave leva verniz, D46).",
      "(rule \"WIRE_IN isolado\"",
      "    (constraint clearance (min 4.0mm))",
      "    (constraint creepage (min 4.0mm))",
      "    (condition \"A.NetName == 'WIRE_IN_*' && B.NetName != 'WIRE_IN_*' && B.NetName != ''\"))", "",
      "# Corrente de balanceamento (~0,44 A): tomadas e dreno do PMOS (GND das CSCs fica de fora).",
      "# Classe BAL roteia com 0,4 mm; o roteador estreita para 0,25 mm na chegada dos pads (trechos curtos).",
      "(rule \"trilhas de balanceamento\"",
      "    (constraint track_width (min 0.25mm))",
      "    (condition \"(A.NetName == 'T??' || A.NetName == 'NetQ*') && A.NetName != 'T00' && A.NetName != 'T07' && A.NetName != 'T14' && A.NetName != 'T21'\"))", ""]
io.open(out, "w", encoding="utf-8", newline="\n").write("\n".join(L))
print("regras:", sum(1 for x in L if x.startswith("(rule")))
