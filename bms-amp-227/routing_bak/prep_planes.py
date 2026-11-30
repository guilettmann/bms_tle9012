"""Arranca as trilhas com violacao de isolamento, tira os preenchimentos e exporta um DSN
com classes por faixa de tensao e regras classe-a-classe (0,6 mm acima de 30 V)."""
import sys, re, io, itertools
import pcbnew

pcb, rpt, dsn = sys.argv[1], sys.argv[2], sys.argv[3]
b = pcbnew.LoadBoard(pcb)
MM, M = pcbnew.FromMM, pcbnew.ToMM
VG, LIM = 4.2, 30.0

GND = {"T00", "T07", "T14", "T21"}
sheet_of = {}
for f in b.GetFootprints():
    for p in f.Pads():
        sheet_of.setdefault(p.GetNetname(), set()).add(f.GetSheetname())
drain_band = {}
for f in b.GetFootprints():
    if f.GetValue().startswith("BSS215"):
        d = {p.GetNumber(): p.GetNetname() for p in f.Pads()}
        j = int(d["2"][1:])
        drain_band[d["3"]] = (j - 1, j)



# ---------------------------------------------------------------- 1. arranca o que viola isolamento
txt = io.open(rpt, encoding="utf-8").read() if rpt != "none" else ""
blocks = re.findall(r"\[clearance\]:.*?\n(?:    .*\n)+", txt)
items = []
for blk in blocks:
    for m in re.finditer(r"@\(([\d.]+) mm, ([\d.]+) mm\): (Track|Via) \[([^\]]+)\](?: on ([^,\n]+?))?(?:, length ([\d.]+) mm)?\n", blk):
        items.append(m.groups())
removed = set()
info = []
for t in list(b.GetTracks()):
    isvia = t.GetClass() == "PCB_VIA"
    st = t.GetStart()
    info.append((t, isvia, t.GetNetname(), t.GetLayerName(), M(st.x), M(st.y), M(t.GetLength()) if not isvia else 0.0))
kill = []
for x, y, kind, net, layer, length in items:
    x, y = float(x), float(y)
    for idx, (t, isvia, n, ly, sx, sy, ln) in enumerate(info):
        if n != net or idx in removed:
            continue
        if kind == "Via" and isvia and abs(sx - x) < 0.01 and abs(sy - y) < 0.01:
            removed.add(idx); kill.append(t); break
        if kind == "Track" and not isvia and layer and ly == layer.strip() and length and abs(ln - float(length)) < 0.002:
            removed.add(idx); kill.append(t); break
for t in kill:
    b.Remove(t)
print("itens com violacao:", len(items), " removidos:", len(removed))

# ---------------------------------------------------------------- 2. tira os preenchimentos (voltam depois)
for z in list(b.Zones()):
    if not z.GetIsRuleArea() and not z.GetZoneName().startswith("PLANO_"):
        b.Remove(z)
pcbnew.SaveBoard(pcb, b)
print("DSN:", pcbnew.ExportSpecctraDSN(b, dsn))

# ---------------------------------------------------------------- 3. faixa de tensao de cada net
def band(net):
    m = re.fullmatch(r"T(\d\d)", net)
    if m:
        return (int(m.group(1)),) * 2
    if net in drain_band:
        return drain_band[net]
    m = re.fullmatch(r".*_([0-3])", net)
    if m and not net.startswith("Net"):
        k = int(m.group(1)); return (7 * k, 7 * k + 7)
    m = re.fullmatch(r"NTC(\d+)", net)
    if m:
        k = (int(m.group(1)) - 1) // 4; return (7 * k, 7 * k + 7)
    iso = {"ISO01": (0, 14), "ISO12": (7, 21), "ISO23": (14, 28), "ISO_IN": (0, 7), "WIRE_OUT": (21, 28)}
    for pre, bd in iso.items():
        if net.startswith(pre):
            return bd
    sh = {s for s in sheet_of.get(net, set()) if s.startswith("csc")}
    if len(sh) == 1:
        k = int(sh.pop()[3]); return (7 * k, 7 * k + 7)
    return None


def width(net):
    if net in GND:
        return 250, "Via[0-3]_600:300_um"
    if re.fullmatch(r"T\d\d", net) or net in drain_band:
        return 400, "Via[0-3]_800:400_um"
    return 200, "Via[0-3]_600:300_um"


s = io.open(dsn, encoding="utf-8").read()
nets = re.findall(r"\(net (\S+)\n", s)
classes = {}
for n in nets:
    bd = band(n)
    w, via = width(n)
    key = (bd, w, via)
    classes.setdefault(key, []).append(n)


def cname(key):
    bd, w, via = key
    return ("NB" if bd is None else f"V{bd[0]:02d}_{bd[1]:02d}") + f"_W{w}"


def mindiff(a, c):
    if a is None or c is None:
        return 0
    if a[1] < c[0]:
        return (c[0] - a[1]) * VG
    if c[1] < a[0]:
        return (a[0] - c[1]) * VG
    return 0


out = []
for key, ns in classes.items():
    bd, w, via = key
    out.append(f"    (class {cname(key)} " + " ".join(ns))
    out.append(f"      (circuit\n        (use_via \"{via}\")\n      )")
    out.append(f"      (rule\n        (width {w})\n        (clearance 200)\n      )\n    )")
npairs = 0
for k1, k2 in itertools.combinations(classes, 2):
    if mindiff(k1[0], k2[0]) > LIM:
        out.append(f"    (class_class\n      (classes {cname(k1)} {cname(k2)})\n"
                   f"      (layer_rule \"Top Layer\"\n        (rule\n          (clearance 600)\n        )\n      )\n"
                   f"      (layer_rule \"Bottom Layer\"\n        (rule\n          (clearance 600)\n        )\n      )\n    )")
        npairs += 1
a = s.index("    (class ")
z = s.index("  (wiring")
# fecha o (network ... ) que fica antes do (wiring
s = s[:a] + "\n".join(out) + "\n  )\n" + s[z:]
io.open(dsn, "w", encoding="utf-8", newline="\n").write(s)
print("classes:", len(classes), " regras classe-classe:", npairs)
