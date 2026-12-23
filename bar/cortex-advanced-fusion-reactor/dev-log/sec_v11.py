import sys; sys.path.insert(0, "/app")
import trimesh, numpy as np, matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
from matplotlib.path import Path
b = trimesh.load("/exports/designs/cortex_afus/v010/cortex_afus_v10_base.stl")
print("bounds", b.bounds)
zs = [1, 4, 8, 12, 16, 20, 26, 34]
fig, axs = plt.subplots(2, 4, figsize=(20, 10))
gx, gy = np.meshgrid(np.linspace(-75, 75, 301), np.linspace(-75, 75, 301))
P = np.c_[gx.ravel(), gy.ravel()]
for ax, z in zip(axs.ravel(), zs):
    s = b.section(plane_origin=[0, 0, z], plane_normal=[0, 0, 1])
    inside = np.zeros(len(P), int)
    if s is not None:
        for e in s.discrete:
            inside += Path(e[:, :2]).contains_points(P)
    ax.imshow((inside % 2).reshape(gx.shape), origin="lower", extent=[-75, 75, -75, 75], cmap="Greys", vmax=1.5)
    t = np.linspace(0, 2 * np.pi, 100); ax.plot(47.75 * np.cos(t), 47.75 * np.sin(t), "r--", lw=.8)
    ax.set_title(f"z={z}"); ax.grid(alpha=.3)
fig.savefig("/exports/designs/.dev/afus_ports/sections_v10.png", dpi=70, bbox_inches="tight")
