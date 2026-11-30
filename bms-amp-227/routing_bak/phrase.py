import pcbnew
p = r"C:\Users\Win 10\Downloads\bms_tle9012\bms-amp-227\bms-amp-227.kicad_pcb"
b = pcbnew.LoadBoard(p); MM = pcbnew.FromMM
TXT = "Professional cell babysitter"
for d in list(b.GetDrawings()):
    if isinstance(d, pcbnew.PCB_TEXT) and d.GetText() == TXT: b.Remove(d)
t = pcbnew.PCB_TEXT(b)
t.SetText(TXT); t.SetLayer(pcbnew.B_SilkS)
t.SetTextSize(pcbnew.VECTOR2I(MM(1.0), MM(1.0))); t.SetTextThickness(MM(0.15)); t.SetItalic(True)
t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_CENTER); t.SetVertJustify(pcbnew.GR_TEXT_V_ALIGN_CENTER)
t.SetMirrored(True)
t.SetPosition(pcbnew.VECTOR2I(MM(141.0), MM(133.0)))
b.Add(t); pcbnew.SaveBoard(p, b)
bb = t.GetBoundingBox(); M = pcbnew.ToMM
print("frase:", round(M(bb.GetLeft()), 2), round(M(bb.GetTop()), 2), round(M(bb.GetRight()), 2), round(M(bb.GetBottom()), 2))
