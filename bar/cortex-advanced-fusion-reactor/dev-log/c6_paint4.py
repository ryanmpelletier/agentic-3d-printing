# 4-colour painting for the cortex AFUS (v13 text base + v16 arch), from the raw game texture + explicit rules
import sys, json, os, urllib.request; sys.path.insert(0, "/app")
import bar, trimesh, numpy as np
from scipy.spatial import cKDTree
from matplotlib.path import Path as MP
R = trimesh.transformations.rotation_matrix
PAL = ["#1c1c1e", "#55585d", "#b4b8be", "#d42020"]; BLK, GUN, SIL, RED = range(4)
OUT = os.environ.get("C6_OUT", "/exports/designs/cortex_afus_6in/v002_test"); os.makedirs(OUT, exist_ok=True)
r = json.load(open("/exports/designs/cortex_afus/v010/recipe.json"))
pieces, meta = bar.load_unit(r["unit"]); pieces = bar.finalize(pieces); pieces, _ = bar.visible_pieces(pieces, set())
S3 = 1.332340250776206; S, PLAT = S3 * 78.2 / 40.1, float(os.environ.get("C6_PLAT", 28)); K = S / S3
# texture samples with the game triangle each came from; one colour per flat game face (facet)
tex = bar.load_texture(meta["texture"]); TH, TW = tex.shape[:2]; team = np.array(bar._hex("#d42020"), float)
GV, GF, GUV, off = [], [], [], 0
for q in pieces:
    if q.get("uv") is None or not len(q["tris"]): continue
    GV.append(q["verts"] * S + [0, 0, PLAT]); GF.append(q["tris"] + off); GUV.append(q["uv"]); off += len(q["verts"])
GV, GF, GUV = np.concatenate(GV), np.concatenate(GF), np.concatenate(GUV)
Ps, Cs, Ts = [], [], []
A_, B_, C_ = GV[GF[:, 0]], GV[GF[:, 1]], GV[GF[:, 2]]
longest = np.max(np.stack([np.linalg.norm(B_ - A_, axis=1), np.linalg.norm(C_ - B_, axis=1), np.linalg.norm(A_ - C_, axis=1)]), 0)
nk = np.clip(np.ceil(longest / (0.25 * K)).astype(int), 1, 200)
for k in np.unique(nk):
    sel = np.flatnonzero(nk == k); i, j = np.meshgrid(np.arange(k + 1), np.arange(k + 1), indexing="ij"); m = (i + j) <= k
    u, v = i[m] / k, j[m] / k; w = 1 - u - v; tri = GF[sel]
    pts = GV[tri[:, 0]][:, None] * w[None, :, None] + GV[tri[:, 1]][:, None] * u[None, :, None] + GV[tri[:, 2]][:, None] * v[None, :, None]
    uvs = (GUV[tri[:, 0]][:, None] * w[None, :, None] + GUV[tri[:, 1]][:, None] * u[None, :, None] + GUV[tri[:, 2]][:, None] * v[None, :, None]).reshape(-1, 2) % 1.0
    px = np.clip((uvs[:, 0] * TW).astype(int), 0, TW - 1); py = np.clip(((1 - uvs[:, 1]) * TH), 0, TH - 1).astype(int)
    rgba = tex[py, px].astype(float); a = rgba[:, 3:4] / 255; a = np.where(a >= 0.4, 1.0, a)
    Ps.append(pts.reshape(-1, 3)); Cs.append(rgba[:, :3] * (1 - a) + team * a); Ts.append(np.repeat(sel, m.sum()))
P, C, TID = np.concatenate(Ps), np.concatenate(Cs), np.concatenate(Ts)
tree = cKDTree(P)
def classify(c):
    r_, g_, b_ = c[:, 0], c[:, 1], c[:, 2]; lum = 0.3 * r_ + 0.59 * g_ + 0.11 * b_
    mx, mn = c.max(1), c.min(1)
    lab = np.full(len(c), GUN)
    lab[lum < 38] = BLK
    lab[(mx - mn < 40) & (lum > 130)] = SIL
    lab[(r_ > 110) & (r_ > 1.8 * g_) & (r_ > 1.8 * b_)] = RED
    return lab
def despeckle(mesh, lab, min_area):
    adj = mesh.face_adjacency; same = lab[adj[:, 0]] == lab[adj[:, 1]]
    comps = trimesh.graph.connected_components(adj[same], nodes=np.arange(len(lab)), min_len=1)
    A = mesh.area_faces; lab = lab.copy()
    small = [c for c in comps if A[c].sum() < min_area[lab[c[0]]]]
    for _ in range(3):
        for c in small:
            cs = set(c.tolist()); nbr = []
            for f in c:
                pass
            m = np.isin(adj[:, 0], c) ^ np.isin(adj[:, 1], c)
            other = np.where(np.isin(adj[m, 0], c), adj[m, 1], adj[m, 0])
            if len(other): lab[c] = np.bincount(lab[other], minlength=4).argmax()
    return lab
