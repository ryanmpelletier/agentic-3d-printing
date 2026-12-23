import sys, numpy as np, trimesh
from matplotlib.path import Path as MP
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
tag = sys.argv[1]; D = f"/exports/designs/.dev/{tag}"
b = trimesh.load(f"{D}/afus_base.stl"); a = trimesh.load(f"{D}/afus_arch.stl")
print("base", np.round(b.extents, 1), b.is_watertight, "vol cm3", round(b.volume / 1000), "| arch", np.round(a.extents, 1), a.is_watertight, round(a.volume / 1000))
# headroom over the tray: first solid above z=6 in a grid over the plate (rotated 330)
pa = np.radians(330); h = 62.1
u = np.arange(-h + 1, h, 2.0); G = np.array([(x, y) for y in u for x in u])
R = np.array([[np.cos(pa), -np.sin(pa)], [np.sin(pa), np.cos(pa)]]); W = G @ R.T
first = np.full(len(W), np.nan)
for z in np.arange(6.5, 90, 0.5):
    sec = b.section(plane_origin=[0, 0, z], plane_normal=[0, 0, 1]); par = np.zeros(len(W), bool)
    if sec is not None:
        for L in sec.discrete: par ^= MP(L[:, :2]).contains_points(W)
    new = par & np.isnan(first); first[new] = z
H = first.reshape(len(u), len(u))
# exclude bosses and jack bay
sc = [(63.5, 17.0), (-17.0, 63.5), (-63.5, -17.0), (17.0, -63.5)]
mask = np.ones(len(W), bool)
for x, y in sc: mask &= np.hypot(W[:, 0] - x, W[:, 1] - y) > 7
jd = np.array([np.cos(pa), np.sin(pa)]); mask &= ~((W @ jd > h - 20) & (np.abs(W @ np.array([-jd[1], jd[0]])) < 15))
v = first[mask]
print("headroom above table over the tray (excl. bosses/jack): min", np.nanmin(v), "p5", np.nanpercentile(v, 5), "median", np.nanmedian(v), "frac<37", np.mean(v < 37).round(3))
fig, ax = plt.subplots(figsize=(6, 5)); im = ax.imshow(H, origin="lower", extent=(u[0], u[-1], u[0], u[-1]), vmin=0, vmax=90); plt.colorbar(im)
ax.contour(u, u, H, levels=[37], colors="r"); ax.set_title(f"{tag}: first solid above table over the tray (plate frame), red=37"); fig.savefig(f"{D}/headroom.png")
