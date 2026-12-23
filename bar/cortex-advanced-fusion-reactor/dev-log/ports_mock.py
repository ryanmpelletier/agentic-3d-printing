"""Mock-ups of the AFUS v10 base with a back power port and two switch options (A: bottom finger pocket, B: back slot)."""
import sys; sys.path.insert(0, "/app")
import bar, trimesh, numpy as np, manifold3d as mf
D = "/exports/designs/.dev/afus_ports"
b = trimesh.load(f"{D}/afus_base.stl")

def M(m): return mf.Manifold(mf.Mesh(vert_properties=np.asarray(m.vertices, np.float32), tri_verts=np.asarray(m.faces, np.uint32)))
def T(o): o = o.to_mesh(); return trimesh.Trimesh(np.asarray(o.vert_properties)[:, :3], np.asarray(o.tri_verts), process=False)
def box(x0, x1, y0, y1, z0, z1): return mf.Manifold.cube([x1 - x0, y1 - y0, z1 - z0]).translate([x0, y0, z0])
def cyl_y(x, z, r, y0, y1):     # cylinder along y
    c = mf.Manifold.cylinder(y1 - y0, r, r, 64)                       # along +z from 0
    m = T(c); m.apply_transform(trimesh.transformations.rotation_matrix(-np.pi / 2, [1, 0, 0]))  # z -> y
    m.apply_translation([x, y0, z]); return M(m)
def tm_box(x0, x1, y0, y1, z0, z1):
    m = trimesh.creation.box([x1 - x0, y1 - y0, z1 - z0]); m.apply_translation([(x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2]); return m
def tm_cyl_y(x, z, r, y0, y1):
    m = trimesh.creation.cylinder(radius=r, height=y1 - y0, sections=48)
    m.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [1, 0, 0])); m.apply_translation([x, (y0 + y1) / 2, z]); return m

JX, JZ = -12.0, 9.5                      # power jack: x position, socket centre height (disc top at 3 mm)
base = M(b)
# shared: room for the jack at the disc edge + a round tunnel through the back wall for the plug
base = base - box(JX - 9, JX + 9, -39, -26, 3, 19) - cyl_y(JX, JZ, 6.5, -75, -32)

disc = trimesh.creation.cylinder(radius=95.25 / 2, height=3.0, sections=96); disc.apply_translation([0, 0, 1.5])
screws = []
for a in (90, 210, 330):
    x, y = 40 * np.cos(np.radians(a)), 40 * np.sin(np.radians(a))
    hd = trimesh.creation.cylinder(radius=2.8, height=1.2, sections=24); hd.apply_translation([x, y, -0.6]); screws.append((hd, "#c0c0c0"))
jack = tm_box(JX - 6, JX + 6, -38.5, -26, 3, 16)
plug = tm_cyl_y(JX, JZ, 5.0, -76, -37)
cable = tm_cyl_y(JX, JZ, 1.8, -112, -76)
parts = [(disc, "#2b2b2b"), (jack, "#3a3a3a"), (plug, "#202020"), (cable, "#202020")] + screws

SX = 13.0
base = M(T(base))                        # materialise once (reusing a lazy CSG tree for A and B tripped a manifold bug)
# A: switch at the disc edge, lever pointing down into a finger pocket open to the bottom (and the back edge)
baseA = base - box(SX - 11, SX + 11, -62, -42.5, -1, 13) - box(SX - 9, SX + 9, -39, -26, 3, 19)
swA = [(tm_box(SX - 6, SX + 6, -47.5, -41.5, 13, 19), "#3a3a3a"), (tm_box(SX - 1.5, SX + 1.5, -46.5, -43.5, 9, 13), "#f2f2f2")]
# B: switch inside the back wall, lever poking out through a slot beside the power hole
baseB = (base - box(SX - 7.03, SX + 7.03, -75, -36, 7.51, 12.49)) - box(SX - 9.01, SX + 9.01, -38.99, -26, 3.02, 19)
swB = [(tm_box(SX - 7, SX + 7, -38.5, -32.5, 6, 14), "#3a3a3a"), (tm_box(SX - 4.5, SX - 1.5, -48, -38.5, 8.5, 11.5), "#f2f2f2")]

OR = "#e8893f"
for tag, bb, sw in (("A", baseA, swA), ("B", baseB, swB)):
    bm = T(bb)
    bm.export(f"{D}/mock_{tag}_base.stl")
    allp = [(bm, OR)] + parts + sw
    bar.render_meshes(allp, f"{D}/mock_{tag}_back.png", force=True, direction="front", azimuth=0, elevation=10)
    bar.render_meshes(allp, f"{D}/mock_{tag}_under.png", force=True, direction="front", azimuth=20, elevation=-35)
    def cutx(x0, x1):
        k = box(x0, x1, -200, 200, -10, 200)
        return [(T(M(m) ^ k), c) for m, c in allp if len(T(M(m) ^ k).faces)]
    bar.render_meshes(cutx(-100, SX), f"{D}/mock_{tag}_cut_switch.png", force=True, direction="front", azimuth=90, elevation=5)
bar.render_meshes([(m, c) for m, c in [(T(base ^ box(-100, JX, -200, 200, -10, 200)), OR)] + [(T(M(p) ^ box(-100, JX, -200, 200, -10, 200)), c) for p, c in parts[:4]] if len(m.faces)],
                  f"{D}/mock_cut_jack.png", force=True, direction="front", azimuth=90, elevation=5)
print("ok")

# ---- Blender renders (render service): back 3/4 view, and flipped to show the underside
import json, urllib.request
def glb(items, path, flip=False):
    ms = [m.copy() for m, _ in items]
    pal = []
    labels = []
    for i, (m, c) in enumerate(items):
        if c not in pal: pal.append(c)
        labels += [pal.index(c)] * len(m.faces)
    allm = trimesh.util.concatenate(ms)
    if flip:
        allm.apply_transform(trimesh.transformations.rotation_matrix(np.pi, [0, 1, 0]))
        allm.apply_translation([0, 0, -allm.bounds[0][2]])
    bar.write_color_glb(allm, np.array(labels), pal, path)
def shoot(src, out):
    job = {"src": src, "out": out, "view_from": "-y", "samples": 64}
    r = urllib.request.Request("http://render:8000/render", json.dumps(job).encode(), {"Content-Type": "application/json"})
    print(out, json.load(urllib.request.urlopen(r, timeout=600)))
GAME = "#55585d"
for tag, bb, sw in (("A", baseA, swA), ("B", baseB, swB)):
    items = [(T(bb), GAME)] + [(m, c) for m, c in parts + sw]
    glb(items, f"{D}/mock_{tag}.glb")
    glb(items, f"{D}/mock_{tag}_flip.glb", flip=True)
    rel = "designs/.dev/afus_ports"
    shoot(f"{rel}/mock_{tag}.glb", f"{rel}/render_{tag}_back.png")
    shoot(f"{rel}/mock_{tag}_flip.glb", f"{rel}/render_{tag}_under.png")

from PIL import Image
for tag in "AB":
    for v, box_ in (("back", (330, 420, 980, 820)), ("under", (380, 300, 1030, 700))):
        Image.open(f"{D}/render_{tag}_{v}.png").crop(box_).resize((975, 600)).save(f"{D}/zoom_{tag}_{v}.png")
