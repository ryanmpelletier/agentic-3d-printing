import numpy as np, trimesh, json, sys
R = trimesh.transformations.rotation_matrix
D = "/exports/designs/.dev/" + sys.argv[1]
b = trimesh.load(f"{D}/afus_base.stl"); a = trimesh.load(f"{D}/afus_arch.stl")
a.apply_transform(R(np.pi, [1, 0, 0])); a.apply_translation([0, 0, 143.21 - a.bounds[0][2]])
s = a.section(plane_origin=[0, 0, 0], plane_normal=[1, 0, 0]); P = np.vstack(s.discrete); P = P[np.abs(P[:, 1]) < 2]
under = P[:, 2].min(); cz = 183.9; top = cz + 76.2
print("assembled height", round(a.bounds[1][2], 1), "arch underside on axis", round(under, 1), "ball top", top, "gap", round(under - top, 1))
rim = b.bounds[1][2]; print("bowl rim top", round(rim, 1), "-> arch above rim", round(under - rim, 1), "ball top above rim", round(top - rim, 1))
# jack hole: probe along the hole axis at z 13.6
hx, hy = 121.5, -70.2; d = np.array([np.cos(np.radians(330)), np.sin(np.radians(330))])
from matplotlib.path import Path as MP
def solid(z, pts):
    sec = b.section(plane_origin=[0, 0, z], plane_normal=[0, 0, 1]); par = np.zeros(len(pts), bool)
    for L in sec.discrete: par ^= MP(L[:, :2]).contains_points(pts)
    return par
t = np.arange(0, 75, 1.0); line = np.array([hx, hy]) - t[:, None] * d
for z in (8.0, 13.6, 19.0):
    print("jack line z", z, "solid along inward path (0=outer face):", "".join("#" if v else "." for v in solid(z, line)))
# switch pocket: plate edge at 62.1+0.3 along 240 deg, look outward from edge
d2 = np.array([np.cos(np.radians(240)), np.sin(np.radians(240))]); t2 = np.arange(40, 140, 1.0); l2 = t2[:, None] * d2
for z in (3.0, 10.0, 18.0, 22.0):
    print("switch line z", z, "from r=40 outward:", "".join("#" if v else "." for v in solid(z, l2)))
