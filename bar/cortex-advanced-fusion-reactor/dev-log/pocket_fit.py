import sys; sys.path.insert(0, "/app")
import trimesh, numpy as np, manifold3d as mf
b = trimesh.load("/exports/designs/.dev/afus_ports/afus_base.stl")
base = mf.Manifold(mf.Mesh(vert_properties=np.asarray(b.vertices, np.float32), tri_verts=np.asarray(b.faces, np.uint32)))
def area(P):
    P = np.asarray(P); return 0.5 * np.sum(P[:, 0] * np.roll(P[:, 1], -1) - np.roll(P[:, 0], -1) * P[:, 1])
outer = {}
for z in (1, 4, 7, 10, 13):
    polys = [p for p in base.slice(z).to_polygons() if area(p) > 0]
    outer[z] = mf.CrossSection(polys, mf.FillRule.Positive) if polys else None
def rect(ang, r0, r1, w):
    a = np.radians(ang); u = np.array([np.cos(a), np.sin(a)]); v = np.array([-u[1], u[0]])
    pts = [u * r0 - v * w / 2, u * r1 - v * w / 2, u * r1 + v * w / 2, u * r0 + v * w / 2]
    return mf.CrossSection([[tuple(p) for p in pts]])
best = []
for ang in range(180, 361, 5):
    for r0, r1, w in ((49, 59, 18),):
        bad = sum((rect(ang, r0 - 2.5, r1 + 2.5, w + 5) - outer[z]).area() for z in outer if outer[z] is not None)
        best.append((round(bad, 1), ang))
print(sorted(best)[:12])
