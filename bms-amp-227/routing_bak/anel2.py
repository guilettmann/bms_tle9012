import io, re
f = r"C:\Users\Win 10\Downloads\bms_tle9012\docs\relatorio_estrutura_software_bms.html"
s = io.open(f, encoding="utf-8").read()

L, R = 33, 62


def row(left, lch="|", rch="|", fill=" "):
    t = left.ljust(R, fill) if fill != " " else left
    t = t.ljust(R)
    if lch and len(left) <= L:
        t = t[:L] + lch + t[L + 1:]
    t = t[:R] + rch
    return t.rstrip()


lines = [
    row("  Master: STM32G491 --UART--> TLE9015", lch=None, rch="+", fill="-"),
    row("", lch="|", rch="|"),
    row("                            IFL", lch="|", rch="|").replace("IFL", "IFL", 1),
    row("", lch="|", rch="|"),
]
# build cleanly by hand instead
lines = []
lines.append("  Master: STM32G491 --UART--> TLE9015 ".ljust(R, "-") + "+")
lines.append((" " * L + "| IFL").ljust(R) + "| IFH")
lines.append((" " * (L - 6) + "transformador").ljust(R - 6) + "transformador")
lines.append((" " * L + "|").ljust(R) + "|")
lines.append(("  Slave 1   [CSC0]-[CSC1]-[CSC2]-[CSC3]").ljust(R) + "|")
lines.append((" " * L + "|").ljust(R) + "|")
lines.append((" " * (L - 6) + "transformador").ljust(R) + "|")
lines.append((" " * L + "|").ljust(R) + "|")
lines.append(("  Slave 2   [CSC0]-[CSC1]-[CSC2]-[CSC3]").ljust(R) + "|")
lines.append((" " * (L - 1) + "...").ljust(R) + "|")
lines.append(("  Slave 5   [CSC0]-[CSC1]-[CSC2]-[CSC3] ").ljust(R, "-") + "+")
diag = "\n".join(lines)
print(diag)

i = s.index('<div class="arq">  Master: STM32G491')
j = s.index("</div>", i)
s = s[:i] + '<div class="arq">' + diag.replace("<", "&lt;") + s[j:]
io.open(f, "w", encoding="utf-8", newline="\n").write(s)
