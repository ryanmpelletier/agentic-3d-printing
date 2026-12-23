import trimesh, numpy as np
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection
R = trimesh.transformations.rotation_matrix
E = "/exports/designs"
cb = trimesh.load(f"{E}/cortex_afus/v013_test/cortex_afus_v13_base.stl")
ca = trimesh.load(f"{E}/cortex_afus/v013_test/cortex_afus_v13_arch.stl")
ca.apply_transform(R(np.pi, [1, 0, 0])); ca.apply_translation([0, 0, 73.24 - ca.bounds[0][2]])
am = trimesh.load(f"{E}/armada_afus/v001_test/armada_afus_v1.stl")
fig, axs = plt.subplots(1, 2, figsize=(14, 6.4), dpi=110, gridspec_kw={"width_ratios": [1.15, 1]})
def proj(ax, m, i, j, off, col):
    v = m.vertices[m.faces][:, :, [i, j]].copy(); v[:, :, 0] += off
    ax.add_collection(PolyCollection(v, facecolors=col, edgecolors="none"))
def dim(ax, x0, x1, y, txt, vert=False):
    if vert:
        ax.annotate("", (y, x0), (y, x1), arrowprops=dict(arrowstyle="<->", color="k", lw=1)); ax.text(y + 3, (x0 + x1) / 2, txt, va="center", fontsize=10)
    else:
        ax.annotate("", (x0, y), (x1, y), arrowprops=dict(arrowstyle="<->", color="k", lw=1)); ax.text((x0 + x1) / 2, y - 9, txt, ha="center", fontsize=10)
for k, (i, j, title) in enumerate([(0, 2, "front view (true scale)"), (0, 1, "top view / footprint (true scale)")]):
    ax = axs[k]; ox = []
    x = 0
    for parts, name in [([(cb, "#9a9a9a"), (ca, "#5fae63")], "Cortex"), ([(am, "#9a9a9a")], "Armada")]:
        lo = min(p.bounds[0][i] for p, _ in parts); hi = max(p.bounds[1][i] for p, _ in parts)
        off = x - lo
        for p, c in parts: proj(ax, p, i, j, off, c)
        jlo = min(p.bounds[0][j] for p, _ in parts); jhi = max(p.bounds[1][j] for p, _ in parts)
        dim(ax, x, x + hi - lo, jlo - 8, f"{hi-lo:.0f} mm")
        if j == 2: dim(ax, jlo, jhi, x + hi - lo + 2, f"{jhi-jlo:.0f} mm", vert=True)
        else: dim(ax, jlo, jhi, x + hi - lo + 2, f"{jhi-jlo:.0f} mm", vert=True)
        ax.text(x + (hi - lo) / 2, jhi + 6, name, ha="center", fontsize=13, weight="bold")
        x += hi - lo + 45
    # P1S plate outline on top view
    if j == 1:
        pass
    ax.set_aspect("equal"); ax.autoscale_view(); ax.margins(0.06); ax.axis("off"); ax.set_title(title)
fig.suptitle("Cortex (base + arch, assembled) vs Armada v1 — same scale", fontsize=14)
fig.savefig(f"{E}/.dev/size_cmp/flat.png", bbox_inches="tight")
