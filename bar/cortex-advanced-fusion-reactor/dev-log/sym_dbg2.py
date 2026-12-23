import sys, numpy as np, trimesh, networkx as nx
from scipy.spatial import cKDTree
src = sys.argv[1]
if src.endswith(".npz"):
    d = np.load(src); m = trimesh.Trimesh(d["V"], d["F"], process=False); labs = d["labs"]; G, Rd = 1, 3
else:
    m = trimesh.load(src, process=False); labs = np.load(sys.argv[2]); G, Rd = 1, 0
pts, fi = trimesh.sample.sample_surface_even(m, 3000000) if False else trimesh.sample.sample_surface(m, 4000000)
pl = labs[fi]; t = cKDTree(pts); n = m.face_normals
sel = (pl == G) & (pts[:, 2] > float(sys.argv[3]))
q = pts[sel]; qf = fi[sel]; red_both = np.ones(len(q), bool)
for deg in (120, 240):
    Rm = trimesh.transformations.rotation_matrix(np.radians(deg), [0, 0, 1])[:3, :3]
    dd, j = t.query(q @ Rm.T, k=5)
    lab = pl[j]; red_both &= (dd[:, 0] < float(sys.argv[4])) & ((lab == Rd).sum(1) >= 4)
f = np.unique(qf[red_both]); A = m.area_faces; fc = m.triangles_center
print("grey faces whose rotated copies are red:", len(f), "area", round(A[f].sum(), 1))
adj = m.face_adjacency; s = np.zeros(len(A), bool); s[f] = True
g = nx.Graph(); g.add_nodes_from(f); g.add_edges_from(adj[s[adj[:, 0]] & s[adj[:, 1]]])
for c in sorted(nx.connected_components(g), key=lambda c: -A[list(c)].sum())[:10]:
    c = np.fromiter(c, int); p = (fc[c] * A[c, None]).sum(0) / A[c].sum(); V = m.vertices[m.faces[c]].reshape(-1, 3)
    print("area", round(A[c].sum(), 2), "faces", len(c), "at", np.round(p, 1), "ang", round(np.degrees(np.arctan2(p[1], p[0]))), "n", np.round(n[c].mean(0), 2), "bbox", np.round(V.min(0), 1), np.round(V.max(0), 1))
