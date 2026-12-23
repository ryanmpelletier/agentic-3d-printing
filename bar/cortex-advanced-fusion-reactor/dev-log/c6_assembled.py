import sys, json, urllib.request; sys.path.insert(0, "/app")
import bar, trimesh, numpy as np
from PIL import Image, ImageDraw, ImageFont
R = trimesh.transformations.rotation_matrix
D = "/exports/designs/.dev/c6b"; rel = "designs/.dev/c6b"
b = trimesh.load(f"{D}/afus_base.stl"); a = trimesh.load(f"{D}/afus_arch.stl")
a.apply_transform(R(np.pi, [1, 0, 0])); a.apply_translation([0, 0, 143.21 - a.bounds[0][2]])
g = trimesh.creation.icosphere(subdivisions=4, radius=76.2); g.apply_translation([0, 0, 183.9])
tray = trimesh.creation.box([123.8, 123.8, 5.9]); tray.apply_transform(R(np.radians(330), [0, 0, 1])); tray.apply_translation([0, 0, 2.95])
def shoot(items, name, deg=0, view="+y"):
    pal, lab, ms = [], [], []
    for m, c in items:
        m = m.copy(); m.apply_transform(R(np.radians(deg), [0, 0, 1])); ms.append(m)
        if c not in pal: pal.append(c)
        lab += [pal.index(c)] * len(m.faces)
    bar.write_color_glb(trimesh.util.concatenate(ms), np.array(lab), pal, f"{D}/{name}.glb")
    job = {"src": f"{rel}/{name}.glb", "out": f"{rel}/{name}.png", "view_from": view, "samples": 48}
    print(name, json.load(urllib.request.urlopen(urllib.request.Request("http://render:8000/render", json.dumps(job).encode(), {"Content-Type": "application/json"}), timeout=900))["ok"])
shoot([(b, "#cfcfcf"), (a, "#6fbf73"), (g, "#5aa0ff")], "asm", 0)
# jack face: rotate so the 330-degree face points at the camera (+y camera looks from +y? use -y view)
shoot([(b, "#cfcfcf")], "jack", 120, "+y")
fl = b.copy(); fl.apply_transform(R(np.pi, [0, 1, 0])); fl.apply_translation([0, 0, -fl.bounds[0][2]])
tf = tray.copy(); tf.apply_transform(R(np.pi, [0, 1, 0])); tf.apply_translation([0, 0, -b.bounds[0][2] + fl.bounds[1][2] - 5.9 - 0.0])
shoot([(fl, "#cfcfcf")], "under", 0, "-y")
ims = [Image.open(f"{D}/{k}.png").convert("RGB").crop((200, 40, 1200, 1010)).resize((640, 620)) for k in ("asm", "jack", "under")]
o = Image.new("RGB", (1920, 660), (24, 24, 26)); f = ImageFont.load_default(size=26)
for i, (im, t) in enumerate(zip(ims, ("assembled with 6\" ball", "plug hole side", "underside: tray recess + switch pocket"))):
    o.paste(im, (640 * i, 40)); ImageDraw.Draw(o).text((640 * i + 12, 6), t, fill=(235, 235, 235), font=f)
o.save(f"{D}/c6_views.png")
