import sys, json, urllib.request; sys.path.insert(0, "/app")
import bar, trimesh, numpy as np
R = trimesh.transformations.rotation_matrix
D = "/exports/designs/.dev/size_cmp"; rel = "designs/.dev/size_cmp"
a = trimesh.load('/exports/designs/.dev/arch_slots_assembled.stl')
for nm, view in (("slots_m", "-y"), ("slots_p", "+y")):
    bar.write_color_glb(a, np.zeros(len(a.faces), int), ["#6fbf73"], f"{D}/{nm}.glb")
    job = {"src": f"{rel}/{nm}.glb", "out": f"{rel}/{nm}.png", "view_from": view, "samples": 64}
    print(nm, json.load(urllib.request.urlopen(urllib.request.Request("http://render:8000/render", json.dumps(job).encode(), {"Content-Type": "application/json"}), timeout=600))["ok"])
