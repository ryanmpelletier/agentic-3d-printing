import trimesh, numpy as np
from matplotlib.path import Path
b = trimesh.load("/exports/designs/.dev/v11/afus_base.stl")
pts = np.array([[0, 0], [0, -20], [15, 15], [-20, 5], [0, 25], [-25, -25]])
print("pts", pts.tolist())
for z in np.arange(2.25, 50, 0.5):
    s = b.section(plane_origin=[0, 0, z], plane_normal=[0, 0, 1])
    par = np.zeros(len(pts), int)
    if s is not None:
        for e in s.discrete: par += Path(e[:, :2]).contains_points(pts)
    print(z, "".join("#" if p % 2 else "." for p in par))
