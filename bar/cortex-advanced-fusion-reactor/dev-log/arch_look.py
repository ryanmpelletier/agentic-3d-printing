import sys, json, urllib.request; sys.path.insert(0, "/app")
import bar, trimesh, numpy as np
R = trimesh.transformations.rotation_matrix
D = "/exports/designs/.dev/size_cmp"; rel = "designs/.dev/size_cmp"
a = trimesh.load('/exports/designs/.dev/arch_raised_assembled.stl')
for deg in (0, 180, 60):
    m = a.copy(); m.apply_transform(R(np.radians(deg), [0, 0, 1]))
    bar.write_color_glb(m, np.zeros(len(m.faces), int), ["#6fbf73"], f"{D}/look{deg}.glb")
    job = {"src": f"{rel}/look{deg}.glb", "out": f"{rel}/look{deg}.png", "view_from": "+y", "samples": 32}
    print(deg, json.load(urllib.request.urlopen(urllib.request.Request("http://render:8000/render", json.dumps(job).encode(), {"Content-Type": "application/json"}), timeout=600))["ok"])
