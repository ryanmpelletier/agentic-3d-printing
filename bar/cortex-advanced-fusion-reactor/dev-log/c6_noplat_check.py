import numpy as np, trimesh
from matplotlib.path import Path as MP
from scipy.spatial import ConvexHull
b = trimesh.load('/exports/designs/.dev/c6c/afus_base.stl')
a = np.radians(330); Rm = np.array([[np.cos(a), -np.sin(a)], [np.sin(a), np.cos(a)]])
g = np.arange(-61.9, 62, 2.0); X, Y = np.meshgrid(g, g); tray = np.c_[X.ravel(), Y.ravel()] @ Rm.T
for z in (29, 32, 36):
    s = b.section(plane_origin=[0, 0, z], plane_normal=[0, 0, 1]); L = [l[:, :2] for l in s.discrete if len(l) > 3]
    inside = np.zeros(len(tray), bool)
    for l in L: inside ^= MP(l).contains_points(tray)            # even-odd: solid material at this z
    allp = np.vstack(L); hull = MP(allp[ConvexHull(allp).vertices])
    print(f'z {z}: tray points under solid {inside.mean():.0%}, inside model hull {hull.contains_points(tray).mean():.0%}')

first = np.full(len(tray), np.inf)
for z in np.arange(6.5, 120, 1.0):
    sec = b.section(plane_origin=[0, 0, z], plane_normal=[0, 0, 1])
    if sec is None: continue
    ins = np.zeros(len(tray), bool)
    for l in sec.discrete:
        if len(l) > 3: ins ^= MP(l[:, :2]).contains_points(tray)
    new = ins & ~np.isfinite(first); first[new] = z
h = first[np.isfinite(first)]
print("first solid over tray (with 28 platform): pct 2/10/50", np.round(np.percentile(h, [2, 10, 50]), 1), "open", (~np.isfinite(first)).mean())
hb = h[h > 25]; print("excluding bosses: min/pct5/median", np.round([hb.min(), *np.percentile(hb, [5, 50])], 1))
