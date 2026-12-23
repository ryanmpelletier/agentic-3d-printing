import numpy as np, trimesh
m = trimesh.load("/exports/designs/cortex_afus_6in/v004_test/cortex_afus_6in_v4_base.stl", process=False)
L = np.load("/exports/designs/cortex_afus_6in/v004_test/.labels_base_u1.npy")
n = m.face_normals; fc = m.triangles_center; A = m.area_faces
key = np.c_[np.round(n * 50), np.round((n * fc).sum(1) / 0.8)].astype(int)
u, inv = np.unique(key, axis=0, return_inverse=True); inv = inv.ravel()
for k in range(len(u)):
    s = inv == k; a = np.bincount(L[s], weights=A[s], minlength=4)
    if a[0] > 100 and (a[1] + a[2]) > 2:
        g = s & np.isin(L, [1, 2])
        p = fc[g].mean(0)
        print(k, "areas r/g/l/b", np.round(a, 1), "grey at", np.round(p, 1), "ang", round(np.degrees(np.arctan2(p[1], p[0]))), "n", np.round(n[s][0], 2), "nfaces grey", g.sum())
