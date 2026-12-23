"""Top view of a G-code layer range (bed outline + paths coloured by tool): gcode_layer.py in.gcode out.png [zmax]"""
import re, sys
from PIL import Image, ImageDraw
src, out = sys.argv[1], sys.argv[2]
zmax = float(sys.argv[3]) if len(sys.argv) > 3 else 0.5
S, B = 3, 272
im = Image.new("RGB", (B * S, B * S), "white"); dr = ImageDraw.Draw(im)
dr.rectangle([0.5 * S, 1 * S, 270.5 * S, 271 * S], outline="black", width=2)
cols = ["#2b2d31", "#7a8088", "#2fae3c", "#d0a000"]
x = y = z = 0.0; tool = 0; e_abs = None
for line in open(src, errors="replace"):
    if line.startswith("T") and line[1:2].isdigit():
        tool = int(line[1]); continue
    if not line.startswith(("G1", "G0")):
        continue
    nx, ny, nz = x, y, z
    for k, v in re.findall(r"([XYZE])([-\d.]+)", line):
        if k == "X": nx = float(v)
        elif k == "Y": ny = float(v)
        elif k == "Z": nz = float(v)
    ext = re.search(r"E([\d.]+)", line) and float(re.search(r"E([-\d.]+)", line).group(1)) > 0
    if ext and nz <= zmax and z <= zmax:
        dr.line([x * S, (B - y) * S, nx * S, (B - ny) * S], fill=cols[tool % 4], width=2)
    x, y, z = nx, ny, nz
im.save(out)
