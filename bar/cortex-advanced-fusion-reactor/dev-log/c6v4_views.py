import sys, json, urllib.request; sys.path.insert(0, "/app")
import bar, trimesh, numpy as np
from PIL import Image
R = trimesh.transformations.rotation_matrix
O = "/exports/designs/cortex_afus_6in/v004_test"; D = "designs/cortex_afus_6in/v004_test"
b = trimesh.load(f"{O}/cortex_afus_6in_v4_base.stl", process=False); L = np.load(f"{O}/.labels_base_u1.npy")
PAL = ["#E72F1D", "#50545b", "#9a9ea6", "#0b0c0f"]
def shoot(m, lab, name, view="+y", pal=PAL):
    bar.write_color_glb(m, lab, pal, f"{O}/{name}.glb")
    job = {"src": f"{D}/{name}.glb", "out": f"{D}/{name}.png", "view_from": view, "samples": 64}
    print(name, json.load(urllib.request.urlopen(urllib.request.Request("http://render:8000/render", json.dumps(job).encode(), {"Content-Type": "application/json"}), timeout=900))["ok"])
m = b.copy(); m.apply_transform(R(np.radians(180), [0, 0, 1])); shoot(m, L, "c6v4_jack")
m = b.copy(); m.apply_transform(R(np.radians(-90), [0, 0, 1])); shoot(m, L, "c6v4_switch")
m = b.copy(); m.apply_transform(R(np.pi, [0, 1, 0])); m.apply_translation([0, 0, -m.bounds[0][2]])
tray = trimesh.creation.box([123.8, 123.8, 5.9]); tray.apply_transform(R(np.radians(270), [0, 0, 1])); tray.apply_translation([0, 0, 2.95]); tray.apply_transform(R(np.pi, [0, 1, 0])); tray.apply_translation([0, 0, -b.bounds[0][2] + m.bounds[1][2] - 2.95 - 3])
shoot(m, L, "c6v4_under", "-y")
ks = ["c6v4_assembled", "c6v4_base", "c6v4_xside", "c6v4_jack", "c6v4_switch", "c6v4_under"]
ims = [Image.open(f"{O}/{k}.png").convert("RGB").crop((150, 0, 1250, 1050)).resize((660, 630)) for k in ks]
o = Image.new("RGB", (660 * 3, 630 * 2), (24, 24, 26))
for i, im in enumerate(ims): o.paste(im, ((i % 3) * 660, (i // 3) * 630))
o.save(f"{O}/c6v4_sheet.png")
Image.open(f"{O}/c6v4_jack.png").convert("RGB").crop((400, 550, 1000, 1000)).resize((800, 600)).save(f"{O}/c6v4_jack_crop.png")
