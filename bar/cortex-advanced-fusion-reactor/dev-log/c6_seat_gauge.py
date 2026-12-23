import sys; sys.path.insert(0, "/app")
import numpy as np, trimesh, manifold3d as mf, bar
O = '/exports/designs/cortex_afus_6in/v004_test/seat_gauge'
H, RI, RO, RF, TF = 55.0, 32.75, 36.75, 55.0, 3.0
cyl = lambda r, h: mf.Manifold.cylinder(h, r, r, 192)
g = (cyl(RO, H) - cyl(RI, H + 2).translate((0, 0, -1)))
foot = cyl(RF, TF) - cyl(RI, TF + 2).translate((0, 0, -1))
g = g + foot
notch = mf.Manifold.cube((15, 80, 12)).translate((-7.5, 0, -1))   # cable exit, +Y side
g = g - notch
mm = g.to_mesh(); t = trimesh.Trimesh(np.asarray(mm.vert_properties)[:, :3], np.asarray(mm.tri_verts))
print('watertight', t.is_watertight, 'size', np.round(t.extents, 1), 'vol cm3', round(t.volume/1000, 1))
t.export(f'{O}/cortex_afus_6in_seat_gauge.stl')
bar.write_painted_3mf(t, np.full(len(t.faces), 2), ["#E72F1D", "#E2DEDB", "#8C9099", "#080A0D"], f'{O}/cortex_afus_6in_seat_gauge_lgrey.3mf', 'cortex_afus_6in_seat_gauge')
