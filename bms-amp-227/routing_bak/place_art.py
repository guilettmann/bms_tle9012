import pcbnew
p = r"C:\Users\Win 10\Downloads\bms_tle9012\bms-amp-227\bms-amp-227.kicad_pcb"
lib = r"C:\Users\Win 10\Downloads\bms_tle9012\bms-amp-227\bms-amp-227-art.pretty"
ITEMS = (("ART_DRAGON", "ART1", 154.75, 124.75, True), ("ART_CAR", "ART2", 148.75, 124.62, False))
new = {name: pcbnew.FootprintLoad(lib, name) for name, *_ in ITEMS}      # carrega antes de mexer na placa
b = pcbnew.LoadBoard(p); MM = pcbnew.FromMM
old = [f for f in b.GetFootprints() if f.GetReference().startswith("ART")]
for f in old: b.Remove(f)
for name, ref, x, y, bottom in ITEMS:
    f = new[name]
    f.SetReference(ref); f.SetFPID(pcbnew.LIB_ID("bms-amp-227-art", name))
    b.Add(f)
    f.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y)))
    if bottom: f.Flip(f.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
    f.SetLocked(True)
    print(ref, name, "em", x, y, "bottom" if bottom else "top")
pcbnew.SaveBoard(p, b)
