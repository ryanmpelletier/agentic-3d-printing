import sys, trimesh, numpy as np
for p in sys.argv[1:]:
    m = trimesh.load_mesh(p, process=False)
    m2 = trimesh.load_mesh(p)
    from trimesh.grouping import group_rows
    e = m2.edges_sorted
    g = group_rows(e, require_count=None)
    counts = np.bincount([len(x) for x in g])
    print(p, "faces", len(m2.faces), "wt", m2.is_watertight, "edge-use hist", counts.tolist())
    bad = [x for x in g if len(x) != 2]
    pts = np.array([m2.vertices[e[x[0]]].mean(0) for x in bad[:2000]]) if bad else None
    if pts is not None:
        print(" bad edges", len(bad), "bbox", pts.min(0).round(1), pts.max(0).round(1))
