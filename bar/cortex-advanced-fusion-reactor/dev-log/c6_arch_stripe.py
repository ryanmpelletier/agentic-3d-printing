# v20 arch = v19 arch + one black stripe across one side of the red crown ring (user's photo request)
import sys, json, os, urllib.request, numpy as np, trimesh
from scipy.spatial import cKDTree
sys.path.insert(0, "/app"); import bar
OUT = "/exports/designs/cortex_afus_6in/v005_test"; K = 78.2 / 40.1; os.makedirs(OUT, exist_ok=True)
SIDE = float(os.environ.get("SIDE", -150)); W = float(os.environ.get("W", 2.5)) * K; TILT = float(os.environ.get("TILT", 0)); SHIFT = float(os.environ.get("SHIFT", 0))
a = trimesh.load("/exports/designs/.dev/c6_arch5_assembled.stl")
L = np.load(f"{OUT}/.labels_arch_u1.npy")
RED, BLK = 0, 3
n = np.r_[np.cos(np.radians(SIDE)), np.sin(np.radians(SIDE)), 0]          # outward normal of the chosen hex side
t = np.r_[-n[1], n[0], 0]                                                 # along the side
d = np.cos(np.radians(TILT)) * t + np.sin(np.radians(TILT)) * n            # stripe plane normal (TILT 0 = stripe square across the ring)
o = SHIFT * t + 9.5 * K * n                                                    # pivot at the middle of the ring side
def split(m, normal, origin):
    v1, f1 = trimesh.intersections.slice_faces_plane(m.vertices, m.faces, normal, origin)[:2]
    v2, f2 = trimesh.intersections.slice_faces_plane(m.vertices, m.faces, -normal, origin)[:2]
    out = trimesh.Trimesh(np.r_[v1, v2], np.r_[f1, f2 + len(v1)], process=False); out.merge_vertices(digits_vertex=4); out.remove_unreferenced_vertices()
    return out
# cut only the crown top (keeps the rest of the arch untouched), then stitch T-junctions where the cut meets uncut faces
cc0 = a.triangles_center; rr0 = np.linalg.norm(cc0[:, :2], axis=1); ZC = cc0[(L == RED) & (rr0 < 19 * K), 2].min() - 1.5 * K; print("crown cut above z", round(ZC, 2))
R = (cc0[:, 2] > ZC) & (rr0 < 19 * K)
reg = a.submesh([np.flatnonzero(R)], append=True); rest = a.submesh([np.flatnonzero(~R)], append=True)
reg = split(split(reg, d, o + d * W / 2), d, o - d * W / 2)
m = trimesh.Trimesh(np.r_[reg.vertices, rest.vertices], np.r_[reg.faces, rest.faces + len(reg.vertices)], process=False)
m.merge_vertices(digits_vertex=4); m.update_faces(m.nondegenerate_faces()); m.remove_unreferenced_vertices()
for it in range(4):
    e = m.edges_sorted; u, cnt = np.unique(e, axis=0, return_counts=True); single = {tuple(x) for x in u[cnt == 1]}
    if not single: break
    V = m.vertices; sv = np.unique(np.array(list(single)).ravel()); F = []; changed = 0
    for f in m.faces:
        done = False
        for k in range(3):
            a0, b0, c0 = f[k], f[(k + 1) % 3], f[(k + 2) % 3]
            if tuple(sorted((a0, b0))) not in single: continue
            ab = V[b0] - V[a0]; L2 = ab @ ab; tt = ((V[sv] - V[a0]) @ ab) / L2
            dist = np.linalg.norm(V[a0] + np.outer(tt, ab) - V[sv], axis=1)
            on = sv[(tt > 1e-6) & (tt < 1 - 1e-6) & (dist < 1e-3)]
            if len(on) == 0: continue
            chain = [a0] + list(on[np.argsort(((V[on] - V[a0]) @ ab))]) + [b0]
            F += [[chain[j], chain[j + 1], c0] for j in range(len(chain) - 1)]; done = True; changed += 1; break
        if not done: F.append(list(f))
    m = trimesh.Trimesh(V, np.array(F), process=False); print("stitched", changed)
print("watertight", m.is_watertight)
print("faces", len(a.faces), "->", len(m.faces), "watertight", m.is_watertight, "volume", round(a.volume, 1), round(m.volume, 1))
# carry labels: each new face lies inside one old face
c = m.triangles_center; T = a.triangles; _, cand = cKDTree(a.triangles_center).query(c, k=16); best = np.full(len(c), np.inf); fm = np.zeros(len(c), int)
for j in range(cand.shape[1]):
    tri = T[cand[:, j]]; w = trimesh.triangles.points_to_barycentric(tri, c)
    bad = np.clip(-w.min(1), 0, None) + np.abs(((c - tri[:, 0]) * a.face_normals[cand[:, j]]).sum(1)) * 10
    u = bad < best; best[u] = bad[u]; fm[u] = cand[u, j]
print("label map worst", round(float(best.max()), 5))
lab = L[fm].copy()
s = (lab == RED) & (np.abs((c - o) @ d) < W / 2) & (c @ n > 5 * K) & (c[:, 2] > ZC)
lab[s] = BLK; print("stripe faces", s.sum())
PAL = ["#E72F1D", "#50545b", "#9a9ea6", "#0b0c0f"]
np.save(f"{OUT}/.labels_arch_u1.npy", lab); m.export(f"{OUT}/cortex_afus_6in_v5_arch.stl")
ap = m.copy(); ap.apply_transform(trimesh.transformations.rotation_matrix(np.pi, [1, 0, 0])); ap.apply_translation([0, 0, -ap.bounds[0][2]])
bar.write_painted_3mf(ap, lab, PAL, f"{OUT}/cortex_afus_6in_v5_arch_color_u1.3mf", "cortex_afus_6in_v5_arch")
def shoot(mesh, name, M):
    mm = mesh.copy(); mm.apply_transform(M); bar.write_color_glb(mm, lab, PAL, f"{OUT}/{name}.glb")
    job = {"src": f"designs/cortex_afus_6in/v005_test/{name}.glb", "out": f"designs/cortex_afus_6in/v005_test/{name}.png", "view_from": "+y", "samples": 64}
    print(name, json.load(urllib.request.urlopen(urllib.request.Request("http://render:8000/render", json.dumps(job).encode(), {"Content-Type": "application/json"}), timeout=600))["ok"])
Rz = lambda deg: trimesh.transformations.rotation_matrix(np.radians(deg), [0, 0, 1])
shoot(m, "c6v5_arch", Rz(20))
top = m.copy(); top.apply_translation(-np.r_[0, 0, ZC + 3 * K])
shoot(top, "c6v5_crown_top", trimesh.transformations.rotation_matrix(-np.pi / 2, [1, 0, 0]))
