exec(open('/exports/designs/.dev/c6_rot_scan.py').read().split("for deg in range")[0])
for deg in (0, 10, 21, 25, 30, 66, 72, 78, 90):
    th = np.radians(deg); s = []
    for z in np.arange(1, 40, 2.0):
        h = hits(z, th); s.append(f"{int(z)}:{'/'.join(str(round(x)) for x in h)}")
    print(deg, ' '.join(s))
# X position on hose-box facet 350 (game facet ids from paint4 grouping are not available here) -> use the engraved v3 base: black cut faces near angle 30
nb = trimesh.load('/exports/designs/cortex_afus_6in/v003_test/cortex_afus_6in_v3_base.stl', process=False)
L = np.load('/exports/designs/cortex_afus_6in/v003_test/.labels_base_u1.npy')
c = nb.triangles_center; ang = np.degrees(np.arctan2(c[:, 1], c[:, 0])) % 360; rr = np.linalg.norm(c[:, :2], axis=1)
for a0, nm in ((30, 'X on hosebox'), (90, 'slots on buttress front')):
    m = (np.abs(ang - a0) < 12) & (L == 3) & (rr > 110) & (c[:, 2] < 60)
    print(nm, 'z', np.round(np.percentile(c[m, 2], [0, 100]), 1), 'r', np.round(np.percentile(rr[m], [0, 100]), 1), 'ang', np.round(np.percentile(ang[m], [0, 100]), 1))
m = (np.abs(ang - 30) < 12) & (rr > 115) & (c[:, 2] < 60) & (np.abs(nb.face_normals[:, :2] @ [np.cos(np.radians(30)), np.sin(np.radians(30))]) > 0.9)
print('hosebox front face z', np.round(np.percentile(c[m, 2], [0, 100]), 1))
