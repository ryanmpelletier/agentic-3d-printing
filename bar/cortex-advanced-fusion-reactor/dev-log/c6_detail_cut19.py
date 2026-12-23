# 6in v5 base (v19 side detail): engrave the game texture's black detail (buttress slots, panel lines, bolt dots) and paint it black.
# Detail shapes are traced from the 4096px game texture in each facet's plane, cut with manifold, cut faces -> black.
exec(open("/exports/designs/.dev/c6_paint4.py").read())
import manifold3d as mf
from scipy import ndimage
from skimage import measure
OUT = os.environ.get("C6_OUT", "/exports/designs/cortex_afus_6in/v002_test"); os.makedirs(OUT, exist_ok=True)
# facet: (mode, mm, grow mm). cut = engraved that deep; raise = stands proud that high. grow thickens the traced shape.
DETAIL = {483: ("cut", 0.6, 0.24 * K), 486: ("cut", 0.6, 0.24 * K), 347: ("cut", 0.6, 0.24 * K),          # slopes: panel line + bolt dots
          482: ("cut", 1.2, 0.0), 485: ("cut", 1.2, 0.0), 346: ("cut", 1.2, 0.0)}      # fronts: 3 slots, as deep as the arch slots
DETAIL.update({350: ("cut", 1.2, 0.0), 326: ("cut", 1.2, 0.0), 472: ("cut", 1.2, 0.0)})                 # hose boxes: X
SIDE_FACETS = {652, 653, 674, 675, 676, 677}                                                     # buttress sides: recess + 2 red rectangles + line
DETAIL.update({g: ("cut", 1.2, 0.0) for g in SIDE_FACETS})
RES, MIN_AREA, INSET = 0.08 * K, 0.5 * K * K, 0.35 * K
LUM = float(os.environ.get('LUM', 52))      # mm/px, smallest kept island mm^2, keep-out from facet edges
A = gm.area_faces
fn = np.zeros((fid.max()+1, 3)); np.add.at(fn, fid, gm.face_normals * A[:, None]); fn /= np.linalg.norm(fn, axis=1, keepdims=True)
fc = np.zeros((fid.max()+1, 3)); np.add.at(fc, fid, gm.triangles_center * A[:, None]); fc /= np.bincount(fid, weights=A)[:, None]
dI = tree.query(fcb)[1]
def blend(rgba):
    a = rgba[:, 3:4] / 255; a = np.where(a >= 0.4, 1.0, a); return rgba[:, :3] * (1 - a) + team * a
