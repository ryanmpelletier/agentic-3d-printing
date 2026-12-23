import sys, json, urllib.request; sys.path.insert(0, "/app")
import bar, trimesh, numpy as np
from PIL import Image, ImageDraw, ImageFont
R = trimesh.transformations.rotation_matrix
out_all = {}
def glb(items, path):
    pal, labels = [], []
    for m, col in items:
        if col not in pal: pal.append(col)
        labels += [pal.index(col)] * len(m.faces)
    bar.write_color_glb(trimesh.util.concatenate([m.copy() for m, _ in items]), np.array(labels), pal, path)
def shoot(src, out, view):
    job = {"src": src, "out": out, "view_from": view, "samples": 64}
    print(out, json.load(urllib.request.urlopen(urllib.request.Request("http://render:8000/render", json.dumps(job).encode(),
                                                                        {"Content-Type": "application/json"}), timeout=600))["ok"])
for v in ("v11", "v12"):
    D = f"/exports/designs/.dev/{v}"; rel = f"designs/.dev/{v}"
    b = trimesh.load(f"{D}/afus_base.stl"); arch = trimesh.load(f"{D}/afus_arch.stl"); arch.apply_translation([0, 0, 14.0])
    if v == "v12":   # arch STL is laid on its top for printing (pegs down): undo by matching the v11 arch bounds
        a11 = trimesh.load("/exports/designs/.dev/v11/afus_arch.stl")
        print("arch bounds", np.round(arch.bounds, 1).tolist(), "v11", np.round(a11.bounds, 1).tolist())
    disc = trimesh.creation.cylinder(radius=95.5 / 2, height=2.0, sections=96); disc.apply_translation([0, 0, 1.0])
    def rot(ms, deg, ax=(0, 0, 1)):
        out = []
        for m, c in ms:
            m = m.copy(); m.apply_transform(R(np.radians(deg), ax)); out.append((m, c))
        return out
    jobs = {"front": rot([(b, "#d9d9d9")], 0), "jack": rot([(b, "#d9d9d9")], -31)}
    for k, its in jobs.items():
        glb(its, f"{D}/q_{k}.glb"); shoot(f"{rel}/q_{k}.glb", f"{rel}/q_{k}.png", "-y")
    fl = b.copy(); fl.apply_transform(R(np.pi, [0, 1, 0])); fl.apply_translation([0, 0, -fl.bounds[0][2]])
    glb([(fl, "#d9d9d9")], f"{D}/q_under.glb"); shoot(f"{rel}/q_under.glb", f"{rel}/q_under.png", "-y")
