import sys, json, urllib.request; sys.path.insert(0, "/app")
import numpy as np, trimesh, bar
from trimesh.transformations import rotation_matrix as R
D = "/exports/designs/cortex_afus/v021_test"
m = trimesh.load(f"{D}/cortex_afus_v21_base.stl", process=False)
lab = np.array([3, 1, 0, 2])[np.load(f"{D}/.labels_base_u1.npy")]
PAL = ["#9a9ea6", "#50545b", "#0b0c0f", "#39FF14"]
for name, deg in (("v21g_base", 20), ("v21g_side", -60)):
    mm = m.copy(); mm.apply_transform(R(np.radians(deg), [0, 0, 1]))
    bar.write_color_glb(mm, lab, PAL, f"{D}/{name}.glb")
    job = {"src": f"{D}/{name}.glb", "out": f"{D}/{name}.png", "view_from": "+y", "samples": 64}
    print(name, json.load(urllib.request.urlopen(urllib.request.Request("http://render:8000/render", json.dumps(job).encode(), {"Content-Type": "application/json"}), timeout=600))["ok"])
