import sys, json, urllib.request; sys.path.insert(0, "/app")
import numpy as np, trimesh, manifold3d as mf, bar
R = trimesh.transformations.rotation_matrix
O = "/exports/designs/cortex_afus/v019_test"; D = "designs/cortex_afus/v019_test"
PAL = ["#d42020", "#50545b", "#c8ccd2", "#1c1c1e"]
new = trimesh.load(f"{O}/cortex_afus_v19_base.stl", process=False); new.merge_vertices(); ub = np.load(f"{O}/.labels_base_u1.npy")
print(len(new.faces), len(ub), np.bincount(ub))
c = np.array([-43.0, -12.3]); n = np.array([-0.5, 0.87])            # facet 674 centre / outward normal (xy)
tc = new.triangles_center; d = tc[:, :2] - c
keep = (np.abs(d @ n) < 22) & (np.abs(d @ np.array([-n[1], n[0]])) < 30)
sub = new.submesh([np.flatnonzero(keep)], append=True); lab = ub[keep]
a = np.degrees(np.arctan2(n[1], n[0]))
for nm, extra in (("v19_side_close", -35), ("v19_side_close2", -60)):
    m = sub.copy(); m.apply_transform(R(np.radians(-90 - a + extra), [0, 0, 1]))
    bar.write_color_glb(m, lab, PAL, f"{O}/{nm}.glb")
    job = {"src": f"{D}/{nm}.glb", "out": f"{D}/{nm}.png", "view_from": "+y", "samples": 64}
    print(nm, json.load(urllib.request.urlopen(urllib.request.Request("http://render:8000/render", json.dumps(job).encode(), {"Content-Type": "application/json"}), timeout=600))["ok"])
