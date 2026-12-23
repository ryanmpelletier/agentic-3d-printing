"""Lamp kit: a BAR building with a real plasma bulb as its glowing core, printed as two parts.

The plasma ball is taken apart: the bare glass bulb sits in the unit's bowl on a seat ring, its neck hanging in a
socket; the driver board (round base disc + components + coiled HV spring) is screwed/glued into a bay in the
bottom; the spring goes up through a hole in the socket floor into the bulb's stem. The cage/arch over the core is a
separate print that sits on keyed pockets with locating pegs, so the bulb can go in (and come out) from the top.

Stack, bottom up (final mm, table at z=0):
  0 .. bay_top            driver bay (open bottom; disc sits flush in it), vents in the plinth, cable notch
  bay_top .. floor_top    socket floor with the spring hole
  floor_top .. seat       neck pocket (neck + nub + margin)
  seat                    seat ring: the globe touches its inner edge, centred
If the unit's own core is lower than that stack needs, the unit stands on a hollow plinth in its footprint shape.
"""
import os

import numpy as np

import bar

KIT_DEFAULTS = {"core_ball_mm": 76.2, "core_clearance_mm": 2.0, "core_neck_mm": 31.75, "core_neck_len_mm": 31.75,
                "core_spring_hole_mm": 12.7, "core_driver_mm": 95.25, "core_driver_h_mm": 38.1, "core_disc_t_mm": 3.0,
                "core_cable_mm": 10.0, "core_wall_mm": 6.35, "core_screws": 3.0, "core_screw_circle_mm": 80.0,
                "core_screw_hole_mm": 2.5, "core_screw_boss_mm": 8.0, "core_screw_angle": 90.0, "core_peg_mm": 3.5, "core_floor_mm": 3.0, "core_post_mm": 0.0, "core_inner_wall_mm": 0.0,
                "core_jack_angle": -1.0, "core_jack_z_mm": 8.5, "core_jack_mm": 11.5, "core_switch_angle": -1.0,
                "core_jack_notch_w_mm": 10.0, "core_jack_bay_w_mm": 16.0, "core_jack_bay_h_mm": 22.0,
                "core_socket_depth_mm": 10.0, "core_rib_mm": 0.0, "core_rib_pitch_mm": 2.6, "core_fill_mm": 0.0, "core_text_cap_mm": 6.5, "core_text_depth_mm": 0.8, "core_text_fill": 0.88, "core_text_tracking": 0.08,
                "core_switch_w_mm": 22.0, "core_switch_reach_mm": 18.0, "core_switch_h_mm": 17.0, "core_platform_mm": 0.0, "core_platform_margin_mm": 6.0, "core_plate_mm": 0.0, "core_plate_angle": 0.0, "arch_split_z": 0.0, "kit_voxel_mm": 0.3}


def _hull2d(pts):
    from scipy.spatial import ConvexHull

    h = ConvexHull(pts)
    return pts[h.vertices]


def _convex_sdf(px, py, poly):
    """>0 inside a CCW convex polygon (exact inside, close enough outside)."""
    d = None
    n = len(poly)
    for i in range(n):
        a, b = poly[i], poly[(i + 1) % n]
        e = b - a
        nrm = np.array([e[1], -e[0]]) / np.hypot(*e)                  # outward for CCW
        di = (px - a[0]) * nrm[0] + (py - a[1]) * nrm[1]
        d = di if d is None else np.maximum(d, di)
    return -d


FONT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fonts")


def _font(weight=700):
    """Orbitron (SIL OFL, fonts/) at a fixed weight: a static instance of the variable font, cached next to it."""
    out = os.path.join(FONT_DIR, f"Orbitron-{weight}.ttf")
    if not os.path.isfile(out):                                   # the code dir is read-only in the container
        import tempfile

        out = os.path.join(tempfile.gettempdir(), f"Orbitron-{weight}.ttf")
    if not os.path.isfile(out):
        from fontTools.ttLib import TTFont
        from fontTools.varLib import instancer

        instancer.instantiateVariableFont(TTFont(os.path.join(FONT_DIR, "Orbitron.ttf")), {"wght": weight}).save(out)
    return out


