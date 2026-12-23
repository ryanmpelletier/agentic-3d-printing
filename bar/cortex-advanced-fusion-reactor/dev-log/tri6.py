import numpy as np, trimesh
d = np.load("/exports/designs/.dev/c6v5_prerim.npz"); m = trimesh.Trimesh(d["V"], d["F"], process=False); L = d["labs"]  # internal: 0 blk 1 gun 2 sil 3 red
fc = m.triangles_center; n = m.face_normals; A = m.area_faces; K = 78.2 / 40.1
for deg in (0, 120, 240):
    Rm = trimesh.transformations.rotation_matrix(np.radians(deg), [0, 0, 1])[:3, :3]
    for sx in (-1, 1):
        p = Rm @ np.r_[sx * 11.11 * K, 36.5 * K, (47.2 - 14) * K]; nn = Rm @ np.r_[sx, 0, 0]
        s = (n @ nn > 0.99) & (np.abs((fc - p) @ nn) < 0.3) & (np.linalg.norm(fc - p, axis=1) < 15 * K)
        print(deg, sx, "plane faces", s.sum(), "area by label b/g/s/r", np.round(np.bincount(L[s], weights=A[s], minlength=4), 1))
s = (n[:, 0] < -0.99) & (fc[:, 1] > 40) & (fc[:, 2] > 40) & (fc[:, 2] < 100) & (fc[:, 0] > -40) & (fc[:, 0] < 0)
xs = np.round(fc[s, 0], 1); u, c = np.unique(xs, return_counts=True)
for x in u[np.argsort(-np.bincount(np.searchsorted(u, xs), weights=A[s]))[:8]]:
    t = s & (np.abs(fc[:, 0] - x) < 0.06); print("x", x, "faces", t.sum(), "y", fc[t, 1].min().round(1), fc[t, 1].max().round(1), "z", fc[t, 2].min().round(1), fc[t, 2].max().round(1), "areas", np.round(np.bincount(L[t], weights=A[t], minlength=4), 1))
