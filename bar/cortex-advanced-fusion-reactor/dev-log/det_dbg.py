exec(open("/exports/designs/.dev/paint4.py").read().split("# ---------------- arch")[0])
from PIL import Image
dI = tree.query(fcb)[1]
fn = np.zeros((fid.max()+1, 3)); A = gm.area_faces; np.add.at(fn, fid, gm.face_normals * A[:, None]); fn /= np.linalg.norm(fn, axis=1, keepdims=True)
fc = np.zeros((fid.max()+1, 3)); np.add.at(fc, fid, gm.triangles_center * A[:, None]); fc /= np.bincount(fid, weights=A)[:, None]
tiles = []
for g in (346, 347):
    n = fn[g]; u = np.cross(n, [0, 0, 1]); u /= np.linalg.norm(u); v = np.cross(n, u)
    # game samples of this facet
    s = np.flatnonzero(fid[TID] == g); p = P[s]
    uv = np.c_[(p - fc[g]) @ u, (p - fc[g]) @ v]
    # print faces whose nearest sample is in this facet
    f = np.flatnonzero((fid[TID[dI]] == g) & (db < 1.5)); q = fcb[f]
    uq = np.c_[(q - fc[g]) @ u, (q - fc[g]) @ v]
    print(g, "game uv range", np.round(uv.min(0), 1), np.round(uv.max(0), 1), "print faces", len(f),
          "uv range", np.round(uq.min(0), 1), np.round(uq.max(0), 1), "plane dist", np.round(np.percentile((q - fc[g]) @ n, [5, 50, 95]), 2),
          "normals.n", np.round(np.percentile(nb[f] @ n, [5, 50, 95]), 2))
    k = 10; lo = np.minimum(uv.min(0), uq.min(0)) - 1; hi = np.maximum(uv.max(0), uq.max(0)) + 1
    Wd, Hd = ((hi - lo) * k).astype(int) + 1
    im = np.full((Hd, Wd * 2 + 10, 3), 30, np.uint8)
    ij = ((uv - lo) * k).astype(int); im[Hd - 1 - ij[:, 1], ij[:, 0]] = np.clip(C[s], 0, 255).astype(np.uint8)
    col = np.array([[230, 47, 29], [90, 94, 100], [160, 160, 160], [0, 0, 0]])[[3, 1, 2, 0]]
    lab = classify(C[dI[f]])
    ij = ((uq - lo) * k).astype(int); im[Hd - 1 - ij[:, 1], ij[:, 0] + Wd + 10] = col[lab]
    tiles.append(Image.fromarray(im).resize((im.shape[1] * 3, Hd * 3), Image.NEAREST))
W = max(t.width for t in tiles); H = sum(t.height for t in tiles) + 10
out = Image.new("RGB", (W, H)); y = 0
for t in tiles: out.paste(t, (0, y)); y += t.height + 10
out.save("/exports/designs/.dev/det_dbg.png")
