import sys, numpy as np, trimesh, networkx as nx
m = trimesh.load(sys.argv[1], process=False); L = np.load(sys.argv[2]); G, RD, BK = 1, 0, 3
fc = m.triangles_center; n = m.face_normals; A = m.area_faces; adj = m.face_adjacency
# grey faces sharing an edge with a red face, where both are (nearly) parallel: grey sitting in a red wall
a, b = adj[:, 0], adj[:, 1]
par = (n[a] * n[b]).sum(1) > 0.95
hit = par & (((L[a] == G) & (L[b] == RD)) | ((L[b] == G) & (L[a] == RD)))
f = np.unique(np.where(L[a[hit]] == G, a[hit], b[hit]))
f = f[(fc[f, 2] > float(sys.argv[3])) & (np.abs(n[f, 2]) < 0.5)]
print("grey faces parallel-adjacent to red:", len(f))
g = nx.Graph(); s = np.zeros(len(L), bool); s[f] = True; g.add_nodes_from(f); g.add_edges_from(adj[s[a] & s[b]])
for c in sorted(nx.connected_components(g), key=lambda c: -A[list(c)].sum())[:25]:
    c = np.fromiter(c, int); p = (fc[c] * A[c, None]).sum(0) / A[c].sum()
    print("area", round(A[c].sum(), 2), "faces", len(c), "at", np.round(p, 1), "ang", round(np.degrees(np.arctan2(p[1], p[0]))), "n", np.round(n[c].mean(0), 2))
