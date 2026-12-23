import trimesh, numpy as np, manifold3d as mf
R = trimesh.transformations.rotation_matrix
a = trimesh.load('/exports/designs/cortex_afus/v012_test/cortex_afus_v12_arch.stl')
a.apply_transform(R(np.pi, [1, 0, 0])); a.apply_translation([0, 0, 73.24 - a.bounds[0][2]])
M = mf.Manifold(mf.Mesh(vert_properties=np.asarray(a.vertices, np.float32), tri_verts=np.asarray(a.faces, np.uint32)))
for z in np.arange(99, 134, 1.0):
    cs = M.slice(z); polys = cs.to_polygons()
    comps = cs.decompose()
    info = [(round(c.area(), 1), tuple(np.round(np.mean(np.vstack(c.to_polygons()), 0), 1))) for c in comps]
    print(z, len(comps), round(cs.area(), 1), info)
