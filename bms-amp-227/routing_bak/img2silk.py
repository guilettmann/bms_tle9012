"""Imagem -> footprint de silk (retangulos de run-length mesclados). Uso: img2silk.py img saida.kicad_mod nome largura_mm [assinatura]"""
import sys, numpy as np
from PIL import Image
img, out, name, wmm = sys.argv[1], sys.argv[2], sys.argv[3], float(sys.argv[4])
sig = sys.argv[5] if len(sys.argv) > 5 and sys.argv[5] else None
dil = int(sys.argv[6]) if len(sys.argv) > 6 else 0          # engrossa tracos finos (pixels de 0,05 mm)
PX = 0.05                                           # mm por pixel
im = Image.open(img).convert("RGBA")
w0, h0 = im.size
wpx = int(round(wmm / PX)); hpx = int(round(h0 * wpx / w0))
im = im.resize((wpx, hpx), Image.LANCZOS)
a = np.asarray(im).astype(float)
lum = 0.299 * a[..., 0] + 0.587 * a[..., 1] + 0.114 * a[..., 2]
ink = (a[..., 3] > 128) & (lum < 200)               # preto (dragao) ou ciano (carrinho), sem fundo
if dil:
    from PIL import ImageFilter
    ink = np.asarray(Image.fromarray((ink * 255).astype("uint8")).filter(ImageFilter.MaxFilter(2 * dil + 1))) > 127
H, W = ink.shape
open_r = {}                                          # (x1,x2) -> y inicial
rects = []
for y in range(H + 1):
    runs = set()
    if y < H:
        row = ink[y]; x = 0
        while x < W:
            if row[x]:
                x1 = x
                while x < W and row[x]: x += 1
                runs.add((x1, x))
            else:
                x += 1
    for k in list(open_r):
        if k not in runs:
            rects.append((k[0], open_r.pop(k), k[1], y))
    for k in runs:
        if k not in open_r: open_r[k] = y
cx, cy = W * PX / 2, H * PX / 2
L = [f'(footprint "{name}"', '  (version 20241229)', '  (generator "img2silk")', '  (layer "F.Cu")',
     '  (attr board_only exclude_from_pos_files exclude_from_bom)',
     f'  (property "Reference" "ART" (at 0 0 0) (layer "F.SilkS") (hide yes) (effects (font (size 1 1) (thickness 0.15))))',
     f'  (property "Value" "{name}" (at 0 0 0) (layer "F.Fab") (hide yes) (effects (font (size 1 1) (thickness 0.15))))']
for x1, y1, x2, y2 in rects:
    X1, Y1, X2, Y2 = x1 * PX - cx, y1 * PX - cy, x2 * PX - cx, y2 * PX - cy
    L.append(f'  (fp_poly (pts (xy {X1:.3f} {Y1:.3f}) (xy {X2:.3f} {Y1:.3f}) (xy {X2:.3f} {Y2:.3f}) (xy {X1:.3f} {Y2:.3f})) (stroke (width 0) (type solid)) (fill yes) (layer "F.SilkS"))')
if sig:
    # assinatura no rabo: acima da linha, no terco esquerdo
    tx = -cx + 0.08 * W * PX; ty = -cy + 0.45
    L.append(f'  (fp_text user "{sig}" (at {tx:.3f} {ty:.3f} 0) (layer "F.SilkS") (effects (font (size 1 1) (thickness 0.15) italic) (justify left)))')
L.append(')')
open(out, "w", encoding="utf-8").write("\n".join(L) + "\n")
print(f"{name}: {W * PX:.1f} x {H * PX:.2f} mm, {len(rects)} retangulos, {ink.mean() * 100:.0f}% preenchido")
