import sys, json, urllib.request, numpy as np, trimesh; sys.path.insert(0, "/app"); import bar
m = trimesh.load("/exports/designs/cortex_afus/v019_test/cortex_afus_v19_base.stl", process=False); L0 = np.load("/exports/designs/cortex_afus/v019_test/.labels_base_u1.npy")
PAL = ["#E72F1D", "#50545b", "#9a9ea6", "#0b0c0f", "#00ff00"]
fc = m.triangles_center; n = m.face_normals
k = np.flatnonzero((np.abs(fc[:, 0] + 11.1) < 0.05) & (np.abs(fc[:, 1] - 35.6) < 0.1) & (np.abs(fc[:, 2] - 47.2) < 0.1) & (L0 == 1))
print("face", k, m.vertices[m.faces[k]].round(2).tolist())
red = (L0 == 0) & (n[:, 0] < -0.99) & (np.abs(fc[:, 1] - 36) < 12) & (np.abs(fc[:, 2] - 47) < 10); print("red side x", np.unique(fc[red, 0].round(2)))
box = ([-25, 20, 35], [0, 55, 62]); s = np.all((fc > box[0]) & (fc < box[1]), axis=1)
for nm, mk in (("t4_a", False), ("t4_b", True)):
    sub = m.submesh([np.flatnonzero(s)], append=True); L = L0[s].copy()
    if mk: L[np.isin(np.flatnonzero(s), k)] = 4
    sub.apply_translation(-sub.bounds.mean(0)); sub.apply_transform(trimesh.transformations.rotation_matrix(np.radians(-90), [0, 0, 1]))
    sub.apply_transform(trimesh.transformations.rotation_matrix(np.radians(-15), [1, 0, 0]))
    bar.write_color_glb(sub, L, PAL, f"/exports/designs/.dev/{nm}.glb")
    job = {"src": f"designs/.dev/{nm}.glb", "out": f"designs/.dev/{nm}.png", "view_from": "+y", "samples": 32}
    print(nm, json.load(urllib.request.urlopen(urllib.request.Request("http://render:8000/render", json.dumps(job).encode(), {"Content-Type": "application/json"}), timeout=600))["ok"])
