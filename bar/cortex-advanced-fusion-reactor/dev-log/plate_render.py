# Render the U1 plate as sliced: painted base (loaded slot colours) + prime tower + bed
import sys, json, re, zipfile, urllib.request; sys.path.insert(0, "/app")
import bar, trimesh, numpy as np
src = "/exports/designs/cortex_afus/v017_test/cortex_afus_v17_base_color_u1.3mf"
pal = ["#E72F1D", "#E2DEDB", "#8C9099", "#080A0D", "#2a2b2e"]          # slots 1-4, bed
m = zipfile.ZipFile(src).read("3D/3dmodel.model").decode()
V = np.array(re.findall(r'<vertex x="([^"]+)" y="([^"]+)" z="([^"]+)"', m), float)
code = {"4": 0, "8": 1, "0C": 2, "1C": 3}
T, L = [], []
for t in re.finditer(r'<triangle v1="(\d+)" v2="(\d+)" v3="(\d+)"(?: paint_color="([^"]*)")?', m):
    T.append([int(t[1]), int(t[2]), int(t[3])]); L.append(code.get(t[4], 0))
base = trimesh.Trimesh(V, np.array(T), process=False); lab = np.array(L)
c = (base.bounds[0] + base.bounds[1]) / 2
base.apply_translation([135.5 - c[0], 136 - c[1], -base.bounds[0][2]])
parts, labs = [base], [lab]
bed = trimesh.creation.box([270, 270, 2]); bed.apply_translation([135.5, 136, -1.01])
parts.append(bed); labs.append(np.full(len(bed.faces), 4))
H = 78.45; n = 40                                                     # tower: bands of all 4 colours
for i in range(n):
    s = trimesh.creation.box([30, 28, H / n]); s.apply_translation([30, 236, H / n * (i + .5)])
    parts.append(s); labs.append(np.full(len(s.faces), [2, 3, 0, 1][i % 4]))
mesh = trimesh.util.concatenate(parts); lab = np.concatenate(labs)
mesh.apply_translation([-135.5, -136, 0])
D = "designs/cortex_afus/v017_test"
for name, deg, view in (("plate_front", 200, "+y"), ("plate_back", 20, "+y")):
    mm = mesh.copy(); mm.apply_transform(trimesh.transformations.rotation_matrix(np.radians(deg), [0, 0, 1]))
    bar.write_color_glb(mm, lab, pal, f"/exports/{D}/{name}.glb")
    job = {"src": f"{D}/{name}.glb", "out": f"{D}/{name}.png", "view_from": view, "samples": 64}
    print(name, json.load(urllib.request.urlopen(urllib.request.Request("http://render:8000/render", json.dumps(job).encode(), {"Content-Type": "application/json"}), timeout=600))["ok"])
