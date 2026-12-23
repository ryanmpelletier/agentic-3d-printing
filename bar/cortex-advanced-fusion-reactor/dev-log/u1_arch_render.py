import sys, json, urllib.request; sys.path.insert(0, "/app"); sys.path.insert(0, "/exports/designs/.dev")
import bar, trimesh, numpy as np
import importlib.util
R = trimesh.transformations.rotation_matrix
src = open("/exports/designs/.dev/u1_model_render.py").read().split("d = \"/exports")[0]   # reuse load() and palette
exec(src)
d = "/exports/designs/cortex_afus/v017_test"
arch, la = load(f"{d}/cortex_afus_v17_arch_color_u1.3mf")
D = "designs/cortex_afus/v017_test"
def shoot(mesh, lab, name, deg, tilt=0):
    m = mesh.copy(); m.apply_translation(-(m.bounds[0] + m.bounds[1]) / 2)
    m.apply_transform(R(np.radians(tilt), [1, 0, 0])); m.apply_transform(R(np.radians(deg), [0, 0, 1]))
    m.apply_translation([0, 0, -m.bounds[0][2]])
    bar.write_color_glb(m, lab, pal, f"/exports/{D}/{name}.glb")
    job = {"src": f"{D}/{name}.glb", "out": f"{D}/{name}.png", "view_from": "+y", "samples": 64}
    print(name, json.load(urllib.request.urlopen(urllib.request.Request("http://render:8000/render", json.dumps(job).encode(), {"Content-Type": "application/json"}), timeout=600))["ok"])
up = arch.copy(); up.apply_transform(R(np.pi, [1, 0, 0]))          # upright, as it sits on the lamp
shoot(up, la, "u1_arch_front", 0); shoot(up, la, "u1_arch_side", 90)
shoot(arch, la, "u1_arch_bed", 30)                                   # as it prints on the bed
from PIL import Image
ims = [Image.open(f"{d}/{n}.png").convert("RGB") for n in ("u1_arch_front", "u1_arch_side", "u1_arch_bed")]
w = [i.crop((int(i.width*.15), int(i.height*.1), int(i.width*.85), int(i.height*.92))) for i in ims]
out = Image.new("RGB", (sum(x.width for x in w), w[0].height)); x = 0
for i in w: out.paste(i, (x, 0)); x += i.width
out.save(f"{d}/u1_arch.png")
