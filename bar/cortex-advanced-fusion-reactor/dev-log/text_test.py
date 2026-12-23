# Text test piece: the v18 base cut at the platform top (z 14), keeping its colours (U1 slots)
import sys, json, urllib.request; sys.path.insert(0, "/app")
import bar, trimesh, numpy as np, manifold3d as mf
from scipy.spatial import cKDTree
O = "/exports/designs/cortex_afus/v018_test"
base = trimesh.load(f"{O}/cortex_afus_v18_base.stl"); lab = np.load(f"{O}/.labels_base_u1.npy")
assert len(lab) == len(base.faces)
M = mf.Manifold(mf.Mesh(vert_properties=np.asarray(base.vertices, np.float32), tri_verts=np.asarray(base.faces, np.uint32)))
cut = M ^ mf.Manifold.cube((400, 400, 14.0)).translate((-200, -200, 0))
parts = sorted(cut.decompose(), key=lambda q: -q.volume())
print('bodies', len(parts), [round(q.volume()) for q in parts[:6]])
cut = parts[0]                                   # the ring only: screw posts dropped for the test
mm = cut.to_mesh(); t = trimesh.Trimesh(np.asarray(mm.vert_properties)[:, :3], np.asarray(mm.tri_verts), process=False)
c = t.triangles_center; ot = cKDTree(base.triangles_center); _, cand = ot.query(c, k=12)
best = np.full(len(c), np.inf); fm = np.zeros(len(c), int)
for j in range(12):
    tri = base.triangles[cand[:, j]]; w = trimesh.triangles.points_to_barycentric(tri, c)
    dpl = np.abs(((c - tri[:, 0]) * base.face_normals[cand[:, j]]).sum(1))
    bad = np.clip(-w.min(1), 0, None) + dpl * 10; u = bad < best; best[u] = bad[u]; fm[u] = cand[u, j]
L = np.where(best < 1e-3, lab[fm], 3)                 # new cut faces (the top) -> black
L = np.where(L == 2, 2, 3)   # test piece: letters light grey, everything else black
print("size", np.round(t.extents, 1), "watertight", t.is_watertight, "faces", len(L), {k: round(float((L == k).mean()), 3) for k in range(4)})
PAL = ["#E72F1D", "#50545b", "#9a9ea6", "#0b0c0f"]
t.export(f"{O}/cortex_afus_v18_texttest.stl")
bar.write_painted_3mf(t, L, PAL, f"{O}/cortex_afus_v18_texttest_color_u1.3mf", "cortex_afus_v18_texttest")
D = "designs/cortex_afus/v018_test"
m = t.copy(); m.apply_transform(trimesh.transformations.rotation_matrix(np.radians(20), [0, 0, 1]))
bar.write_color_glb(m, L, PAL, f"{O}/v18_texttest.glb")
print(json.load(urllib.request.urlopen(urllib.request.Request("http://render:8000/render", json.dumps({"src": f"{D}/v18_texttest.glb", "out": f"{D}/v18_texttest.png", "view_from": "+y", "samples": 64}).encode(), {"Content-Type": "application/json"}), timeout=600))["ok"])
