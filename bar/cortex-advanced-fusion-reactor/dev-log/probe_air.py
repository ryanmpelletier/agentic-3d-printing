import trimesh, numpy as np
from matplotlib.path import Path
a = trimesh.load("/exports/designs/.dev/v11/afus_inside_space.stl")
b = trimesh.load("/exports/designs/.dev/v11/afus_base.stl")
pts = np.array([[0, 0], [0, -20], [15, 15], [-20, 5], [0, 25], [-25, -25], [30, 0]])
def par(m, z):
    s = m.section(plane_origin=[0, 0, z], plane_normal=[0, 0, 1]); p = np.zeros(len(pts), int)
    if s is not None:
        for e in s.discrete: p += Path(e[:, :2]).contains_points(pts)
    return p % 2
for z in (8, 11, 13.5, 16, 18, 20, 24, 28):
    pa, pb = par(a, z), par(b, z)
    print(z, "".join("I" if x else ("#" if y else ".") for x, y in zip(pa, pb)))
