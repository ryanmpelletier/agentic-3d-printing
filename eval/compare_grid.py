"""Rows of (game render | print render) for several units -> one sheet.  args: out.png  ref1 ours1 label1  ref2 ours2 label2 ..."""
import sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont
out = sys.argv[1]; trip = sys.argv[2:]
H = 420
BG = (30, 31, 34)
def fit(p, autocrop=False):
    im = Image.open(p).convert("RGBA")
    bg = Image.new("RGBA", im.size, BG + (255,)); bg.alpha_composite(im); im = bg.convert("RGB")
    if autocrop:                                   # crop the render to the model (differs from the dark backdrop)
        a = np.asarray(im).astype(int); ref = a[5, 5]
        m = (np.abs(a - ref).sum(2) > 40)
        ys, xs = np.where(m)
        if len(xs):
            pad = 30; x0, x1 = max(0, xs.min() - pad), min(im.width, xs.max() + pad)
            y0, y1 = max(0, ys.min() - pad), min(im.height, ys.max() + pad)
            s = max(x1 - x0, y1 - y0); cx, cy = (x0 + x1) // 2, (y0 + y1) // 2
            im = im.crop((cx - s // 2, cy - s // 2, cx + s // 2, cy + s // 2))
    return im.resize((H, H), Image.LANCZOS)
try: f = ImageFont.truetype("DejaVuSans.ttf", 22)
except Exception: f = ImageFont.load_default()
rows = [trip[i:i + 3] for i in range(0, len(trip), 3)]
cols = 2 if len(rows) > 3 else 1
nr = (len(rows) + cols - 1) // cols
W = cols * (2 * H + 40) + 20
c = Image.new("RGB", (W, nr * (H + 44) + 50), BG)
d = ImageDraw.Draw(c)
d.text((20, 12), sys.argv[0] and __import__("os").environ.get("GRID_TITLE", "left: in game (beyondallreason.info)   right: print render, 4 filaments"), fill="#ccc", font=f)
for i, (r, o, lab) in enumerate(rows):
    x0 = 20 + (i % cols) * (2 * H + 40); y0 = 50 + (i // cols) * (H + 44)
    c.paste(fit(r), (x0, y0 + 30)); c.paste(fit(o, True), (x0 + H + 10, y0 + 30))
    d.text((x0, y0 + 2), lab, fill="#eee", font=f)
c.save(out)
print("saved", out, c.size)
