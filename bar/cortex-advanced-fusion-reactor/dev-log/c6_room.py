import numpy as np, trimesh, matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
from matplotlib.path import Path as MP
from scipy.spatial import ConvexHull
b = trimesh.load('/exports/designs/.dev/c6c/afus_base.stl')
V = b.vertices
for nm, sel in (("with platform", V[:, 2] > -1), ("no platform", V[:, 2] > 28.2)):
    P = V[sel][:, :2]; P = P[ConvexHull(P).vertices]
    for W in (20, 30):
        ok = []
        for sx in (-1, 1):
            for sy in (-1, 1):   # bed 270 centred on the part's centre; tower square in each corner, 3 mm gap to the part
                c = np.array([sx * (135 - W / 2), sy * (135 - W / 2)])
                sq = c + np.array([[x, y] for x in np.linspace(-W/2 - 3, W/2 + 3, 15) for y in np.linspace(-W/2 - 3, W/2 + 3, 15)])
                ok.append(not MP(P).contains_points(sq).any())
        print(nm, f"size {np.ptp(P, 0).round(1)}", f"tower {W}mm fits in corners:", ok)
# ceiling over the tray w/o platform
a = np.radians(330); Rm = np.array([[np.cos(a), -np.sin(a)], [np.sin(a), np.cos(a)]])
g = np.arange(-61, 61.1, 1.0); X, Y = np.meshgrid(g, g); loc = np.c_[X.ravel(), Y.ravel()]; tray = loc @ Rm.T
first = np.full(len(tray), np.nan)
for z in np.arange(6.5, 130, 0.5):
    sec = b.section(plane_origin=[0, 0, z], plane_normal=[0, 0, 1]); ins = np.zeros(len(tray), bool)
    for l in sec.discrete:
        if len(l) > 3: ins ^= MP(l[:, :2]).contains_points(tray)
    new = ins & np.isnan(first); first[new] = z
H = (first - 28).reshape(X.shape)
plt.figure(figsize=(7, 6)); im = plt.pcolormesh(X, Y, np.nan_to_num(H, nan=120), vmin=0, vmax=60, cmap='viridis'); plt.colorbar(im, label='mm above table, no platform')
plt.contour(X, Y, np.nan_to_num(H, nan=120), [37], colors='r'); plt.gca().set_aspect('equal'); plt.title('ceiling over the tray without the 28 mm platform (red = 37)')
plt.savefig('/exports/designs/cortex_afus_6in/v002_test/c6_noplat_headroom.png', dpi=90)
h = np.nan_to_num(H, nan=120).ravel(); print('tray area with < 37 mm (no platform):', round((h < 37).mean() * 100), '%; < 30:', round((h < 30).mean() * 100), '%')
