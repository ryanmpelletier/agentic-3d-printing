import numpy as np, trimesh, manifold3d as mf
from matplotlib.path import Path as MP
b = trimesh.load('/exports/designs/.dev/c6c/afus_base.stl')
M = mf.Manifold(mf.Mesh(vert_properties=np.asarray(b.vertices, np.float32), tri_verts=np.asarray(b.faces, np.uint32)))
a = np.radians(270); Rm = np.array([[np.cos(a), -np.sin(a)], [np.sin(a), np.cos(a)]])
def area(p): x, y = p[:, 0], p[:, 1]; return 0.5 * (x @ np.roll(y, -1) - y @ np.roll(x, -1))
for marg in (0, 3):
    h = 61.9 + marg; e = np.linspace(-h, h, 120)
    edge = np.r_[np.c_[e, -h + 0 * e], np.c_[e, h + 0 * e], np.c_[-h + 0 * e, e], np.c_[h + 0 * e, e]] @ Rm.T
    for z in (28.5, 31, 34, 38, 45):
        outer = [np.asarray(p) for p in M.slice(z).to_polygons() if len(p) > 2 and area(np.asarray(p)) > 0]
        ins = np.zeros(len(edge), bool)
        for p in outer: ins |= MP(p).contains_points(edge)
        ang = np.degrees(np.arctan2(edge[~ins, 1], edge[~ins, 0])).round()
        print(f'tray edge +{marg} mm, z {z}: {ins.mean():.0%} inside the outer wall', '' if ins.all() else f'outside near angles {sorted(set((ang // 15 * 15).astype(int).tolist()))}')
