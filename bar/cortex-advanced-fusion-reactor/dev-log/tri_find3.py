import sys, numpy as np, trimesh, networkx as nx
m = trimesh.load(sys.argv[1], process=False); L = np.load(sys.argv[2]); G, RD, BK = 1, 0, 3
fc = m.triangles_center; n = m.face_normals; A = m.area_faces; adj = m.face_adjacency
nr = np.zeros(len(L), int); nk = np.zeros(len(L), int)
for a, b in ((0, 1), (1, 0)):
    np.add.at(nr, adj[:, a], L[adj[:, b]] == RD); np.add.at(nk, adj[:, a], L[adj[:, b]] == BK)
zlo = float(sys.argv[3])
grey = (L == G) & (fc[:, 2] > zlo)
g = nx.Graph(); f = np.flatnonzero(grey); g.add_nodes_from(f); s = np.zeros(len(L), bool); s[f] = True
g.add_edges_from(adj[s[adj[:, 0]] & s[adj[:, 1]]])
out = []
for c in nx.connected_components(g):
    c = np.fromiter(c, int)
    if A[c].sum() > 200 * float(sys.argv[4]): continue
    if nr[c].sum() > 0 and nk[c].sum() > 0:
        p = (fc[c] * A[c, None]).sum(0) / A[c].sum(); out.append((A[c].sum(), len(c), p, n[c].mean(0)))
for a, k, p, nn in sorted(out, key=lambda x: -x[0])[:20]:
    print("area", round(a, 2), "faces", k, "at", np.round(p, 1), "ang", round(np.degrees(np.arctan2(p[1], p[0]))), "n", np.round(nn, 2))