def _text_on_faces(base, poly, pm, words, centers=None, cap_mm=6.5, depth=0.8, z_mid=6.0, fill=0.88, weight=700, tracking=0.08):
    """Engrave words on the platform faces round the front (the unit faces +Y): one word per face, read left to
    right from outside, each centred on its face. Exact (manifold) cut. -> (mesh, report)"""
    import manifold3d as mf3
    import trimesh
    from matplotlib.font_manager import FontProperties
    from matplotlib.textpath import TextPath

    n = len(poly)
    faces = []
    for i in range(n):
        a, b = poly[i], poly[(i + 1) % n]
        e = b - a
        L = float(np.hypot(*e))
        nrm = np.array([e[1], -e[0]]) / L
        faces.append((i, L, nrm, (a + b) / 2 + pm * nrm, float(np.degrees(np.arctan2(nrm[1], nrm[0]))) % 360))
    if not centers:                                       # default: once, round the front
        centers = [min(faces, key=lambda f: abs((f[4] - 90 + 180) % 360 - 180))[0]]
    k = len(words)
    # reading left -> right from outside = increasing normal angle (CCW faces); the middle word on each centre face
    idx, wl = [], []
    for c0 in centers:
        idx += [(c0 + j - (k - 1) // 2) % n for j in range(k)]
        wl += list(words)
    if len(set(idx)) < len(idx):
        raise ValueError("text repeats overlap on the same faces")
    words = wl
    fp = FontProperties(fname=_font(weight))
    paths = []
    for w in words:
        tp = TextPath((0, 0), w, size=100, prop=fp)
        bb = tp.get_extents()
        paths.append((tp, bb))
    capref = TextPath((0, 0), "H", size=100, prop=fp).get_extents().height
    cap = cap_mm
    paths = paths * len(centers)
    for (tp, bb), fi in zip(paths, idx):                  # one cap height for all words, each fits its face
        cap = min(cap, fill * faces[fi][1] / (bb.width / capref * (1 + tracking)))
    sc = cap / capref
    cut, rep = None, []
    for (tp, bb), fi, w in zip(paths, idx, words):
        _, L, nrm, M, ang = faces[fi]
        polys = [np.asarray(q) for q in tp.to_polygons(closed_only=True) if len(q) >= 3]
        cx, cy = (bb.x0 + bb.x1) / 2, capref / 2
        cs = mf3.CrossSection([((q - [cx, cy]) * sc)[:-1] if np.allclose(q[0], q[-1]) else (q - [cx, cy]) * sc
                               for q in polys], mf3.FillRule.NonZero)
        ex = mf3.Manifold.extrude(cs, depth + 1.5).translate([0, 0, -depth])
        r = np.array([-nrm[1], nrm[0], 0.0])                # reader's right
        up = np.array([0.0, 0.0, 1.0])
        nn = np.array([nrm[0], nrm[1], 0.0])
        T = np.column_stack([r, up, nn, [M[0], M[1], z_mid]])
        ex = ex.transform(T.tolist())
        cut = ex if cut is None else cut + ex
        rep.append({"word": w, "face": int(fi), "face_len_mm": round(L, 1), "width_mm": round(bb.width * sc, 1)})
    bm = mf3.Manifold(mf3.Mesh(vert_properties=np.asarray(base.vertices, np.float32),
                               tri_verts=np.asarray(base.faces, np.uint32)))
    om = (bm - cut).to_mesh()
    out = trimesh.Trimesh(np.asarray(om.vert_properties)[:, :3], np.asarray(om.tri_verts), process=False)
    return out, {"words": rep, "cap_mm": round(cap, 1), "depth_mm": depth, "font": f"Orbitron {weight}"}


def _clean(m):
    """Make the mesh survive STL/3MF export: collapse micro-edges (vertices closer than float32 can tell apart get
    welded on load and leave pinholes), keep the main body. Checked by a float32 round trip."""
    import trimesh

    def survives(q):
        r = trimesh.Trimesh(np.asarray(q.vertices, np.float32).astype(float), q.faces, process=True)
        return r.is_watertight and len(r.split(only_watertight=False)) == 1

    if survives(m):
        return m
    r = bar.refine(m, 1.2)                     # splitting first lets the collapse step weld the bad pairs
    for tol in (1e-3, 5e-3, 2e-2):
        q = bar.simplify(r, tol)
        if survives(q):
            return q
    return m


def _refine_safe(m, edge):
    import trimesh

    r = bar.refine(m, edge)
    ok = trimesh.Trimesh(np.asarray(r.vertices, np.float32).astype(float), r.faces, process=True).is_watertight
    return r if ok else m


def build(params, out_dir, stem):
    import trimesh
    from scipy import ndimage

    p = {**KIT_DEFAULTS, **{k: v for k, v in params.items() if v is not None}}
    g = {k: float(p[k]) for k in KIT_DEFAULTS}
    if float(p.get("voxel_mm") or 0) > 0:
        g["kit_voxel_mm"] = float(p["voxel_mm"])
    warnings = []
    pieces, meta = bar.load_unit(p["unit"])
    marks = bar.markers(pieces)
    pieces = bar.finalize(pieces)
    pieces, dropped = bar.visible_pieces(pieces, set())
    c0 = marks[p.get("core_piece") or "emit"]

    # ---- scale: the cage just clears the globe (like lamp mode)
    pts = np.concatenate([bar._surface_samples(q["verts"], q["tris"], 1.0) for q in pieces])
    d = np.linalg.norm(pts - c0, axis=1)
    above = pts[:, 2] > c0[2] - 0.25 * (pts[:, 2].max() - c0[2])
    free_r = float(d[above].min())
    Rg = g["core_ball_mm"] / 2
    Rc = Rg + g["core_clearance_mm"]
    s = Rc / free_r
    if float(p.get("height_mm") or 0) > 0 or float(p.get("width_mm") or 0) > 0:
        V0 = np.concatenate([q["verts"] for q in pieces])
        s = max(s, float(p["height_mm"]) / float(V0[:, 2].max()) if float(p.get("height_mm") or 0) > 0 else
                float(p["width_mm"]) / float(np.ptp(V0[:, :2], 0).max()))

    # ---- vertical stack -> plinth height
    rn = g["core_neck_mm"] / 2 + 0.75                                 # neck pocket radius
    rb = g["core_driver_mm"] / 2 + 0.4                                # driver bay radius
    bay_top = g["core_disc_t_mm"] + g["core_driver_h_mm"] + 3.0
    floor_top = bay_top + 2.4
    seat = floor_top + g["core_neck_len_mm"] + 1.5
    cz_need = seat + np.sqrt(Rg ** 2 - rn ** 2)                       # globe touches the seat's inner edge
    hollow = g["core_wall_mm"] > 0                                    # shell body, open bottom, no driver bay/plinth
    plinth = g["core_platform_mm"] if hollow else max(0.0, cz_need - c0[2] * s)   # hollow: optional platform
    cz = c0[2] * s + plinth
    seat = cz - np.sqrt(Rg ** 2 - rn ** 2)                            # (same as above when the plinth is used)
    c = np.array([c0[0] * s, c0[1] * s, cz])

    # ---- split the model into base and arch (connected parts of the game mesh that start above the bowl rim)
    joint = str(p.get("core_joint") or "slit").lower()
    # sockets: the brackets the cables plug into stay on the base; the arch is just the cables and what's above them
    thr = g["arch_split_z"] or (0.73 if joint == "sockets" else 0.715) * c0[2]
    if joint == "one":                                                  # one piece: everything is base
        thr = np.inf
    base_m, arch_m, brackets, hoses = [], [], [], []
    for q in pieces:
        tm = trimesh.Trimesh(q["verts"], q["tris"], process=True)
        for comp in tm.split(only_watertight=False):
            is_arch = comp.bounds[0][2] >= thr
            (base_m, arch_m)[int(is_arch)].append(comp)
            ext = comp.bounds[1] - comp.bounds[0]
            if not is_arch and ext[2] > 0.5 * c0[2] and ext[:2].max() < 0.2 * c0[2] and len(comp.faces) <= 120:
                hoses.append(comp)                                       # the thin tubes down the front (game: ribbed texture)
            if joint == "sockets" and not is_arch and comp.bounds[0][2] >= 0.66 * c0[2]:
                brackets.append(comp)
    one_piece = not arch_m and joint in ("none", "one")                 # e.g. armafus: claws open at the top, the
    if not arch_m and not one_piece:                                     # bulb drops in; no separate arch
        raise ValueError("lamp kit: found no separate cage/arch above the core (core_joint=none for one piece)")
    sh = np.array([0, 0, plinth])
    base_meshes = [(np.asarray(m.vertices) * s + sh, np.asarray(m.faces)) for m in base_m]
    arch_meshes = [(np.asarray(m.vertices) * s + sh, np.asarray(m.faces)) for m in arch_m]
    z_foot = min(v[:, 2].min() for v, _ in arch_meshes) if arch_meshes else 1e9   # bottom of the arch's feet

    # footprint (unit's ground outline) for the plinth
    Vb = np.concatenate([v for v, _ in base_meshes])
    gnd = Vb[Vb[:, 2] <= plinth + 1.5][:, :2]
    poly = _hull2d(gnd)

    allV = np.concatenate([Vb] + [v for v, _ in arch_meshes])
    pm = g["core_platform_margin_mm"] if hollow and plinth > 0 else 0.0
    lo = np.minimum(allV.min(0), [c[0] - rb - 6, c[1] - rb - 6, 0.0]) - 2 - pm
    hi = np.maximum(allV.max(0), [c[0] + rb + 6, c[1] + rb + 6, 0.0]) + 2 + pm
    lo[2] = -1.0
    voxel = max(g["kit_voxel_mm"], float((hi - lo).max()) / 600)
    mf = float(p.get("min_feature") or 1.2)
    fb, lo, voxel = bar.solidify_field(base_meshes, mf, voxel, 0, lo=lo, hi=hi)
    fa = bar.solidify_field(arch_meshes, mf, voxel, 0, lo=lo, hi=hi)[0] if arch_meshes else None
    shape = fb.shape
    if fa is None:
        fa = np.full(shape, -1.0, np.float32)
    X = (lo[0] + np.arange(shape[0]) * voxel)[:, None, None]
    Y = (lo[1] + np.arange(shape[1]) * voxel)[None, :, None]
    Z = (lo[2] + np.arange(shape[2]) * voxel)[None, None, :]
    rho = np.sqrt((X - c[0]) ** 2 + (Y - c[1]) ** 2)
    # the driver: a round disc (core_driver_mm) or a square tray (core_plate_mm, edges at core_plate_angle).
    # rho_d = distance measure whose level set R_d is the driver's outline (Chebyshev for the square).
    if g["core_plate_mm"] > 0:
        _pa = np.radians(g["core_plate_angle"])
        rho_d = np.maximum(np.abs((X - c[0]) * np.cos(_pa) + (Y - c[1]) * np.sin(_pa)),
                           np.abs(-(X - c[0]) * np.sin(_pa) + (Y - c[1]) * np.cos(_pa)))
        R_d = g["core_plate_mm"] / 2
    else:
        rho_d, R_d = rho, g["core_driver_mm"] / 2

    # ---- base: plinth + collar, then cuts
    if plinth > 0 and hollow:
        # platform: the unit stands on a slab pm wider than its footprint (2 mm chamfer round the top edge);
        # the shell code below hollows it with everything else, so the driver gets plinth mm more headroom
        fp2 = np.maximum(_convex_sdf(X, Y, poly), rb + 5.0 - rho) + pm
        fb = np.maximum(fb, np.minimum(fp2 - np.maximum(0.0, Z - (plinth - 2.0)), np.minimum(Z - 0.0, plinth - Z)))
    elif plinth > 0:
        fp2 = np.maximum(_convex_sdf(X, Y, poly), rb + 5.0 - rho)       # footprint, at least 5 mm around the bay
        fb = np.maximum(fb, np.minimum(fp2, np.minimum(Z - 0.0, plinth + 0.8 - Z)))
    collar_r = rn + 4.0
    fb = np.maximum(fb, np.minimum(collar_r - rho, np.minimum(Z - ((seat - 22) if hollow else (bay_top - 1)), seat - Z)))
    if g["core_rib_mm"] > 0 and hoses:
        # ribbed hoses: stacked rings, each flaring out going up then stepping back in (prints without supports)
        fh, _, _ = bar.solidify_field([(np.asarray(m.vertices) * s + sh, np.asarray(m.faces)) for m in hoses],
                                      mf, voxel, 0, lo=lo, hi=hi)
        P_ = g["core_rib_pitch_mm"]
        fb = np.maximum(fb, fh + g["core_rib_mm"] * ((Z % P_) / P_ - 0.15))
        del fh
    fb = np.minimum(fb, Z - 0.0)                                        # flat bottom
    # pedestals: in the game the arch's feet barely touch the hoses below; fill each foot's footprint down to the
    # base (<= 14 mm) so the separate arch has something to sit on and a peg can go in (the cavity cut trims it)
    kf = min(int(round((z_foot - lo[2]) / voxel)), shape[2] - 3)
    if joint == "sockets" and brackets:                                 # anchor the brackets (now base) on the hoses
        X2, Y2 = X[:, :, 0], Y[:, :, 0]
        foot = np.zeros(shape[:2], bool)
        for bm in brackets:
            foot |= _convex_sdf(X2, Y2, _hull2d(np.asarray(bm.vertices)[:, :2] * s)) > voxel
        z_b = min(float(bm.bounds[0][2]) * s + plinth for bm in brackets)
        kt = int(round((z_b - lo[2]) / voxel)) + 1
        min_solid = 0
    else:
        foot = ndimage.binary_erosion(fa[:, :, kf + 2] > 0, iterations=1)
        kt, min_solid = kf, int(6.0 / voxel)                            # >= 6 mm solid under each foot for a peg
    k0 = max(0, kt - int(14.0 / voxel))
    seg = fb[:, :, k0:kt] > 0
    has = seg.any(2) & foot
    top = k0 + (seg.shape[2] - 1 - np.argmax(seg[:, :, ::-1], axis=2))    # highest base voxel under each column
    kk = np.arange(k0, kt + 1)[None, None, :]
    fill = has[:, :, None] & ((kk > top[:, :, None]) | (kk >= kt - min_solid if min_solid else False))
    sub = fb[:, :, k0:kt + 1]
    fb[:, :, k0:kt + 1] = np.where(fill, np.maximum(sub, 0.5 * voxel), sub)
    if os.environ.get("KIT_DEBUG"):
        lab0, n0 = ndimage.label(foot)
        for i in range(1, n0 + 1):
            fm0 = lab0 == i
            col = fb[:, :, :kf][fm0] > 0                                # columns x z
            hit = col.any(1)
            tops = np.where(hit, col.shape[1] - 1 - np.argmax(col[:, ::-1], axis=1), -1)
            print("ped", i, "cols", int(fm0.sum()), "with base below(any depth)", int(hit.sum()),
                  "gap_mm median", round(float(np.median((kf - tops[hit]) * voxel)) if hit.any() else -1, 1),
                  "min", round(float(((kf - tops[hit]) * voxel).min()) if hit.any() else -1, 1),
                  "filled", int((has & fm0).sum()), flush=True)
    del seg, fill, sub
    if g["core_fill_mm"] > 0:
        # raise any deep recess over the electronics to core_fill_mm (armafus: the slots between the claws reach almost
        # to the table); the hollow under it then has core_fill_mm - core_inner_wall_mm of headroom
        fb = np.maximum(fb, np.minimum(R_d + 3.0 - rho_d, np.minimum(Z - 0.0, g["core_fill_mm"] - Z)))
    cut = Rc - np.sqrt(rho ** 2 + (Z - c[2]) ** 2)                      # globe cavity...
    cut = np.minimum(cut, np.maximum(rho - collar_r, Z - seat))         # ...but keep the seat ring
    cut = np.maximum(cut, np.minimum(Rc - rho, Z - c[2]))               # open above the equator (drop-in)
    if not hollow:
        cut = np.maximum(cut, np.minimum(rn - rho, np.minimum(Z - floor_top, seat + 5 - Z)))       # neck pocket
        cut = np.maximum(cut, np.minimum(g["core_spring_hole_mm"] / 2 - rho, np.minimum(Z - bay_top + 1, floor_top + 1 - Z)))
        cut = np.maximum(cut, np.minimum(rb - rho, bay_top - Z))        # driver bay, open at the bottom
    def notch_sdf():
        w = g["core_cable_mm"]
        return np.minimum(np.minimum(w / 2 - np.abs(X - c[0]), c[1] - Y), w - Z)
    if g["core_cable_mm"] > 0 and not hollow:                           # cable notch out the back (-Y)
        cut = np.maximum(cut, notch_sdf())
    vents = []
    if plinth > 12 and not hollow:                                      # side vents near the top of the plinth
        vz = plinth - 7.0
        for ang in (30, 150, 210, 330):
            a = np.radians(ang)
            u = (X - c[0]) * np.cos(a) + (Y - c[1]) * np.sin(a)          # along the vent
            v = -(X - c[0]) * np.sin(a) + (Y - c[1]) * np.cos(a)
            cut = np.maximum(cut, np.minimum(np.minimum(7.0 - np.abs(v), u - rb + 2),
                                             np.minimum(2.0 - np.abs(Z - vz), 200 - u)))
            vents.append(ang)
    fb = np.minimum(fb, -cut)
    del cut

    # ---- joint: pockets for the arch feet + locating pegs (on the base) / holes (in the arch)
    sock = None
    if joint == "sockets" and brackets:
        # below the bracket tops the arch is only straight pegs (the cable cross-section just above the brackets),
        # core_socket_depth_mm long; the cut below turns them into real holes in the base
        z_bt0 = max(float(bm.bounds[1][2]) * s + plinth for bm in brackets)
        X2, Y2 = X[:, :, 0], Y[:, :, 0]
        bfp = np.zeros(shape[:2], bool)
        for bm in brackets:
            bfp |= _convex_sdf(X2, Y2, _hull2d(np.asarray(bm.vertices)[:, :2] * s)) > -2.0
        # the cable ends just above the bracket tops (scaled-up units: they start a bit higher; search up)
        for z_off in (1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 8.0):
            sl = (fa[:, :, int(round((z_bt0 + z_off - lo[2]) / voxel))] > 0) & bfp
            # (thin, open tube walls: close them into rings, fill, then drop specks)
            sl = ndimage.binary_opening(ndimage.binary_fill_holes(ndimage.binary_closing(sl, iterations=3)))
            lb0, n0 = ndimage.label(sl)
            if os.environ.get("KIT_DEBUG"):
                raw = (fa[:, :, int(round((z_bt0 + z_off - lo[2]) / voxel))] > 0)
                print("sockdbg z_bt0", round(z_bt0, 2), "z_foot", round(z_foot, 2), "off", z_off, "raw px", int(raw.sum()),
                      "in bfp", int((raw & bfp).sum()), "comps", n0, "areas", sorted((np.bincount(lb0.ravel())[1:] * voxel ** 2).round(1).tolist())[-6:], flush=True)
            if n0 and (np.bincount(lb0.ravel())[1:] * voxel ** 2 >= 3.0).sum() >= len(brackets):
                break
        if os.environ.get("KIT_DEBUG"):
            lb_, n_ = ndimage.label(sl)
            for i in range(1, n_ + 1):
                m_ = lb_ == i
                print("sock", i, "area", round(m_.sum() * voxel ** 2, 1), "inscr",
                      round(2 * ndimage.distance_transform_edt(m_).max() * voxel, 2),
                      "bbox", [round(int(a.max() - a.min() + 1) * voxel, 1) for a in np.nonzero(m_)], flush=True)
        labc, npc = ndimage.label(sl)
        dp = float(p.get("core_socket_peg_mm") or 4.0)
        ctr = []
        for i in range(1, npc + 1):
            ii, jj = np.nonzero(labc == i)
            if len(ii) * voxel ** 2 >= 3.0:                            # round peg centred on each cable end
                ctr.append((lo[0] + (ii.min() + ii.max()) / 2 * voxel, lo[1] + (jj.min() + jj.max()) / 2 * voxel))
        if ctr:
            sd = np.max([dp / 2 - np.sqrt((X - x_) ** 2 + (Y - y_) ** 2) for x_, y_ in ctr], axis=0)
            # never deeper than the brackets are thick (minus a 2 mm floor): a deeper hole comes out under them
            th_b = z_bt0 - min(float(bm.bounds[0][2]) * s + plinth for bm in brackets)
            Ls = min(g["core_socket_depth_mm"], th_b - 2.0)
            if Ls < g["core_socket_depth_mm"]:
                warnings.append(f"sockets: holes {Ls:.1f} mm deep (brackets are {th_b:.1f} mm thick)")
            fa = np.where(Z < z_bt0 + 0.5, np.minimum(sd, Z - (z_bt0 - Ls)), fa)
            if z_off > 1.0:                                              # bridge up into the cable ends
                fa = np.where(Z < z_bt0 + z_off + 1.0, np.maximum(fa, np.minimum(sd, Z - (z_bt0 - Ls))), fa)
            # cap the cable ends solid for a few mm (hollow tube ends would leave the pegs loose)
            fa = np.maximum(fa, np.where(sl[:, :, None] & (Z > z_bt0 + 0.3) & (Z < z_bt0 + z_off + 3.0), voxel, -1.0))
            sock = {"pegs": len(ctr), "peg_length_mm": Ls, "peg_mm": dp, "top_z": round(z_bt0, 1), "found_at_mm": z_off}
    fb = np.minimum(fb, -(fa + 0.25))
    pr = g["core_peg_mm"] / 2
    foot = fa[:, :, kf + 2] > 0
    lab, nfeet = ndimage.label(foot)
    solid_b = fb > 0
    k_top = kf - 1 - int(np.ceil((mf / 2 + 0.3) / voxel))              # below the (thickened) foot + pocket gap
    depth_ok = solid_b[:, :, max(0, k_top - int(4.5 / voxel)):k_top].all(axis=2)
    room = np.minimum(ndimage.distance_transform_edt(depth_ok), ndimage.distance_transform_edt(foot)) * voxel
    pegs, tab = [], None
    xs, ys = lo[0] + np.arange(shape[0]) * voxel, lo[1] + np.arange(shape[1]) * voxel
    joint = str(p.get("core_joint") or "slit").lower()
    feet = [lab == i for i in range(1, nfeet + 1) if (lab == i).sum() * voxel ** 2 >= 20]
    if joint == "slit" and feet:
        # one flat tab on the base under the back foot (-Y), a matching slit in that foot; the others just sit in
        # their pockets. The tab is on the base so the arch still prints flat on its feet.
        fm = min(feet, key=lambda m: np.argwhere(m)[:, 1].mean())
        ok_f = ndimage.binary_erosion(fm, iterations=max(1, int(np.ceil(1.0 / voxel))))       # >= 1 mm foot wall
        ok_b = ndimage.binary_erosion(depth_ok, iterations=max(1, int(np.ceil(0.6 / voxel))))
        allowed = ok_f & ok_b
        rm = np.where(fm, room, 0)
        k = np.unravel_index(np.argmax(rm), rm.shape)
        cx, cy = float(xs[k[0]]), float(ys[k[1]])
        gx, gy = np.meshgrid(xs, ys, indexing="ij")
        best = None
        ht = 1.2 + 0.25                                                 # half thickness of the slit
        for ang in range(0, 180, 10):
            a_ = np.radians(ang)
            u = (gx - cx) * np.cos(a_) + (gy - cy) * np.sin(a_)
            v = -(gx - cx) * np.sin(a_) + (gy - cy) * np.cos(a_)
            for hl in (7.0, 6.0, 5.0, 4.0, 3.0, 2.5):
                rect = (np.abs(u) <= hl + 0.25) & (np.abs(v) <= ht)
                if rect.any() and not (rect & ~allowed).any():
                    if best is None or hl > best[1]:
                        best = (ang, hl)
                    break
        if best is None:
            warnings.append("no room for the locating tab under the back foot; the arch sits in its pockets only")
        else:
            ang, hl = best
            tab = {"x": round(cx, 1), "y": round(cy, 1), "angle_deg": ang, "length_mm": 2 * hl, "thickness_mm": 2.4,
                   "height_mm": 4.0}
            a_ = np.radians(ang)
            u = (X - cx) * np.cos(a_) + (Y - cy) * np.sin(a_)
            v = -(X - cx) * np.sin(a_) + (Y - cy) * np.cos(a_)
            blade = lambda hl_, ht_, z0, z1: np.minimum(np.minimum(hl_ - np.abs(u), ht_ - np.abs(v)),
                                                        np.minimum(Z - z0, z1 - Z))
            fb = np.maximum(fb, blade(hl, 1.2, z_foot - 5.0, z_foot + 4.0))
            fa = np.minimum(fa, -blade(hl + 0.25, 1.45, z_foot - 1.0, z_foot + 4.5))
    elif joint == "cables":
        # the arch's cable bundles carry on below their bracket as pins into holes in the base (hidden joint)
        cab = [(v, f_) for v, f_ in arch_meshes if z_foot + 0.3 < v[:, 2].min() < z_foot + 4.0]
        if not cab:
            warnings.append("cables joint: no cable ends found at the arch feet")
        else:
            fc, _, _ = bar.solidify_field(cab, mf, voxel, 0, lo=lo, hi=hi)
            zc = max(v[:, 2].min() for v, _ in cab) + 1.0                # just above the highest cable end
            sl = fc[:, :, int(round((zc - lo[2]) / voxel))] > 0
            del fc
            sl = ndimage.binary_opening(sl)                                 # drop slivers
            labc, npins = ndimage.label(sl)
            keep = np.zeros_like(sl)
            for i in range(1, npins + 1):
                if (labc == i).sum() * voxel ** 2 >= 3.0:                  # >= ~2 mm wide pins only
                    keep |= labc == i
            sd = (ndimage.distance_transform_edt(keep) - ndimage.distance_transform_edt(~keep)) * voxel   # 2D SDF
            sd = sd[:, :, None]
            L = 5.5
            fa = np.maximum(fa, np.minimum(sd, np.minimum(Z - (z_foot - L), zc + 0.5 - Z)))
            fb = np.minimum(fb, -np.minimum(sd + 0.2, np.minimum(Z - (z_foot - L - 0.6), z_foot + 2.0 - Z)))
            n_ok = int(ndimage.label(keep)[1])
            tab = {"pins": n_ok, "pin_length_mm": L, "clearance_mm": 0.2}
    elif joint == "sockets":
        # nothing to add: cutting the arch (+0.25 mm) out of the base left cable-shaped holes in the brackets' tops
        z_bt = max(float(bm.bounds[1][2]) * s + plinth for bm in brackets) if brackets else z_foot
        ends = [v for v, _ in arch_meshes if v[:, 2].min() < z_bt]
        tab = {"sockets": len(ends), "brackets": len(brackets), "clearance_mm": 0.25,
               "hole_depth_mm": round(sock["peg_length_mm"] if sock else z_bt - z_foot, 1), "pegs": sock}
    elif joint == "pegs":
        for i, fm in enumerate(feet, 1):
            rm = np.where(fm, room, 0)
            r_here = min(pr, float(rm.max()) - 0.8 - 0.2)
            if r_here < 1.0:
                warnings.append(f"arch foot {i}: no room for a locating peg (sits in its keyed pocket only)")
                continue
            ij = np.argwhere(rm >= r_here + 1.0)
            cen = np.argwhere(fm).mean(0)
            k = ij[np.argmin(((ij - cen) ** 2).sum(1))]
            pegs.append((float(xs[k[0]]), float(ys[k[1]]), round(r_here, 2)))
    for px, py, r_p in pegs:
        rr = np.sqrt((X - px) ** 2 + (Y - py) ** 2)
        fb = np.maximum(fb, np.minimum(r_p - rr, np.minimum(Z - (z_foot - 5.0), z_foot + 4.0 - Z)))
        fa = np.minimum(fa, -np.minimum(r_p + 0.2 - rr, np.minimum(Z - (z_foot - 1.0), z_foot + 4.5 - Z)))

    opening, inner, screws, ports = None, None, [], {}
    if hollow:
        # shell from the OUTSIDE envelope: outside air = air reachable from the top/sides (the table closes the
        # bottom; gaps < 2 mm count as closed). Everything else is "inside": fill it, then keep only core_wall_mm
        # under every outside surface. The inside runs out through the bottom (the original base disc screws on).
        t = g["core_wall_mm"]
        S = fb > 0
        k0z = int(np.ceil((0.0 - lo[2]) / voxel))
        rc = 1.0
        clo = ndimage.distance_transform_edt(ndimage.distance_transform_edt(~S) * voxel <= rc) * voxel > rc
        clo |= S
        air_o = ~clo
        del clo
        air_o[:, :, :k0z] = False
        labo, _ = ndimage.label(air_o)
        del air_o
        edge_ids = np.unique(np.concatenate([labo[0].ravel(), labo[-1].ravel(), labo[:, 0].ravel(), labo[:, -1].ravel(),
                                             labo[:, :, -1].ravel()]))
        filled = ~np.isin(labo, edge_ids[edge_ids > 0])
        del labo
        filled[:, :, :k0z] = filled[:, :, k0z][:, :, None]                 # open bottom: the floor isn't a wall
        npad = int(np.ceil(t / voxel)) + 2
        Dp = ndimage.distance_transform_edt(np.concatenate([np.repeat(filled[:, :, :1], npad, axis=2), filled], axis=2))
        D = Dp[:, :, npad:] * voxel                                        # depth below the outside surface
        del Dp
        fb = np.maximum(fb, np.where(filled & (Z > 0), D - voxel, -1.0))   # hidden voids/back faces -> solid...
        fb = np.minimum(fb, t - D)                                          # ...then hollow out past the wall
        ft = float(g.get("core_floor_mm", 0) or 0)
        if ft > 0:
            # closed bottom: a floor plate under the whole footprint (the disc recess below opens the centre). The
            # hollow's ceilings outside the disc get 45-degree fills down to it, so nothing needs support in there
            # (supports inside a closed floor could never be taken out; the centre is reached through the disc hole).
            fb = np.maximum(fb, np.where(filled, np.minimum(ft - Z, Z + 1.0), -1.0))
            rd_ = R_d + 0.3 if g["core_screws"] > 0 and R_d > 0 else 0.0
            reach = filled & (rho_d > rd_ + 1.0) & (Z > ft)
            sol = fb > 0
            added = np.zeros_like(sol)
            for k in range(sol.shape[2] - 2, k0z, -1):
                need = ndimage.binary_erosion(sol[:, :, k + 1]) & reach[:, :, k] & ~sol[:, :, k]
                if need.any():
                    sol[:, :, k] |= need
                    added[:, :, k] = need
            fb = np.where(added, np.maximum(fb, voxel * 0.5), fb)
            del sol, added, reach
        fb = np.minimum(fb, Z - 0.0)
        # openings that would have let the "outside" in: neck hole through the bowl floor, cable notch
        post = np.minimum(rn - rho, np.minimum(seat + 5 - Z, Z + 1))
        if g["core_cable_mm"] > 0:
            post = np.maximum(post, notch_sdf())
        fb = np.minimum(fb, -post)
        rd_in = R_d + 0.3
        skin = lambda sdf, k=2.0: np.minimum(sdf, np.where(filled, D - k, -1.0))   # cuts never break the outside
        iw = g["core_inner_wall_mm"]
        if iw > 0 and R_d > 0:
            # headroom for the driver's parts: above the disc, thin everything to iw under the outside surfaces
            # (keeping iw around the neck pocket too). Reached through the disc hole, so supports come out.
            fb = np.minimum(fb, -skin(np.minimum(np.minimum(rd_in - 1.0 - rho_d, Z - g["core_disc_t_mm"]),
                                                 -post - iw), iw))
        inner = filled & (D >= t - 2.5 * voxel)                           # the hollow's walls (painted plain, below)
        # driver disc screwed on from below: flush recess + bosses (up to the shell above) with pilot holes
        screws = []
        if g["core_screws"] > 0 and R_d > 0:
            dt = g["core_disc_t_mm"]
            rd = R_d + 0.3
            fb = np.minimum(fb, -np.minimum(rd - rho_d, dt - Z))           # recess: the disc sits flush
            kd = int(np.ceil((dt - lo[2]) / voxel))
            angs = [float(a) for a in str(p.get("core_screw_angles") or "").replace(";", ",").split(",") if a.strip()]
            if not angs:
                angs = [g["core_screw_angle"] + 360.0 * i / g["core_screws"] for i in range(int(g["core_screws"]))]
            zb = dt + g["core_post_mm"]                                   # boss bottoms clear the disc's own posts
            for i, ang_ in enumerate(angs):
                a_ = np.radians(ang_)
                bx = c[0] + g["core_screw_circle_mm"] / 2 * np.cos(a_)
                by = c[1] + g["core_screw_circle_mm"] / 2 * np.sin(a_)
                rr = np.sqrt((X - bx) ** 2 + (Y - by) ** 2)
                col = (rr[:, :, 0] <= g["core_screw_boss_mm"] / 2)
                above = (fb[:, :, kd + 1:] > 0)[col]                      # columns x z above the disc
                if not above.size or not above.any(1).any():
                    warnings.append(f"screw {i + 1}: nothing above to anchor a boss")
                    continue
                first = np.where(above.any(1), above.argmax(1), above.shape[1])
                z_top = lo[2] + (kd + 1 + int(np.median(first)) + 3) * voxel   # into the shell by ~3 voxels
                z_top = max(z_top, zb + 10.0)
                if g["core_post_mm"] > 0:                                  # room for the post + screw head below
                    fb = np.minimum(fb, -skin(np.minimum(g["core_screw_boss_mm"] / 2 + 1.0 - rr, np.minimum(Z - dt + 0.5, zb - Z))))
                boss = np.minimum(g["core_screw_boss_mm"] / 2 - rr, np.minimum(Z - zb, z_top - Z))
                fb = np.maximum(fb, boss)
                depth = min(12.0, z_top - zb - 1.5)
                fb = np.minimum(fb, -np.minimum(g["core_screw_hole_mm"] / 2 - rr, np.minimum(Z + 1, zb + depth - Z)))
                screws.append({"_exact": (float(bx), float(by), float(zb), float(z_top), float(depth)),
                               "angle": round(ang_ % 360, 1), "x": round(float(bx), 1), "y": round(float(by), 1),
                               "boss_from_mm": round(float(zb), 1), "boss_h_mm": round(float(z_top - dt), 1),
                               "hole_depth_mm": round(float(depth), 1)})
        if g["core_jack_angle"] >= 0:
            # power cable: an open-bottom bay from the jack (on the disc edge, facing out) to a notch in the middle of
            # the platform face the jack looks at (the notch is centred on it). Plug the cable in, lay it in the notch, then screw the disc on.
            # Walled off from the hollow; only the notch shows from outside.
            a_ = np.radians(g["core_jack_angle"])
            d_ = np.array([np.cos(a_), np.sin(a_)])
            e_ = np.array([-d_[1], d_[0]])
            J = np.asarray(c[:2], float) + rd_in * d_
            hits = []
            for i in range(len(poly)):
                a0, b0 = poly[i], poly[(i + 1) % len(poly)]
                ed = b0 - a0
                ln = float(np.hypot(*ed))
                nrm = np.array([ed[1], -ed[0]]) / ln
                den = float(d_ @ nrm)
                if den > 1e-6:
                    hits.append((float((a0 - J) @ nrm + pm) / den, i, ln, nrm, ed / ln, den))
            tt, fi, ln, nrm, tf, den = min(hits)
            M = (poly[fi] + poly[(fi + 1) % len(poly)]) / 2 + pm * nrm
            bw, bh = g["core_jack_bay_w_mm"], g["core_jack_bay_h_mm"]
            dh, zc, dt_ = g["core_jack_mm"], g["core_jack_z_mm"], g["core_disc_t_mm"]
            nw = max(g["core_jack_notch_w_mm"], dh + 2.0)
            pts = [J + k * bw / 2 * e_ for k in (-1, 1)] + [J + 18.0 * d_ + k * bw / 2 * e_ for k in (-1, 1)] \
                + [M - (t + 4.0) * nrm + k * nw / 2 * tf for k in (-1, 1)] + [M + k * nw / 2 * tf for k in (-1, 1)]
            hp = _hull2d(np.array(pts))
            # bay: closed underneath (floor flush with the disc top), never through the outside
            bay = lambda e: np.minimum(_convex_sdf(X, Y, hp) + e, np.minimum(Z - (dt_ - e), bh + e - Z))
            fb = np.maximum(fb, np.where(filled & (rho_d > rd_in), bay(2.0), -1.0))
            fb = np.minimum(fb, -skin(bay(0.0), 2.0))
            # the only thing seen from outside: a clean round hole through the middle of that face
            uf = (X - M[0]) * nrm[0] + (Y - M[1]) * nrm[1]
            vf = (X - M[0]) * tf[0] + (Y - M[1]) * tf[1]
            fb = np.minimum(fb, -np.minimum(dh / 2 - np.sqrt(vf ** 2 + (Z - zc) ** 2), uf + t + 4.0))
            ua = (X - c[0]) * d_[0] + (Y - c[1]) * d_[1]
            va = -(X - c[0]) * d_[1] + (Y - c[1]) * d_[0]
            # the jack itself + the plug: room inside the disc edge (never through the outside)
            fb = np.minimum(fb, -skin(np.minimum(np.minimum(bw / 2 - np.abs(va), np.minimum(ua - rd_in + 16.0, rd_in + 0.5 - ua)),
                                                 np.minimum(Z - g["core_disc_t_mm"], bh - Z))))
            ports["jack"] = {"angle": g["core_jack_angle"], "bay_w_mm": bw, "bay_h_mm": bh, "hole_mm": dh,
                             "hole_z_mm": zc, "hole_span_z": [round(zc - dh / 2, 1), round(zc + dh / 2, 1)], "face": int(fi), "face_len_mm": round(ln, 1),
                             "hole_xy": [round(float(M[0]), 1), round(float(M[1]), 1)],
                             "hole_from_corner_mm": round(ln / 2 - dh / 2, 1)}
        if g["core_switch_angle"] >= 0:
            # switch: a finger pocket under the base, open only at the bottom; its inner end opens onto the disc edge
            # where the switch lever pokes out. Walled off from the hollow.
            a_ = np.radians(g["core_switch_angle"])
            ua = (X - c[0]) * np.cos(a_) + (Y - c[1]) * np.sin(a_)
            va = -(X - c[0]) * np.sin(a_) + (Y - c[1]) * np.cos(a_)
            w, h, reach = g["core_switch_w_mm"], g["core_switch_h_mm"], g["core_switch_reach_mm"]
            def pocket(e):
                wide = np.minimum(w / 2 + e - np.abs(va), np.minimum(ua - rd_in + 4.0 + e * 0, rd_in + reach - 4.0 + e - ua))
                tip = np.minimum(w / 3 + e - np.abs(va), np.minimum(ua - rd_in + 4.0, rd_in + reach + e - ua))
                return np.minimum(np.maximum(wide, tip), np.minimum(Z + 1.0, h + e - Z))
            fb = np.maximum(fb, np.where(filled & (rho_d > rd_in), pocket(2.0), -1.0))
            fb = np.minimum(fb, -skin(pocket(0.0), 2.0))
            ports["switch"] = {"angle": g["core_switch_angle"], "width_mm": w, "reach_mm": reach, "height_mm": h}
        fb = np.minimum(fb, Z - 0.0)                                    # nothing below the table
        air = np.minimum(np.minimum(np.where(filled, D - t, -1.0), Z - 0.05), -fb)   # the hollow inside (preview)
        del D, filled, S
        try:
            air_m = bar.mesh_field(air, lo, voxel)
            air_m.export(os.path.join(out_dir, stem + "_inside_space.stl"))
        except Exception as e:
            warnings.append(f"inside-space preview failed: {e}")
        del air
        bot = fb[:, :, k0z + 1] > 0
        foot0 = ndimage.binary_fill_holes(bot)
        hole = foot0 & ~bot
        if hole.any():
            ij = np.argwhere(hole)
            hx, hy = xs[ij[:, 0]], ys[ij[:, 1]]
            opening = {"area_cm2": round(float(hole.sum() * voxel ** 2) / 100, 1),
                       "x_mm": [round(float(hx.min()), 1), round(float(hx.max()), 1)],
                       "y_mm": [round(float(hy.min()), 1), round(float(hy.max()), 1)],
                       "max_disc_mm": round(2 * float((ndimage.distance_transform_edt(foot0) * voxel).max()), 1)}
    base = _clean(bar.mesh_field(fb, lo, voxel))
    if screws:
        # the voxel grid makes small round things faceted: redo each boss and pilot hole as exact cylinders, and end
        # the hole in a steep cone so the slicer sees no flat ceiling to support inside it
        rb_ = g["core_screw_boss_mm"] / 2 + 0.15
        rh_ = g["core_screw_hole_mm"] / 2
        tip = 1.5 * rh_
        try:
            add, sub = [], []
            for sc in screws:
                bx, by, zb_, zt_, dep = sc["_exact"]
                cy = trimesh.creation.cylinder(radius=rb_, height=zt_ - zb_ - 0.5, sections=96)
                cy.apply_translation([bx, by, zb_ + (zt_ - zb_ - 0.5) / 2]); add.append(cy)
                hl = trimesh.creation.cylinder(radius=rh_, height=zb_ + dep + 1.0, sections=96)
                hl.apply_translation([bx, by, (zb_ + dep - 1.0) / 2])
                cn = trimesh.creation.cone(radius=rh_, height=tip, sections=96)
                cn.apply_translation([bx, by, zb_ + dep - 0.01])
                sub += [hl, cn]
            b2 = trimesh.boolean.union([base] + add, engine="manifold")
            b2 = trimesh.boolean.difference([b2] + sub, engine="manifold")
            b2 = _clean(b2)
            if b2.is_watertight:
                base = b2
            else:
                warnings.append("exact screw bosses: boolean result not watertight, kept the voxel ones")
        except Exception as e:
            warnings.append(f"exact screw bosses failed ({type(e).__name__}: {e}), kept the voxel ones")
    for sc in screws:
        sc.pop("_exact", None)
    text_rep = None
    if str(p.get("core_text") or "").strip() and plinth > 0 and hollow:
        # words engraved on the platform faces round the front ("|" separates faces)
        words = [w.strip() for w in str(p["core_text"]).split("|") if w.strip()]
        try:
            centers = None
            at = str(p.get("core_text_at") or "front").lower()
            nang = [float(np.degrees(np.arctan2(-(poly[(i + 1) % len(poly)] - poly[i])[0],
                                                (poly[(i + 1) % len(poly)] - poly[i])[1]))) % 360
                    for i in range(len(poly))]
            if at[:1].isdigit() or at[:1] == "-":                       # e.g. "0,90,180": the middle word on the
                centers = [min(range(len(poly)), key=lambda i: abs((nang[i] - float(a_) + 180) % 360 - 180))
                           for a_ in at.split(",") if a_.strip()]      # face facing each angle
            if at == "hoses" and hoses:
                # the face under each group of ribbed hoses (the unit's 3-fold sides)
                ha = sorted(float(np.degrees(np.arctan2(*(m.centroid[[1, 0]])))) % 360 for m in hoses)
                groups = [[ha[0]]]
                for a_ in ha[1:]:
                    (groups[-1].append(a_) if a_ - groups[-1][-1] < 25 else groups.append([a_]))
                if len(groups) > 1 and groups[0][0] + 360 - groups[-1][-1] < 25:
                    groups[0] += groups.pop()
                gang = [float(np.degrees(np.angle(np.mean(np.exp(1j * np.radians(gr)))))) % 360 for gr in groups]
                nang = [float(np.degrees(np.arctan2(-(poly[(i + 1) % len(poly)] - poly[i])[0],
                                                    (poly[(i + 1) % len(poly)] - poly[i])[1]))) % 360
                        for i in range(len(poly))]
                centers = [min(range(len(poly)), key=lambda i: abs((nang[i] - ga + 180) % 360 - 180)) for ga in gang]
            b2, text_rep = _text_on_faces(base, poly, pm, words, centers=centers, cap_mm=g["core_text_cap_mm"],
                                          depth=g["core_text_depth_mm"], z_mid=(plinth - 2.0) / 2,
                                          fill=g["core_text_fill"], tracking=g["core_text_tracking"])
            if b2.is_watertight:
                base = b2
            else:
                warnings.append("text: engraving result not watertight, left off")
                text_rep = None
        except Exception as e:
            warnings.append(f"text failed ({type(e).__name__}: {e})")
    dropped_b = list(bar.mesh_field.dropped)
    arch = None if one_piece else _clean(bar.mesh_field(fa, lo, voxel))
    dropped_a = [] if one_piece else list(bar.mesh_field.dropped)
    del fb, fa
    if dropped_b or dropped_a:
        warnings.append(f"loose bits removed: base {dropped_b[:5]}, arch {dropped_a[:5]} (mm3)")

    # ---- previews (orange base, green arch, blue bulb, grey driver)
    def bulb_parts():
        ball = trimesh.creation.icosphere(subdivisions=4, radius=Rg)
        ball.apply_translation(c)
        neck = trimesh.creation.cylinder(radius=g["core_neck_mm"] / 2 - 0.3, height=g["core_neck_len_mm"], sections=48)
        neck.apply_translation([c[0], c[1], seat + 3 - g["core_neck_len_mm"] / 2])
        disc = trimesh.creation.cylinder(radius=g["core_driver_mm"] / 2, height=g["core_disc_t_mm"], sections=64)
        disc.apply_translation([c[0], c[1], g["core_disc_t_mm"] / 2])
        bh = g["core_driver_h_mm"] if not hollow else max(5.0, min(g["core_driver_h_mm"],
                                                                     seat - g["core_neck_len_mm"] - g["core_disc_t_mm"] - 3))
        box = trimesh.creation.box([40, 30, bh])                     # stand-in for the board (hollow: what fits under the neck)
        box.apply_translation([c[0] - 8, c[1], g["core_disc_t_mm"] + bh / 2])
        spring = trimesh.creation.cylinder(radius=4, height=seat + 8 - g["core_neck_len_mm"] - g["core_disc_t_mm"],
                                           sections=24)
        spring.apply_translation([c[0], c[1], g["core_disc_t_mm"] + spring.extents[2] / 2])
        return [(ball, "#5aa0ff"), (neck, "#5aa0ff"), (disc, "#2b2b2b"), (box, "#555555"), (spring, "#222222")]

    lamp = bulb_parts()
    render = bar.render_meshes
    raw = [trimesh.Trimesh(v, f, process=False) for v, f in base_meshes + arch_meshes]
    render([(m, "#8fb4e0") for m in raw], os.path.join(out_dir, "step1_import.png"))
    A = [] if arch is None else [arch]                                  # one-piece kits have no arch
    a_off = [m.copy() for m in A]
    for m in a_off:
        m.apply_translation([0, 0, 45])
    render([(base, "#e8893f")] + [(m, "#3fb950") for m in a_off], os.path.join(out_dir, "step2_solid.png"))
    cy = float(c[1])
    def half(m):
        k = (m.vertices[m.faces][:, :, 1] <= cy + 0.01).all(axis=1)
        return m.submesh([np.flatnonzero(k)], append=True)
    render([(half(base), "#e8893f")] + [(half(m), "#3fb950") for m in A] + [(half(m), col) for m, col in lamp],
           os.path.join(out_dir, "step3_base.png"), direction="front", azimuth=180)
    render([(base, "#e8893f")] + [(m, "#3fb950") for m in A] + lamp[:2], os.path.join(out_dir, "preview_lamp.png"))

    # ---- colour (assembled, one palette), then split back into parts
    color = None
    colors = int(p.get("colors") or 0)
    labels_b = labels_a = pal = None
    if colors > 0:
        base = _refine_safe(base, max(1.0, 4 * voxel))
        if arch is not None:
            arch = _refine_safe(arch, max(1.0, 4 * voxel))
            A = [arch]
        team = p.get("team_color") or bar.TEAM_COLORS.get(meta["unit"][:3], "#888888")
        scaled = [{"verts": q["verts"] * s + sh, "tris": q["tris"], "uv": q.get("uv")} for q in pieces]
        cpts, ccols = bar.color_samples(scaled, meta["texture"], team, spacing=max(voxel, 0.25))
        pal_in = [x.strip() for x in str(p.get("palette") or "").split(",") if x.strip()] or None
        look = None
        if not pal_in and p.get("color_style", "game") == "game":
            ccols = bar.tone_game(ccols, bar.tone_curve(meta["unit"], ccols) if str(p.get("color_ref", "auto")) == "auto" else None)
            names = bar.GAME_SETS[min(max(colors, 2), 4)]
            pal_in = [bar.GAME_FILAMENTS[n] if n != "team" else team for n in names]
            look = [bar.GAME_LOOK[n] if n != "team" else team for n in names]
        both = trimesh.util.concatenate([base] + A)
        nb_ = len(base.faces)
        labels, pal, cstats = bar.colorize(both, cpts, ccols, colors, pal_in, p.get("base_color") or None,
                                           plinth if plinth > 0 else None, smooth=int(p.get("color_smooth", 8)),
                                           look=look)
        dark = int(np.argmin([sum(bar._hex(x)) for x in pal]))
        cent = both.triangles_center
        rc = np.hypot(cent[:, 0] - c[0], cent[:, 1] - c[1])
        hidden = ((rc < rb + 0.6) & (cent[:, 2] < floor_top + 0.5)) | ((rc < rn + 0.6) & (cent[:, 2] < seat - 0.5))
        if inner is not None:                                         # hollow shell: its inside walls
            ii = np.clip(np.round((cent - lo) / voxel).astype(int), 0, np.array(inner.shape) - 1)
            hidden |= inner[ii[:, 0], ii[:, 1], ii[:, 2]]
            for sc in screws:                                        # screw bosses
                hidden |= (np.hypot(cent[:, 0] - sc["x"], cent[:, 1] - sc["y"]) < g["core_screw_boss_mm"] / 2 + 0.6) & \
                          (cent[:, 2] < g["core_disc_t_mm"] + sc["boss_h_mm"] + 0.5)
            hidden |= (rc < g["core_driver_mm"] / 2 + 0.8) & (cent[:, 2] < g["core_disc_t_mm"] + 0.3)   # recess
            hidden[nb_:] = False                                      # (base faces only)
        labels[hidden] = dark                                         # insides: no tool changes for nothing
        nb = len(base.faces)
        labels_b, labels_a = labels[:nb], labels[nb:]
        color = {"palette": pal, "filaments": cstats, "team_color": team,
                 "texture": os.path.basename(meta["texture"]) if meta["texture"] else None}
        items = [(both.submesh([np.flatnonzero(labels == i)], append=True), col) for i, col in enumerate(pal)
                 if (labels == i).any()]
        render(items + lamp[:2], os.path.join(out_dir, "preview_color.png"))
        bar.write_color_glb(both, labels, pal, os.path.join(out_dir, stem + "_color.glb"))

    # ---- print layout: base as is; arch upright on its feet (flat bottoms), moved to z=0
    arch_p = arch.copy() if arch is not None else None
    if arch_p is not None and joint in ("cables", "sockets"):          # pins hang below the feet: print on the cap
        arch_p.apply_transform(trimesh.transformations.rotation_matrix(np.pi, [1, 0, 0]))
    if arch_p is not None:
        arch_p.apply_translation([0, 0, -arch_p.bounds[0][2]])
    base.export(os.path.join(out_dir, stem + ".stl"))
    base.export(os.path.join(out_dir, stem + "_base.stl"))
    if arch_p is not None:
        arch_p.export(os.path.join(out_dir, stem + "_arch.stl"))
    if color:
        bar.write_painted_3mf(base, labels_b, pal, os.path.join(out_dir, stem + "_color.3mf"), stem + "_base")
        bar.write_painted_3mf(base, labels_b, pal, os.path.join(out_dir, stem + "_base_color.3mf"), stem + "_base")
        if arch_p is not None:
            bar.write_painted_3mf(arch_p, labels_a, pal, os.path.join(out_dir, stem + "_arch_color.3mf"), stem + "_arch")
    render([(base, "#e8893f")] + ([(trimesh.Trimesh(arch_p.vertices + [base.bounds[1][0] - arch_p.bounds[0][0] + 10, 0, 0],
                                                     arch_p.faces), "#3fb950")] if arch_p is not None else []),
           os.path.join(out_dir, "preview_parts.png"))
    render([(base, "#e8893f")], os.path.join(out_dir, "preview_iso.png"))
    render([(base, "#e8893f")] + [(m, "#3fb950") for m in A], os.path.join(out_dir, "preview_front.png"), direction="front")
    bar.make_sheet(out_dir, [("step1_import.png", "1  game model"),
                             ("step2_solid.png", "2  one print" if one_piece else "2  base + arch (2 prints)"),
                             ("step3_base.png", "3  cut-away: bulb, neck, spring, driver"),
                             ("preview_parts.png", "4  print parts"),
                             ("preview_color.png", f"5  colours ({len(pal)} filaments)" if color else "")])

    both = trimesh.util.concatenate([base] + A)
    sm, comz = bar._support_margin(both)
    tip = float(np.degrees(np.arctan2(sm, comz)))
    lo_, hi_ = both.bounds
    core = {"mount": "kit", "ball_diameter_mm": g["core_ball_mm"], "cavity_diameter_mm": round(2 * Rc, 1),
            "globe_center_height_mm": round(float(cz), 1), "plinth_mm": round(plinth, 1), "riser_mm": 0.0,
            "seat_height_mm": round(float(seat), 1), "neck_pocket_mm": [round(2 * rn, 1), round(seat - floor_top, 1)],
            "spring_hole_mm": g["core_spring_hole_mm"], "driver_bay_mm": [round(2 * rb, 1), round(bay_top, 1)],
            "joint": joint, "tab": tab, "pegs": len(pegs), "peg_mm": [round(2 * q[2], 1) for q in pegs], "vents": len(vents),
            "cable_notch_mm": [g["core_cable_mm"], g["core_cable_mm"]] if g["core_cable_mm"] > 0 else None,
            "arch_size_mm": [round(float(v), 1) for v in arch_p.extents] if arch_p is not None else None,
            "wall_mm": g["core_wall_mm"] if hollow else None, "screws": screws,
            "floor_mm": float(g.get("core_floor_mm", 0) or 0) if hollow else None, "text": text_rep, "ports": ports if hollow else None,
            "disc_mm": [g["core_driver_mm"], g["core_disc_t_mm"]], "bottom_opening": opening,
            "base_size_mm": [round(float(v), 1) for v in base.extents]}
    if joint == "pegs" and len(pegs) < len(feet):
        warnings.append(f"{len(feet) - len(pegs)} of {len(feet)} arch feet have no peg")
    return {
        "unit": meta, "scale_mm_per_elmo": round(s, 4), "dropped_pieces": dropped, "voxel_mm": round(voxel, 3),
        "size_mm": [round(float(v), 1) for v in hi_ - lo_],
        "watertight": bool(all(m.is_watertight for m in [base] + A)), "bodies": 1 + len(A),
        "volume_cm3": round(float(sum(m.volume for m in [base] + A)) / 1000, 2), "triangles": int(len(both.faces)),
        "stability": {"tip_angle_deg": round(tip, 1), "stands": tip > 0}, "base": {}, "lift_mm": 0.0,
        "pose": "rest", "color": color, "core": core, "pieces_fused_before_base": 2, "warnings": warnings,
        "params": p, "_color_faces": None,
    }
