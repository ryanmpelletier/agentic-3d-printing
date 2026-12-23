# trace preview for the buttress side faces: texture | traced black mask
exec(open("/exports/designs/.dev/paint4.py").read().split("# ---------------- arch")[0])
from scipy import ndimage
from PIL import Image
A = gm.area_faces; NF = fid.max() + 1
fn = np.zeros((NF, 3)); np.add.at(fn, fid, gm.face_normals * A[:, None]); fn /= np.linalg.norm(fn, axis=1, keepdims=True)
fa = np.bincount(fid, weights=A, minlength=NF)
fc = np.zeros((NF, 3)); np.add.at(fc, fid, gm.triangles_center * A[:, None]); fc /= fa[:, None]
sides = np.flatnonzero((np.abs(fa - 1322.5) < 3) & (np.abs(fn[:, 2]) < 0.05))
print('side facets', sides.tolist(), [round(float(np.degrees(np.arctan2(fc[g][1], fc[g][0]))), 1) for g in sides])
def blend(rgba):
    a = rgba[:, 3:4] / 255; a = np.where(a >= 0.4, 1.0, a); return rgba[:, :3] * (1 - a) + team * a
RES = 0.08; LUM = float(os.environ.get('LUM', 52)); INSET = 0.35; MIN_AREA = 0.5
rows = []
for g in sides:
    n = fn[g]; u = np.cross(n, [0, 0, 1]); u /= np.linalg.norm(u); v = np.cross(n, u)
    tr = np.flatnonzero(fid == g); T3 = GV[GF[tr]]
    T2 = np.stack([(T3 - fc[g]) @ u, (T3 - fc[g]) @ v], -1)
    lo, hi = T2.reshape(-1, 2).min(0), T2.reshape(-1, 2).max(0)
    xs = np.arange(lo[0], hi[0], RES); ys = np.arange(lo[1], hi[1], RES); X, Y = np.meshgrid(xs, ys)
    q = np.c_[X.ravel(), Y.ravel()]; col = np.full((len(q), 3), 60.0); black = np.zeros(len(q), bool); inside = np.zeros(len(q), bool)
    for k, t in enumerate(T2):
        a_, b_, c_ = t; m = np.c_[b_ - a_, c_ - a_]; w = np.linalg.solve(m, (q - a_).T).T
        ok = (w >= -1e-6).all(1) & (w.sum(1) <= 1 + 1e-6) & ~inside
        uvt = GUV[GF[tr[k]]]; uvq = (uvt[0] + w[ok, :1] * (uvt[1] - uvt[0]) + w[ok, 1:] * (uvt[2] - uvt[0])) % 1.0
        px = np.clip((uvq[:, 0] * TW).astype(int), 0, TW - 1); py = np.clip(((1 - uvq[:, 1]) * TH).astype(int), 0, TH - 1)
        cc = blend(tex[py, px].astype(float)); col[ok] = cc; black[ok] = (0.3 * cc[:, 0] + 0.59 * cc[:, 1] + 0.11 * cc[:, 2]) < LUM; inside |= ok
    B = black.reshape(X.shape); I = ndimage.binary_erosion(inside.reshape(X.shape), iterations=int(INSET / RES))
    B = ndimage.binary_opening(B & I, iterations=2)
    lab_, nl = ndimage.label(B); sizes = ndimage.sum(B, lab_, range(1, nl + 1)) * RES * RES
    B = np.isin(lab_, 1 + np.flatnonzero(sizes >= MIN_AREA)); B = ndimage.binary_closing(B, iterations=1)
    C = col.reshape(X.shape + (3,)); M = np.where(B[..., None], [0, 0, 0], np.where(inside.reshape(X.shape)[..., None], [212, 32, 32], [60, 60, 60]))
    im = np.concatenate([C, np.full((C.shape[0], 10, 3), 255), M], 1)[::-1].clip(0, 255).astype(np.uint8)
    rows.append(Image.fromarray(im)); print(g, 'size mm', np.round(hi - lo, 1), 'black mm2', round(B.sum() * RES * RES, 1), 'islands', ndimage.label(B)[1])
W = max(r.size[0] for r in rows); S = Image.new('RGB', (W, sum(r.size[1] + 10 for r in rows)), (255, 255, 255)); y = 0
for r in rows: S.paste(r, (0, y)); y += r.size[1] + 10
S.save('/exports/designs/.dev/side_preview.png')
