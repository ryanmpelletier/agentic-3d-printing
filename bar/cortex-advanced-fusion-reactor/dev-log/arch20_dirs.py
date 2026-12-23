import numpy as np, trimesh, collections
m = trimesh.load("/exports/designs/cortex_afus/v020_test/cortex_afus_v20_arch.stl", process=False); lab = np.load("/exports/designs/cortex_afus/v020_test/.labels_arch_u1.npy")
c = m.triangles_center; r = np.linalg.norm(c[:, :2], axis=1)
s = (lab == 2) & (r > 18) & (r < 30)
ang = np.degrees(np.arctan2(c[s, 1], c[s, 0])); print(collections.Counter((ang // 15 * 15).astype(int)).most_common(10))
for a0 in (-90, 30, 150):
    sel = (np.abs(((np.degrees(np.arctan2(c[:, 1], c[:, 0])) - a0 + 180) % 360) - 180) < 20) & (r > 30)
    print(a0, "far reach r", r[sel].max().round(1) if sel.any() else None, "min z", c[sel, 2].min().round(1) if sel.any() else None)
