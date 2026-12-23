import numpy as np, trimesh, collections
for dg in (4, 3, 2):
    m = trimesh.load("/exports/designs/cortex_afus/v020_test/cortex_afus_v20_arch.stl", process=False)
    m.merge_vertices(digits_vertex=dg); m.update_faces(m.nondegenerate_faces()); m.update_faces(m.unique_faces()); m.remove_unreferenced_vertices()
    e = m.edges_sorted; u, cnt = np.unique(e, axis=0, return_counts=True)
    print(dg, collections.Counter(cnt), m.is_watertight, m.is_winding_consistent, round(m.volume, 1))
    if dg == 3:
        for b in u[cnt != 2]: print(m.vertices[b].round(3).tolist())
