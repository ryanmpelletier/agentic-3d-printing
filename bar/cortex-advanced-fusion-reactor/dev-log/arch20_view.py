import sys, json, urllib.request, numpy as np, trimesh
sys.path.insert(0, "/app"); import bar
O = "/exports/designs/cortex_afus/v020_test"; PAL = ["#E72F1D", "#50545b", "#9a9ea6", "#0b0c0f"]
m = trimesh.load(f"{O}/cortex_afus_v20_arch.stl", process=False); lab = np.load(f"{O}/.labels_arch_u1.npy")
keep = np.linalg.norm(m.triangles_center[:, :2], axis=1) < 24
sub = m.submesh([np.flatnonzero(keep & (m.triangles_center[:, 2] > 140))], append=True); sl = lab[keep & (m.triangles_center[:, 2] > 140)]
sub.apply_translation(-sub.bounds.mean(0))
def shoot(name, M):
    mm = sub.copy(); mm.apply_transform(M); bar.write_color_glb(mm, sl, PAL, f"{O}/{name}.glb")
    job = {"src": f"designs/cortex_afus/v020_test/{name}.glb", "out": f"designs/cortex_afus/v020_test/{name}.png", "view_from": "+y", "samples": 64}
    print(name, json.load(urllib.request.urlopen(urllib.request.Request("http://render:8000/render", json.dumps(job).encode(), {"Content-Type": "application/json"}), timeout=600))["ok"])
Rx = lambda d: trimesh.transformations.rotation_matrix(np.radians(d), [1, 0, 0]); Rz = lambda d: trimesh.transformations.rotation_matrix(np.radians(d), [0, 0, 1])
shoot("v20_crown_close", Rx(-60) @ Rz(0))
