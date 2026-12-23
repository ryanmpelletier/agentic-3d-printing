import numpy as np, trimesh, sys
for tag, stl, lab in (("v19", "cortex_afus/v019_test/cortex_afus_v19_base.stl", "cortex_afus/v019_test/.labels_base_u1.npy"),
                      ("v21", "cortex_afus/v021_test/cortex_afus_v21_base.stl", "cortex_afus/v021_test/.labels_base_u1.npy")):
    m = trimesh.load("/exports/designs/" + stl, process=False); L = np.load("/exports/designs/" + lab)
    c = m.triangles_center; n = m.face_normals; A = m.area_faces
    P = np.array([-11.11, 35.6, 47.2])
    near = (np.linalg.norm(c - P, axis=1) < 4)
    for v in range(4):
        s = near & (L == v); print(tag, ["red","gun","lgrey","black"][v], s.sum(), round(float(A[s].sum()), 2))
    s = near & (L == 1)
    if s.any(): print("  gun faces normals", np.round(n[s][:5], 2), np.round(c[s][:5], 2))
