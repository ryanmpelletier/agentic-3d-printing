import numpy as np, trimesh
d = np.load("/exports/designs/.dev/c6v5_prerim.npz"); new = trimesh.Trimesh(d["V"], d["F"], process=False); labs = d["labs"]
print("pre watertight", new.is_watertight)
z0 = 121.351
for dig in (5, 4, 3):
    v1, f1 = trimesh.intersections.slice_faces_plane(new.vertices, new.faces, [0, 0, 1], [0, 0, z0])[:2]
    v2, f2 = trimesh.intersections.slice_faces_plane(new.vertices, new.faces, [0, 0, -1], [0, 0, z0])[:2]
    c = trimesh.Trimesh(np.r_[v1, v2], np.r_[f1, f2 + len(v1)], process=False); c.merge_vertices(digits_vertex=dig)
    c.update_faces(c.nondegenerate_faces()); c.remove_unreferenced_vertices()
    e = c.edges_sorted; u, cnt = np.unique(e, axis=0, return_counts=True)
    bad = u[cnt != 2]; print("digits", dig, "watertight", c.is_watertight, "bad edges", len(bad), "z of bad", np.unique(c.vertices[bad.ravel(), 2].round(3))[:10])
# grey triangle candidates near the rim on buttress sides
fc = new.triangles_center; n = new.face_normals; r = np.linalg.norm(fc[:, :2], axis=1)
g = (labs == 1) & (fc[:, 2] > 100) & (np.abs(n[:, 2]) < 0.3)
adj = new.face_adjacency; nbr_red = np.zeros(len(labs), int)
for a_, b_ in ((0, 1), (1, 0)):
    np.add.at(nbr_red, adj[:, a_], labs[adj[:, b_]] == 3)
cand = g & (nbr_red > 0)
print("grey faces touching red, z>100, steep:", cand.sum())
ang = np.degrees(np.arctan2(fc[cand, 1], fc[cand, 0])).round(); 
for k in np.flatnonzero(cand)[:40]:
    print(np.round(fc[k], 1), "n", np.round(n[k], 2), "area", round(new.area_faces[k], 2))
