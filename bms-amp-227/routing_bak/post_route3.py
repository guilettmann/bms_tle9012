"""Importa o .ses; GND de cada CSC em In1, In2 e bottom; vias de costura sob os R_BAL; preenche."""
import sys, math
import pcbnew

pcb, ses = sys.argv[1], sys.argv[2]
b = pcbnew.LoadBoard(pcb)
MM, M = pcbnew.FromMM, pcbnew.ToMM
OX, OY, BW, BH = 50.0, 50.0, 110.0, 85.0
XL, W, H, YB = 13.4, 41.69, 35.5, 71.0          # place14: CSCs 2 x 2, faixa de isolamento abaixo de YB
TRU, BAR, G = XL + W, 4.0, 0.4                  # transformador no meio; folga entre GNDs de CSCs diferentes
GNDS = ("T00", "T07", "T14", "T21")
POLY = {
    0: [(0.5, 0.5), (XL + W - G, 0.5), (XL + W - G, H - G), (0.5, H - G)],
    1: [(XL + W + G, 0.5), (BW - 0.5, 0.5), (BW - 0.5, H - G), (XL + W + G, H - G)],
    2: [(0.5, H + G), (XL + W - G, H + G), (XL + W - G, YB), (0.5, YB)],
    3: [(XL + W + G, H + G), (BW - 0.5, H + G), (BW - 0.5, BH - 0.5), (TRU + BAR / 2 + 0.6, BH - 0.5),
        (TRU + BAR / 2 + 0.6, YB), (XL + W + G, YB)],
}
VIA_D, VIA_H, CLR = 0.6, 0.3, 0.3

print("SES importado:", pcbnew.ImportSpecctraSES(b, ses))
tracks = [t for t in b.GetTracks() if t.GetClass() != "PCB_VIA"]
vias = [t for t in b.GetTracks() if t.GetClass() == "PCB_VIA"]
lay = {}
for t in tracks:
    lay[t.GetLayerName()] = lay.get(t.GetLayerName(), 0) + 1
print("trilhas por camada:", lay, " vias:", len(vias))

# planos: tira os antigos (nao-regra) e cria GND por coluna em In1, In2 e bottom
for z in list(b.Zones()):
    if not z.GetIsRuleArea():
        b.Remove(z)
for layer in (pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.In3_Cu, pcbnew.In4_Cu, pcbnew.B_Cu):
    for k, net in enumerate(GNDS):
        z = pcbnew.ZONE(b)
        z.SetLayer(layer)
        z.SetNet(b.FindNet(net))
        z.SetZoneName(f"GND_CSC{k}_{b.GetLayerName(layer)}")
        z.SetLocalClearance(MM(0.3))
        z.SetMinThickness(MM(0.2))
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
        z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
        ol = z.Outline(); ol.NewOutline()
        for (x, y) in POLY[k]:
            ol.Append(MM(OX + x), MM(OY + y))
        b.Add(z)

# areas sob os R_BAL passam a aceitar via (para a costura); continuam sem trilha
for z in b.Zones():
    if z.GetIsRuleArea() and z.GetZoneName().startswith("RBAL_TERMICO"):
        z.SetDoNotAllowVias(False)

# obstaculos para as vias de costura: pads e trilhas de outros nets
pads = [(p, p.GetBoundingBox()) for f in b.GetFootprints() for p in f.Pads()]
segs = [(M(t.GetStart().x), M(t.GetStart().y), M(t.GetEnd().x), M(t.GetEnd().y), M(t.GetWidth()) / 2, t.GetNetname()) for t in tracks]
old_vias = [(M(v.GetPosition().x), M(v.GetPosition().y), M(v.GetWidth(pcbnew.F_Cu)) / 2, v.GetNetname()) for v in vias]


def seg_dist(px, py, x1, y1, x2, y2):
    dx, dy = x2 - x1, y2 - y1
    L = dx * dx + dy * dy
    t = 0 if L == 0 else max(0, min(1, ((px - x1) * dx + (py - y1) * dy) / L))
    return math.hypot(px - (x1 + t * dx), py - (y1 + t * dy))


def free(x, y, net):
    r = VIA_D / 2 + CLR
    for p, bb in pads:
        if p.GetNetname() == net:
            continue
        if M(bb.GetLeft()) - r < x < M(bb.GetRight()) + r and M(bb.GetTop()) - r < y < M(bb.GetBottom()) + r:
            return False
    for (x1, y1, x2, y2, hw, n) in segs:
        if n != net and seg_dist(x, y, x1, y1, x2, y2) < hw + r:
            return False
    for (vx, vy, vr, n) in old_vias:
        if math.hypot(x - vx, y - vy) < vr + r:
            return False
    return True


added = 0
for k, net in enumerate(GNDS):
    area = [z for z in b.Zones() if z.GetZoneName() == f"RBAL_TERMICO_CSC{k}"][0]
    bb = area.GetBoundingBox()
    xs = sorted({M(f.GetPosition().x) for f in b.GetFootprints() if f.GetSheetname() == f"csc{k}" and f.GetValue() == "18R"})
    mids = [(xs[i] + xs[i + 1]) / 2 for i in range(len(xs) - 1)]
    y = M(bb.GetTop()) + 0.8
    while y < M(bb.GetBottom()) - 0.6:
        for x in mids:
            if free(x, y, net):
                v = pcbnew.PCB_VIA(b)
                v.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y)))
                v.SetWidth(MM(VIA_D)); v.SetDrill(MM(VIA_H))
                v.SetNet(b.FindNet(net))
                b.Add(v)
                old_vias.append((x, y, VIA_D / 2, net))
                added += 1
        y += 1.6
print("vias de costura:", added)

pcbnew.ZONE_FILLER(b).Fill(b.Zones())
pcbnew.SaveBoard(pcb, b)
print("salvo")
