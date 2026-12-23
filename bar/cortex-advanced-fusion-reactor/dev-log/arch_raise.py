import sys, os, trimesh, numpy as np
R = trimesh.transformations.rotation_matrix
raise_mm = float(sys.argv[1]) if len(sys.argv) > 1 else 15.0
cuts = [82.0, 101.5]                      # straight vertical cable runs (assembled z)
a = trimesh.load('/exports/designs/cortex_afus/v012_test/cortex_afus_v12_arch.stl')
T = R(np.pi, [1, 0, 0]); a2 = a.copy(); a2.apply_transform(T)
T = trimesh.transformations.translation_matrix([0, 0, 73.24 - a2.bounds[0][2]]) @ T
a.apply_transform(T)
# which faces straddle each cut (they get stretched) - should be near-vertical cable walls only
v = a.vertices.copy(); L = raise_mm / len(cuts)
for z in cuts:
    tri = a.vertices[a.faces][:, :, 2]; st = (tri.min(1) < z) & (tri.max(1) > z)
    print(f'cut {z}: {st.sum()} faces straddle, max |normal z| {np.abs(a.face_normals[st, 2]).max():.3f}')
    v[a.vertices[:, 2] > z, 2] += L
out = trimesh.Trimesh(v, a.faces, process=False)
print('assembled z', np.round(out.bounds[:, 2], 2), 'watertight', out.is_watertight, 'vol', round(out.volume / 1000, 2))
s = out.section(plane_origin=[0, 0, 0], plane_normal=[1, 0, 0]); P = np.vstack(s.discrete); P = P[np.abs(P[:, 1]) < 2]
print('underside on axis', np.unique(P[:, 2].round(1)))
out.export('/exports/designs/.dev/arch_raised_assembled.stl')
out.apply_transform(np.linalg.inv(T)); out.apply_translation([0, 0, -out.bounds[0][2]])
d = '/exports/designs/cortex_afus/v014_test'; os.makedirs(d, exist_ok=True)
f = f'{d}/cortex_afus_v14_arch_raise{int(raise_mm)}.stl'; out.export(f)
m = trimesh.load(f); print('reloaded watertight', m.is_watertight, 'bodies', len(m.split()), 'size', np.round(m.bounds[1] - m.bounds[0], 1))
