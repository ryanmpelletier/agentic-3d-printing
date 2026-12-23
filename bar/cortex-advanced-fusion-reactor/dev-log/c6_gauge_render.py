import sys, json, urllib.request; sys.path.insert(0, "/app")
import bar, trimesh, numpy as np
from PIL import Image
R = trimesh.transformations.rotation_matrix
O = "/exports/designs/cortex_afus_6in/v004_test/seat_gauge"; D = "designs/cortex_afus_6in/v004_test/seat_gauge"
g = trimesh.load(f"{O}/cortex_afus_6in_seat_gauge.stl")
cz = 55 + np.sqrt(76.2**2 - 32.75**2)
ball = trimesh.creation.icosphere(5, 76.2); ball.apply_translation([0, 0, cz])
neck = trimesh.creation.cylinder(32, 70 - 10.3, sections=96); neck.apply_translation([0, 0, (70 + 10.3) / 2])
def shoot(ms, cols, name, deg, view):
    ms2 = []; lab = []
    for i, m in enumerate(ms):
        m = m.copy(); m.apply_transform(R(np.radians(deg), [0, 0, 1])); ms2.append(m); lab += [i] * len(m.faces)
    bar.write_color_glb(trimesh.util.concatenate(ms2), np.array(lab), cols, f"{O}/{name}.glb")
    job = {"src": f"{D}/{name}.glb", "out": f"{D}/{name}.png", "view_from": view, "samples": 48}
    print(name, json.load(urllib.request.urlopen(urllib.request.Request("http://render:8000/render", json.dumps(job).encode(), {"Content-Type": "application/json"}), timeout=900))["ok"])
shoot([g], ["#8c9099"], "gauge_alone", 30, "+y")
shoot([g, ball, neck], ["#8c9099", "#d9e6f2", "#c9b98a"], "gauge_ball", 30, "+y")
ims = [Image.open(f"{O}/{k}.png").convert("RGB") for k in ("gauge_alone", "gauge_ball")]
w, h = ims[0].size
o = Image.new("RGB", (w * 2, h)); o.paste(ims[0], (0, 0)); o.paste(ims[1], (w, 0)); o.save(f"{O}/gauge_sheet.png")
print(w, h)
