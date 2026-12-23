import sys, json, urllib.request; sys.path.insert(0, "/app")
import bar, trimesh, numpy as np
from PIL import Image, ImageDraw, ImageFont
R = trimesh.transformations.rotation_matrix
E = "/exports/designs"; D = f"{E}/.dev/size_cmp"; rel = "designs/.dev/size_cmp"
b = trimesh.load(f"{E}/cortex_afus/v012_test/cortex_afus_v12_base.stl")
old = trimesh.load(f"{E}/cortex_afus/v012_test/cortex_afus_v12_arch.stl")
old.apply_transform(R(np.pi, [1, 0, 0])); old.apply_translation([0, 0, 73.24 - old.bounds[0][2]])
new = trimesh.load(f"{E}/.dev/arch_raised_assembled.stl")
def shoot(items, name, deg):
    pal, lab, ms = [], [], []
    for m, c in items:
        m = m.copy(); m.apply_transform(R(np.radians(deg), [0, 0, 1])); ms.append(m)
        if c not in pal: pal.append(c)
        lab += [pal.index(c)] * len(m.faces)
    bar.write_color_glb(trimesh.util.concatenate(ms), np.array(lab), pal, f"{D}/{name}.glb")
    job = {"src": f"{rel}/{name}.glb", "out": f"{rel}/{name}.png", "view_from": "+y", "samples": 64}
    print(name, json.load(urllib.request.urlopen(urllib.request.Request("http://render:8000/render", json.dumps(job).encode(), {"Content-Type": "application/json"}), timeout=600))["ok"])
for tag, arch in (("old", old), ("new", new)):
    shoot([(b, "#cfcfcf"), (arch, "#6fbf73")], f"ar_{tag}", 30)
ims = [Image.open(f"{D}/ar_{k}.png").convert("RGB") for k in ("old", "new")]
w, h = ims[0].size; o = Image.new("RGB", (2 * w, h)); f = ImageFont.load_default(size=36)
for i, (im, t) in enumerate(zip(ims, ("v12 arch (printed base)", "v14 arch, +15 mm"))):
    o.paste(im, (w * i, 0)); ImageDraw.Draw(o).text((w * i + 30, 20), t, fill=(235, 235, 235), font=f)
o = o.resize((w, h // 2)); o.save(f"{E}/cortex_afus/v014_test/arch_raise_compare.png")
