# contact sheet: game-texture images of every facet near one buttress (around front 482 / slope 483)
exec(open("/exports/designs/.dev/paint4.py").read().split("# ---------------- arch")[0])
from PIL import Image, ImageDraw
A = gm.area_faces
NF = fid.max() + 1
fn = np.zeros((NF, 3)); np.add.at(fn, fid, gm.face_normals * A[:, None]); fn /= np.linalg.norm(fn, axis=1, keepdims=True)
fa = np.bincount(fid, weights=A, minlength=NF)
fc = np.zeros((NF, 3)); np.add.at(fc, fid, gm.triangles_center * A[:, None]); fc /= fa[:, None]
ang = lambda p: np.degrees(np.arctan2(p[..., 1], p[..., 0]))
a0 = ang(fc[483]); print('482', fc[482].round(1), fn[482].round(2), ' 483', fc[483].round(1), fn[483].round(2), 'angle', round(float(a0), 1))
da = (ang(fc) - a0 + 180) % 360 - 180
rr = np.hypot(fc[:, 0], fc[:, 1])
cand = np.flatnonzero((np.abs(da) < 30) & (fa > 4) & (rr > 20))
def blend(rgba):
    a = rgba[:, 3:4] / 255; a = np.where(a >= 0.4, 1.0, a); return rgba[:, :3] * (1 - a) + team * a
RES = 0.1; tiles = []
for g in cand:
    n = fn[g]; u = np.cross(n, [0, 0, 1]); u = u / np.linalg.norm(u) if np.linalg.norm(u) > 1e-3 else np.array([1., 0, 0]); v = np.cross(n, u)
    tr = np.flatnonzero(fid == g); T3 = GV[GF[tr]]
    T2 = np.stack([(T3 - fc[g]) @ u, (T3 - fc[g]) @ v], -1)
    lo, hi = T2.reshape(-1, 2).min(0), T2.reshape(-1, 2).max(0)
    xs = np.arange(lo[0], hi[0], RES); ys = np.arange(lo[1], hi[1], RES); X, Y = np.meshgrid(xs, ys)
    q = np.c_[X.ravel(), Y.ravel()]; col = np.full((len(q), 3), 40.0); inside = np.zeros(len(q), bool)
    for k, t in enumerate(T2):
        a_, b_, c_ = t; m = np.c_[b_ - a_, c_ - a_]
        if abs(np.linalg.det(m)) < 1e-9: continue
        w = np.linalg.solve(m, (q - a_).T).T
        ok = (w >= -1e-6).all(1) & (w.sum(1) <= 1 + 1e-6) & ~inside
        uvt = GUV[GF[tr[k]]]; uvq = (uvt[0] + w[ok, :1] * (uvt[1] - uvt[0]) + w[ok, 1:] * (uvt[2] - uvt[0])) % 1.0
        px = np.clip((uvq[:, 0] * TW).astype(int), 0, TW - 1); py = np.clip(((1 - uvq[:, 1]) * TH).astype(int), 0, TH - 1)
        col[ok] = blend(tex[py, px].astype(float)); inside |= ok
    im = Image.fromarray(np.flipud(col.reshape(X.shape + (3,))).clip(0, 255).astype(np.uint8))
    s = 220 / max(im.size); im = im.resize((max(1, int(im.size[0] * s)), max(1, int(im.size[1] * s))))
    t = Image.new('RGB', (230, 270), (90, 90, 90)); t.paste(im, (5, 5)); d = ImageDraw.Draw(t)
    d.text((5, 230), f"{g} n=({n[0]:.2f},{n[1]:.2f},{n[2]:.2f})", fill=(255, 255, 0)); d.text((5, 248), f"z{fc[g][2]:.0f} r{rr[g]:.0f} da{da[g]:.0f} A{fa[g]:.0f}", fill=(255, 255, 0))
    tiles.append(t)
    print(g, 'n', n.round(2), 'c', fc[g].round(1), 'r', round(rr[g], 1), 'da', round(da[g], 1), 'area', round(fa[g], 1))
cols = 6; rows = (len(tiles) + cols - 1) // cols
S = Image.new('RGB', (cols * 230, rows * 270), (60, 60, 60))
for i, t in enumerate(tiles): S.paste(t, ((i % cols) * 230, (i // cols) * 270))
S.save('/exports/designs/.dev/butt_facets.png'); print(len(tiles), 'tiles')
