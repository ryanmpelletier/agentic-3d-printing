import numpy as np, trimesh, manifold3d as mf, matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
from matplotlib.path import Path as MP
b = trimesh.load('/exports/designs/.dev/c6c/afus_base.stl')
M = mf.Manifold(mf.Mesh(vert_properties=np.asarray(b.vertices, np.float32), tri_verts=np.asarray(b.faces, np.uint32)))
a = np.radians(330); Rm = np.array([[np.cos(a), -np.sin(a)], [np.sin(a), np.cos(a)]])
g = np.arange(-61, 61.1, 1.0); X, Y = np.meshgrid(g, g); tray = np.c_[X.ravel(), Y.ravel()] @ Rm.T
first = np.full(len(tray), np.nan)
for z in np.arange(6.25, 140, 0.5):
    ins = np.zeros(len(tray), bool)
    for p in M.slice(z).to_polygons():
        if len(p) > 2: ins ^= MP(np.asarray(p)).contains_points(tray)
    new = ins & np.isnan(first); first[new] = z
H = np.nan_to_num(first - 28, nan=150).reshape(X.shape)
plt.figure(figsize=(7, 6)); im = plt.pcolormesh(X, Y, H, vmin=0, vmax=80, cmap='viridis'); plt.colorbar(im, label='mm above table if the 28 mm platform is removed')
plt.contour(X, Y, H, [37], colors='r'); plt.gca().set_aspect('equal'); plt.title('ceiling over the tray, no platform (red = 37 needed)')
plt.savefig('/exports/designs/cortex_afus_6in/v002_test/c6_noplat_headroom.png', dpi=90)
h = H.ravel(); print('tray area < 37:', round((h < 37).mean() * 100, 1), '%  < 30:', round((h < 30).mean() * 100, 1), '%  median', np.median(h))
# where is it low (excluding bosses ~ r<6 of boss centres)?
