import numpy as np, trimesh
m = trimesh.load("/exports/designs/cortex_afus_6in/v005_test/cortex_afus_6in_v5_base.stl", process=False)
L = np.load("/exports/designs/cortex_afus_6in/v005_test/.labels_base_u1.npy")
fc = m.triangles_center; n = m.face_normals; r = np.linalg.norm(fc[:, :2], axis=1)
s = (L == 0) & (fc[:, 2] > 118) & (np.abs(n[:, 2]) < 0.9) & (r > 80)
z = m.vertices[m.faces[s]][:, :, 2]
print("red rim wall faces", s.sum(), "vertex z min/max", z.min().round(2), z.max().round(2), "face height p50/p99/max", np.percentile(np.ptp(z, 1), [50, 99, 100]).round(2))
t = (fc[:, 2] > 110) & (r > 80) & (r < 105) & (np.abs(n[:, 2]) < 0.9)
zz = m.vertices[m.faces[t]][:, :, 2]; print("all rim-area wall faces", t.sum(), "height p50/p99/max", np.percentile(np.ptp(zz, 1), [50, 99, 100]).round(2), "labels", np.bincount(L[t], minlength=4))
