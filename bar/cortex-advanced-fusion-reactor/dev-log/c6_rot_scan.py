import sys; sys.path.insert(0, "/app")
import numpy as np, trimesh, manifold3d as mf, bar, json
from scipy.spatial import cKDTree
b = trimesh.load('/exports/designs/.dev/c6d/afus_base.stl')
M = mf.Manifold(mf.Mesh(vert_properties=np.asarray(b.vertices, np.float32), tri_verts=np.asarray(b.faces, np.uint32)))
r = json.load(open("/exports/designs/cortex_afus/v010/recipe.json"))
pieces, meta = bar.load_unit(r["unit"]); pieces = bar.finalize(pieces); pieces, _ = bar.visible_pieces(pieces, set())
S = 1.332340250776206 * 78.2 / 40.1
GV, GF, off = [], [], 0
for q in pieces:
    if q.get("uv") is None or not len(q["tris"]): continue
    GV.append(q["verts"] * S); GF.append(q["tris"] + off); off += len(q["verts"])
GV, GF = np.concatenate(GV), np.concatenate(GF); comp = np.load('/exports/designs/.dev/game_comp.npy')
gt = cKDTree(GV[GF].mean(1))
NAMES = {10: 'bowl', 11: 'hex', 14: 'deck', 15: 'buttress', 36: 'buttress', 37: 'buttress', 12: 'hosebox', 16: 'hosebox', 34: 'hosebox',
         45: 'rail', 46: 'rail', 47: 'rail', 13: 'btblock', 35: 'btblock', 38: 'btblock'}
def hits(z, th):
    d = np.array([np.cos(th), np.sin(th)]); out = []
    for p in M.slice(z).to_polygons():
        p = np.asarray(p); a = p; bb = np.roll(p, -1, 0); e = bb - a
        den = d[0] * e[:, 1] - d[1] * e[:, 0]; ok = np.abs(den) > 1e-9
        t = (a[:, 0] * e[:, 1] - a[:, 1] * e[:, 0]) / np.where(ok, den, 1); s = (a[:, 0] * d[1] - a[:, 1] * d[0]) / np.where(ok, den, 1)
        g = ok & (t > 0) & (s >= 0) & (s <= 1); out += t[g].tolist()
    return sorted(out)
for deg in range(0, 360, 3):
    th = np.radians(deg); row = []
    for z in (8.0, 13.6, 19.0):
        h = hits(z, th); ro = h[-1]; P = np.r_[ro * np.cos(th), ro * np.sin(th), z]
        c = comp[gt.query(P)[1]]; row.append((round(ro, 1), NAMES.get(int(c), str(int(c))), len(h)))
    print(deg, row)
