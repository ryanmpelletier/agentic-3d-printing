import sys, json, urllib.request; sys.path.insert(0, "/app")
import bar, trimesh, numpy as np
from PIL import Image
R = trimesh.transformations.rotation_matrix
D = "/exports/designs/.dev/v12"; rel = "designs/.dev/v12"
b = trimesh.load(f"{D}/text_base.stl"); a = trimesh.load(f"{D}/afus_arch.stl")
a.apply_transform(R(np.pi, [1, 0, 0])); a.apply_translation([0, 0, 73.24 - a.bounds[0][2]])
def shoot(items, name, view):
    pal, lab = [], []
    for m, c in items:
        if c not in pal: pal.append(c)
        lab += [pal.index(c)] * len(m.faces)
    bar.write_color_glb(trimesh.util.concatenate([m for m, _ in items]), np.array(lab), pal, f"{D}/{name}.glb")
    job = {"src": f"{rel}/{name}.glb", "out": f"{rel}/{name}.png", "view_from": view, "samples": 96}
    print(name, json.load(urllib.request.urlopen(urllib.request.Request("http://render:8000/render", json.dumps(job).encode(), {"Content-Type": "application/json"}), timeout=600))["ok"])
#shoot([(b, "#d0d0d0"), (a, "#d0d0d0")], "txt_full", "+y")
# low, straight-on look at the lettering: tip the model back so the camera sees the platform band face-on
bt = b.copy(); bt.apply_transform(R(np.radians(22), [1, 0, 0]))
shoot([(bt, "#d0d0d0")], "txt_band", "+y")
