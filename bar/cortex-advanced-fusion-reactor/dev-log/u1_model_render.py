# Finished-model renders in the U1's loaded colours (base alone + assembled with arch and ball)
import sys, json, re, zipfile, urllib.request; sys.path.insert(0, "/app")
import bar, trimesh, numpy as np
R = trimesh.transformations.rotation_matrix
pal = ["#E72F1D", "#E2DEDB", "#8C9099", "#080A0D", "#ff6040"]
code = {"4": 0, "8": 1, "0C": 2, "1C": 3}
def load(p):
    m = zipfile.ZipFile(p).read("3D/3dmodel.model").decode()
    V = np.array(re.findall(r'<vertex x="([^"]+)" y="([^"]+)" z="([^"]+)"', m), float)
    T, L = [], []
    for t in re.finditer(r'<triangle v1="(\d+)" v2="(\d+)" v3="(\d+)"(?: paint_color="([^"]*)")?', m):
        T.append([int(t[1]), int(t[2]), int(t[3])]); L.append(code.get(t[4], 0))
    return trimesh.Trimesh(V, np.array(T), process=False), np.array(L)
d = "/exports/designs/cortex_afus/v017_test"
base, lb = load(f"{d}/cortex_afus_v17_base_color_u1.3mf")
arch, la = load(f"{d}/cortex_afus_v17_arch_color_u1.3mf")
# base back to the design frame (axis at x=y=0)
ref = trimesh.load("/exports/designs/.dev/v17c/afus_base.stl")
base.apply_translation(((ref.bounds[0] + ref.bounds[1]) / 2 - (base.bounds[0] + base.bounds[1]) / 2) * [1, 1, 0] + [0, 0, ref.bounds[0][2] - base.bounds[0][2]])
# arch: match the assembled reference
aref = trimesh.load("/exports/designs/.dev/arch_slots_assembled.stl")
arch.apply_transform(R(np.pi, [1, 0, 0]))
arch.apply_translation((aref.bounds[0] + aref.bounds[1]) / 2 - (arch.bounds[0] + arch.bounds[1]) / 2)
globe = trimesh.creation.icosphere(subdivisions=4, radius=38.1); globe.apply_translation([0, 0, 93.94 + 10])
D = "designs/cortex_afus/v017_test"
def shoot(mesh, lab, name, deg):
    m = mesh.copy(); m.apply_transform(R(np.radians(deg), [0, 0, 1]))
    bar.write_color_glb(m, lab, pal, f"/exports/{D}/{name}.glb")
    job = {"src": f"{D}/{name}.glb", "out": f"{D}/{name}.png", "view_from": "+y", "samples": 64}
    print(name, json.load(urllib.request.urlopen(urllib.request.Request("http://render:8000/render", json.dumps(job).encode(), {"Content-Type": "application/json"}), timeout=600))["ok"])
shoot(base, lb, "u1_base_front", 0)
shoot(base, lb, "u1_base_back", 180)
shoot(trimesh.util.concatenate([base, arch, globe]), np.r_[lb, la, np.full(len(globe.faces), 4)], "u1_assembled", 0)
