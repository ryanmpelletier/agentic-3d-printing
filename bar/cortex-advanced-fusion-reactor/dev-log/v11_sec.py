import sys; sys.path.insert(0, "/app")
import bar, trimesh, numpy as np, manifold3d as mf
D = sys.argv[1]; st = sys.argv[2]
b = trimesh.load(f"{D}/{st}_base.stl")
def M(m): return mf.Manifold(mf.Mesh(vert_properties=np.asarray(m.vertices, np.float32), tri_verts=np.asarray(m.faces, np.uint32)))
def T(o): o = o.to_mesh(); return trimesh.Trimesh(np.asarray(o.vert_properties)[:, :3], np.asarray(o.tri_verts), process=False)
disc = trimesh.creation.cylinder(radius=95.5 / 2, height=2.0, sections=96); disc.apply_translation([0, 0, 1.0])
def keep(m, ang):   # keep the far half beyond a vertical plane through the centre, plane normal = direction ang
    h = trimesh.creation.box([200, 400, 400]); h.apply_translation([100, 0, 150])
    h.apply_transform(trimesh.transformations.rotation_matrix(np.radians(ang), [0, 0, 1])); return T(M(m) ^ M(h))
for nm, ang, az in (("y0", 90, 0), ("x0", 0, 90), ("jack", 329 - 90, 329 - 180)):
    bar.render_meshes([(keep(b, ang), "#e8893f"), (keep(disc, ang), "#2b2b2b")], f"{D}/cut_{nm}.png", force=True,
                      direction="front", azimuth=az, elevation=8)
