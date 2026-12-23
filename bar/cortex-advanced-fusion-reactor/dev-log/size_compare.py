import sys, json, urllib.request; sys.path.insert(0, "/app")
import bar, trimesh, numpy as np
from PIL import Image, ImageDraw, ImageFont
R = trimesh.transformations.rotation_matrix
E = "/exports/designs"; D = f"{E}/.dev/size_cmp"; rel = "designs/.dev/size_cmp"
import os; os.makedirs(D, exist_ok=True)
cb = trimesh.load(f"{E}/cortex_afus/v013_test/cortex_afus_v13_base.stl")
ca = trimesh.load(f"{E}/cortex_afus/v013_test/cortex_afus_v13_arch.stl")
ca.apply_transform(R(np.pi, [1, 0, 0])); ca.apply_translation([0, 0, 73.24 - ca.bounds[0][2]])
am = trimesh.load(f"{E}/armada_afus/v001_test/armada_afus_v1.stl")
def ctr(m): c = m.bounds.mean(0); return c
cc = ctr(trimesh.util.concatenate([cb, ca])); ac = ctr(am)
gap = 25
cw = (cb.bounds[1] - cb.bounds[0])[0]; aw = (am.bounds[1] - am.bounds[0])[0]
for m in (cb, ca): m.apply_translation([-cc[0] - (cw / 2 + gap / 2), -cc[1], 0])
am.apply_translation([-ac[0] + (aw / 2 + gap / 2), -ac[1], 0])
ct = trimesh.util.concatenate([cb, ca])
print("cortex assembled", np.round(ct.bounds[1] - ct.bounds[0], 1), "vol cm3", round((cb.volume + ca.volume) / 1000, 1))
print("armada", np.round(am.bounds[1] - am.bounds[0], 1), "vol cm3", round(am.volume / 1000, 1))
def shoot(items, name, tilt=0):
    pal, lab, ms = [], [], []
    for m, c in items:
        m = m.copy()
        if tilt: m.apply_transform(R(np.radians(tilt), [1, 0, 0]))
        ms.append(m)
        if c not in pal: pal.append(c)
        lab += [pal.index(c)] * len(m.faces)
    bar.write_color_glb(trimesh.util.concatenate(ms), np.array(lab), pal, f"{D}/{name}.glb")
    job = {"src": f"{rel}/{name}.glb", "out": f"{rel}/{name}.png", "view_from": "+y", "samples": 64}
    print(name, json.load(urllib.request.urlopen(urllib.request.Request("http://render:8000/render", json.dumps(job).encode(), {"Content-Type": "application/json"}), timeout=600))["ok"])
items = [(cb, "#cfcfcf"), (ca, "#6fbf73"), (am, "#cfcfcf")]
shoot(items, "side", 0); shoot(items, "tilt", 25)
