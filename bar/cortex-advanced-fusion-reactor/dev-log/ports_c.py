"""Mock-up C: power cable out of the middle of the back-right block's face; switch hidden in a pocket underneath."""
import sys; sys.path.insert(0, "/app")
import bar, trimesh, numpy as np, manifold3d as mf, json, urllib.request
from PIL import Image
D = "/exports/designs/.dev/afus_ports"
b = trimesh.load(f"{D}/afus_base.stl")
def M(m): return mf.Manifold(mf.Mesh(vert_properties=np.asarray(m.vertices, np.float32), tri_verts=np.asarray(m.faces, np.uint32)))
def T(o): o = o.to_mesh(); return trimesh.Trimesh(np.asarray(o.vert_properties)[:, :3], np.asarray(o.tri_verts), process=False)
def seg_cyl(p0, p1, r, sections=48):
    m = trimesh.creation.cylinder(radius=r, segment=[p0, p1], sections=sections); return m
def rbox(ang, r0, r1, w, z0, z1):          # box spanning radius r0..r1 along direction ang, width w
    m = trimesh.creation.box([r1 - r0, w, z1 - z0]); m.apply_translation([(r0 + r1) / 2, 0, (z0 + z1) / 2])
    m.apply_transform(trimesh.transformations.rotation_matrix(np.radians(ang), [0, 0, 1])); return m

n = np.array([0.68, -0.733, 0.0]); n /= np.linalg.norm(n)   # outward normal of the back-right block's face
c = np.array([57.5, -34.5, 9.5])                 # middle of that face, at the jack's socket height
HOLE = 10.5                                      # passes the barrel plug's moulded part (assumed ~10 mm)
u = -n                                           # into the model
J0, J1 = c + u * 21, c + u * 30                  # jack body (socket mouth at J0, facing the hole)
base = M(b)
base = base - M(seg_cyl(c + n * 4, J0 + u * 0.5, HOLE / 2))          # plug tunnel straight to the jack
ang_j = np.degrees(np.arctan2(u[1], u[0]))
clear = trimesh.creation.box([13, 16, 14]); clear.apply_translation([0, 0, 0])
Tm = np.eye(4); Tm[:3, :3] = trimesh.transformations.rotation_matrix(np.arctan2(u[1], u[0]), [0, 0, 1])[:3, :3]
mid = (J0 + J1) / 2; Tm[:3, 3] = [mid[0], mid[1], 3 + 7]
clear.apply_transform(Tm)
base = M(T(base - M(clear)))
SW = 210.0                                        # switch: pocket under the back-left corner, open only underneath
pocket = rbox(SW, 49.0, 57.0, 16, -1, 11)
slot = rbox(SW, 46.0, 50.0, 6, 10, 14)            # lever passes from the switch inside down into the pocket
base = M(T(base - M(pocket) - M(slot) - M(rbox(SW, 41.5, 48.5, 14, 3, 18))))
bm = T(base)
bm.export(f"{D}/mock_C_base.stl")

disc = trimesh.creation.cylinder(radius=95.25 / 2, height=3.0, sections=96); disc.apply_translation([0, 0, 1.5])
jack = trimesh.creation.box([9, 11, 12]); jack.apply_transform(Tm); jack.apply_translation([0, 0, -1])
plug_in = seg_cyl(J0 - u * 0.0, c - u * 4, 4.8)                  # plug fully inside the tunnel
cable_out = seg_cyl(c, c + n * 18 + [0, 0, -7.6], 1.9)
cable_tab = seg_cyl(c + n * 18 + [0, 0, -7.6], c + n * 80 + [0, 0, -7.6], 1.9)
sw_body = rbox(SW, 42, 48, 12, 4, 12)
sw_lever = rbox(SW, 47.0, 49.5, 3, 6.5, 10.5)
screws = []
for a in (90, 210, 330):
    x, y = 40 * np.cos(np.radians(a)), 40 * np.sin(np.radians(a))
    hd = trimesh.creation.cylinder(radius=2.8, height=1.2, sections=24); hd.apply_translation([x, y, -0.6]); screws.append((hd, "#c0c0c0"))
GAME = "#55585d"
items = [(bm, GAME), (disc, "#2b2b2b"), (jack, "#3a3a3a"), (plug_in, "#202020"),
         (cable_out, "#202020"), (cable_tab, "#202020"), (sw_body, "#3a3a3a"), (sw_lever, "#f2f2f2")] + screws

def glb(items, path, flip=False):
    pal, labels = [], []
    for m, col in items:
        if col not in pal: pal.append(col)
        labels += [pal.index(col)] * len(m.faces)
    allm = trimesh.util.concatenate([m.copy() for m, _ in items])
    if flip:
        allm.apply_transform(trimesh.transformations.rotation_matrix(np.pi, [0, 1, 0]))
        allm.apply_translation([0, 0, -allm.bounds[0][2]])
    bar.write_color_glb(allm, np.array(labels), pal, path)
def shoot(src, out):
    job = {"src": src, "out": out, "view_from": "-y", "samples": 64}
    print(out, json.load(urllib.request.urlopen(urllib.request.Request("http://render:8000/render", json.dumps(job).encode(),
                                                                        {"Content-Type": "application/json"}), timeout=600)))
rel = "designs/.dev/afus_ports"
glb(items, f"{D}/mock_C.glb"); shoot(f"{rel}/mock_C.glb", f"{rel}/render_C_back.png")
Image.open(f"{D}/render_C_back.png").crop((330, 420, 1030, 851)).resize((975, 600)).save(f"{D}/zoom_C_back.png")
# straight-on underside and a cut through the cable path
bar.render_meshes([(bm, "#e8893f"), (disc, "#2b2b2b"), (sw_lever, "#f2f2f2")], f"{D}/bottom_C.png", force=True,
                  direction="front", azimuth=180, elevation=-70)
glb(items, f"{D}/mock_C_flip.glb", flip=True); shoot(f"{rel}/mock_C_flip.glb", f"{rel}/render_C_under.png")
Image.open(f"{D}/render_C_under.png").crop((330, 250, 1070, 706)).resize((975, 600)).save(f"{D}/zoom_C_under.png")
