import sys, re, pcbnew
b = pcbnew.LoadBoard(sys.argv[1]); M = pcbnew.ToMM
nets = {}
for f in b.GetFootprints():
    for p in f.Pads():
        n = p.GetNetname()
        if re.fullmatch(r"T\d\d|NTC\d+", n):
            nets.setdefault(n, []).append(f"{f.GetReference()}.{p.GetNumber()}({f.GetValue()[:6]},{M(p.GetPosition().x)-50:.1f},{M(p.GetPosition().y)-50:.1f},{'B' if f.IsFlipped() else 'F'})")
for n in sorted(nets, key=lambda x: (x[0], int(re.sub(r'\D', '', x)))):
    print(n, len(nets[n]), " ".join(nets[n]))
