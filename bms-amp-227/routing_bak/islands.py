"""Componentes conexos de um net pela geometria (trilhas, vias, pads). Lista; com --apaga, remove os sem pad."""
import sys, math
import pcbnew
pcb, nets, apaga = sys.argv[1], sys.argv[2].split(","), "--apaga" in sys.argv
b = pcbnew.LoadBoard(pcb); M = pcbnew.ToMM
TOL = 0.01

for net in nets:
    items = []   # (tipo, obj, pontos [(x,y,layerset)])
    for t in b.GetTracks():
        if t.GetNetname() != net:
            continue
        s, e = t.GetStart(), t.GetEnd()
        if t.GetClass() == "PCB_VIA":
            items.append(("via", t, [(M(s.x), M(s.y), "all")], M(t.GetWidth(pcbnew.F_Cu)) / 2))
        else:
            items.append(("trk", t, [(M(s.x), M(s.y), t.GetLayerName()), (M(e.x), M(e.y), t.GetLayerName())], M(t.GetWidth()) / 2))
    pads = []
    for f in b.GetFootprints():
        for p in f.Pads():
            if p.GetNetname() == net:
                bb = p.GetBoundingBox()
                lays = {b.GetLayerName(L) for L in (pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.B_Cu) if p.IsOnLayer(L)}
                pads.append((f.GetReference() + "." + p.GetNumber(), (M(bb.GetLeft()), M(bb.GetTop()), M(bb.GetRight()), M(bb.GetBottom())), lays))
    n = len(items) + len(pads)
    par = list(range(n))

    def find(a):
        while par[a] != a:
            par[a] = par[par[a]]; a = par[a]
        return a

    def uni(a, c):
        par[find(a)] = find(c)

    def same_layer(l1, l2):
        return l1 == "all" or l2 == "all" or l1 == l2

    # trilha-trilha / trilha-via: extremos coincidentes (ou extremo sobre via)
    for i in range(len(items)):
        for j in range(i + 1, len(items)):
            for (x1, y1, l1) in items[i][2]:
                for (x2, y2, l2) in items[j][2]:
                    r = max(items[i][3] if items[i][0] == "via" else 0, items[j][3] if items[j][0] == "via" else 0, TOL)
                    if same_layer(l1, l2) and math.hypot(x1 - x2, y1 - y2) <= r:
                        uni(i, j)
    # item-pad: extremo dentro do retangulo do pad, na mesma camada
    for i, it in enumerate(items):
        for k, (name, (x1, y1, x2, y2), lays) in enumerate(pads):
            for (x, y, l) in it[2]:
                if x1 - TOL <= x <= x2 + TOL and y1 - TOL <= y <= y2 + TOL and (l == "all" or l in lays):
                    uni(i, len(items) + k)
    comps = {}
    for i in range(n):
        comps.setdefault(find(i), []).append(i)
    print(f"== {net}: {len(items)} trilhas/vias, {len(pads)} pads, {len(comps)} componentes")
    kill = []
    for root, mem in comps.items():
        pd = [pads[m - len(items)][0] for m in mem if m >= len(items)]
        its = [items[m] for m in mem if m < len(items)]
        tag = "OK" if pd else "SEM PAD"
        L = sum(M(x[1].GetLength()) for x in its if x[0] == "trk")
        print(f"   {tag:8s} pads={pd} itens={len(its)} comprimento={L:.2f} mm")
        if not pd:
            kill += [x[1] for x in its]
    if apaga:
        for t in kill:
            b.Remove(t)
        print("   removidos:", len(kill))
if apaga:
    pcbnew.SaveBoard(pcb, b)
