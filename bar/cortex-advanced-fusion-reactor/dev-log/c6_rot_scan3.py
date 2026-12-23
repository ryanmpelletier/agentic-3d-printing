import numpy as np, trimesh
nb = trimesh.load('/exports/designs/cortex_afus_6in/v003_test/cortex_afus_6in_v3_base.stl', process=False)
L = np.load('/exports/designs/cortex_afus_6in/v003_test/.labels_base_u1.npy')
c = nb.triangles_center; n = nb.face_normals
for a0, nm, rmin in ((90, 'buttress front', 128), (30, 'hosebox front', 112)):
    d = np.array([np.cos(np.radians(a0)), np.sin(np.radians(a0))]); t = np.array([-d[1], d[0]])
    ang = np.degrees(np.arctan2(c[:, 1], c[:, 0])) % 360
    face = (np.abs(ang - a0) < 15) & (c[:, :2] @ d > rmin) & (c[:, 2] < 45)
    flat = face & (n[:, :2] @ d > 0.97)
    print(nm, 'outer face: lateral', np.round(np.percentile(c[flat] @ np.r_[t, 0], [0, 100]), 1), 'z', np.round(np.percentile(c[flat, 2], [0, 100]), 1))
    blk = face & (L == 3) & (n[:, :2] @ d < 0.97)       # recess walls
    print(nm, 'recess: lateral', np.round(np.percentile(c[blk] @ np.r_[t, 0], [0, 100]), 1), 'z', np.round(np.percentile(c[blk, 2], [0, 100]), 1))
