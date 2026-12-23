import trimesh, numpy as np
m = trimesh.load('/exports/designs/.dev/arch_raised_assembled.stl')
fc = m.triangles_center; A = m.area_faces
seeds = [((-1.1, -53.6, 98.1), (0, -1, 0)), ((-0.1, -46.4, 133.9), (0, -0.87, 0.5)), ((-3.6, -26.6, 153.4), (-0.01, -0.5, 0.87))]
for c, n in seeds:
    c = np.array(c); n = np.array(n, float); n /= np.linalg.norm(n)
    ok = (np.linalg.norm(fc - c, axis=1) < 16) & (m.face_normals @ n > 0.97)
    off = (fc[ok] - c) @ n
    h, e = np.histogram(off, bins=np.arange(-6, 3, 0.25), weights=A[ok])
    print('offset histogram (area):', [(round(e[i], 2), round(h[i], 1)) for i in range(len(h)) if h[i] > 3])
    top = e[np.nonzero(h > 10)[0].max()]; sel = ok.copy(); sel[ok] = np.abs(off - (top + 0.125)) < 0.3
    c2 = c + np.median((fc[sel] - c) @ n) * n
    u = np.cross([0, 0, 1], n); u /= np.linalg.norm(u); v = np.cross(n, u)
    P = m.vertices[np.unique(m.faces[sel])]
    pu, pv = (P - c2) @ u, (P - c2) @ v
    print('  panel c', np.round(c2, 2), 'u', np.round([pu.min(), pu.max()], 2), 'v', np.round([pv.min(), pv.max()], 2), 'area', round(A[sel].sum(), 1))
