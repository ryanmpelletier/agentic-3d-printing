import sys, trimesh
for f in sys.argv[1:]:
    m = trimesh.load(f); print(f.split("/")[-1], "bodies", len(m.split(only_watertight=False)), "watertight", m.is_watertight)
