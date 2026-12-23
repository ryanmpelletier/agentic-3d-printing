import sys, json, urllib.request; sys.path.insert(0, "/app")
import bar, trimesh, numpy as np
R = trimesh.transformations.rotation_matrix
D = "/exports/designs/.dev/v12"; rel = "designs/.dev/v12"
b = trimesh.load(f"{D}/afus_base.stl")
def shoot(m, name):
    bar.write_color_glb(m, np.zeros(len(m.faces), int), ["#d9d9d9"], f"{D}/{name}.glb")
    job = {"src": f"{rel}/{name}.glb", "out": f"{rel}/{name}.png", "view_from": "-y", "samples": 64}
    print(name, json.load(urllib.request.urlopen(urllib.request.Request("http://render:8000/render", json.dumps(job).encode(), {"Content-Type": "application/json"}), timeout=600))["ok"])
m = b.copy(); m.apply_transform(R(np.radians(-60), [0, 0, 1])); shoot(m, "h_face")
tf = np.array([np.cos(np.radians(60)), np.sin(np.radians(60))]); M = np.array([65.7, -38.0])
keep = (b.triangles_center[:, :2] - M) @ tf > 0
cut = b.submesh([np.nonzero(keep)[0]], append=True)
cut.apply_transform(R(np.radians(30), [0, 0, 1])); shoot(cut, "h_cut")
