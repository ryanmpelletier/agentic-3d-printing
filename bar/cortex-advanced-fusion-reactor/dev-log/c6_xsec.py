import numpy as np, trimesh, matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
b = trimesh.load('/exports/designs/.dev/c6c/afus_base.stl')
fig, ax = plt.subplots(1, 2, figsize=(16, 7))
for a_, ang in zip(ax, (0, 90)):
    n = np.array([np.cos(np.radians(ang)), np.sin(np.radians(ang)), 0])
    s = b.section(plane_origin=[0, 0, 0], plane_normal=n)
    u = np.cross([0, 0, 1], n)
    for L in s.discrete: a_.plot(L @ u, L[:, 2], 'k-', lw=0.6)
    a_.add_patch(plt.Circle((0, 183.9), 76.2, fill=False, color='orange'))
    a_.axhline(37, color='r', ls='--', lw=0.8); a_.axhline(28, color='b', ls=':', lw=0.8)
    a_.set_aspect('equal'); a_.set_title(f'section normal {ang} deg (red = 37 mm needed, blue = platform top)'); a_.grid(alpha=.3)
plt.tight_layout(); plt.savefig('/exports/designs/cortex_afus_6in/v002_test/c6_xsec.png', dpi=90)
