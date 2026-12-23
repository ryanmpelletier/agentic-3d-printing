# v18 base: engrave the game texture's black detail (buttress slots, panel lines, bolt dots) and paint it black.
# Detail shapes are traced from the 4096px game texture in each facet's plane, cut with manifold, cut faces -> black.
exec(open("/exports/designs/.dev/paint4.py").read().split("# ---------------- arch")[0])
import manifold3d as mf
from scipy import ndimage
from skimage import measure
OUT = "/exports/designs/cortex_afus/v018_test"; os.makedirs(OUT, exist_ok=True)
DETAIL = {483: 0.4, 486: 0.4, 347: 0.4,    # buttress slopes: panel line + bolt dots (depth mm)
          482: 0.6, 485: 0.6, 346: 0.6}    # buttress fronts: 3 slots
RES, MIN_AREA, INSET = 0.08, 0.5, 0.35
LUM = float(os.environ.get('LUM', 52))      # mm/px, smallest kept island mm^2, keep-out from facet edges
A = gm.area_faces
fn = np.zeros((fid.max()+1, 3)); np.add.at(fn, fid, gm.face_normals * A[:, None]); fn /= np.linalg.norm(fn, axis=1, keepdims=True)
fc = np.zeros((fid.max()+1, 3)); np.add.at(fc, fid, gm.triangles_center * A[:, None]); fc /= np.bincount(fid, weights=A)[:, None]
dI = tree.query(fcb)[1]
def blend(rgba):
    a = rgba[:, 3:4] / 255; a = np.where(a >= 0.4, 1.0, a); return rgba[:, :3] * (1 - a) + team * a
tools, report = [], {}
for g, depth in DETAIL.items():
    n = fn[g]; u = np.cross(n, [0, 0, 1]); u /= np.linalg.norm(u); v = np.cross(n, u)
    tr = np.flatnonzero(fid == g); T3 = GV[GF[tr]]                       # (k,3,3)
    T2 = np.stack([(T3 - fc[g]) @ u, (T3 - fc[g]) @ v], -1)               # facet triangles in plane coords
    lo, hi = T2.reshape(-1, 2).min(0), T2.reshape(-1, 2).max(0)
    xs = np.arange(lo[0], hi[0], RES); ys = np.arange(lo[1], hi[1], RES); X, Y = np.meshgrid(xs, ys)
    q = np.c_[X.ravel(), Y.ravel()]; black = np.zeros(len(q), bool); inside = np.zeros(len(q), bool)
    for k, t in enumerate(T2):                                             # barycentric per game triangle -> UV -> texel
        a_, b_, c_ = t; m = np.c_[b_ - a_, c_ - a_]; w = np.linalg.solve(m, (q - a_).T).T
        ok = (w >= -1e-6).all(1) & (w.sum(1) <= 1 + 1e-6) & ~inside
        uvt = GUV[GF[tr[k]]]; uvq = (uvt[0] + w[ok, :1] * (uvt[1] - uvt[0]) + w[ok, 1:] * (uvt[2] - uvt[0])) % 1.0
        px = np.clip((uvq[:, 0] * TW).astype(int), 0, TW - 1); py = np.clip(((1 - uvq[:, 1]) * TH).astype(int), 0, TH - 1)
        cc = blend(tex[py, px].astype(float)); black[ok] = (0.3 * cc[:, 0] + 0.59 * cc[:, 1] + 0.11 * cc[:, 2]) < LUM; inside |= ok
    B = black.reshape(X.shape); I = inside.reshape(X.shape)
    I = ndimage.binary_erosion(I, iterations=int(INSET / RES))
    B = ndimage.binary_opening(B & I, iterations=2)                       # drop hairline scratches
    lab_, nl = ndimage.label(B); sizes = ndimage.sum(B, lab_, range(1, nl + 1)) * RES * RES
    B = np.isin(lab_, 1 + np.flatnonzero(sizes >= MIN_AREA))
    B = ndimage.binary_closing(B, iterations=1)
    polys = []
    for cnt in measure.find_contours(np.pad(B, 1).astype(float), 0.5):
        cnt = cnt - 1; xy = np.c_[lo[0] + cnt[:, 1] * RES, lo[1] + cnt[:, 0] * RES]
        if len(xy) >= 4: polys.append(xy[:-1])
    cs = mf.CrossSection(polys, mf.FillRule.EvenOdd).simplify(0.03)
    # print surface offset along n (print faces mapped to this facet, facing the same way)
    f = np.flatnonzero((fid[TID[dI]] == g) & (db < 1.5) & (nb @ n > 0.95))
    off = float(np.median((fcb[f] - fc[g]) @ n)) if len(f) else 0.0
    above = 0.5
    tool = cs.extrude(depth + above).translate((0, 0, -depth))
    M4 = np.c_[u, v, n, fc[g] + n * off]                                  # 3x4: local (x,y,z) -> world
    tools.append(tool.transform(M4))
    report[g] = {"area_mm2": round(float(cs.area()), 1), "islands": len(cs.decompose()), "surface_off": round(off, 2), "depth": depth}
print(report)
src = mf.Manifold(mf.Mesh(vert_properties=np.asarray(base.vertices, np.float32), tri_verts=np.asarray(base.faces, np.uint32)))
src = src.as_original(); src_id = src.original_id()
cut = src - mf.Manifold.batch_boolean(tools, mf.OpType.Add)
mm = cut.to_mesh()
V = np.asarray(mm.vert_properties)[:, :3]; F = np.asarray(mm.tri_verts)
fidm = np.asarray(mm.face_id); runs = np.asarray(mm.run_index); rid = np.asarray(mm.run_original_id)
tri_src = np.zeros(len(F), bool)
for r in range(len(rid)):
    if rid[r] == src_id: tri_src[runs[r] // 3:runs[r + 1] // 3] = True
new = trimesh.Trimesh(V, F, process=False)
labs = np.where(tri_src, lb[np.clip(fidm, 0, len(lb) - 1)], BLK)
print("faces", len(F), "cut faces", (~tri_src).sum(), "watertight", new.is_watertight, "vol change", round(new.volume - base.volume, 1))
new.export(f"{OUT}/cortex_afus_v18_base.stl"); np.save(f"{OUT}/.labels_base_old.npy", labs)
