"""Strip of single-layer top views, paths in the real filament colours:
gcode_layers.py in.gcode out.png "#c1,#c2,#c3,#c4" z1 z2 z3 ..."""
import re, sys
from PIL import Image, ImageDraw, ImageFont
src, out, pal = sys.argv[1], sys.argv[2], sys.argv[3].split(",")
zs = [float(a) for a in sys.argv[4:]]
S = 4
segs = {z: [] for z in zs}
x = y = z = 0.0; tool = 0
for line in open(src, errors="replace"):
    if line[:1] == "T" and line[1:2].isdigit():
        tool = int(line[1]); continue
    if line.startswith(";TYPE:"):
        support = "Support" in line; continue
    if not line.startswith(("G1", "G0", "G2", "G3")):
        continue
    nx, ny, nz = x, y, z
    for k, v in re.findall(r"([XYZ])([-\d.]+)", line):
        if k == "X": nx = float(v)
        elif k == "Y": ny = float(v)
        else: nz = float(v)
    m = re.search(r"E([-\d.]+)", line)
    if m and float(m.group(1)) > 0:
        for zt in zs:
            if abs(nz - zt) < 0.1:
                segs[zt].append((x, y, nx, ny, "#e8e2d0" if globals().get("support") else pal[tool % len(pal)]))
    x, y, z = nx, ny, nz
allp = [(a, b) for s in segs.values() for q in s for a, b in ((q[0], q[1]), (q[2], q[3]))]
x0, x1 = min(p[0] for p in allp) - 4, max(p[0] for p in allp) + 4
y0, y1 = min(p[1] for p in allp) - 4, max(p[1] for p in allp) + 4
W, H = int((x1 - x0) * S), int((y1 - y0) * S)
strip = Image.new("RGB", (W * len(zs), H + 50), "#f4f4f2")
try: font = ImageFont.truetype("DejaVuSans.ttf", 26)
except Exception: font = ImageFont.load_default()
for i, zt in enumerate(zs):
    im = Image.new("RGB", (W, H), "#f4f4f2"); dr = ImageDraw.Draw(im)
    for a, b, c, d, col in segs[zt]:
        dr.line([(a - x0) * S, (y1 - b) * S, (c - x0) * S, (y1 - d) * S], fill=col, width=2)
    strip.paste(im, (i * W, 50))
    ImageDraw.Draw(strip).text((i * W + 14, 12), f"layer at z = {zt:g} mm", fill="#222", font=font)
strip.save(out)
print(out, {z: len(s) for z, s in segs.items()})
