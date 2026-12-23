import sys, json, urllib.request; sys.path.insert(0, "/app")
import bar, trimesh, numpy as np
from PIL import Image, ImageDraw, ImageFont
D = "/exports/designs/.dev/v11"; rel = "designs/.dev/v11"
b = trimesh.load(f"{D}/afus_base.stl"); arch = trimesh.load(f"{D}/afus_arch.stl"); arch.apply_translation([0, 0, 14.0])   # STL is dropped to the bed for printing
CZ = 93.9
globe = trimesh.creation.icosphere(subdivisions=4, radius=76.2 / 2); globe.apply_translation([0, 0, CZ])
disc = trimesh.creation.cylinder(radius=95.5 / 2, height=2.0, sections=96); disc.apply_translation([0, 0, 1.0])
def glb(items, path, flip=False):
    pal, labels = [], []
    for m, col in items:
        if col not in pal: pal.append(col)
        labels += [pal.index(col)] * len(m.faces)
    allm = trimesh.util.concatenate([m.copy() for m, _ in items])
    if flip:
        allm.apply_transform(trimesh.transformations.rotation_matrix(np.pi, [0, 1, 0])); allm.apply_translation([0, 0, -allm.bounds[0][2]])
    bar.write_color_glb(allm, np.array(labels), pal, path)
def shoot(src, out, view):
    job = {"src": src, "out": out, "view_from": view, "samples": 64}
    print(out, json.load(urllib.request.urlopen(urllib.request.Request("http://render:8000/render", json.dumps(job).encode(),
                                                                        {"Content-Type": "application/json"}), timeout=600))["ok"])
items = [(b, "#55585d"), (arch, "#2e7d32"), (globe, "#9ec9ff")]
glb(items, f"{D}/plat.glb"); shoot(f"{rel}/plat.glb", f"{rel}/plat_front.png", "+y"); shoot(f"{rel}/plat.glb", f"{rel}/plat_back.png", "-y")
rot = [(m.copy().apply_transform(trimesh.transformations.rotation_matrix(np.radians(-60), [0, 0, 1])), c) for m, c in items]
glb(rot, f"{D}/plat_r.glb"); shoot(f"{rel}/plat_r.glb", f"{rel}/plat_side.png", "-y")
glb([(b, "#55585d"), (disc, "#2b2b2b")], f"{D}/plat_flip.glb", flip=True); shoot(f"{rel}/plat_flip.glb", f"{rel}/plat_under.png", "-y")
f = ImageFont.load_default(size=30)
row = [Image.open(f"{D}/{k}.png").convert("RGB").crop((250, 150, 1150, 1050)).resize((600, 600)) for k in ("opt2_front", "now_side", "now_my")]
row0 = [Image.open(f"{D}/{k}.png").convert("RGB").crop((250, 150, 1150, 1050)).resize((600, 600)) for k in ("now_front", "now_side", "now_my")]
row1 = [Image.open(f"{D}/{k}.png").convert("RGB").crop((250, 150, 1150, 1050)).resize((600, 600)) for k in ("plat_front", "plat_side", "plat_back")]
out = Image.new("RGB", (1800, 2 * 650), (24, 24, 26))
for j, (r, lab) in enumerate(((row0, "BEFORE (v10 look)"), (row1, "v11: on a 14 mm platform, 6 mm wider all round (front / side / back)"))):
    for i, im in enumerate(r): out.paste(im, (600 * i, 650 * j + 50))
    ImageDraw.Draw(out).text((16, 650 * j + 8), lab, fill=(240, 240, 240), font=f)
out.save(f"{D}/platform_compare.png")
