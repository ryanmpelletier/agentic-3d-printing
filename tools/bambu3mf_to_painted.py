# Convert a Bambu Studio painted 3MF (one painted object, N placed copies) to our painted 3MF (bar.write_painted_3mf).
# Usage (ai3d-studio-1): python bambu3mf_to_painted.py IN.3mf OUT.3mf "#c1,#c2,#c3,#c4" [scale]
# env N=<count> PITCH=<mm> COLS=<n>: ignore the designer's placement and lay N copies out on a grid
import sys, re, zipfile, numpy as np, trimesh
sys.path.insert(0, "/app"); import bar
from scipy.spatial import cKDTree
src, out, cols = sys.argv[1], sys.argv[2], sys.argv[3].split(","); sc = float(sys.argv[4]) if len(sys.argv) > 4 else 1.0
z = zipfile.ZipFile(src)
obj = z.read("3D/Objects/object_1.model").decode()
V = np.array(re.findall(r'<vertex x="([^"]+)" y="([^"]+)" z="([^"]+)"', obj), float)
tri = re.findall(r'<triangle v1="(\d+)" v2="(\d+)" v3="(\d+)"([^/]*)/>', obj)
F = np.array([[int(a), int(b), int(c)] for a, b, c, _ in tri])
SIMPLE = {"": 0, "4": 0, "8": 1, "0C": 2, "1C": 3}          # state 1..4 -> slot index 0..3 (unpainted = slot 1)
lab = np.full(len(F), -1)
for i, (_, _, _, rest) in enumerate(tri):
    m = re.search(r'paint_color="([^"]*)"', rest); code = m.group(1) if m else ""
    if code in SIMPLE: lab[i] = SIMPLE[code]
mesh = trimesh.Trimesh(V, F, process=False)
bad = lab < 0; print("faces", len(F), "subdivided (filled from neighbours)", int(bad.sum()))
if bad.any():
    c = mesh.triangles_center; lab[bad] = lab[~bad][cKDTree(c[~bad]).query(c[bad])[1]]
top = z.read("3D/3dmodel.model").decode()
items = re.findall(r'<item objectid="\d+"[^>]*transform="([^"]+)"', top)
import os
N = int(os.environ.get("N", 0))
if N:
    P = float(os.environ.get("PITCH", 25)); C = int(os.environ.get("COLS", 5))
    items = ["1 0 0 0 1 0 0 0 1 %f %f 0" % ((i % C) * P, (i // C) * P) for i in range(N)]
meshes, labs = [], []
for t in items:
    a = np.array(t.split(), float); M = np.eye(4); M[:3, :3] = a[:9].reshape(3, 3).T; M[:3, 3] = a[9:]
    m = mesh.copy(); m.apply_transform(M); m.apply_scale(sc); meshes.append(m); labs.append(lab)
allm = trimesh.util.concatenate(meshes); allm.apply_translation([0, 0, -allm.bounds[0][2]])
L = np.concatenate(labs)
print("copies", len(items), "plate extents", allm.extents.round(2), "per-copy", meshes[0].extents.round(2), "faces per slot", np.bincount(L, minlength=4))
bar.write_painted_3mf(allm, L, cols, out, "hen")