def region_vote(mesh, lab, ang=14.0, rounds=3, min_area=6.0):
    """Split the mesh into flat regions (neighbours whose smoothed normals differ < ang deg) and give each
    region its area-weighted majority colour - one clean colour per model face, no texture wear."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    adj = mesh.face_adjacency; A = mesh.area_faces; n = mesh.face_normals.copy() * A[:, None]
    for _ in range(rounds):
        m = n.copy(); np.add.at(m, adj[:, 0], n[adj[:, 1]]); np.add.at(m, adj[:, 1], n[adj[:, 0]]); n = m
    n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12
    ok = (n[adj[:, 0]] * n[adj[:, 1]]).sum(1) > np.cos(np.radians(ang))
    e = adj[ok]; N = len(lab)
    _, reg = connected_components(coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), shape=(N, N)), directed=False)
    W = np.zeros((reg.max() + 1, 4)); np.add.at(W, (reg, lab), A)
    out = W.argmax(1)[reg]
    # tiny regions (voxel corners, slivers): take the colour of their bigger neighbours
    ra = np.bincount(reg, weights=A)
    tiny = ra[reg] < min_area
    for _ in range(6):
        V = np.zeros((N, 4)); big = ~tiny
        np.add.at(V, (adj[:, 0], out[adj[:, 1]]), np.where(big[adj[:, 1]], A[adj[:, 1]], 0))
        np.add.at(V, (adj[:, 1], out[adj[:, 0]]), np.where(big[adj[:, 0]], A[adj[:, 0]], 0))
        has = tiny & (V.sum(1) > 0); out[has] = V[has].argmax(1); tiny = tiny & ~has
    return out, reg.max() + 1
gm = trimesh.Trimesh(GV, GF, process=False); gm.merge_vertices()
fid = np.arange(len(GF))
for i_, f_ in enumerate(gm.facets): fid[f_] = len(GF) + i_
_, fid = np.unique(fid, return_inverse=True)
lab_s = classify(C)
Wf = np.zeros((fid.max() + 1, 4)); np.add.at(Wf, (fid[TID], lab_s), 1.0)
FACE_LAB = Wf.argmax(1)
print("game faces", len(GF), "flat groups", fid.max() + 1)
def tex_labels(pts, k=1):
    d, i = tree.query(pts)
    return FACE_LAB[fid[TID[i]]], d
def tex_labels_old(pts, k=6):
    d, i = tree.query(pts, k=k)
    labs = classify(C[i.ravel()]).reshape(i.shape)
    out = np.array([np.bincount(row, minlength=4).argmax() for row in labs])
    return out, d[:, 0]
# ---------------- base
base = trimesh.load(os.environ.get("C6_BASE", "/exports/designs/.dev/c6c/afus_base.stl"))
fcb = base.triangles_center; nb = base.face_normals
lb, db = tex_labels(fcb)
lb[db > 2.5 * K] = BLK                                   # far from the game surface: insides, underside
# platform band (ours, z < 14): gunmetal sides, silver letters
from scipy.spatial import ConvexHull
band = fcb[:, 2] < PLAT - 0.05
dd = np.full(len(fcb), np.inf)
zl = np.arange(0.1, PLAT, 0.2)
for zz in zl:
    sec = base.section(plane_origin=[0, 0, zz], plane_normal=[0, 0, 1])
    if sec is None: continue
    ol = max(sec.discrete, key=lambda L: np.ptp(L[:, 0]))[:, :2]; outer = ol[ConvexHull(ol).vertices]; outer = np.r_[outer, outer[:1]]
    j = np.flatnonzero(band & (np.abs(fcb[:, 2] - zz) <= 0.1001))
    if not len(j): continue
    A_, B_ = outer[:-1], outer[1:]; ab = B_ - A_
    for k in range(0, len(j), 3000):
        jj = j[k:k + 3000]; xy = fcb[jj, :2]
        t = np.clip(((xy[:, None, :] - A_) * ab).sum(2) / (ab ** 2).sum(1), 0, 1)
        q = A_ + t[..., None] * ab; dist = np.min(np.linalg.norm(xy[:, None, :] - q, axis=2), axis=1)
        ins = MP(outer).contains_points(xy); dd[jj] = np.where(ins, dist, -dist)
lb[band & (dd < 0.25)] = GUN
lb[band & (np.abs(nb[:, 2]) > 0.9) & (fcb[:, 2] < 0.1)] = BLK      # bottom
letter = band & (dd > 0.25) & (dd < 1.5) & (np.abs(nb[:, 2]) < 0.5) & (fcb[:, 2] > 5.0) & (fcb[:, 2] < PLAT - 1.5)
print("letter faces", letter.sum())
lb[letter] = GUN; lb[band & (dd < 0.25)] = GUN
lb = bar._smooth_labels(base, lb, 2)
lb[band & (dd < 0.25)] = GUN; lb[band & (np.abs(nb[:, 2]) > 0.9) & (fcb[:, 2] < 0.1)] = BLK; lb[letter] = SIL
lb[(nb[:, 2] < -0.9) & (fcb[:, 2] < 0.1)] = BLK      # bottom
