import sys, json, urllib.request; sys.path.insert(0, "/app")
import bar, trimesh, numpy as np
from trimesh.transformations import rotation_matrix as R
PAL = ["#E72F1D", "#50545b", "#9a9ea6", "#0b0c0f"]
for tag, stl, lab in (("v19", "v019_test/cortex_afus_v19_base.stl", "v019_test/.labels_base_u1.npy"),
                      ("v21", "v021_test/cortex_afus_v21_base.stl", "v021_test/.labels_base_u1.npy")):
    m = trimesh.load("/exports/designs/cortex_afus/" + stl, process=False); L = np.load("/exports/designs/cortex_afus/" + lab)
    c = m.triangles_center; keep = (c[:, 1] > 15) & (np.abs(c[:, 0]) < 40)
    sub = m.submesh([np.flatnonzero(keep)], append=True); sub.apply_transform(R(np.radians(-75), [0, 0, 1]))
    name = f"v21_tri_{tag}"
    bar.write_color_glb(sub, L[keep], PAL, f"/exports/designs/cortex_afus/v021_test/{name}.glb")
    job = {"src": f"designs/cortex_afus/v021_test/{name}.glb", "out": f"designs/cortex_afus/v021_test/{name}.png", "view_from": "+y", "samples": 64}
    print(name, json.load(urllib.request.urlopen(urllib.request.Request("http://render:8000/render", json.dumps(job).encode(), {"Content-Type": "application/json"}), timeout=600))["ok"])
