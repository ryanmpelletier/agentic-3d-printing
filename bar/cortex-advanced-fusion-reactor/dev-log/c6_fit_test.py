import sys; sys.path.insert(0, "/app")
import numpy as np, trimesh, manifold3d as mf, bar
O = '/exports/designs/cortex_afus_6in/v004_test/fit_test'
b = trimesh.load('/exports/designs/cortex_afus_6in/v004_test/cortex_afus_6in_v4_base.stl')
M = mf.Manifold(mf.Mesh(vert_properties=np.asarray(b.vertices, np.float32), tri_verts=np.asarray(b.faces, np.uint32)))
c = M ^ mf.Manifold.cube((400, 400, 42)).translate((-200, -200, 0))
print('bodies', len(c.decompose()))
mm = c.to_mesh(); t = trimesh.Trimesh(np.asarray(mm.vert_properties)[:, :3], np.asarray(mm.tri_verts))
print('watertight', t.is_watertight, 'size', np.round(t.extents, 1), 'vol cm3', round(t.volume / 1000, 1))
t.export(f'{O}/cortex_afus_6in_v4_fittest.stl')
bar.write_painted_3mf(t, np.ones(len(t.faces), int), ["#E72F1D", "#E2DEDB", "#8C9099", "#080A0D"], f'{O}/cortex_afus_6in_v4_fittest_white.3mf', 'cortex_afus_6in_v4_fittest')
