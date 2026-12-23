import sys, json, urllib.request; sys.path.insert(0, "/app")
import bar, trimesh, numpy as np
from scipy.spatial import cKDTree
r = json.load(open("/exports/designs/cortex_afus/v010/recipe.json"))
pieces, meta = bar.load_unit(r["unit"]); marks = bar.markers(pieces); pieces = bar.finalize(pieces); pieces, _ = bar.visible_pieces(pieces, set())
P, C = bar.color_samples(pieces, meta["texture"], "#d42020", spacing=0.3)
m = trimesh.Trimesh(np.concatenate([q["verts"] for q in pieces]), np.concatenate([q["tris"] + o for q, o in zip(pieces, np.cumsum([0] + [len(q["verts"]) for q in pieces[:-1]]))]), process=False)
_, i = cKDTree(P).query(m.triangles_center); col = C[i]
q = (np.round(col / 32) * 32).clip(0, 255).astype(int); keys, lab = np.unique(q, axis=0, return_inverse=True)
pal = ['#%02x%02x%02x' % tuple(k) for k in keys]
D = "/exports/designs/.dev/ref_corafus"
bar.write_color_glb(m, lab.ravel(), pal, f"{D}/raw.glb")
for v in ("+y", "-y"):
    job = {"src": "designs/.dev/ref_corafus/raw.glb", "out": f"designs/.dev/ref_corafus/raw{v[0]}.png", "view_from": v, "samples": 32}
    print(json.load(urllib.request.urlopen(urllib.request.Request("http://render:8000/render", json.dumps(job).encode(), {"Content-Type": "application/json"}), timeout=600))["ok"])
red = (col[:, 0] > 150) & (col[:, 1] < 80); print('red face share', red.mean().round(3))
