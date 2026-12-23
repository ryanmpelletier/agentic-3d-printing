import sys, json, urllib.request; sys.path.insert(0, "/app")
import bar, trimesh, numpy as np, manifold3d as mf
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
from PIL import Image
D = "/exports/designs/.dev/v11"; rel = "designs/.dev/v11"
b = trimesh.load(f"{D}/afus_base.stl"); b10 = trimesh.load("/exports/designs/cortex_afus/v010/cortex_afus_v10_base.stl")
arch = trimesh.load(f"{D}/afus_arch.stl")
P = json.load(open("/exports/designs/.dev/v11_params.json"))
RD, DT, Rs = 95.5 / 2, 2.0, 83.5 / 2
def pol(a, r, z=0): return np.array([r * np.cos(np.radians(a)), r * np.sin(np.radians(a)), z])
def box(sz, ang, r, z0):                       # box centred at radius r along ang, sitting on z0
    m = trimesh.creation.box(sz); m.apply_translation([r, 0, z0 + sz[2] / 2])
    m.apply_transform(trimesh.transformations.rotation_matrix(np.radians(ang), [0, 0, 1])); return m
def cyl(p0, p1, r): return trimesh.creation.cylinder(radius=r, segment=[p0, p1], sections=32)
angs = [float(a) for a in P["core_screw_angles"].split(",")]
parts = [(trimesh.creation.cylinder(radius=RD, height=DT, sections=96).apply_translation([0, 0, DT / 2]), "#2b2b2b")]
for a in angs:
    p = pol(a, Rs)
    parts += [(cyl(p + [0, 0, DT], p + [0, 0, DT + 7], 3.2), "#333333"), (cyl(p + [0, 0, -1.2], p, 2.8), "#c0c0c0"),
              (cyl(p, p + [0, 0, 16], 1.2), "#c0c0c0")]
# estimated electronics (from the photos, generous)
JA = P["core_jack_angle"]; jz = P["core_jack_z_mm"]
parts += [(box([11, 11, 12], JA, RD - 6.5, DT), "#3a3a3a"),                                  # jack housing
          (cyl(pol(JA, RD - 1.5, jz), pol(JA, RD + 22, jz), 4.75), "#202020"),                # plug body
          (cyl(pol(JA, RD + 22, jz), pol(JA, RD + 60, jz), 1.9), "#202020")]                  # cable
C = angs[2]
parts += [(box([24, 30, 1.0], C, Rs - 8, DT + 7), "#d9c49a"),                                # switch board on post C
          (box([12, 14, 14], C - 12, Rs - 10, DT + 8), "#1c1c1c"),                          # CF block
          (box([7, 12, 5], 90, RD - 3, DT + 8), "#c8c8c8"),                                  # slide switch body
          (box([6, 3, 3], 90, RD + 3, DT + 9), "#f2f2f2"),                                   # lever (poking past the edge)
          (box([48, 46, 17], 270, 12, DT), "#4a4a4a")]                                       # battery box (est.)

def glb(items, path, flip=False):
    pal, labels = [], []
    for m, col in items:
        if col not in pal: pal.append(col)
        labels += [pal.index(col)] * len(m.faces)
    allm = trimesh.util.concatenate([m.copy() for m, _ in items])
    if flip:
        allm.apply_transform(trimesh.transformations.rotation_matrix(np.pi, [0, 1, 0])); allm.apply_translation([0, 0, -allm.bounds[0][2]])
    bar.write_color_glb(allm, np.array(labels), pal, path)
def shoot(src, out, view="-y"):
    job = {"src": src, "out": out, "view_from": view, "samples": 64}
    print(out, json.load(urllib.request.urlopen(urllib.request.Request("http://render:8000/render", json.dumps(job).encode(),
                                                                        {"Content-Type": "application/json"}), timeout=600)))
if 0:
    GAME = "#55585d"
    glb([(b10, GAME), (arch, "#2e7d32")], f"{D}/v10_out.glb"); shoot(f"{rel}/v10_out.glb", f"{rel}/r_v10_back.png")
    glb([(b, GAME), (arch, "#2e7d32")] + parts[-8:-5], f"{D}/v11_out.glb"); shoot(f"{rel}/v11_out.glb", f"{rel}/r_v11_back.png")
    glb([(b, GAME)] + [q for q in parts if q[1] in ("#2b2b2b", "#c0c0c0", "#f2f2f2")], f"{D}/v11_flip.glb", flip=True)
    shoot(f"{rel}/v11_flip.glb", f"{rel}/r_v11_under.png")
    glb([(b, GAME)], f"{D}/v11_flip_nodisc.glb", flip=True); shoot(f"{rel}/v11_flip_nodisc.glb", f"{rel}/r_v11_under_nodisc.png")
    
    def M(m): return mf.Manifold(mf.Mesh(vert_properties=np.asarray(m.vertices, np.float32), tri_verts=np.asarray(m.faces, np.uint32)))
    def T(o): o = o.to_mesh(); return trimesh.Trimesh(np.asarray(o.vert_properties)[:, :3], np.asarray(o.tri_verts), process=False)
    def halfcut(m, ang):            # keep the half on the left of the vertical plane along `ang` through the centre
        h = trimesh.creation.box([400, 200, 400]); h.apply_translation([0, 100, 150])
        h.apply_transform(trimesh.transformations.rotation_matrix(np.radians(ang), [0, 0, 1]))
        return T(M(m) ^ M(h))
    for nm, a in (("jack", JA), ("switch", 90.0)):
        its = [(halfcut(b, a), "#e8893f")] + [(halfcut(m, a), c) for m, c in parts]
        its = [(m, c) for m, c in its if len(m.faces)]
        bar.render_meshes(its, f"{D}/section_{nm}.png", force=True, direction="front", azimuth=a - 90 + 180 + 90, elevation=10)
    
# headroom map: lowest solid above the disc top, straight up from each point inside the disc
xs = np.linspace(-47, 47, 189); gx, gy = np.meshgrid(xs, xs); ok = np.hypot(gx, gy) < 47
from matplotlib.path import Path
Pt = np.c_[gx.ravel(), gy.ravel()]; H = np.full(gx.size, np.nan)
for z in np.arange(DT + 0.25, 50, 0.5):
    sec = b.section(plane_origin=[0, 0, z], plane_normal=[0, 0, 1])
    if sec is None: continue
    inside = np.zeros(len(Pt), int)
    for e in sec.discrete: inside += Path(e[:, :2]).contains_points(Pt)
    hit = (inside % 2 == 1) & np.isnan(H); H[hit] = z - DT
H = H.reshape(gx.shape); H[~ok] = np.nan
fig, ax = plt.subplots(figsize=(8, 7))
im = ax.imshow(H, origin="lower", extent=[-47, 47, -47, 47], cmap="viridis", vmin=0, vmax=40)
plt.colorbar(im, label="clear height above the disc (mm)")
cs = ax.contour(gx, gy, np.nan_to_num(H, nan=99), levels=[10, 17, 25], colors=["red", "orange", "white"], linewidths=1.2)
ax.clabel(cs, fmt="%d mm")
for a, nm in zip(angs, "ABC"):
    p = pol(a, Rs); ax.plot(*p[:2], "wo", ms=8); ax.text(p[0], p[1] + 3, nm, color="w", ha="center", fontsize=12)
ax.set_title("v11: headroom above the disc (from above, +y = front)")
fig.savefig(f"{D}/headroom.png", dpi=100, bbox_inches="tight")
print("headroom centre", np.nanmedian(H[np.hypot(gx, gy) < 15]), "pct>=17mm", np.mean(H[ok] >= 17))
