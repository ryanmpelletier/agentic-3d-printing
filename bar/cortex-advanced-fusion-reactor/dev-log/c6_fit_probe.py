import numpy as np, trimesh, manifold3d as mf
b = trimesh.load('/exports/designs/cortex_afus_6in/v004_test/cortex_afus_6in_v4_base.stl')
M = mf.Manifold(mf.Mesh(vert_properties=np.asarray(b.vertices, np.float32), tri_verts=np.asarray(b.faces, np.uint32)))
for zc in (36, 40, 45):
    c = M ^ mf.Manifold.cube((400, 400, zc)).translate((-200, -200, 0))
    parts = c.decompose()
    info = sorted([(round(p.volume() / 1000, 1), np.round(np.asarray(p.bounding_box()), 1).tolist()) for p in parts], reverse=True)
    print(zc, len(parts), info[:8])
