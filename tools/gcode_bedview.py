# Full-bed top view of a G-code file (whole 270x270 U1 bed), coloured by feature: part, support, brim.
# Usage (studio): python gcode_bedview.py in.gcode out.png [max_layer]
import sys, re
from PIL import Image, ImageDraw
src, out = sys.argv[1], sys.argv[2]; maxl = int(sys.argv[3]) if len(sys.argv) > 3 else 10**9
S, BED = 3, (0, 270)
COL = {"part": (120, 126, 136), "support": (214, 140, 60), "brim": (90, 160, 210)}
im = Image.new("RGB", (270 * S + 20, 270 * S + 20), (40, 42, 46)); d = ImageDraw.Draw(im)
P = lambda x, y: (10 + x * S, 10 + (270 - y) * S)
d.rectangle([P(0, 270), P(270, 0)], fill=(205, 205, 200))
for g in range(0, 271, 10): d.line([P(g, 0), P(g, 270)], fill=(190, 190, 185)); d.line([P(0, g), P(270, g)], fill=(190, 190, 185))
x = y = 0.0; layer = 0; kind = "part"; rel = False
for line in open(src):
    if line.startswith(";LAYER_CHANGE"): layer += 1; continue
    if layer > maxl: break
    if line.startswith(";TYPE:"):
        t = line[6:].strip().lower(); kind = "support" if "support" in t else "brim" if t in ("brim", "skirt") else "part"; continue
    if line.startswith(("G1 ", "G0 ")):
        mx = re.search(r"X([-\d.]+)", line); my = re.search(r"Y([-\d.]+)", line); me = re.search(r"E([-\d.]+)", line)
        nx = float(mx.group(1)) if mx else x; ny = float(my.group(1)) if my else y
        if me and float(me.group(1)) > 0 and layer >= 1 and (mx or my): d.line([P(x, y), P(nx, ny)], fill=COL[kind], width=max(1, round(0.45 * S)))
        x, y = nx, ny
for i, (k, c) in enumerate(COL.items()): d.rectangle([12 + i * 110, 12, 24 + i * 110, 24], fill=c); d.text((30 + i * 110, 12), k, fill=(20, 20, 20))
im.save(out); print(out)
