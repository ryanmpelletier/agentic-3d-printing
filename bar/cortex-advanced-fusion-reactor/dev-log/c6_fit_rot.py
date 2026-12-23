import numpy as np, trimesh
O = '/exports/designs/cortex_afus_6in/v004_test/fit_test'
t = trimesh.load(f'{O}/cortex_afus_6in_v4_fittest.stl')
P = t.vertices[:, :2]; best = None
for a in np.arange(0, 120, 0.5):
    th = np.radians(a); R = np.array([[np.cos(th), -np.sin(th)], [np.sin(th), np.cos(th)]]); Q = P @ R.T
    e = np.ptp(Q, 0); s = e.max()
    if best is None or s < best[0]: best = (s, a, e)
print('best angle', best[1], 'extents', np.round(best[2], 1))
t.apply_transform(trimesh.transformations.rotation_matrix(np.radians(best[1]), [0, 0, 1]))
t.apply_translation(-t.bounds[0] * [0, 0, 1])
t.export(f'{O}/cortex_afus_6in_v4_fittest_bed.stl'); print(np.round(t.extents, 1))
