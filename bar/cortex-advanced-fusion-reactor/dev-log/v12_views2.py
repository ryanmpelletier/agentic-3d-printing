import sys, json, urllib.request; sys.path.insert(0, "/app")
import bar, trimesh, numpy as np
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
R = trimesh.transformations.rotation_matrix
D = "/exports/designs/.dev/v12"; rel = "designs/.dev/v12"
b = trimesh.load(f"{D}/afus_base.stl")
M = np.array([65.7, -38.0])
# face normal from the platform outline at z=5
sec = b.section([0, 0, 5.0], [0, 0, 1]); p2, _ = sec.to_planar(to_2D=np.eye(4))
best = None
for ent in p2.entities:
    pts = p2.vertices[ent.points]
    for a, c in zip(pts[:-1], pts[1:]):
        L = np.linalg.norm(c - a)
        if L < 5: continue
        t = np.clip(np.dot(M - a, c - a) / L ** 2, 0, 1); d = np.linalg.norm(a + t * (c - a) - M)
        if best is None or d < best[0]: best = (d, a, c)
_, a, c = best; e = (c - a) / np.linalg.norm(c - a); n = np.array([e[1], -e[0]])
if np.dot(n, M - (a + c) / 2 + M) < 0: n = -n
if np.dot(n, M) < 0: n = -n
ang = -30.0; print("face normal", round(ang, 1), "edge", a.round(1), c.round(1))
m = b.copy(); m.apply_transform(R(np.radians(-90 - ang), [0, 0, 1]))
bar.write_color_glb(m, np.zeros(len(m.faces), int), ["#d9d9d9"], f"{D}/q_jack2.glb")
job = {"src": f"{rel}/q_jack2.glb", "out": f"{rel}/q_jack2.png", "view_from": "-y", "samples": 64}
print(json.load(urllib.request.urlopen(urllib.request.Request("http://render:8000/render", json.dumps(job).encode(), {"Content-Type": "application/json"}), timeout=600))["ok"])
# bottom map: what is open at z = 0.5 / 6 / 16 seen from below
fig, ax = plt.subplots(figsize=(9, 9), dpi=110); fig.patch.set_facecolor("#18181a"); ax.set_facecolor("#18181a")
from matplotlib.path import Path as MP
gx, gy = np.meshgrid(np.linspace(-80, 80, 640), np.linspace(-80, 80, 640)); G = np.c_[gx.ravel(), gy.ravel()]
img = np.zeros(gx.shape + (3,)) + np.array([24, 24, 26]) / 255
for z, col in ((16.0, (0.25, 0.4, 0.9)), (0.5, (0.85, 0.85, 0.85))):
    s_ = b.section([0, 0, z], [0, 0, 1]); q, _ = s_.to_planar(to_2D=np.eye(4))
    par = np.zeros(len(G), bool)
    for loop in q.discrete:
        par ^= MP(loop).contains_points(G)
    par = par.reshape(gx.shape)
    img[par] = col
ax.imshow(img[:, ::-1], extent=(-80, 80, -80, 80), origin="lower")
th = np.linspace(0, 2 * np.pi, 200); ax.plot(-95.5 / 2 * np.cos(th), 95.5 / 2 * np.sin(th), color="#ffb020", lw=1.5, ls="--")
for nm, deg, r in (("jack", 329, 49), ("switch", 56, 49), ("A", 314, 41.7), ("B", 197.9, 41.7), ("C", 83.7, 41.7)):
    x, y = r * np.cos(np.radians(deg)), r * np.sin(np.radians(deg))
    ax.plot(-x, y, "o", color="#ff4040"); ax.text(-x + 2, y + 2, nm, color="#ff6060", fontsize=13)
ax.text(-M[0], M[1] - 8, "notch", color="#7fd07f", fontsize=13, ha="center")
ax.set_aspect("equal"); ax.axis("off")
ax.set_title("v12 bottom, seen from below (grey = solid at the table, blue = solid at z 16 only, dashed = disc)", color="w")
fig.savefig(f"{D}/bottom_map.png", facecolor=fig.get_facecolor(), bbox_inches="tight")