tools, adds, report = [], [], {}
X_FACETS = {350, 326, 472}
SQUARE_FACETS = {483, 486, 347}; SQ_W, SQ_PAD = 0.8 * K, 0.6 * K   # pad line width; pad side = 2 x dot offset + SQ_PAD
for g, (mode, depth, grow) in DETAIL.items():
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
    if g in SIDE_FACETS:                                                   # keep only what is exposed print surface on this plane
        from matplotlib.path import Path
        fpr = np.flatnonzero((fid[TID[dI]] == g) & (db < 1.5 * K) & (nb @ n > 0.95)); E = np.zeros(len(q), bool)
        for t in base.triangles[fpr]:
            t2 = np.stack([(t - fc[g]) @ u, (t - fc[g]) @ v], -1); bl, bh = t2.min(0), t2.max(0)
            m_ = (q[:, 0] >= bl[0]) & (q[:, 0] <= bh[0]) & (q[:, 1] >= bl[1]) & (q[:, 1] <= bh[1])
            if m_.any(): E[m_] |= Path(t2).contains_points(q[m_], radius=1e-3)
        E = ndimage.binary_closing(E.reshape(X.shape), iterations=2)
        Ef = E.copy()                                                      # un-inset exposure (box runs to the bottom edge)
        E = ndimage.binary_erosion(E, iterations=int(INSET / RES))
        # The lower bar and the long trim line are buried by the deck on the print, so rebuild the motif clean
        # (vertical line + 2 bars with the red gap between) and fit it into the exposed panel around the line.
        Bt = B.copy(); ny_, nx_ = Bt.shape
        upper = Bt[: ny_ // 2]                                             # line column: most black in the panel half
        cnt = upper.sum(0); ixl = int(np.argmax(cnt)); xl = xs[ixl]; LW = 1.0 * K
        win = np.abs(xs - xl) < 8.0 * K; rows = (Bt[:, win].sum(1) * RES) > 5.0 * K
        runs = []; r0 = None
        for i_, on in enumerate(np.r_[rows, False]):
            if on and r0 is None: r0 = i_
            if not on and r0 is not None: runs.append((r0, i_ - 1)); r0 = None
        runs = [r_ for r_ in runs if (r_[1] - r_[0]) * RES > 1.5 * K][:2]
        y0, y1 = ys[runs[0][0]], ys[runs[0][1]]; bh = y1 - y0
        gap = (ys[runs[1][0]] - y1) if len(runs) > 1 else 1.7 * K
        cols_ = np.flatnonzero(Bt[runs[0][0]:runs[0][1] + 1].sum(0) * RES > 0.6 * bh); bx0, bx1 = xs[cols_.min()], xs[cols_.max()]
        ec = E[:, ixl]; top = int(np.argmax(ec)); bot = top
        while bot + 1 < ny_ and ec[bot + 1]: bot += 1
        pt, pb = ys[top] + 0.8 * K, ys[bot] - 0.8 * K                              # usable panel span along the line
        tot = 2 * bh + gap
        if tot > pb - pt: k_ = (pb - pt) / tot; bh *= k_; gap *= k_; tot = pb - pt
        b1 = max(pt, min(y0, pb - tot)); b2 = b1 + bh + gap
        L = (np.abs(X - xl) <= LW / 2) & (Y >= pt) & (Y <= pb)
        R1 = (X >= bx0) & (X <= bx1) & (Y >= b1) & (Y <= b1 + bh); R2 = (X >= bx0) & (X <= bx1) & (Y >= b2) & (Y <= b2 + bh)
        rec = (X >= bx0) & (X <= bx1) & (Y >= b1) & (Y <= ys[bot] + 1.0 * K)     # one black recess, down to the bottom of the panel (user: no red below)
        yc = b1 + bh + gap / 2; rh = min(2.0 * K, gap - 0.6 * K)
        isl = (np.abs(Y - yc) <= rh / 2) & (((X >= bx0 + 0.5 * K) & (X <= xl - LW / 2 - 0.3 * K)) | ((X >= xl + LW / 2 + 0.3 * K) & (X <= bx1 - 0.5 * K)))
        B = ((L & (Y < b1) & E) | (rec & ~isl & Ef))                            # line straight up out of the middle of the box (user); 2 red rectangles inside
        report.setdefault("side", {})[g] = {"line_x": round(float(xl), 2), "bar": [round(float(bx1 - bx0), 1), round(float(bh), 1)], "gap": round(float(gap), 1),
                                           "moved_up": round(float(y0 - b1), 1), "panel": [round(float(pt), 1), round(float(pb), 1)]}
    if grow > 0: B = ndimage.binary_dilation(B, iterations=int(round(grow / RES))) & I
    if g in SQUARE_FACETS:                                                 # square pad around each bolt dot (inner L; part edges close it)
        In = inside.reshape(X.shape); yy, xx = np.nonzero(In); fx0, fx1 = xs[xx.min()], xs[xx.max()]; fy0, fy1 = ys[yy.min()], ys[yy.max()]
        lab2, n2 = ndimage.label(B); sq = []
        for k in range(1, n2 + 1):
            m_ = lab2 == k; a_ = m_.sum() * RES * RES
            if a_ > 8 * K * K: continue                                            # the panel line, not a dot
            cy_, cx_ = ndimage.center_of_mass(m_); cx_, cy_ = xs[0] + cx_ * RES, ys[0] + cy_ * RES
            kx = fx0 if cx_ - fx0 < fx1 - cx_ else fx1; ky = fy0 if cy_ - fy0 < fy1 - cy_ else fy1
            sx, sy = (1 if kx == fx0 else -1), (1 if ky == fy0 else -1)
            S = 2 * max(abs(cx_ - kx), abs(cy_ - ky)) + SQ_PAD; w = SQ_W
            lx, ly = kx + sx * S, ky + sy * S
            r1 = (np.abs(Y - ly) <= w / 2) & ((X - kx) * sx >= 0) & ((X - lx) * sx <= w / 2)
            r2 = (np.abs(X - lx) <= w / 2) & ((Y - ky) * sy >= 0) & ((Y - ly) * sy <= w / 2)
            B |= (r1 | r2) & I; sq.append([round(cx_ - kx, 2), round(cy_ - ky, 2), round(S, 2)])
        report.setdefault("squares", {})[g] = sq
    polys = []
    for cnt in measure.find_contours(np.pad(B, 1).astype(float), 0.5):
        cnt = cnt - 1; xy = np.c_[lo[0] + cnt[:, 1] * RES, lo[1] + cnt[:, 0] * RES]
        if len(xy) >= 4: polys.append(xy[:-1])
    cs = mf.CrossSection(polys, mf.FillRule.EvenOdd).simplify(0.03 * K)
    if g in X_FACETS:                                                     # replace the trace with a clean X fitted to it
        yy, xx = np.nonzero(B); px_ = np.c_[lo[0] + xx * RES, lo[1] + yy * RES]
        (x0, y0), (x1, y1) = px_.min(0), px_.max(0)
        L = np.hypot(x1 - x0, y1 - y0); w = float(cs.area()) / (2 * L - 0)   # stroke width from traced area
        w = float(np.clip(w * 1.1, 1.2 * K, 4.0 * K)); r = w / 2
        def stroke(a, b):
            return mf.CrossSection.batch_hull([mf.CrossSection.circle(r, 32).translate(a), mf.CrossSection.circle(r, 32).translate(b)])
        cs = stroke((x0 + r, y0 + r), (x1 - r, y1 - r)) + stroke((x0 + r, y1 - r), (x1 - r, y0 + r))
        report.setdefault("X", {})[g] = {"w": round(w, 2), "box": [round(x1 - x0, 1), round(y1 - y0, 1)]}
    # print surface offset along n (print faces mapped to this facet, facing the same way)
    f = np.flatnonzero((fid[TID[dI]] == g) & (db < 1.5 * K) & (nb @ n > 0.95))
    off = float(np.median((fcb[f] - fc[g]) @ n)) if len(f) else 0.0
    M4 = np.c_[u, v, n, fc[g] + n * off]                                  # 3x4: local (x,y,z) -> world
    if mode == "cut":
        tools.append(cs.extrude(depth + 0.5).translate((0, 0, -depth)).transform(M4))
    else:                                                                  # embedded 0.6 so it fuses with the wall
        adds.append(cs.extrude(depth + 0.6).translate((0, 0, -0.6)).transform(M4))
    report[g] = {"mode": mode, "area_mm2": round(float(cs.area()), 1), "islands": len(cs.decompose()), "surface_off": round(off, 2), "depth": depth}
print(report)
src = mf.Manifold(mf.Mesh(vert_properties=np.asarray(base.vertices, np.float32), tri_verts=np.asarray(base.faces, np.uint32)))
src = src.as_original(); src_id = src.original_id()
cut = src - mf.Manifold.batch_boolean(tools, mf.OpType.Add)
if adds: cut = cut + mf.Manifold.batch_boolean(adds, mf.OpType.Add)
mm = cut.to_mesh()
V = np.asarray(mm.vert_properties)[:, :3]; F = np.asarray(mm.tri_verts)
fidm = np.asarray(mm.face_id); runs = np.asarray(mm.run_index); rid = np.asarray(mm.run_original_id)
tri_src = np.zeros(len(F), bool)
for r in range(len(rid)):
    if rid[r] == src_id: tri_src[runs[r] // 3:runs[r + 1] // 3] = True
new = trimesh.Trimesh(V, F, process=False)
labs = np.where(tri_src, lb[np.clip(fidm, 0, len(lb) - 1)], BLK)
print("faces", len(F), "cut faces", (~tri_src).sum(), "watertight", new.is_watertight, "vol change", round(new.volume - base.volume, 1))
new.export(f"{OUT}/" + os.environ.get("C6_NAME", "cortex_afus_6in_v2") + "_base.stl"); np.save(f"{OUT}/.labels_base_old.npy", labs)
