"""Troca o bloco (stackup ...) por um 6 camadas 1,6 mm tipico (cobre externo 1 oz, interno 0,5 oz)."""
import sys, re, io
p = sys.argv[1]
s = io.open(p, encoding="utf-8").read()
cu = lambda n, t: f'\t\t\t(layer "{n}"\n\t\t\t\t(type "copper")\n\t\t\t\t(thickness {t})\n\t\t\t)\n'
di = lambda i, typ, t: (f'\t\t\t(layer "dielectric {i}"\n\t\t\t\t(type "{typ}")\n\t\t\t\t(thickness {t})\n'
                        f'\t\t\t\t(material "FR4")\n\t\t\t\t(epsilon_r 4.5)\n\t\t\t\t(loss_tangent 0.02)\n\t\t\t)\n')
body = (cu("F.Cu", 0.035) + di(1, "prepreg", 0.1) + cu("In1.Cu", 0.0152) + di(2, "core", 0.535) +
        cu("In2.Cu", 0.0152) + di(3, "prepreg", 0.2) + cu("In3.Cu", 0.0152) + di(4, "core", 0.535) +
        cu("In4.Cu", 0.0152) + di(5, "prepreg", 0.1) + cu("B.Cu", 0.035))
a = s.index('\t\t\t(layer "F.Cu"\n\t\t\t\t(type "copper")')
e = s.index('\t\t\t(layer "B.Mask"')
s = s[:a] + body + s[e:]
io.open(p, "w", encoding="utf-8", newline="\n").write(s)
print("stackup 6 camadas gravado")
