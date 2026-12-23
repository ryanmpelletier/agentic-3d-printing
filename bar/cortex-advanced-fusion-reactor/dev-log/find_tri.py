import numpy as np, trimesh, networkx as nx
m = trimesh.load("/exports/designs/cortex_afus/v019_test/cortex_afus_v19_base.stl", process=False)
L = np.load("/exports/designs/cortex_afus/v019_test/.labels_base_u1.npy")
print(len(m.faces), len(L), np.bincount(L))
adj = m.face_adjacency
same = L[adj[:,0]] == L[adj[:,1]]
g = nx.Graph(); g.add_nodes_from(range(len(L))); g.add_edges_from(adj[same])
fc = m.triangles_center; A = m.area_faces
for comp in nx.connected_components(g):
    c = np.fromiter(comp, int); lab = L[c[0]]
    a = A[c].sum()
    if a > 60: continue
    # neighbours
    nb = np.r_[adj[np.isin(adj[:,0], c), 1], adj[np.isin(adj[:,1], c), 0]]
    nb = nb[~np.isin(nb, c)]
    nl = np.bincount(L[nb], minlength=4)
    if lab in (1,2) and nl[0] > 0:
        p = fc[c].mean(0); print("island", lab, len(c), "area", round(a,2), "at", np.round(p,1), "ang", round(np.degrees(np.arctan2(p[1],p[0]))), "nbr", nl, "n", np.round(m.face_normals[c].mean(0),2))
