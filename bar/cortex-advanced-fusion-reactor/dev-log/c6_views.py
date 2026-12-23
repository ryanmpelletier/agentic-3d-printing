import sys, json, urllib.request; sys.path.insert(0, "/app")
import bar, trimesh, numpy as np
from PIL import Image, ImageDraw, ImageFont
R = trimesh.transformations.rotation_matrix
tag = sys.argv[1]; D = f"/exports/designs/.dev/{tag}"; rel = f"designs/.dev/{tag}"
b = trimesh.load(f"{D}/afus_base.stl"); a = trimesh.load(f"{D}/afus_arch.stl")
rep = json.load(open(sys.argv[2])) if len(sys.argv) > 2 else None
a.apply_transform(R(np.pi, [1, 0, 0]))
zfoot = float(sys.argv[3]) if len(sys.argv) > 3 else None
def shoot(items, name, view="+y"):
    pal, lab = [], []
    for m, c in items:
        if c not in pal: pal.append(c)
        lab += [pal.index(c)] * len(m.faces)
    bar.write_color_glb(trimesh.util.concatenate([m for m, _ in items]), np.array(lab), pal, f"{D}/{name}.glb")
    job = {"src": f"{rel}/{name}.glb", "out": f"{rel}/{name}.png", "view_from": view, "samples": 48}
    print(name, json.load(urllib.request.urlopen(urllib.request.Request("http://render:8000/render", json.dumps(job).encode(), {"Content-Type": "application/json"}), timeout=900))["ok"])
def rot(items, deg):
    out = []
    for m, c in items:
        m = m.copy(); m.apply_transform(R(np.radians(deg), [0, 0, 1])); out.append((m, c))
    return out
shoot([(b, "#cfcfcf")], "v_front"); shoot(rot([(b, "#cfcfcf")], 180), "v_back")
fl = b.copy(); fl.apply_transform(R(np.pi, [0, 1, 0])); fl.apply_translation([0, 0, -fl.bounds[0][2]]); shoot([(fl, "#cfcfcf")], "v_under", "-y")
ims = [Image.open(f"{D}/{k}.png").convert("RGB").crop((200, 60, 1200, 1010)).resize((640, 608)) for k in ("v_front", "v_back", "v_under")]
o = Image.new("RGB", (1920, 640), (24, 24, 26)); f = ImageFont.load_default(size=26)
for i, (im, t) in enumerate(zip(ims, ("front", "back", "underside (tray recess)"))):
    o.paste(im, (640 * i, 32)); ImageDraw.Draw(o).text((640 * i + 12, 2), t, fill=(235, 235, 235), font=f)
o.save(f"{D}/views.png")
