# 6" arch: the 3" v16 slot cut (3 slots per raised block panel) scaled to the 6" model. No cable raise (see notes).
import sys, os, json, trimesh, numpy as np, manifold3d as mf
R = trimesh.transformations.rotation_matrix
S3, P3, S6, P6 = 1.332340250776206, 14.0, 1.332340250776206 * 78.2 / 40.1, 28.0; K = S6 / S3
SW, SL, GAP, DEP = 2.0 * K, 5.6 * K, 1.5 * K, 1.2
a = trimesh.load('/exports/designs/.dev/c6b/afus_arch.stl')
T = R(np.pi, [1, 0, 0]); a.apply_transform(T); T = trimesh.transformations.translation_matrix([0, 0, 143.21 - a.bounds[0][2]]) @ T
m = trimesh.load('/exports/designs/.dev/c6b/afus_arch.stl'); m.apply_transform(T)
fc, A = m.triangles_center, m.area_faces
def unraise15(z): return z - 7.5 if z < 109 else z - 15          # 3" +15 seeds -> unraised 3" z
def to6(p): p = np.array(p, float); return np.r_[p[:2] * K, (unraise15(p[2]) - P3) * K + P6]
seeds = [(to6((-1.1, -53.6, 98.1)), (0, -1, 0)), (to6((-0.1, -46.4, 133.9)), (0, -0.87, 0.5)), (to6((-3.6, -26.6, 153.4)), (-0.01, -0.5, 0.87))]
def fit(c, n):
    ok = (np.linalg.norm(fc - c, axis=1) < 16 * K) & (m.face_normals @ n > 0.97)
    if ok.sum() < 5: return None
    off = (fc[ok] - c) @ n
    h, e = np.histogram(off, bins=np.arange(-6 * K, 3 * K, 0.25 * K), weights=A[ok])
    if not (h > 10 * K * K).any(): return None
    top = e[np.nonzero(h > 10 * K * K)[0].max()]; sel = ok.copy(); sel[ok] = np.abs(off - (top + 0.125 * K)) < 0.3 * K
    n = np.average(m.face_normals[sel], axis=0, weights=A[sel]); n /= np.linalg.norm(n)
    c2 = c + np.median((fc[sel] - c) @ n) * n
    u = np.cross([0, 0, 1], n); u /= np.linalg.norm(u); v = np.cross(n, u)
    P = m.vertices[np.unique(m.faces[sel])]; pu, pv = (P - c2) @ u, (P - c2) @ v
    ctr = c2 + u * (pu.min() + pu.max()) / 2 + v * (pv.min() + pv.max()) / 2
    return ctr, u, v, n, np.ptp(pu), np.ptp(pv), A[sel].sum()
M = mf.Manifold(mf.Mesh(vert_properties=np.asarray(m.vertices, np.float32), tri_verts=np.asarray(m.faces, np.uint32)))
cuts, rep, panels = [], [], []
for k in range(3):
    Rk = R(np.radians(120 * k), [0, 0, 1])[:3, :3]
    for c, n in seeds:
        r = fit(Rk @ c, Rk @ (np.array(n, float) / np.linalg.norm(n)))
        if r is None: rep.append((k, 'NOT FOUND')); continue
        ctr, u, v, n2, w, h, area = r
        rep.append((k, np.round(ctr, 1).tolist(), round(w, 1), round(h, 1), round(area, 0)))
        panels.append(dict(c=ctr.tolist(), u=u.tolist(), v=v.tolist(), n=n2.tolist(), w=float(w), h=float(h)))
        sl = min(SL, h - 2.4 * K)
        T4 = np.eye(4); T4[:3, 0], T4[:3, 1], T4[:3, 2], T4[:3, 3] = u, v, n2, ctr
        for j in (-1, 0, 1):
            box = mf.Manifold.cube((SW, sl, DEP + 1.0), center=True).translate((j * (SW + GAP), 0, (1.0 - DEP) / 2))
            cuts.append(box.transform(np.asarray(T4[:3, :4])))
for r in rep: print(r)
json.dump(panels, open('/exports/designs/.dev/c6_arch_panels.json', 'w'))
M = M - mf.Manifold.batch_boolean(cuts, mf.OpType.Add)
mm = M.to_mesh(); out = trimesh.Trimesh(np.asarray(mm.vert_properties)[:, :3], np.asarray(mm.tri_verts), process=False)
print('watertight', out.is_watertight, 'vol', round(out.volume / 1000, 2), 'panels', len(panels))
out.export('/exports/designs/.dev/c6_arch_slots_assembled.stl')
