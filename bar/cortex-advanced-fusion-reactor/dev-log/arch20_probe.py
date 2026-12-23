import numpy as np, trimesh
a = trimesh.load("/exports/designs/.dev/arch_slots_assembled.stl")
L = np.load("/exports/designs/cortex_afus/v019_test/.labels_arch_u1.npy")
print(len(a.faces), a.is_watertight, a.bounds.round(2))
red = L == 0; c = a.triangles_center
print("red faces", red.sum(), "bbox", c[red].min(0).round(2), c[red].max(0).round(2))
up = red & (a.face_normals[:, 2] > 0.9)
print("red up faces", up.sum(), "z", np.unique(c[up, 2].round(2)))
r = np.linalg.norm(c[red, :2], axis=1); print("red r", r.min().round(2), r.max().round(2))
ang = np.degrees(np.arctan2(a.face_normals[red, 1], a.face_normals[red, 0])).round(0); nz = a.face_normals[red, 2].round(2)
import collections; print(collections.Counter(zip(ang[nz < 0.9], nz[nz < 0.9])).most_common(12))
print("red tri area max", a.area_faces[red].max().round(2), "edges", a.edges_unique_length.max().round(1))
# hex outer & arm directions: where are the arch legs (low z)?
low = c[:, 2] < a.bounds[0][2] + 5; print("leg centers", c[low, :2].mean(0).round(1), np.unique(np.sign(c[low, 0])))
