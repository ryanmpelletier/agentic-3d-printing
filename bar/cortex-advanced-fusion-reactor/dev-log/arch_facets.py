import trimesh, numpy as np
m = trimesh.load('/exports/designs/.dev/arch_raised_assembled.stl')
cen = np.array([0, 0, 108.0])  # roughly the hoop centre
out = []
for i, f in enumerate(m.facets):
    A = m.area_faces[f].sum()
    if A < 40: continue
    n = m.facets_normal[i]; c = m.triangles_center[f].mean(0)
    r = c - cen; r /= np.linalg.norm(r)
    if n @ r < 0.5: continue
    out.append((round(A, 1), np.round(c, 1), np.round(n, 2)))
out.sort(key=lambda t: (t[1][2]))
for o in out: print(o)
print(len(out))
