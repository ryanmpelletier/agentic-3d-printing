# which part of buttress side facet 674 is real, exposed print surface (vs buried in the deck/bowl)
exec(open("/exports/designs/.dev/paint4.py").read().split("# ---------------- arch")[0])
from scipy import ndimage
from PIL import Image
A = gm.area_faces; NF = fid.max() + 1
fn = np.zeros((NF, 3)); np.add.at(fn, fid, gm.face_normals * A[:, None]); fn /= np.linalg.norm(fn, axis=1, keepdims=True)
fa = np.bincount(fid, weights=A, minlength=NF)
fc = np.zeros((NF, 3)); np.add.at(fc, fid, gm.triangles_center * A[:, None]); fc /= fa[:, None]
g = 674; n = fn[g]; u = np.cross(n, [0, 0, 1]); u /= np.linalg.norm(u); v = np.cross(n, u)
f = np.flatnonzero((fid[TID[dI]] == g) & (db < 1.5) & (nb @ n > 0.95)) if 'dI' in dir() else None
from scipy.spatial import cKDTree
dI = tree.query(fcb)[1]
f = np.flatnonzero((fid[TID[dI]] == g) & (db < 1.5) & (nb @ n > 0.95))
off = float(np.median((fcb[f] - fc[g]) @ n)); print('print faces on facet', len(f), 'offset', round(off, 2))
tr = np.flatnonzero(fid == g); T3 = GV[GF[tr]]; T2 = np.stack([(T3 - fc[g]) @ u, (T3 - fc[g]) @ v], -1)
lo, hi = T2.reshape(-1, 2).min(0), T2.reshape(-1, 2).max(0); RES = 0.2
xs = np.arange(lo[0], hi[0], RES); ys = np.arange(lo[1], hi[1], RES); X, Y = np.meshgrid(xs, ys)
P = fc[g] + n * off + X.ravel()[:, None] * u + Y.ravel()[:, None] * v
# exposed = inside a print face that lies on this facet plane (rasterise those triangles)
from matplotlib.path import Path
q = np.c_[X.ravel(), Y.ravel()]; E = np.zeros(len(q), bool)
for t in base.triangles[f]:
    t2 = np.stack([(t - fc[g]) @ u, (t - fc[g]) @ v], -1)
    bl, bh = t2.min(0), t2.max(0); m = (q[:, 0] >= bl[0]) & (q[:, 0] <= bh[0]) & (q[:, 1] >= bl[1]) & (q[:, 1] <= bh[1])
    if m.any(): E[m] |= Path(t2).contains_points(q[m], radius=1e-3)
E = E.reshape(X.shape)
print('exposed fraction of facet bbox', round(E.mean(), 2))
z = (fc[g] + n * off + X[..., None] * u + Y[..., None] * v)[..., 2]
print('z range of facet', round(z.min(), 1), round(z.max(), 1), ' exposed z range', round(z[E].min(), 1), round(z[E].max(), 1))
Image.fromarray((E[::-1] * 255).astype(np.uint8)).resize((X.shape[1] * 2, X.shape[0] * 2)).save('/exports/designs/.dev/side_expose.png')
# overlay: texture (world-up orientation), hidden parts dimmed
def blend(rgba):
    a = rgba[:, 3:4] / 255; a = np.where(a >= 0.4, 1.0, a); return rgba[:, :3] * (1 - a) + team * a
col = np.full((len(q), 3), 60.0); ins = np.zeros(len(q), bool)
for k, t in enumerate(T2):
    a_, b_, c_ = t; m = np.c_[b_ - a_, c_ - a_]; w = np.linalg.solve(m, (q - a_).T).T
    ok = (w >= -1e-6).all(1) & (w.sum(1) <= 1 + 1e-6) & ~ins
    uvt = GUV[GF[tr[k]]]; uvq = (uvt[0] + w[ok, :1] * (uvt[1] - uvt[0]) + w[ok, 1:] * (uvt[2] - uvt[0])) % 1.0
    px = np.clip((uvq[:, 0] * TW).astype(int), 0, TW - 1); py = np.clip(((1 - uvq[:, 1]) * TH).astype(int), 0, TH - 1)
    col[ok] = blend(tex[py, px].astype(float)); ins |= ok
C = col.reshape(X.shape + (3,)); Ed = ndimage.binary_closing(E, iterations=2)
O = np.where(Ed[..., None], C, C * 0.25 + 20)
Image.fromarray(O.clip(0, 255).astype(np.uint8)).resize((X.shape[1] * 3, X.shape[0] * 3), Image.NEAREST).save('/exports/designs/.dev/side_expose_overlay.png')
print('facet size', np.round(hi - lo, 1))
# traced black (LUM 52) on top: exposed -> black, hidden -> grey outline
lum = (0.3 * col[:, 0] + 0.59 * col[:, 1] + 0.11 * col[:, 2]).reshape(X.shape) < 52
O2 = np.where(Ed[..., None], [212, 32, 32], [70, 70, 70]).astype(float)
O2[~ins.reshape(X.shape)] = [30, 30, 30]
O2[lum & Ed] = [0, 0, 0]; O2[lum & ~Ed & ins.reshape(X.shape)] = [150, 150, 150]
Image.fromarray(O2.astype(np.uint8)).resize((X.shape[1] * 3, X.shape[0] * 3), Image.NEAREST).save('/exports/designs/.dev/side_expose_trace.png')
yy, xx = np.nonzero(Ed); print('exposed bbox (mm, x right, y down from top-left):', round(xs[xx.min()] - xs[0], 1), round(xs[xx.max()] - xs[0], 1), round(ys[yy.min()] - ys[0], 1), round(ys[yy.max()] - ys[0], 1))
