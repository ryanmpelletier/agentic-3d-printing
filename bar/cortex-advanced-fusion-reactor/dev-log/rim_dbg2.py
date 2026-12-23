import numpy as np, trimesh
d = np.load("/exports/designs/.dev/c6v5_prerim.npz"); new = trimesh.Trimesh(d["V"], d["F"], process=False)
z0 = 121.351
e = new.edges_sorted; u, cnt = np.unique(e, axis=0, return_counts=True); print("pre bad edges", (cnt != 2).sum(), "degenerate faces", (~new.nondegenerate_faces()).sum())
v1, f1 = trimesh.intersections.slice_faces_plane(new.vertices, new.faces, [0, 0, 1], [0, 0, z0])[:2]
v2, f2 = trimesh.intersections.slice_faces_plane(new.vertices, new.faces, [0, 0, -1], [0, 0, z0])[:2]
for mode in ("merge_only", "merge_nodegen"):
    c = trimesh.Trimesh(np.r_[v1, v2], np.r_[f1, f2 + len(v1)], process=False); c.merge_vertices(digits_vertex=6)
    if mode == "merge_nodegen": c.update_faces(c.nondegenerate_faces())
    c.remove_unreferenced_vertices()
    e = c.edges_sorted; u, cnt = np.unique(e, axis=0, return_counts=True); print(mode, "faces", len(c.faces), "watertight", c.is_watertight, "bad edges", (cnt != 2).sum())
