import numpy as np, trimesh, matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
b = trimesh.load('/exports/designs/.dev/c6c/afus_base.stl')
a = np.radians(330); Rm = np.array([[np.cos(a), -np.sin(a)], [np.sin(a), np.cos(a)]])
sq = np.array([[-61.9, -61.9], [61.9, -61.9], [61.9, 61.9], [-61.9, 61.9], [-61.9, -61.9]]) @ Rm.T
fig, ax = plt.subplots(1, 4, figsize=(24, 6))
for a_, z in zip(ax, (50, 58, 60, 66)):
    for L in b.section(plane_origin=[0, 0, z], plane_normal=[0, 0, 1]).discrete: a_.fill(L[:, 0], L[:, 1], alpha=.3); a_.plot(L[:, 0], L[:, 1], 'k', lw=.5)
    a_.plot(sq[:, 0], sq[:, 1], 'r'); a_.set_aspect('equal'); a_.set_title(f'z {z}')
# vertical section through the flat region, along the tray's local y axis
n = Rm @ np.array([1.0, 0]); s = b.section(plane_origin=[0, 0, 0], plane_normal=np.r_[n, 0]); u = np.cross([0, 0, 1], np.r_[n, 0])
plt.savefig('/exports/designs/cortex_afus_6in/v002_test/c6_z59.png', dpi=70)
fig, a_ = plt.subplots(figsize=(10, 7))
for L in s.discrete: a_.plot(L @ u, L[:, 2], 'k', lw=.6)
a_.axhline(58.5, color='r', ls='--'); a_.set_aspect('equal'); a_.grid(alpha=.3); plt.savefig('/exports/designs/cortex_afus_6in/v002_test/c6_vsec_tray.png', dpi=80)
