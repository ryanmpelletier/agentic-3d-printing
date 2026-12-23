import sys, json, urllib.request; sys.path.insert(0, "/app")
import bar, trimesh, numpy as np
from PIL import Image, ImageDraw, ImageFont
R = trimesh.transformations.rotation_matrix
D = "/exports/designs/.dev/v12"; rel = "designs/.dev/v12"
b = trimesh.load(f"{D}/afus_base.stl"); a = trimesh.load(f"{D}/afus_arch.stl")
a.apply_transform(R(np.pi, [1, 0, 0])); a.apply_translation([0, 0, 73.24 - a.bounds[0][2]])
globe = trimesh.creation.icosphere(subdivisions=4, radius=76.2 / 2); globe.apply_translation([0, 0, 93.9])
def shoot(items, name, view="-y"):
    pal, lab = [], []
    for m, c in items:
        if c not in pal: pal.append(c)
        lab += [pal.index(c)] * len(m.faces)
    bar.write_color_glb(trimesh.util.concatenate([m for m, _ in items]), np.array(lab), pal, f"{D}/{name}.glb")
    job = {"src": f"{rel}/{name}.glb", "out": f"{rel}/{name}.png", "view_from": view, "samples": 64}
    print(name, json.load(urllib.request.urlopen(urllib.request.Request("http://render:8000/render", json.dumps(job).encode(), {"Content-Type": "application/json"}), timeout=600))["ok"])
def rot(ms, deg):
    out = []
    for m, c in ms:
        m = m.copy(); m.apply_transform(R(np.radians(deg), [0, 0, 1])); out.append((m, c))
    return out
items = [(b, "#bdbdbd"), (a, "#2e7d32"), (globe, "#9ec9ff")]
shoot(items, "as_front", "+y"); shoot(rot(items, -60), "as_side")
shoot([(trimesh.load(f"{D}/afus_arch.stl"), "#2e7d32")], "as_print")
f = ImageFont.load_default(size=30)
ims = [Image.open(f"{D}/{k}.png").convert("RGB").crop((200, 60, 1200, 1010)).resize((700, 665)) for k in ("as_front", "as_side", "as_print")]
o = Image.new("RGB", (2100, 715), (24, 24, 26))
for i, (im, t) in enumerate(zip(ims, ("assembled: front", "assembled: side", "arch as it prints (cap down, pegs up)"))):
    o.paste(im, (700 * i, 50)); ImageDraw.Draw(o).text((700 * i + 16, 10), t, fill=(240, 240, 240), font=f)
o.save(f"{D}/arch_views.png")
# low close-ups of each bracket, globe hidden, arch bright green
low = [(b, "#bdbdbd"), (a, "#00ff00")]
for k, deg in (("lo_a", 0), ("lo_b", 120), ("lo_c", 240)):
    its = []
    for m, c in low:
        m = m.copy(); m.apply_transform(R(np.radians(deg), [0, 0, 1])); m.apply_transform(R(np.radians(12), [1, 0, 0])); its.append((m, c))
    shoot(its, k)
ims = [Image.open(f"{D}/{k}.png").convert("RGB") for k in ("lo_a", "lo_b", "lo_c")]
import numpy as np2
for k, im in zip(("lo_a", "lo_b", "lo_c"), ims):
    A = np2.asarray(im).astype(int); g = (A[..., 1] > 120) & (A[..., 0] < 90) & (A[..., 2] < 90)
    ys = np2.nonzero(g)[0]; print(k, "green px", int(g.sum()), "lowest green row", int(ys.max()) if len(ys) else None)
o2 = Image.new("RGB", (2100, 665), (24, 24, 26))
for i, im in enumerate(ims): o2.paste(im.crop((200, 60, 1200, 1010)).resize((700, 665)), (700 * i, 0))
o2.save(f"{D}/green_check.png")
