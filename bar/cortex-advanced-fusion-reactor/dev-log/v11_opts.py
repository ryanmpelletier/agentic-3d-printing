import sys, json, urllib.request; sys.path.insert(0, "/app")
import bar, trimesh, numpy as np, manifold3d as mf
from PIL import Image
D = "/exports/designs/.dev/v11"; rel = "designs/.dev/v11"
b = trimesh.load(f"{D}/afus_base.stl"); arch = trimesh.load(f"{D}/afus_arch.stl")
RISE = 12.0
def M(m): return mf.Manifold(mf.Mesh(vert_properties=np.asarray(m.vertices, np.float32), tri_verts=np.asarray(m.faces, np.uint32)))
def T(o): o = o.to_mesh(); return trimesh.Trimesh(np.asarray(o.vert_properties)[:, :3], np.asarray(o.tri_verts), process=False)
globe = trimesh.creation.icosphere(subdivisions=4, radius=76.2 / 2); globe.apply_translation([0, 0, 79.9])
# option 1: stretch the bottom band (walls are vertical there) so everything above moves up RISE
b1 = b.copy(); v = b1.vertices.copy(); v[v[:, 2] > 2.0, 2] += RISE; b1.vertices = v
a1 = arch.copy(); a1.apply_translation([0, 0, RISE]); g1 = globe.copy(); g1.apply_translation([0, 0, RISE])
# option 2: fill the open space under the bowl, inside the disc's footprint, up to 10.5 + RISE above the table
fill = trimesh.creation.cylinder(radius=47.0, height=2 + 10.5 + RISE, sections=128)
fill.apply_translation([0, 0, (2 + 10.5 + RISE) / 2])
b2 = T(M(b) + M(fill))
GAME, GREEN, GLASS = "#55585d", "#2e7d32", "#9ec9ff"
def glb(items, path):
    pal, labels = [], []
    for m, col in items:
        if col not in pal: pal.append(col)
        labels += [pal.index(col)] * len(m.faces)
    bar.write_color_glb(trimesh.util.concatenate([m.copy() for m, _ in items]), np.array(labels), pal, path)
def shoot(src, out, view):
    job = {"src": src, "out": out, "view_from": view, "samples": 64}
    r = json.load(urllib.request.urlopen(urllib.request.Request("http://render:8000/render", json.dumps(job).encode(),
                                                                {"Content-Type": "application/json"}), timeout=600))
    print(out, r)
sets = {"now": [(b, GAME), (arch, GREEN), (globe, GLASS)],
        "opt1": [(b1, GAME), (a1, GREEN), (g1, GLASS)],
        "opt2": [(b2, GAME), (arch, GREEN), (globe, GLASS)]}
for k, items in sets.items():  # front (+y), rotated side, back (-y)
    glb(items, f"{D}/{k}.glb"); shoot(f"{rel}/{k}.glb", f"{rel}/{k}_front.png", "+y")
    rot = [(m.copy().apply_transform(trimesh.transformations.rotation_matrix(np.radians(-60), [0, 0, 1])), c) for m, c in items]
    glb(rot, f"{D}/{k}_r.glb"); shoot(f"{rel}/{k}_r.glb", f"{rel}/{k}_side.png", "-y")
from PIL import ImageDraw, ImageFont
tiles = []
for k, lab in (("now", "Now (v11): electronics don't fit"), ("opt1", "Option 1: base raised 12 mm"), ("opt2", "Option 2: space under the bowl filled")):
    row = [Image.open(f"{D}/{k}_{v}.png").convert("RGB") for v in ("front", "side", "my")]
    row = [im.crop((250, 120, 1150, 900)).resize((540, 468)) for im in row]
    t = Image.new("RGB", (540 * 3, 468 + 44), (30, 30, 32)); [t.paste(im, (540 * i, 44)) for i, im in enumerate(row)]
    ImageDraw.Draw(t).text((14, 8), lab, fill=(235, 235, 235), font=ImageFont.load_default(size=28))
    tiles.append(t)
out = Image.new("RGB", (540 * 3, sum(t.height for t in tiles)))
y = 0
for t in tiles: out.paste(t, (0, y)); y += t.height
out.save(f"{D}/options_compare.png")
