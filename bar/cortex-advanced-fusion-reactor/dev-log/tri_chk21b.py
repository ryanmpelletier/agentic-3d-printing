import numpy as np, trimesh
m = trimesh.load("/exports/designs/cortex_afus/v021_test/cortex_afus_v21_base.stl", process=False); L = np.load("/exports/designs/cortex_afus/v021_test/.labels_base_u1.npy")
c = m.triangles_center; n = m.face_normals; A = m.area_faces
P = np.array([-11.11, 35.6, 47.2]); N = np.array([-1., 0, 0])
for k in range(3):
    th = np.radians(120 * k); Rz = np.array([[np.cos(th), -np.sin(th), 0], [np.sin(th), np.cos(th), 0], [0, 0, 1]])
    for mir in (1, -1):
        p = P.copy(); nn = N.copy()
        p[0] *= mir; nn[0] *= mir   # mirror across x=0 (the other side of the same buttress)
        p = Rz @ p; nn = Rz @ nn
        on = (np.abs((c - p) @ nn) < 0.1) & (n @ nn > 0.98) & (np.linalg.norm(c - p, axis=1) < 12)
        print(k, mir, "plane faces", on.sum(), {nm: round(float(A[on & (L == v)].sum()), 1) for v, nm in enumerate(["red","gun","lgrey","black"])}, "z", np.round(np.percentile(c[on, 2], [0, 100]), 1) if on.any() else "-")
