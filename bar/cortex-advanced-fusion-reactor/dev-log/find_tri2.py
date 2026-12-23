import numpy as np, trimesh
m = trimesh.load("/exports/designs/cortex_afus/v019_test/cortex_afus_v19_base.stl", process=False)
L = np.load("/exports/designs/cortex_afus/v019_test/.labels_base_u1.npy")
n = m.face_normals; fc = m.triangles_center; A = m.area_faces
key = np.c_[np.round(n * 50), np.round((n * fc).sum(1) / 0.3)].astype(int)
u, inv = np.unique(key, axis=0, return_inverse=True); inv = inv.ravel()
for k in range(len(u)):
    s = inv == k; a = np.bincount(L[s], weights=A[s], minlength=4)
    if a[0] > 20 and (a[1] + a[2]) > 0.3:
        g = s & np.isin(L, [1, 2])
        p = fc[g].mean(0)
        print(k, "areas r/g/l/b", np.round(a, 1), "grey at", np.round(p, 1), "ang", round(np.degrees(np.arctan2(p[1], p[0]))), "n", np.round(n[s][0], 2), "nfaces grey", g.sum())
for k in (1380, 245177, 1329):
    s = (inv == k) & np.isin(L, [1, 2]); f = np.flatnonzero(s)
    print(k, "grey faces", f.size, "yz bounds", np.round(m.vertices[m.faces[f]].reshape(-1,3).min(0),2), np.round(m.vertices[m.faces[f]].reshape(-1,3).max(0),2))
    s2 = (inv == k); print("   plane yz bounds", np.round(fc[s2].min(0),1), np.round(fc[s2].max(0),1))
