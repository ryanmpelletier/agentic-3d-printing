import sys; sys.path.insert(0, "/app")
import bar, trimesh, numpy as np
D = "/exports/designs/.dev/afus_ports"
disc = trimesh.creation.cylinder(radius=95.25 / 2, height=3.0, sections=96); disc.apply_translation([0, 0, 1.5])
for t in "AB":
    b = trimesh.load(f"{D}/mock_{t}_base.stl")
    sw = trimesh.creation.box([3, 3, 4]); sw.apply_translation([13, -45, 11])          # A's lever, seen in its pocket
    items = [(b, "#e8893f"), (disc, "#2b2b2b")] + ([(sw, "#f2f2f2")] if t == "A" else [])
    bar.render_meshes(items, f"{D}/bottom_{t}.png", force=True, direction="front", azimuth=180, elevation=-70)
