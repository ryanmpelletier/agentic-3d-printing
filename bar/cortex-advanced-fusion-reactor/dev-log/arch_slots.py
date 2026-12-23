# v15 arch: the +15 arch with three slots cut into each block's raised panel (like the game texture)
import sys, os, trimesh, numpy as np, manifold3d as mf
R = trimesh.transformations.rotation_matrix
RAISE = float(sys.argv[1]) if len(sys.argv) > 1 else 15.0
TAG = sys.argv[2] if len(sys.argv) > 2 else 'v015'
SW, SL, GAP, DEP = 2.0, 5.6, 1.5, 0.8
m = trimesh.load('/exports/designs/.dev/arch_raised_assembled.stl')
fc, A = m.triangles_center, m.area_faces
dz = 15.0 - RAISE
seeds = [((-1.1, -53.6, 98.1 - dz / 2), (0, -1, 0)), ((-0.1, -46.4, 133.9 - dz), (0, -0.87, 0.5)), ((-3.6, -26.6, 153.4 - dz), (-0.01, -0.5, 0.87))]
def fit(c, n):
    ok = (np.linalg.norm(fc - c, axis=1) < 16) & (m.face_normals @ n > 0.97)
    if ok.sum() < 5: return None
    off = (fc[ok] - c) @ n
    h, e = np.histogram(off, bins=np.arange(-6, 3, 0.25), weights=A[ok])
    if not (h > 10).any(): return None
    top = e[np.nonzero(h > 10)[0].max()]; sel = ok.copy(); sel[ok] = np.abs(off - (top + 0.125)) < 0.3
    n = np.average(m.face_normals[sel], axis=0, weights=A[sel]); n /= np.linalg.norm(n)
    c2 = c + np.median((fc[sel] - c) @ n) * n
    u = np.cross([0, 0, 1], n); u /= np.linalg.norm(u); v = np.cross(n, u)
    P = m.vertices[np.unique(m.faces[sel])]; pu, pv = (P - c2) @ u, (P - c2) @ v
    ctr = c2 + u * (pu.min() + pu.max()) / 2 + v * (pv.min() + pv.max()) / 2
    return ctr, u, v, n, np.ptp(np.asarray(pu)), np.ptp(np.asarray(pv)), A[sel].sum()
M = mf.Manifold(mf.Mesh(vert_properties=np.asarray(m.vertices, np.float32), tri_verts=np.asarray(m.faces, np.uint32)))
cut = None; rep = []; panels = []
for k in range(3):
    Rk = R(np.radians(120 * k), [0, 0, 1])[:3, :3]
    for c, n in seeds:
        r = fit(Rk @ np.array(c), Rk @ (np.array(n, float) / np.linalg.norm(n)))
        if r is None: rep.append((k, 'NOT FOUND')); continue
        ctr, u, v, n2, w, h, area = r
        rep.append((k, np.round(ctr, 1).tolist(), round(w, 1), round(h, 1), round(area, 0)))
        panels.append(dict(c=ctr.tolist(), u=u.tolist(), v=v.tolist(), n=n2.tolist(), w=float(w), h=float(h)))
        sl = min(SL, h - 2.4)
        for j in (-1, 0, 1):
            box = mf.Manifold.cube((SW, sl, DEP + 1.0), center=True).translate((j * (SW + GAP), 0, (1.0 - DEP) / 2 + 0.0))
            # box spans n from -DEP to +1.0 around the panel surface
            box = box.translate((0, 0, -0.0))
            T = np.eye(4); T[:3, 0], T[:3, 1], T[:3, 2], T[:3, 3] = u, v, n2, ctr
            b = box.transform(T[:3, :4].tolist() if False else np.asarray(T[:3, :4]))
            cut = b if cut is None else cut + b
for r in rep: print(r)
import json
json.dump(panels, open(f'/exports/designs/.dev/arch_panels_{TAG}.json', 'w'))
M = M - cut
mm = M.to_mesh(); out = trimesh.Trimesh(np.asarray(mm.vert_properties)[:, :3], np.asarray(mm.tri_verts), process=False)
print('watertight', out.is_watertight, 'vol', round(out.volume / 1000, 2))
out.export('/exports/designs/.dev/arch_slots_assembled.stl')
# back to print orientation (same transform as arch_raise.py)
a = trimesh.load('/exports/designs/cortex_afus/v012_test/cortex_afus_v12_arch.stl')
T = R(np.pi, [1, 0, 0]); a.apply_transform(T); T = trimesh.transformations.translation_matrix([0, 0, 73.24 - a.bounds[0][2]]) @ T
out.apply_transform(np.linalg.inv(T)); out.apply_translation([0, 0, -out.bounds[0][2]])
d = f'/exports/designs/cortex_afus/{TAG}_test'; os.makedirs(d, exist_ok=True)
f = f'{d}/cortex_afus_{TAG.replace("v0", "v")}_arch.stl'; out.export(f)
g = trimesh.load(f); print('reloaded watertight', g.is_watertight, 'bodies', len(g.split()), 'size', np.round(g.bounds[1] - g.bounds[0], 1))
