import numpy as np, trimesh
d = np.load("/exports/designs/.dev/c6v5_prerim.npz"); new = trimesh.Trimesh(d["V"], d["F"], process=False); labs = d["labs"]
fc = new.triangles_center; n = new.face_normals; A = new.area_faces
for sx in (-1, 1):
    pl = (np.abs(n[:, 0] - sx) < 0.03) & (np.abs(fc[:, 0] - sx * 21.6) < 0.4) & (fc[:, 1] < -60) & (fc[:, 2] > 60)
    print("side x", sx * 21.6, "areas by label b/g/s/r", np.round(np.bincount(labs[pl], weights=A[pl], minlength=4), 1))
    g = pl & (labs == 1); V = new.vertices[new.faces[g]].reshape(-1, 3)
    if g.any(): print("  grey y", V[:, 1].min().round(1), V[:, 1].max().round(1), "z", V[:, 2].min().round(1), V[:, 2].max().round(1))
    r = pl & (labs == 3); V = new.vertices[new.faces[r]].reshape(-1, 3); print("  red y", V[:, 1].min().round(1), V[:, 1].max().round(1), "z", V[:, 2].min().round(1), V[:, 2].max().round(1))
    for k in np.flatnonzero(g): print("   ", np.round(new.vertices[new.faces[k]][:, 1:], 1).tolist(), round(A[k], 1))
