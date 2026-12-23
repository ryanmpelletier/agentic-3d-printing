import sys, json, urllib.request; sys.path.insert(0, "/app")
import bar, trimesh, numpy as np
from PIL import Image, ImageDraw, ImageFont
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
from matplotlib.path import Path as MP
R = trimesh.transformations.rotation_matrix
tag = sys.argv[1] if len(sys.argv) > 1 else "arm1"
D = f"/exports/designs/.dev/{tag}"; rel = f"designs/.dev/{tag}"
b = trimesh.load(f"{D}/armafus_base.stl")
globe = trimesh.creation.icosphere(subdivisions=4, radius=76.2 / 2); globe.apply_translation([0, 0, 100.8])
def shoot(items, name, view="+y"):
    pal, lab = [], []
    for m, c in items:
        if c not in pal: pal.append(c)
        lab += [pal.index(c)] * len(m.faces)
    bar.write_color_glb(trimesh.util.concatenate([m for m, _ in items]), np.array(lab), pal, f"{D}/{name}.glb")
    job = {"src": f"{rel}/{name}.glb", "out": f"{rel}/{name}.png", "view_from": view, "samples": 64}
    print(name, json.load(urllib.request.urlopen(urllib.request.Request("http://render:8000/render", json.dumps(job).encode(), {"Content-Type": "application/json"}), timeout=600))["ok"])
def rot(items, deg, tilt=0):
    out = []
    for m, c in items:
        m = m.copy(); m.apply_transform(R(np.radians(deg), [0, 0, 1]))
        if tilt: m.apply_transform(R(np.radians(tilt), [1, 0, 0]))
        out.append((m, c))
    return out
items = [(b, "#cfcfcf"), (globe, "#5aa0ff")]
shoot(items, "v_front", "+y"); shoot(rot(items, 180), "v_back", "+y"); shoot(rot([(b, "#cfcfcf")], 0, 16), "v_text", "+y")
fl = b.copy(); fl.apply_transform(R(np.pi, [0, 1, 0])); fl.apply_translation([0, 0, -fl.bounds[0][2]]); shoot([(fl, "#cfcfcf")], "v_under", "-y")
# headroom map
def solid_at(z, P):
    sec = b.section(plane_origin=[0, 0, z], plane_normal=[0, 0, 1]); par = np.zeros(len(P), bool)
    if sec is None: return par
    for L in sec.discrete: par ^= MP(L[:, :2]).contains_points(P)
    return par
xs = np.arange(-50, 50.1, 1.5); G = np.array([(x, y) for y in xs for x in xs])
first = np.full(len(G), np.nan)
for z in np.arange(2.5, 70, 0.5):
    sl = solid_at(z, G); new = sl & np.isnan(first); first[new] = z
H = first.reshape(len(xs), len(xs))
fig, ax = plt.subplots(figsize=(7, 6), dpi=100)
im = ax.imshow(H, origin="lower", extent=(xs[0], xs[-1], xs[0], xs[-1]), cmap="viridis", vmin=0, vmax=50)
th = np.linspace(0, 2 * np.pi, 200); ax.plot(47.75 * np.cos(th), 47.75 * np.sin(th), "w--", lw=1)
cs = ax.contour(xs, xs, H, levels=[24.5], colors="r"); plt.colorbar(im, label="first solid above the disc (z mm)")
ax.set_title(f"{tag}: ceiling over the disc (red = 24.5 mm needed); +y = front"); fig.savefig(f"{D}/headroom.png", bbox_inches="tight")
ims = [Image.open(f"{D}/{k}.png").convert("RGB").crop((200, 60, 1200, 1010)).resize((640, 608)) for k in ("v_front", "v_back", "v_text", "v_under")]
o = Image.new("RGB", (2560, 640), (24, 24, 26)); f = ImageFont.load_default(size=26)
for i, (im, t) in enumerate(zip(ims, ("front", "back (plug hole)", "text, tilted", "underside"))):
    o.paste(im, (640 * i, 32)); ImageDraw.Draw(o).text((640 * i + 12, 2), t, fill=(235, 235, 235), font=f)
o.save(f"{D}/views.png")
