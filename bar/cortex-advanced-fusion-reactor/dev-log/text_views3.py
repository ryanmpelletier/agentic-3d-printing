import sys, json, urllib.request; sys.path.insert(0, "/app")
import bar, trimesh, numpy as np
from PIL import Image, ImageDraw, ImageFont
R = trimesh.transformations.rotation_matrix
D = "/exports/designs/.dev/v13"; rel = "designs/.dev/v13"
b = trimesh.load(f"{D}/afus_base.stl"); a = trimesh.load(f"{D}/afus_arch.stl")
a.apply_transform(R(np.pi, [1, 0, 0])); a.apply_translation([0, 0, 73.24 - a.bounds[0][2]])
def shoot(items, name):
    pal, lab = [], []
    for m, c in items:
        if c not in pal: pal.append(c)
        lab += [pal.index(c)] * len(m.faces)
    bar.write_color_glb(trimesh.util.concatenate([m for m, _ in items]), np.array(lab), pal, f"{D}/{name}.glb")
    job = {"src": f"{rel}/{name}.glb", "out": f"{rel}/{name}.png", "view_from": "+y", "samples": 96}
    print(name, json.load(urllib.request.urlopen(urllib.request.Request("http://render:8000/render", json.dumps(job).encode(), {"Content-Type": "application/json"}), timeout=600))["ok"])
ims = []
for k, th in enumerate((30, 150, 270)):
    its = []
    for m, c in ((b, "#d0d0d0"), (a, "#d0d0d0")):
        m = m.copy(); m.apply_transform(R(np.radians(90 - th), [0, 0, 1])); m.apply_transform(R(np.radians(14), [1, 0, 0])); its.append((m, c))
    shoot(its, f"rep{k}"); ims.append(Image.open(f"{D}/rep{k}.png").convert("RGB"))
f = ImageFont.load_default(size=28)
o = Image.new("RGB", (2100, 700), (24, 24, 26))
for i, im in enumerate(ims):
    o.paste(im.crop((150, 0, 1250, 1050)).resize((700, 668)), (700 * i, 32))
    ImageDraw.Draw(o).text((700 * i + 14, 2), f"repeat {i + 1}: ALL under the hoses", fill=(235, 235, 235), font=f)
o.save(f"{D}/text_x3.png")
