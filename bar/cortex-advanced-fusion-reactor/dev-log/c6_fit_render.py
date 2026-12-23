import sys, json, urllib.request; sys.path.insert(0, "/app")
import bar, trimesh, numpy as np
from PIL import Image
R = trimesh.transformations.rotation_matrix
O = "/exports/designs/cortex_afus_6in/v004_test/fit_test"; D = "designs/cortex_afus_6in/v004_test/fit_test"
t = trimesh.load(f"{O}/cortex_afus_6in_v4_fittest.stl")
tray = trimesh.creation.box([123.8, 123.8, 5.9]); tray.apply_transform(R(np.radians(270), [0, 0, 1])); tray.apply_translation([0, 0, 2.95])
def shoot(ms, name, deg, view):
    ms2 = []; lab = []
    for i, m in enumerate(ms):
        m = m.copy(); m.apply_transform(R(np.radians(deg), [0, 0, 1])); ms2.append(m); lab += [i] * len(m.faces)
    bar.write_color_glb(trimesh.util.concatenate(ms2), np.array(lab), ["#e2dedb", "#3a7bd5"], f"{O}/{name}.glb")
    job = {"src": f"{D}/{name}.glb", "out": f"{D}/{name}.png", "view_from": view, "samples": 48}
    print(name, json.load(urllib.request.urlopen(urllib.request.Request("http://render:8000/render", json.dumps(job).encode(), {"Content-Type": "application/json"}), timeout=900))["ok"])
shoot([t], "fit_top", 180, "+y")
u = t.copy(); u.apply_transform(R(np.pi, [1, 0, 0])); u.apply_translation([0, 0, -u.bounds[0][2]])
shoot([u], "fit_under", 0, "+y")
ims = [Image.open(f"{O}/{k}.png").convert("RGB").crop((100, 50, 1300, 1000)).resize((840, 665)) for k in ("fit_top", "fit_under")]
o = Image.new("RGB", (1680, 665)); o.paste(ims[0], (0, 0)); o.paste(ims[1], (840, 0)); o.save(f"{O}/fit_sheet.png")
