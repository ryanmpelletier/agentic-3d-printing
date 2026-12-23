# Top-down view of what a G-code actually prints: every extrusion drawn in z order, so each spot shows its top colour.
# gcode_topview.py in.gcode out.png "#c1,#c2,#c3,#c4" [px_per_mm]
import re, sys
from PIL import Image, ImageDraw
src, out, pal = sys.argv[1], sys.argv[2], sys.argv[3].split(","); S = float(sys.argv[4]) if len(sys.argv) > 4 else 4
segs = []; x = y = z = 0.0; tool = 0; e_rel = True
for line in open(src, errors="replace"):
    if line[:1] == "T" and line[1:2].isdigit(): tool = int(line[1]); continue
    if not line.startswith(("G1 ", "G0 ")): continue
    nx, ny, nz = x, y, z
    for k, v in re.findall(r"([XYZ])([-\d.]+)", line):
        if k == "X": nx = float(v)
        elif k == "Y": ny = float(v)
        else: nz = float(v)
    m = re.search(r"E([-\d.]+)", line)
    if m and float(m.group(1)) > 0 and (nx, ny) != (x, y): segs.append((z, x, y, nx, ny, tool))
    x, y, z = nx, ny, nz
segs.sort(key=lambda s: s[0])
xs = [s[1] for s in segs] + [s[3] for s in segs]; ys = [s[2] for s in segs] + [s[4] for s in segs]
x0, x1, y0, y1 = min(xs) - 2, max(xs) + 2, min(ys) - 2, max(ys) + 2
im = Image.new("RGB", (int((x1 - x0) * S), int((y1 - y0) * S)), "#2a2c30"); dr = ImageDraw.Draw(im)
w = max(1, round(0.45 * S))
for zz, a, b, c, d, t in segs:
    dr.line([(a - x0) * S, (y1 - b) * S, (c - x0) * S, (y1 - d) * S], fill=pal[t % len(pal)], width=w)
im.save(out); print(out, len(segs), "segments", im.size)
