import sys, numpy as np, trimesh, networkx as nx
from scipy.spatial import cKDTree
m = trimesh.load(sys.argv[1], process=False); L = np.load(sys.argv[2]); G, RD, BK = 1, 0, 3
fc = m.triangles_center; n = m.face_normals; A = m.area_faces; adj = m.face_adjacency
R = np.flatnonzero(L == RD); t = cKDTree(fc[R]); sc = float(sys.argv[4])
g_ = np.flatnonzero((L == G) & (fc[:, 2] > float(sys.argv[3])) & (np.abs(n[:, 2]) < 0.6))
dd, j = t.query(fc[g_], k=8, distance_upper_bound=4 * sc)
keep = []
for i, (ds, js) in enumerate(zip(dd, j)):
    for d_, jj in zip(ds, js):
        if not np.isfinite(d_): break
        r = R[jj]
        if n[r] @ n[g_[i]] > 0.97:
            off = (fc[r] - fc[g_[i]]) @ n[r]
            if 0.2 * sc < off < 2.0 * sc: keep.append(g_[i]); break
f = np.array(sorted(set(keep)), int); print("recessed grey faces next to red:", len(f))
s = np.zeros(len(L), bool); s[f] = True; g = nx.Graph(); g.add_nodes_from(f); g.add_edges_from(adj[s[adj[:, 0]] & s[adj[:, 1]]])
for c in sorted(nx.connected_components(g), key=lambda c: -A[list(c)].sum())[:20]:
    c = np.fromiter(c, int); p = (fc[c] * A[c, None]).sum(0) / A[c].sum()
    print("area", round(A[c].sum(), 2), "faces", len(c), "at", np.round(p, 1), "ang", round(np.degrees(np.arctan2(p[1], p[0]))), "n", np.round(n[c].mean(0), 2))
