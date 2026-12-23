src = open("/exports/designs/.dev/ports_mock.py").read().split("OR = ")[0]
exec(src)
import json, urllib.request
from PIL import Image
cols = ["#ff0000", "#00ff00", "#0080ff", "#ffff00", "#ff00ff", "#00ffff", "#ff8000", "#ffffff"]
pts = [(45, -45, 10), (55, -30, 10), (35, -52, 8), (60, -15, 10), (40, -40, 20), (25, -50, 15), (50, -40, 5), (30, -45, 25)]
items = [(T(baseB), "#55585d")] + parts + swB
for p, c in zip(pts, cols):
    s = trimesh.creation.icosphere(radius=2.0); s.apply_translation(p); items.append((s, c))
pal = []; labels = []
for m, c in items:
    if c not in pal: pal.append(c)
    labels += [pal.index(c)] * len(m.faces)
bar.write_color_glb(trimesh.util.concatenate([m for m, _ in items]), np.array(labels), pal, f"{D}/mark.glb")
job = {"src": "designs/.dev/afus_ports/mark.glb", "out": "designs/.dev/afus_ports/mark.png", "view_from": "-y", "samples": 32}
print(json.load(urllib.request.urlopen(urllib.request.Request("http://render:8000/render", json.dumps(job).encode(), {"Content-Type": "application/json"}), timeout=600)))
Image.open(f"{D}/mark.png").crop((330, 420, 980, 820)).resize((975, 600)).save(f"{D}/mark_zoom.png")
