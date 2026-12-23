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
                "core_switch_w_mm": 22.0, "core_switch_reach_mm": 18.0, "core_switch_h_mm": 17.0, "core_platform_mm": 0.0, "core_platform_margin_mm": 6.0, "arch_split_z": 0.0, "kit_voxel_mm": 0.3}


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
    base_m, arch_m, brackets = [], [], []
    for q in pieces:
        tm = trimesh.Trimesh(q["verts"], q["tris"], process=True)
        for comp in tm.split(only_watertight=False):
            is_arch = comp.bounds[0][2] >= thr
            (base_m, arch_m)[int(is_arch)].append(comp)
            if joint == "sockets" and not is_arch and comp.bounds[0][2] >= 0.66 * c0[2]:
                brackets.append(comp)
    if not arch_m:
        raise ValueError("lamp kit: found no separate cage/arch above the core")
    sh = np.array([0, 0, plinth])
    base_meshes = [(np.asarray(m.vertices) * s + sh, np.asarray(m.faces)) for m in base_m]
    arch_meshes = [(np.asarray(m.vertices) * s + sh, np.asarray(m.faces)) for m in arch_m]
    z_foot = min(v[:, 2].min() for v, _ in arch_meshes)               # bottom of the arch's feet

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
    fa, _, _ = bar.solidify_field(arch_meshes, mf, voxel, 0, lo=lo, hi=hi)
    shape = fb.shape
    X = (lo[0] + np.arange(shape[0]) * voxel)[:, None, None]
    Y = (lo[1] + np.arange(shape[1]) * voxel)[None, :, None]
    Z = (lo[2] + np.arange(shape[2]) * voxel)[None, None, :]
    rho = np.sqrt((X - c[0]) ** 2 + (Y - c[1]) ** 2)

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
    fb = np.minimum(fb, Z - 0.0)                                        # flat bottom
    # pedestals: in the game the arch's feet barely touch the hoses below; fill each foot's footprint down to the
    # base (<= 14 mm) so the separate arch has something to sit on and a peg can go in (the cavity cut trims it)
    kf = int(round((z_foot - lo[2]) / voxel))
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
               "hole_depth_mm": round(z_bt - z_foot, 1)}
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
            rd_ = g["core_driver_mm"] / 2 + 0.3 if g["core_screws"] > 0 and g["core_driver_mm"] > 0 else 0.0
            reach = filled & (rho > rd_ + 1.0) & (Z > ft)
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
        rd_in = g["core_driver_mm"] / 2 + 0.3
        skin = lambda sdf, k=2.0: np.minimum(sdf, np.where(filled, D - k, -1.0))   # cuts never break the outside
        iw = g["core_inner_wall_mm"]
        if iw > 0 and g["core_driver_mm"] > 0:
            # headroom for the driver's parts: above the disc, thin everything to iw under the outside surfaces
            # (keeping iw around the neck pocket too). Reached through the disc hole, so supports come out.
            fb = np.minimum(fb, -skin(np.minimum(np.minimum(rd_in - 1.0 - rho, Z - g["core_disc_t_mm"]),
                                                 -post - iw), iw))
        inner = filled & (D >= t - 2.5 * voxel)                           # the hollow's walls (painted plain, below)
        # driver disc screwed on from below: flush recess + bosses (up to the shell above) with pilot holes
        screws = []
        if g["core_screws"] > 0 and g["core_driver_mm"] > 0:
            dt = g["core_disc_t_mm"]
            rd = g["core_driver_mm"] / 2 + 0.3
            fb = np.minimum(fb, -np.minimum(rd - rho, dt - Z))           # recess: the disc sits flush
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
                screws.append({"angle": round(ang_ % 360, 1), "x": round(float(bx), 1), "y": round(float(by), 1),
                               "boss_from_mm": round(float(zb), 1), "boss_h_mm": round(float(z_top - dt), 1),
                               "hole_depth_mm": round(float(depth), 1)})
        if g["core_jack_angle"] >= 0:
            # power cable: a round hole straight out from the jack (on the disc edge, facing out) through the outside,
            # sleeved where it crosses the hollow so nobody sees into it
            a_ = np.radians(g["core_jack_angle"])
            ua = (X - c[0]) * np.cos(a_) + (Y - c[1]) * np.sin(a_)
            va = -(X - c[0]) * np.sin(a_) + (Y - c[1]) * np.cos(a_)
            rj = g["core_jack_mm"] / 2
            rad = np.sqrt(va ** 2 + (Z - g["core_jack_z_mm"]) ** 2)
            fb = np.maximum(fb, np.where(filled, np.minimum(rj + 2.0 - rad, ua - rd_in), -1.0))
            fb = np.minimum(fb, -np.minimum(rj - rad, ua - rd_in + 8.0))
            # the jack itself + its round cap: room inside the disc edge (never through the outside)
            fb = np.minimum(fb, -skin(np.minimum(np.minimum(9.0 - np.abs(va), np.minimum(ua - rd_in + 16.0, rd_in - ua)),
                                                 np.minimum(Z - g["core_disc_t_mm"], g["core_disc_t_mm"] + 16.0 - Z))))
            ports["jack"] = {"angle": g["core_jack_angle"], "hole_mm": g["core_jack_mm"], "z_mm": g["core_jack_z_mm"]}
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
            fb = np.maximum(fb, np.where(filled & (rho > rd_in), pocket(2.0), -1.0))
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
    dropped_b = list(bar.mesh_field.dropped)
    arch = _clean(bar.mesh_field(fa, lo, voxel))
    dropped_a = list(bar.mesh_field.dropped)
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
    a_off = arch.copy()
    a_off.apply_translation([0, 0, 45])
    render([(base, "#e8893f"), (a_off, "#3fb950")], os.path.join(out_dir, "step2_solid.png"))
    cy = float(c[1])
    def half(m):
        k = (m.vertices[m.faces][:, :, 1] <= cy + 0.01).all(axis=1)
        return m.submesh([np.flatnonzero(k)], append=True)
    render([(half(base), "#e8893f"), (half(arch), "#3fb950")] + [(half(m), col) for m, col in lamp],
           os.path.join(out_dir, "step3_base.png"), direction="front", azimuth=180)
    render([(base, "#e8893f"), (arch, "#3fb950")] + lamp[:2], os.path.join(out_dir, "preview_lamp.png"))

    # ---- colour (assembled, one palette), then split back into parts
    color = None
    colors = int(p.get("colors") or 0)
    labels_b = labels_a = pal = None
    if colors > 0:
        base = _refine_safe(base, max(1.0, 4 * voxel))
        arch = _refine_safe(arch, max(1.0, 4 * voxel))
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
        both = trimesh.util.concatenate([base, arch])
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
    arch_p = arch.copy()
    if joint in ("cables", "sockets"):                                 # pins hang below the feet: print on the cap
        arch_p.apply_transform(trimesh.transformations.rotation_matrix(np.pi, [1, 0, 0]))
    arch_p.apply_translation([0, 0, -arch_p.bounds[0][2]])
    base.export(os.path.join(out_dir, stem + ".stl"))
    base.export(os.path.join(out_dir, stem + "_base.stl"))
    arch_p.export(os.path.join(out_dir, stem + "_arch.stl"))
    if color:
        bar.write_painted_3mf(base, labels_b, pal, os.path.join(out_dir, stem + "_color.3mf"), stem + "_base")
        bar.write_painted_3mf(base, labels_b, pal, os.path.join(out_dir, stem + "_base_color.3mf"), stem + "_base")
        bar.write_painted_3mf(arch_p, labels_a, pal, os.path.join(out_dir, stem + "_arch_color.3mf"), stem + "_arch")
    render([(base, "#e8893f"), (trimesh.Trimesh(arch_p.vertices + [base.bounds[1][0] - arch_p.bounds[0][0] + 10, 0, 0],
                                                arch_p.faces), "#3fb950")], os.path.join(out_dir, "preview_parts.png"))
    render([(base, "#e8893f")], os.path.join(out_dir, "preview_iso.png"))
    render([(base, "#e8893f"), (arch, "#3fb950")], os.path.join(out_dir, "preview_front.png"), direction="front")
    bar.make_sheet(out_dir, [("step1_import.png", "1  game model"), ("step2_solid.png", "2  base + arch (2 prints)"),
                             ("step3_base.png", "3  cut-away: bulb, neck, spring, driver"),
                             ("preview_parts.png", "4  print parts"),
                             ("preview_color.png", f"5  colours ({len(pal)} filaments)" if color else "")])

    sm, comz = bar._support_margin(trimesh.util.concatenate([base, arch]))
    tip = float(np.degrees(np.arctan2(sm, comz)))
    both = trimesh.util.concatenate([base, arch])
    lo_, hi_ = both.bounds
    core = {"mount": "kit", "ball_diameter_mm": g["core_ball_mm"], "cavity_diameter_mm": round(2 * Rc, 1),
            "globe_center_height_mm": round(float(cz), 1), "plinth_mm": round(plinth, 1), "riser_mm": 0.0,
            "seat_height_mm": round(float(seat), 1), "neck_pocket_mm": [round(2 * rn, 1), round(seat - floor_top, 1)],
            "spring_hole_mm": g["core_spring_hole_mm"], "driver_bay_mm": [round(2 * rb, 1), round(bay_top, 1)],
            "joint": joint, "tab": tab, "pegs": len(pegs), "peg_mm": [round(2 * q[2], 1) for q in pegs], "vents": len(vents),
            "cable_notch_mm": [g["core_cable_mm"], g["core_cable_mm"]] if g["core_cable_mm"] > 0 else None,
            "arch_size_mm": [round(float(v), 1) for v in arch_p.extents],
            "wall_mm": g["core_wall_mm"] if hollow else None, "screws": screws,
            "floor_mm": float(g.get("core_floor_mm", 0) or 0) if hollow else None, "ports": ports if hollow else None,
            "disc_mm": [g["core_driver_mm"], g["core_disc_t_mm"]], "bottom_opening": opening,
            "base_size_mm": [round(float(v), 1) for v in base.extents]}
    if joint == "pegs" and len(pegs) < len(feet):
        warnings.append(f"{len(feet) - len(pegs)} of {len(feet)} arch feet have no peg")
    return {
        "unit": meta, "scale_mm_per_elmo": round(s, 4), "dropped_pieces": dropped, "voxel_mm": round(voxel, 3),
        "size_mm": [round(float(v), 1) for v in hi_ - lo_],
        "watertight": bool(base.is_watertight and arch.is_watertight), "bodies": 2,
        "volume_cm3": round(float(base.volume + arch.volume) / 1000, 2), "triangles": int(len(both.faces)),
        "stability": {"tip_angle_deg": round(tip, 1), "stands": tip > 0}, "base": {}, "lift_mm": 0.0,
        "pose": "rest", "color": color, "core": core, "pieces_fused_before_base": 2, "warnings": warnings,
        "params": p, "_color_faces": None,
    }
