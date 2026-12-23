import sys, json, urllib.request, numpy as np, trimesh; sys.path.insert(0, "/app"); import bar
d = np.load("/exports/designs/.dev/c6v5_prerim.npz"); new = trimesh.Trimesh(d["V"], d["F"], process=False); labs = d["labs"]
perm = np.array([3, 1, 2, 0]); PAL = ["#E72F1D", "#50545b", "#9a9ea6", "#0b0c0f"]
fc = new.triangles_center
for nm, box, deg, mark in (("tri_a", ([-60, -125, 70], [5, -50, 135]), -90, False), ("tri_b", ([-60, -125, 70], [5, -50, 135]), -90, True)):
    s = np.all((fc > box[0]) & (fc < box[1]), axis=1); sub = new.submesh([np.flatnonzero(s)], append=True); L = perm[labs[s]].copy()
    if mark:
        f2 = sub.triangles_center; n2 = sub.face_normals
        L[(np.abs(n2[:, 0] + 1) < 0.03) & (np.abs(f2[:, 0] + 21.6) < 0.4)] = 4
    sub.apply_translation(-sub.bounds.mean(0)); sub.apply_transform(trimesh.transformations.rotation_matrix(np.radians(deg), [0, 0, 1]))
    bar.write_color_glb(sub, L, PAL + ["#00ff00"], f"/exports/designs/.dev/{nm}.glb")
    job = {"src": f"designs/.dev/{nm}.glb", "out": f"designs/.dev/{nm}.png", "view_from": "+y", "samples": 32}
    print(nm, json.load(urllib.request.urlopen(urllib.request.Request("http://render:8000/render", json.dumps(job).encode(), {"Content-Type": "application/json"}), timeout=600))["ok"])
