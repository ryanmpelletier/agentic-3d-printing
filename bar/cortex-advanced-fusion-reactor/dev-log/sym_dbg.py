import numpy as np, trimesh, networkx as nx
from scipy.spatial import cKDTree
d = np.load("/exports/designs/.dev/c6v5_prerim.npz"); new = trimesh.Trimesh(d["V"], d["F"], process=False); labs = d["labs"]
fc = new.triangles_center; n = new.face_normals; A = new.area_faces; t = cKDTree(fc)
diff = np.zeros(len(fc), bool); cnt = np.zeros(len(fc), int)
for deg in (120, 240):
    Rm = trimesh.transformations.rotation_matrix(np.radians(deg), [0, 0, 1])[:3, :3]
    dd, j = t.query(fc @ Rm.T); ok = (dd < 0.6) & ((n @ Rm.T * n[j]).sum(1) > 0.95)
    cnt += (ok & (labs[j] != labs)); diff |= ok
odd = (cnt == 2) & (fc[:, 2] > 30)   # differs from both rotated copies
print("odd faces", odd.sum())
adj = new.face_adjacency; e = adj[odd[adj[:, 0]] & odd[adj[:, 1]]]
g = nx.Graph(); g.add_nodes_from(np.flatnonzero(odd)); g.add_edges_from(e)
cs = sorted(nx.connected_components(g), key=lambda c: -A[list(c)].sum())
for c in cs[:15]:
    c = np.fromiter(c, int); p = (fc[c] * A[c, None]).sum(0) / A[c].sum()
    print("area", round(A[c].sum(), 1), "faces", len(c), "at", np.round(p, 1), "ang", round(np.degrees(np.arctan2(p[1], p[0]))), "labels", np.bincount(labs[c], minlength=4), "n", np.round(n[c].mean(0), 2))
