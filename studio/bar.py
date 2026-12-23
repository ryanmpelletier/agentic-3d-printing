"""Beyond All Reason (BAR) unit models -> printable miniatures.

Model source: github.com/beyond-all-reason/Beyond-All-Reason, objects3d/Units/<unit>.s3o, pinned to BAR_REF.
Each model file carries its own licence (objects3d/LICENSE_MANIFEST.md); we record it with every design.

Pipeline (each step can be rendered for inspection):
  1. import   parse .s3o, apply the piece hierarchy offsets, convert Y-up -> Z-up, scale to mm
  2. solidify voxel SDF: every surface thickened to >= min_feature, closed volumes filled, pieces fused
  3. base     add a display base (round, chamfered), sink the feet into it; flying units get a stand post
  4. check    one watertight body, minimum thickness, centre of mass over the base, tipping angle
"""
import io
import json
import os
import re
import struct
import urllib.error
import urllib.request

import numpy as np

BAR_REPO = "beyond-all-reason/Beyond-All-Reason"
BAR_REF = os.environ.get("BAR_REF", "9997f2fd334fb48648bb0eaaaecad826cea24969")
CACHE = os.environ.get("BAR_CACHE", "/exports/designs/.bar_cache")
RAW = f"https://raw.githubusercontent.com/{BAR_REPO}/{BAR_REF}/"


# ---------- fetching (cached, pinned commit) ----------
def _fetch(rel):
    path = os.path.join(CACHE, BAR_REF[:12], rel)
    if not os.path.isfile(path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        req = urllib.request.Request(RAW + rel, headers={"User-Agent": "ai3d-studio"})
        with urllib.request.urlopen(req, timeout=60) as r:
            data = r.read()
        tmp = path + ".part"
        open(tmp, "wb").write(data)
        os.replace(tmp, path)
    return open(path, "rb").read()


def unit_names():
    d = json.loads(_fetch("language/en/units.json"))["units"]
    return d["names"], d["descriptions"]


def licenses():
    """model path (relative to objects3d/) -> (licence, author)"""
    out = {}
    for line in _fetch("objects3d/LICENSE_MANIFEST.md").decode().splitlines():
        m = re.match(r"\|\s*`([^`]+)`\s*\|\s*([^|]+?)\s*\|\s*([^|]+?)\s*\|", line)
        if m:
            lic = m.group(2).strip("` _")
            out[m.group(1)] = ("awaiting licence (all rights reserved by the author)" if lic.startswith("awaiting")
                               else lic, m.group(3).strip())
    return out


def license_note(lic):
    if lic.startswith(("CC-BY", "CC0", "GPL")):
        return "shareable under its licence (credit the author; CC-BY-SA = share-alike)"
    return "personal use only: do not share or sell the STL"


def search_units(query="", limit=40):
    names, descs = unit_names()
    q = query.strip().lower()
    faction = {"armada": "arm", "cortex": "cor", "legion": "leg"}
    pre = [faction[w] for w in q.split() if w in faction]
    words = [w for w in q.split() if w not in faction]
    hits = []
    for code, name in names.items():
        desc = descs.get(code, "")
        hay = f"{code} {name} {desc}".lower()
        if (not pre or code.startswith(tuple(pre))) and all(w in hay for w in words):
            hits.append((code, name, desc))
    # prefer exact code/name matches, then shorter codes (base units over variants)
    hits.sort(key=lambda h: (h[0] != q and h[1].lower() != q, not h[0].startswith(("arm", "cor", "leg")), len(h[0])))
    return hits[:limit]


# ---------- .s3o parsing ----------
_HDR = struct.Struct("<12sIfffffIIII")
_PIECE = struct.Struct("<10I3f")


def parse_s3o(data):
    """Return (pieces, header). pieces: list of dict(name, verts (N,3) world-space Spring coords, tris (M,3))."""
    magic, version, radius, height, mx, my, mz, root, _coll, _t1, _t2 = _HDR.unpack_from(data, 0)
    if not magic.startswith(b"Spring unit"):
        raise ValueError("not an .s3o file")

    def cstr(off):
        return data[off:data.index(b"\0", off)].decode("latin-1")

    pieces = []

    def walk(off, parent_offset, depth=0, parent=-1):
        (name_off, n_child, child_off, n_vert, vert_off, _vtype, prim, n_idx, idx_off, _c,
         ox, oy, oz) = _PIECE.unpack_from(data, off)
        origin = parent_offset + np.array([ox, oy, oz])
        name = cstr(name_off)
        me = len(pieces)
        node = {"name": name, "offset": np.array([ox, oy, oz], float), "parent": parent, "depth": depth,
                "local": np.zeros((0, 3)), "tris": np.zeros((0, 3), np.int64)}
        pieces.append(node)
        if n_vert and n_idx:
            raw8 = np.frombuffer(data, dtype="<f4", count=n_vert * 8, offset=vert_off).reshape(n_vert, 8)
            v, node["uv"] = raw8[:, :3], raw8[:, 6:8].astype(np.float64)
            idx = np.frombuffer(data, dtype="<u4", count=n_idx, offset=idx_off).astype(np.int64)
            if prim == 0:                      # triangles
                tris = idx[: len(idx) // 3 * 3].reshape(-1, 3)
            elif prim == 2:                    # quads
                q = idx[: len(idx) // 4 * 4].reshape(-1, 4)
                tris = np.concatenate([q[:, [0, 1, 2]], q[:, [0, 2, 3]]])
            else:                              # triangle strips (with 0xFFFFFFFF restarts)
                tl, strip = [], []
                for i in idx:
                    if i == 0xFFFFFFFF:
                        strip = []
                        continue
                    strip.append(i)
                    if len(strip) >= 3:
                        a, b, c = strip[-3:]
                        tl.append((a, b, c) if len(strip) % 2 else (b, a, c))
                tris = np.array(tl, dtype=np.int64).reshape(-1, 3)
            tris = tris[(tris < n_vert).all(axis=1)]
            node["local"], node["tris"] = v.astype(np.float64), tris
        node["verts"] = node["local"] + origin
        node["origin"] = origin
        kids = np.frombuffer(data, dtype="<u4", count=n_child, offset=child_off) if n_child else []
        for k in kids:
            walk(int(k), origin, depth + 1, me)

    walk(root, np.zeros(3))
    tex = cstr(_t1) if _t1 else ""
    return pieces, {"radius": radius, "height": height, "mid": (mx, my, mz), "version": version, "texture": tex}


def _rot(rx, ry, rz):
    """Recoil piece rotation (degrees, Spring axes): applied Y (heading), then X (pitch), then Z (roll)."""
    a, b, c = np.radians([rx, ry, rz]) * POSE_SIGN
    X = np.array([[1, 0, 0], [0, np.cos(a), -np.sin(a)], [0, np.sin(a), np.cos(a)]])
    Y = np.array([[np.cos(b), 0, np.sin(b)], [0, 1, 0], [-np.sin(b), 0, np.cos(b)]])
    Z = np.array([[np.cos(c), -np.sin(c), 0], [np.sin(c), np.cos(c), 0], [0, 0, 1]])
    return Y @ X @ Z


POSE_SIGN = np.array([1.0, 1.0, 1.0])  # verified: walk keyframes stride forward with +1


def apply_pose(pieces, turns=None, moves=None):
    """Recompute world-space verts (Spring axes) with per-piece turns {name: [rx,ry,rz] deg} and moves {name: [x,y,z]}."""
    turns, moves = turns or {}, moves or {}
    R, T = [], []
    for p in pieces:
        r = _rot(*turns.get(p["name"], (0, 0, 0)))
        t = p["offset"] + np.array(moves.get(p["name"], (0, 0, 0)), float)
        if p["parent"] >= 0:
            pr, pt = R[p["parent"]], T[p["parent"]]
            r, t = pr @ r, pt + pr @ t
        R.append(r)
        T.append(t)
        p["verts"] = p["local"] @ r.T + t
        p["origin"] = t
    return pieces


def spring_to_zup(v):
    """Spring/Recoil model space (Y up, left-handed X) -> print space (Z up). Proper rotation, no mirroring."""
    return np.stack([-v[:, 0], v[:, 2], v[:, 1]], axis=1)


def load_unit(code):
    """Fetch and parse a unit; returns (pieces in Z-up model units, meta)."""
    code = code.strip().lower()
    if not re.fullmatch(r"[a-z0-9_]{2,40}", code):
        raise ValueError("unit code looks wrong; use bar_search_units to find it (e.g. armpw)")
    rel = f"Units/{code}.s3o"
    try:
        data = _fetch("objects3d/" + rel)
    except Exception as e:
        raise ValueError(f"No model objects3d/{rel} in BAR @ {BAR_REF[:8]} ({e}). Use bar_search_units.")
    pieces, hdr = parse_s3o(data)
    names, descs = unit_names()
    lic, author = licenses().get(rel, ("unrecorded (treat as all rights reserved)", "unknown"))
    meta = {"unit": code, "name": names.get(code, code), "description": descs.get(code, ""), "license": lic,
            "author": author, "license_note": license_note(lic),
            "source": f"https://github.com/{BAR_REPO}/blob/{BAR_REF}/objects3d/{rel}", **hdr}
    return pieces, meta


def markers(pieces):
    """Z-up positions of every piece origin (emitters like `emit`, `flare` are empty marker pieces)."""
    return {p["name"]: spring_to_zup(np.asarray(p["origin"], float)[None])[0] for p in pieces}


def finalize(pieces):
    """Spring -> Z-up world verts for geometry-bearing pieces only."""
    return [{"name": p["name"], "verts": spring_to_zup(p["verts"]), "tris": p["tris"], "depth": p["depth"],
             "uv": p.get("uv")} for p in pieces if len(p["tris"])]


def unit_def_flags(code):
    """Read the unit's definition file for flags that matter for printing (flying, hover)."""
    tree_p = os.path.join(CACHE, BAR_REF[:12], "_unit_paths.json")
    if not os.path.isfile(tree_p):
        req = urllib.request.Request(f"https://api.github.com/repos/{BAR_REPO}/git/trees/{BAR_REF}?recursive=1",
                                     headers={"User-Agent": "ai3d-studio"})
        with urllib.request.urlopen(req, timeout=60) as r:
            tree = json.load(r)["tree"]
        paths = {os.path.basename(t["path"])[:-4].lower(): t["path"] for t in tree
                 if t["path"].startswith("units/") and t["path"].endswith(".lua")}
        os.makedirs(os.path.dirname(tree_p), exist_ok=True)
        json.dump(paths, open(tree_p, "w"))
    paths = json.load(open(tree_p))
    src = _fetch(paths[code]).decode("utf-8", "replace").lower() if code in paths else ""
    flag = lambda k: re.search(rf"\b{k}\s*=\s*true", src) is not None
    return {"can_fly": flag("canfly"), "building": "/buildings/" in paths.get(code, "").lower() or "yardmap" in src, "hover": "hover" in src and "movementclass" in src and "hover" in
            (re.search(r'movementclass\s*=\s*"([^"]+)"', src) or [None, ""])[1], "def_path": paths.get(code)}


# ---------- geometry pipeline ----------
def visible_pieces(pieces, exclude=()):
    """Drop pieces the game hides by parking them underground (commander medals/crown etc.) or that were excluded."""
    keep, dropped = [], []
    for p in pieces:
        if p["name"] in exclude or p["verts"][:, 2].max() < -0.5:
            dropped.append(p["name"])
        else:
            keep.append(p)
    return keep, dropped


def _surface_samples(V, F, spacing):
    """Deterministic, roughly uniform points on every triangle (barycentric lattice, finer for big triangles)."""
    A, B, C = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]
    longest = np.max(np.stack([np.linalg.norm(B - A, axis=1), np.linalg.norm(C - B, axis=1),
                               np.linalg.norm(A - C, axis=1)]), axis=0)
    n = np.clip(np.ceil(longest / spacing).astype(int), 1, 400)
    out = [V]
    for k in np.unique(n):
        sel = n == k
        i, j = np.meshgrid(np.arange(k + 1), np.arange(k + 1), indexing="ij")
        m = (i + j) <= k
        u, v = (i[m] / k), (j[m] / k)
        w = 1 - u - v
        a, b, c = A[sel], B[sel], C[sel]
        pts = a[:, None, :] * w[None, :, None] + b[:, None, :] * u[None, :, None] + c[:, None, :] * v[None, :, None]
        out.append(pts.reshape(-1, 3))
    return np.concatenate(out)


def _chamfered_disc_sdf(X, Y, Z, cx, cy, R, top, chamfer):
    rho = np.hypot(X - cx, Y - cy)
    return np.minimum.reduce([R - rho, Z, top - Z, (R - chamfer + (top - Z) - rho) / np.sqrt(2)])


def _cyl_sdf(X, Y, Z, cx, cy, r, z0, z1):
    return np.minimum.reduce([r - np.hypot(X - cx, Y - cy), Z - z0, z1 - Z])


def solidify_field(meshes, min_feature, voxel, pad, lo=None, hi=None):
    """Signed field f (>0 inside) on a grid: union of all surfaces thickened to min_feature, closed volumes filled.
    `lo`/`hi` force the grid box (to put several parts on one grid)."""
    from scipy import ndimage
    from scipy.spatial import cKDTree

    V = np.concatenate([m[0] for m in meshes])
    if lo is None:
        lo, hi = V.min(0) - pad, V.max(0) + pad
    lo, hi = np.asarray(lo, float), np.asarray(hi, float)
    shape = np.ceil((hi - lo) / voxel).astype(int) + 1
    pts = np.concatenate([_surface_samples(v, f, voxel * 0.5) for v, f in meshes])
    idx = np.clip(np.round((pts - lo) / voxel).astype(int), 0, shape - 1)
    surf = np.zeros(shape, bool)
    surf[idx[:, 0], idx[:, 1], idx[:, 2]] = True
    r = min_feature / 2
    coarse = ndimage.distance_transform_edt(~surf) * voxel           # voxel-accurate distance to surface
    band = coarse <= r + 2 * voxel
    d = np.full(shape, np.inf)
    bi = np.argwhere(band)
    d[band], _ = cKDTree(pts).query(lo + bi * voxel, workers=-1)      # precise distance near the surface
    shell = d <= r
    filled = ndimage.binary_fill_holes(shell)                        # closed volumes become solid
    f = np.where(np.isfinite(d), r - d, -(coarse - r))
    f[filled & ~shell] = np.maximum(f[filled & ~shell], voxel)       # interior of closed volumes counts as inside
    return f, lo, voxel


def mesh_field(f, lo, voxel):
    import trimesh
    from skimage.measure import marching_cubes

    from scipy import ndimage

    lab, n = ndimage.label(f > 0)
    if n > 1:                                                        # keep the main body; report real loose parts
        sizes = np.bincount(lab.ravel())[1:] * voxel ** 3
        keep = int(np.argmax(sizes)) + 1
        mesh_field.dropped = [round(float(v), 1) for i, v in enumerate(sizes) if i + 1 != keep and v > 1.0]
        f = np.where(lab == keep, f, np.minimum(f, -voxel))
    else:
        mesh_field.dropped = []
    solid = f > 0                                                    # fill sealed internal air pockets
    holes = ndimage.binary_fill_holes(solid) & ~solid
    if holes.any():
        f = np.where(holes, voxel, f)
    f = np.where(f == 0.0, -1e-6, f)                                 # exact zeros on grid nodes -> degenerate faces
    fp = np.pad(f, 1, constant_values=-1.0)                          # guarantee closed surfaces at the grid edge
    verts, faces, _, _ = marching_cubes(fp, 0.0, spacing=(voxel,) * 3, allow_degenerate=False)
    m = trimesh.Trimesh(verts + lo - voxel, faces[:, ::-1], process=True)
    if m.volume < 0:
        m.invert()
    m = simplify(m, voxel * 0.25)
    parts = m.split(only_watertight=False)
    if len(parts) > 1:                                               # drop zero-volume specks left by simplify
        parts = [q for q in parts if abs(q.volume) > 0.5]
        m = trimesh.util.concatenate(parts) if parts else m
    return m


def simplify(m, tol):
    """Merge near-coplanar marching-cubes triangles (keeps the mesh manifold); typically 5-10x fewer faces."""
    import manifold3d as mf
    import trimesh

    try:
        man = mf.Manifold(mf.Mesh(vert_properties=np.asarray(m.vertices, np.float32),
                                  tri_verts=np.asarray(m.faces, np.uint32)))
        sm = man.simplify(tol)
        if sm.status() != mf.Error.NoError or sm.is_empty():
            return m
        out = sm.to_mesh()                                           # manifold by construction; don't re-merge
        return trimesh.Trimesh(np.asarray(out.vert_properties, np.float64)[:, :3], np.asarray(out.tri_verts),
                               process=False)
    except Exception:
        return m


def refine(m, edge):
    """Split triangles until no edge is longer than `edge` mm (manifold-preserving; same shape, more triangles), so
    per-triangle colour boundaries can follow the texture instead of long simplification slivers."""
    import manifold3d as mf
    import trimesh

    try:
        man = mf.Manifold(mf.Mesh(vert_properties=np.asarray(m.vertices, np.float32),
                                  tri_verts=np.asarray(m.faces, np.uint32))).refine_to_length(edge)
        out = man.to_mesh()
        r = trimesh.Trimesh(np.asarray(out.vert_properties, np.float64)[:, :3], np.asarray(out.tri_verts),
                            process=False)
        return r if r.is_watertight else m
    except Exception:
        return m


def _support_margin(m, z_tol=0.4):
    """Signed distance (mm) from the centre of mass (projected) to the edge of the contact polygon, and COM height."""
    from scipy.spatial import ConvexHull

    com = m.center_mass
    P = m.vertices[m.vertices[:, 2] <= m.bounds[0, 2] + z_tol][:, :2]
    if len(P) < 3:
        return -1.0, float(com[2])
    hull = ConvexHull(P)
    # hull.equations: a*x + b*y + c <= 0 inside, (a,b) unit normal
    dist = -(hull.equations[:, :2] @ com[:2] + hull.equations[:, 2])
    return float(dist.min()), float(com[2])


RENDER = True   # squad plates build many units; they switch per-unit renders off


def render_meshes(items, path, direction="iso", azimuth=None, elevation=0.0, force=False):
    """items: list of (trimesh, color). Writes a PNG via build123d-mcp's patched VTK renderer."""
    if not (RENDER or force):
        return
    from build123d_mcp.tools.render import _vtk_render_tesselated

    data = [(f"m{i}", [tuple(v) for v in m.vertices.tolist()], [tuple(f) for f in m.faces.tolist()], c)
            for i, (m, c) in enumerate(items)]
    if azimuth is None:
        # BAR units face +Y. The renderer's conventions differ per view (verified with the Pawn's guns):
        # "iso" at az 0 and "front" at az 180 both look at the unit's face.
        azimuth = 180.0 if direction == "front" else 0.0
    open(path, "wb").write(_vtk_render_tesselated(data, direction, "", None, azimuth, elevation))


PIECE_COLORS = ["#8fb8de", "#f4a582", "#a6d96a", "#fddc84", "#c2a5cf", "#f7b6d2", "#80cdc1", "#dfc27d"]


def build_miniature(params, out_dir, stem):
    """Run the whole pipeline; writes <stem>.stl and step_*.png into out_dir; returns a summary dict."""
    import trimesh

    p = {"unit": "", "height_mm": 0.0, "mm_per_elmo": 1.0, "min_feature": 1.2, "base": "auto",
         "base_diameter": 0.0, "lift_mm": -1.0, "exclude_pieces": "", "pose": "rest", "core_ball_mm": 0.0,
         "core_piece": "emit", "core_clearance_mm": 1.5, "core_stand_mm": 0.0, "width_mm": 0.0, "core_split": "auto", "colors": 0,
         "core_mount": "auto", "core_center_mm": 0.0, "core_cable_mm": 10.0,
         "palette": "", "team_color": "", "base_color": "", "voxel_mm": 0.0, "orb": "auto",
         "color_style": "game", **params}
    pose_info = None
    if str(p.get("core_mount", "")).lower() == "kit":                 # bare bulb + driver board built into the model
        import lamp_kit
        return lamp_kit.build({"unit": p["unit"], **params}, out_dir, stem)   # kit defaults, not lamp-mode ones
    if p.get("mesh_path"):                                            # any mesh (e.g. AI-generated), Z up
        gm = trimesh.load(p["mesh_path"], force="mesh", process=True)
        uv, tex = None, None
        vis = getattr(gm, "visual", None)
        if getattr(vis, "uv", None) is not None and len(vis.uv) == len(gm.vertices):   # textured (TRELLIS.2 GLB)
            img = getattr(vis.material, "baseColorTexture", None) or getattr(vis.material, "image", None)
            if img is not None:
                uv, tex = np.asarray(vis.uv, float), os.path.join(out_dir, "_texture.png")
                img.convert("RGB").save(tex)
        pieces = [{"name": "mesh", "verts": np.asarray(gm.vertices, float), "tris": np.asarray(gm.faces),
                   "depth": 0, "uv": uv}]
        meta = {"unit": "mesh", "texture": tex}
        flags = {"can_fly": False, "building": False}
        marks, dropped = {}, []
    else:
        pieces, meta = load_unit(p["unit"])
        flags = unit_def_flags(meta["unit"])
        if p.get("pose") not in (None, "", "rest"):
            turns, moves, pose_info = resolve_pose(meta["unit"], p["pose"])
            apply_pose(pieces, turns, moves)
        marks = markers(pieces)
        pieces = finalize(pieces)
        excl = {s.strip() for s in str(p["exclude_pieces"]).split(",") if s.strip()}
        if float(p["core_ball_mm"]) > 0:                              # lamp mode: spinning parts around the core
            excl |= spinning_pieces(meta["unit"])                     # would lose their hub to the ball/stand
        pieces, dropped = visible_pieces(pieces, excl)
    if not pieces:
        raise ValueError("no visible geometry left")
    V = np.concatenate([q["verts"] for q in pieces])
    model_h = float(V[:, 2].max() - min(V[:, 2].min(), 0))
    model_w = float(max(V[:, 0].max() - V[:, 0].min(), V[:, 1].max() - V[:, 1].min()))
    s = (float(p["height_mm"]) / model_h if float(p["height_mm"]) > 0 else
         float(p["width_mm"]) / model_w if float(p["width_mm"]) > 0 else (float(p["mm_per_elmo"]) or 1.0))
    core = None
    if float(p["core_ball_mm"]) > 0:                                  # lamp mode: hollow for a real plasma/LED ball
        if p["core_piece"] not in marks:
            raise ValueError(f"no piece named {p['core_piece']!r}; pieces: {sorted(marks)}")
        c0 = marks[p["core_piece"]]
        pts = np.concatenate([_surface_samples(q["verts"], q["tris"], 1.0) for q in pieces])
        d = np.linalg.norm(pts - c0, axis=1)
        above = pts[:, 2] > c0[2] - 0.25 * (pts[:, 2].max() - c0[2])  # ignore the floor under the core
        free_r = float(d[above].min())                                # space around the core, touching nothing
        ball_r = float(p["core_ball_mm"]) / 2 + float(p["core_clearance_mm"])
        if float(p["height_mm"]) <= 0 and float(p["width_mm"]) <= 0 and float(p["mm_per_elmo"]) in (0.0, 1.0):
            s = ball_r / free_r                                       # scale the building so the ball fits its cage
        mount = str(p["core_mount"]).lower()
        if mount == "auto":
            mount = "sleeve" if float(p["core_stand_mm"]) > 0 or float(p["core_center_mm"]) > 0 else "split"
        core = {"center_model": c0, "free_radius_model": free_r, "ball_r": ball_r, "mount": mount,
                "clear": float(p["core_clearance_mm"]), "cable": float(p["core_cable_mm"])}
    orb = None
    want_orb = str(p["orb"]).lower()
    if want_orb == "auto":
        want_orb = "on" if meta["unit"] in ORB_UNITS and not core else "off"
    if want_orb == "on" and not core:                                 # the glowing ball the game draws as an effect
        name = ORB_UNITS.get(meta["unit"], "emit")
        if name not in marks:
            raise ValueError(f"orb: no marker piece {name!r} on this unit")
        c0 = marks[name]
        pts = np.concatenate([_surface_samples(q["verts"], q["tris"], 1.0) for q in pieces])
        d = np.linalg.norm(pts - c0, axis=1)
        above = pts[:, 2] > c0[2] - 0.25 * (pts[:, 2].max() - c0[2])
        orb = {"center_model": c0, "r_model": float(d[above].min())}
    meshes = [(q["verts"] * s, q["tris"]) for q in pieces]
    warnings = []

    # step 1: raw import, one colour per piece
    raw = [trimesh.Trimesh(v, f, process=False) for v, f in meshes]
    render_meshes([(m, PIECE_COLORS[i % len(PIECE_COLORS)]) for i, m in enumerate(raw)],
                  os.path.join(out_dir, "step1_import.png"))

    # step 2: solidify (fuse pieces, thicken thin parts, fill volumes)
    size = (V.max(0) - V.min(0)) * s
    voxel = float(np.clip(size.max() / 260, 0.12, 0.35))
    voxel = max(min(voxel, p["min_feature"] / 4), size.max() / 450)   # cap the grid at ~450 cells per axis
    if float(p["voxel_mm"]) > 0:                                      # explicit detail level (finer = slower, more RAM)
        voxel = max(float(p["voxel_mm"]), size.max() / 900, 0.08)
    lift = float(p["lift_mm"]) if float(p["lift_mm"]) >= 0 else (float(np.clip(size.max() * 0.6, 15, 45))
                                                                   if flags["can_fly"] else 0.0)
    meshes = [(v + [0, 0, lift], f) for v, f in meshes]
    base_mode = p["base"] if p["base"] != "auto" else ("none" if flags["building"] and not lift else "round")
    if p.get("mesh_path") and p["base"] == "auto":                    # generated: a base only if it would tip over
        sm0, comz0 = _support_margin(trimesh.Trimesh(np.concatenate([v for v, _ in meshes]),
                                                     np.concatenate([f_ + sum(len(v) for v, _ in meshes[:i])
                                                                     for i, (_, f_) in enumerate(meshes)]),
                                                     process=False), z_tol=max(0.4, 0.02 * size[2]))
        base_mode = "none" if np.degrees(np.arctan2(sm0, comz0)) >= 20 else "round"
    if core and float(p["core_center_mm"]) > 0:                      # match the real lamp's globe height
        zc = float(core["center_model"][2] * s + lift)
        gap = float(p["core_center_mm"]) - zc
        if gap > 0.5:                                                 # lamp is taller: raise the model on a hollow plinth
            base_mode, core["plinth_mm"] = "round", round(gap, 1)
        elif gap < -0.5:                                              # lamp is shorter: it stands on a printed riser
            core["riser_mm"] = round(-gap, 1)
        core["notch_h"] = 12.0 + core.get("riser_mm", 0.0)
    f, lo, voxel = solidify_field(meshes, p["min_feature"], voxel, pad=0)
    if core:
        f = _carve_core(f, lo, voxel, core, s, float(p["core_stand_mm"]), lift)
    if orb:
        f = _add_orb(f, lo, voxel, orb, s, lift)
    if base_mode == "none" and not lift:                             # flat bottom at the model's ground plane
        z0 = max(min(float(np.concatenate([m[0] for m in meshes])[:, 2].min()), 0.0), lo[2])
        if p.get("mesh_path"):
            z0 = float(np.concatenate([m[0] for m in meshes])[:, 2].min()) + 0.02 * float(size[2])
        Zg = lo[2] + np.arange(f.shape[2]) * voxel
        f = np.minimum(f, (Zg - z0 - 0.37 * voxel)[None, None, :])  # off-grid, so no exact zeros
    split_parts = None
    if core and core["mount"] != "sleeve" and base_mode == "none" and not lift and str(p["core_split"]) != "false":
        zc = float(core["center_final"][2])
        Zg = lo[2] + np.arange(f.shape[2]) * voxel
        enclosed = (f[:, :, Zg > zc + core["ball_r"] * 0.5] > 0).any()   # geometry over the ball -> it can't drop in
        if enclosed or str(p["core_split"]) == "true":
            split_parts = split_with_pins(f, lo, voxel, zc, p["min_feature"])
    solid = mesh_field(f, lo, voxel)
    bodies = solid.split(only_watertight=False)
    render_meshes([(solid, "#e8893f")], os.path.join(out_dir, "step2_solid.png"))

    # step 3: base (+ stand post for flying units), fused in the same field so the result is one solid
    final = solid
    base_info = {}
    shift_dz = 0.0
    if base_mode != "none":
        Vall = np.concatenate([m[0] for m in meshes])
        zmin = Vall[:, 2].min()
        low = Vall[Vall[:, 2] <= zmin + max(1.0, 0.04 * size[2])] if not lift else Vall
        c = low[:, :2].mean(0) if not lift else np.array([solid.center_mass[0], solid.center_mass[1]])
        foot_r = float(np.max(np.linalg.norm(Vall[:, :2] - c, axis=1)))
        R = float(p["base_diameter"]) / 2 if float(p["base_diameter"]) > 0 else float(np.clip(foot_r * 0.9 + 2, 10, 70))
        t = float(np.clip(R * 0.12, 2.5, 5.0))
        sink = 0.8 if not lift else 0.0
        if core and core.get("plinth_mm"):
            t = core["plinth_mm"] + sink
        for attempt in range(3):
            dz = t - sink - (zmin if not lift else 0)          # put the feet `sink` mm into the base top
            shift_dz = dz
            shifted = [(v + [0, 0, dz], fc) for v, fc in meshes]
            margin = max(R * 0.25, 6) + p["min_feature"]
            f, lo, voxel = solidify_field(shifted, p["min_feature"], voxel, pad=0)
            if core:
                f = _carve_core(f, lo, voxel, core, s, float(p["core_stand_mm"]), lift + dz)
            if orb:
                f = _add_orb(f, lo, voxel, orb, s, lift + dz)
            # grow the grid to include the base/post
            need_lo = np.array([c[0] - R - 1, c[1] - R - 1, -1.0])
            need_hi = lo + (np.array(f.shape) - 1) * voxel
            need_hi = np.maximum(need_hi, [c[0] + R + 1, c[1] + R + 1, t + 1])
            new_lo = np.minimum(lo, need_lo)
            off = np.round((lo - new_lo) / voxel).astype(int)
            shape = np.ceil((need_hi - new_lo) / voxel).astype(int) + 1
            g = np.full(shape, -1.0)
            g[off[0]:off[0] + f.shape[0], off[1]:off[1] + f.shape[1], off[2]:off[2] + f.shape[2]] = f
            X, Y, Z = np.meshgrid(*(new_lo[i] + np.arange(shape[i]) * voxel for i in range(3)), indexing="ij")
            if lift:
                # aim the post at the model: the solid column nearest the centre of mass (models have gaps)
                above = (g > 0) & (Z > t + 0.5)
                cols = above.any(axis=2)
                pr = float(np.clip(size.max() * 0.05, 1.6, 3.0))
                px, py = c[0], c[1]
                if cols.any():
                    ij = np.argwhere(cols)
                    xy = np.stack([X[ij[:, 0], ij[:, 1], 0], Y[ij[:, 0], ij[:, 1], 0]], 1)
                    k = int(np.argmin(np.hypot(xy[:, 0] - c[0], xy[:, 1] - c[1])))
                    px, py = float(xy[k, 0]), float(xy[k, 1])
                col = (np.hypot(X - px, Y - py) <= max(voxel, 0.6)) & above
                ztop = float(Z[col].min()) + 2.0 if col.any() else t + lift
                g = np.maximum(g, _cyl_sdf(X, Y, Z, px, py, pr, t - 0.5, ztop))
                if float(p["base_diameter"]) > 0:                    # small fixed disc: keep it under the post
                    c = np.array([px, py])
                base_info["post"] = {"radius_mm": round(pr, 2), "height_mm": round(ztop - t, 1)}
            g = np.maximum(g, _chamfered_disc_sdf(X, Y, Z, c[0], c[1], R, t, min(1.0, t * 0.3)))
            if core and core["mount"] == "sleeve":                   # the lamp goes up through the plinth too
                g = _carve_core(g, new_lo, voxel, core, s, float(p["core_stand_mm"]), lift + dz)
            final = mesh_field(g, new_lo, voxel)
            sm, comz = _support_margin(final)
            tip = float(np.degrees(np.arctan2(sm, comz)))
            if tip >= 20 or float(p["base_diameter"]) > 0:
                break
            R = R + max(3.0, comz * np.tan(np.radians(20)) - sm)   # widen the base until it resists a 20 degree tilt
        base_info.update({"diameter_mm": round(2 * R, 1), "thickness_mm": round(t, 1)})
        render_meshes([(final, "#e8893f")], os.path.join(out_dir, "step3_base.png"))
    sm, comz = _support_margin(final)
    tip = float(np.degrees(np.arctan2(sm, comz)))
    if tip < 15:
        warnings.append(f"Unstable without support: tips over at {tip:.0f} deg. Use base='round'.")

    if mesh_field.dropped:
        warnings.append(f"{len(mesh_field.dropped)} loose piece(s) not touching the model were removed "
                        f"(volumes {', '.join(f'{v:g}' for v in sorted(mesh_field.dropped, reverse=True)[:5])} mm3); "
                        "use exclude_pieces or a larger min_feature if that's wrong.")
    color = color_faces = None
    if int(p["colors"]) > 0:
        final = refine(final, max(1.0, 4 * voxel))                    # colour edges need triangles to follow them
        team = p["team_color"] or TEAM_COLORS.get(meta["unit"][:3], "#888888")
        scaled = [{"verts": q["verts"] * s + [0, 0, lift + shift_dz], "tris": q["tris"], "uv": q.get("uv")}
                  for q in pieces]
        cpts, ccols = color_samples(scaled, meta["texture"], team, spacing=max(voxel, 0.25))
        if orb:                                                       # the ball glows in the team colour
            sph = trimesh.creation.icosphere(subdivisions=5, radius=orb["r_final"])
            sph.apply_translation(orb["center_final"])
            cpts = np.vstack([cpts, sph.vertices])
            ccols = np.vstack([ccols, np.tile(_hex(team), (len(sph.vertices), 1))])
        pal_in = [c.strip() for c in str(p["palette"]).split(",") if c.strip()] or None
        look = None
        base_top = base_info.get("thickness_mm") if base_info else None
        color_note = None
        if not pal_in and p["color_style"] == "game" and not p.get("mesh_path"):
            raw_cols = ccols
            curve = tone_curve(meta["unit"], raw_cols) if str(p.get("color_ref", "auto")) == "auto" else None
            ccols = tone_game(ccols, curve)                           # texture -> how the game renders it
            k = int(p["colors"])
            names = list(GAME_SETS[min(max(k, 2), 4)])
            acc = str(p.get("color_accent", "auto")).strip().lower()
            ahex = (_accent_color(raw_cols, team) if acc == "auto" else None if acc in ("off", "", "none") else acc)
            if k >= 4 and ahex:                                       # e.g. gold rings: swap in an accent filament
                trial = names + ["accent"]
                fil = lambda n: ahex if n == "accent" else team if n == "team" else GAME_FILAMENTS[n]
                lk = lambda n: ahex if n == "accent" else team if n == "team" else GAME_LOOK[n]
                _, _, st = colorize(final, cpts, ccols, 5, [fil(n) for n in trial], p["base_color"] or None, base_top,
                                    smooth=2, look=[lk(n) for n in trial])
                share = {f["color"]: f["surface_share"] for f in st}
                drop = min(("gunmetal", "silver"), key=lambda n: share.get(_to_hex(_hex(GAME_FILAMENTS[n])), 0.0))
                names = [n for n in trial if n != drop]
                color_note = f"accent {ahex} replaces {drop}"
            fil = lambda n: ahex if n == "accent" else team if n == "team" else GAME_FILAMENTS[n]
            lk = lambda n: ahex if n == "accent" else team if n == "team" else GAME_LOOK[n]
            pal_in = [fil(n) for n in names]
            look = [lk(n) for n in names]
        labels, pal, cstats = colorize(final, cpts, ccols, int(p["colors"]), pal_in, p["base_color"] or None,
                                       base_top, smooth=int(p.get("color_smooth", 8)), look=look)
        color = {"palette": pal, "filaments": cstats, "team_color": team,
                 "texture": os.path.basename(meta["texture"]) if meta["texture"] else None, "note": color_note}
        color_faces = (final.vertices.copy(), final.faces.copy(), labels.copy(), pal)   # for squad plates
        col_items = [(final.submesh([np.flatnonzero(labels == i)], append=True), c) for i, c in enumerate(pal)
                     if (labels == i).any()]
        if core:                                                      # show the lamp in place
            col_items += _lamp_parts(core, p)
        render_meshes(col_items, os.path.join(out_dir, "preview_color.png"))
    if split_parts:                                                  # two printable parts, laid out on one plate
        lower, upper, pins = split_parts
        lower_m, upper_m = mesh_field(*lower), mesh_field(*upper)
        upper_m.apply_transform(trimesh.transformations.rotation_matrix(np.pi, [1, 0, 0]))
        upper_m.apply_translation(-upper_m.bounds[0] + [0, 0, 0])
        low_shift = np.array([-lower_m.bounds[0, 0], -lower_m.bounds[0, 1], 0.0])
        lower_m.apply_translation(low_shift)
        BED, GAP = 265.0, 8.0
        le, ue = lower_m.extents, upper_m.extents
        if le[0] + GAP + ue[0] <= BED and max(le[1], ue[1]) <= BED:
            upper_m.apply_translation([le[0] + GAP, 0, 0]); one_plate = True
        elif le[1] + GAP + ue[1] <= BED and max(le[0], ue[0]) <= BED:
            upper_m.apply_translation([0, le[1] + GAP, 0]); one_plate = True
        else:
            one_plate = False
        lower_m.export(os.path.join(out_dir, stem + "_bottom.stl"))
        upper_m.export(os.path.join(out_dir, stem + "_top.stl"))
        render_meshes([(lower_m, "#e8893f"), (upper_m, "#c0662a")], os.path.join(out_dir, "preview_parts.png"))
        warnings.append(f"Printed as 2 parts so the ball can go in: bottom (bowl/base) + top (cage, printed upside down), "
                        f"cut at the ball's equator with {pins} locating pins. Drop the ball in, then press the top on "
                        f"(glue optional)." + ("" if one_plate else
                        f" The parts don't fit the bed together: print {stem}_bottom and {stem}_top as two separate jobs "
                        f"(slice each file)."))
        plate = trimesh.util.concatenate([lower_m, upper_m]) if one_plate else lower_m
        plate.export(os.path.join(out_dir, stem + ".stl"))
        if color:                                                    # colour each part with the shared palette
            Tu = trimesh.transformations.rotation_matrix(np.pi, [1, 0, 0])
            Tu[:3, 3] = 0
            up_pts = trimesh.transformations.transform_points(cpts, Tu)
            # same translation the upper mesh got: recompute from its bounds vs. the rotated original
            up0 = mesh_field(*upper)
            up0.apply_transform(Tu)
            up_pts += upper_m.bounds[0] - up0.bounds[0]
            low_pts = cpts + low_shift
            l1, _, _ = colorize(lower_m, low_pts, ccols, len(color["palette"]), color["palette"])
            l2, _, _ = colorize(upper_m, up_pts, ccols, len(color["palette"]), color["palette"])
            r1 = _relabel(l1, lower_m, color["palette"], low_pts, ccols)
            r2 = _relabel(l2, upper_m, color["palette"], up_pts, ccols)
            write_painted_3mf(lower_m, r1, color["palette"], os.path.join(out_dir, stem + "_bottom_color.3mf"), stem)
            write_painted_3mf(upper_m, r2, color["palette"], os.path.join(out_dir, stem + "_top_color.3mf"), stem)
            color_mesh = plate if one_plate else trimesh.util.concatenate([lower_m, upper_m])
            color_labels = np.concatenate([r1, r2])
    else:
        final.export(os.path.join(out_dir, stem + ".stl"))
        if color:
            color_mesh, color_labels = final, labels
    if color:
        write_painted_3mf(color_mesh, color_labels, color["palette"], os.path.join(out_dir, stem + "_color.3mf"), stem)
        write_color_glb(final, labels, color["palette"], os.path.join(out_dir, stem + "_color.glb"))  # assembled view
    if core:                                                         # cut-away so the cavity is visible
        cy = float(core["center_model"][1] * s)
        keep = (final.vertices[final.faces][:, :, 1] <= cy).all(axis=1)
        half = final.submesh([np.flatnonzero(keep)], append=True)
        lamp = _lamp_parts(core, p)
        cut = []
        for m, col in lamp:
            k = (m.vertices[m.faces][:, :, 1] <= cy + 0.01).all(axis=1)
            cut.append((m.submesh([np.flatnonzero(k)], append=True), col))
        render_meshes([(half, "#e8893f")] + cut,
                      os.path.join(out_dir, "step3_base.png"), direction="front", azimuth=180)
        render_meshes([(final, "#e8893f")] + lamp, os.path.join(out_dir, "preview_lamp.png"))
        if core.get("riser_mm"):                                      # the lamp stands on this inside the sleeve
            rm = lamp[-1][0].copy()
            rm.apply_translation([-rm.bounds[0][0], -rm.bounds[0][1], -rm.bounds[0][2]])
            rm.export(os.path.join(out_dir, stem + "_lamp_riser.stl"))
    render_meshes([(final, "#e8893f")], os.path.join(out_dir, "preview_iso.png"))
    render_meshes([(final, "#e8893f")], os.path.join(out_dir, "preview_front.png"), direction="front")
    make_sheet(out_dir, [("step1_import.png", "1  generated mesh" if p.get("mesh_path") else "1  game model (pieces)"), ("step2_solid.png", "2  fused + thickened"),
                         ("step3_base.png", "3  cut-away: core cavity + ball" if core else "3  base / stand"),
                         ("preview_lamp.png" if core else "preview_front.png", "4  with the ball" if core else "4  final, front"),
                         ("preview_parts.png", "5  print parts"),
                         ("preview_color.png", f"{6 if split_parts else 5}  colours ({len(color['palette'])} filaments)"
                          if color else "")])
    lo_, hi_ = final.bounds
    return {
        "unit": meta, "scale_mm_per_elmo": round(s, 4), "dropped_pieces": dropped, "voxel_mm": round(voxel, 3),
        "size_mm": [round(float(v), 1) for v in hi_ - lo_], "watertight": bool(final.is_watertight),
        "bodies": 2 if split_parts else 1, "volume_cm3": round(float(final.volume) / 1000, 2), "triangles": int(len(final.faces)),
        "stability": {"tip_angle_deg": round(tip, 1), "stands": tip > 0},
        "base": base_info, "lift_mm": lift, "pose": pose_info or "rest", "color": color,
        "core": ({"ball_diameter_mm": float(p["core_ball_mm"]), "cavity_diameter_mm": round(2 * core["ball_r"], 1),
                  "center_mm": [round(float(v), 1) for v in core["center_model"] * s],
                  "stand_hole_mm": round(float(p["core_stand_mm"]), 1), "mount": core["mount"],
                  "channel_diameter_mm": round(2 * core.get("channel_r", 0), 1),
                  "globe_center_height_mm": round(float(core["center_final"][2]), 1),
                  "plinth_mm": core.get("plinth_mm", 0.0), "riser_mm": core.get("riser_mm", 0.0),
                  "cable_notch_mm": ([core["cable"], core.get("notch_h", 12.0)]
                                     if core["mount"] == "sleeve" and core["cable"] > 0 else None)} if core else None), "pieces_fused_before_base": len(bodies), "warnings": warnings,
        "params": p, "_color_faces": color_faces,
    }


def make_sheet(out_dir, panels):
    from PIL import Image, ImageDraw

    if not RENDER:
        return

    ims = [(Image.open(os.path.join(out_dir, f)).convert("RGB"), t) for f, t in panels
           if os.path.isfile(os.path.join(out_dir, f))]
    if not ims:
        return
    w, h = ims[0][0].size
    sheet = Image.new("RGB", (w * len(ims), h), "white")
    d = ImageDraw.Draw(sheet)
    ims = [(im, t) for im, t in ims if t]
    sheet = Image.new("RGB", (w * len(ims), h), "white")
    d = ImageDraw.Draw(sheet)
    for i, (im, t) in enumerate(ims):
        sheet.paste(im.resize((w, h)), (i * w, 0))
        d.text((i * w + 16, 14), t, fill=(60, 60, 60), font_size=26)
    sheet.save(os.path.join(out_dir, "steps.png"))


# ---------- poses from the game's animation scripts ----------
_TURN = re.compile(r"turn\s+(\w+)\s+to\s+([xyz])-axis\s+<\s*(-?[\d.]+)\s*>")
_MOVE = re.compile(r"move\s+(\w+)\s+to\s+([xyz])-axis\s+\[\s*(-?[\d.]+)\s*\]")


def walk_frames(code):
    """Absolute piece turns/moves after each keyframe of the unit's Walk() animation (.bos script)."""
    try:
        src = _fetch(f"scripts/Units/{code}.bos").decode("utf-8", "replace")
    except Exception:
        return []
    m = re.search(r"\n\s*Walk\s*\(\s*\)\s*\{", src)
    if not m:
        return []
    body, depth, i = [], 0, m.end() - 1
    for j in range(i, len(src)):                                     # take the balanced { ... } of Walk()
        depth += {"{": 1, "}": -1}.get(src[j], 0)
        if depth == 0:
            body = src[i:j]
            break
    frames, cur, turns, moves = [], None, {}, {}
    ax = {"x": 0, "y": 1, "z": 2}
    for line in body.splitlines():
        fm = re.search(r"//\s*Frame:\s*(\d+)", line)
        if fm:
            if cur is not None:
                frames.append((cur, {k: list(v) for k, v in turns.items()}, {k: list(v) for k, v in moves.items()}))
            cur = int(fm.group(1))
        for piece, a, val in _TURN.findall(line):
            turns.setdefault(piece, [0.0, 0.0, 0.0])[ax[a]] = float(val)
        for piece, a, val in _MOVE.findall(line):
            moves.setdefault(piece, [0.0, 0.0, 0.0])[ax[a]] = float(val)
    if cur is not None:
        frames.append((cur, turns, moves))
    return frames


def resolve_pose(code, pose):
    """pose: 'walk:<n>' (n-th keyframe of the walk cycle, 1-based) or JSON
    {"turn": {"piece": [x, y, z] degrees}, "move": {"piece": [x, y, z]}} (a bare {"piece": [x,y,z]} = turns)."""
    pose = str(pose).strip()
    if pose.startswith("walk"):
        frames = walk_frames(code)
        if not frames:
            raise ValueError(f"{code} has no Walk() animation (buildings/aircraft don't walk); use a custom pose")
        n = int(pose.split(":")[1]) if ":" in pose else max(1, len(frames) // 2)
        if not 1 <= n <= len(frames):
            raise ValueError(f"{code}'s walk cycle has keyframes 1..{len(frames)}")
        _, turns, moves = frames[n - 1]
        return turns, moves, f"walk keyframe {n}/{len(frames)}"
    try:
        d = json.loads(pose)
    except json.JSONDecodeError:
        raise ValueError("pose must be 'rest', 'walk:<n>', or JSON like {\"turn\": {\"ruparm\": [-60, 0, 0]}}")
    turns = d.get("turn", {k: v for k, v in d.items() if k != "move"})
    return ({k: [float(x) for x in v] for k, v in turns.items()},
            {k: [float(x) for x in v] for k, v in d.get("move", {}).items()}, "custom")


def unit_info(code):
    pieces, meta = load_unit(code)
    kids = {}
    for i, p in enumerate(pieces):
        kids.setdefault(p["parent"], []).append(i)
    lines = []

    def tree(i, ind):
        p = pieces[i]
        geo = "" if len(p["tris"]) else " (empty: marker/emitter)"
        lines.append("  " * ind + p["name"] + geo)
        for k in kids.get(i, []):
            tree(k, ind + 1)
    for r in kids.get(-1, []):
        tree(r, 0)
    frames = walk_frames(code)
    return meta, lines, len(frames)


def _carve_core(f, lo, voxel, core, s, stand_mm, dz):
    """Cut a spherical cavity for the ball plus a vertical channel below it (for the lamp's stand/cable)
    that opens through the bottom."""
    c = core["center_model"] * s + [0, 0, dz]
    core["center_final"] = c
    X, Y, Z = np.meshgrid(*(lo[i] + np.arange(f.shape[i]) * voxel for i in range(3)), indexing="ij")
    R = core["ball_r"]
    cav = R - np.sqrt((X - c[0]) ** 2 + (Y - c[1]) ** 2 + (Z - c[2]) ** 2)          # >0 inside the cavity
    if core.get("mount") == "sleeve":         # the whole lamp (globe on its base) goes in from below
        sr = max(R, stand_mm / 2 + core.get("clear", 1.5))
    else:
        sr = (stand_mm / 2 + 1.0) if stand_mm > 0 else max(6.0, R * 0.25)             # stand/cable channel radius
    core["channel_r"] = sr
    chan = np.minimum(sr - np.hypot(X - c[0], Y - c[1]), c[2] - Z)
    cut = np.maximum(cav, chan)
    w = core.get("cable", 0.0)
    if core.get("mount") == "sleeve" and w > 0:  # notch at the floor, out the back (-Y), for the power cable
        h = core.get("notch_h", 12.0)
        notch = np.minimum(np.minimum(w / 2 - np.abs(X - c[0]), c[1] - Y), h - Z)
        cut = np.maximum(cut, notch)
    return np.minimum(f, -cut)


def _lamp_parts(core, p):
    """Stand-in for the real lamp, for previews: globe (blue), its base (grey), the printed riser (green)."""
    import trimesh

    c, rg = core["center_final"], float(p["core_ball_mm"]) / 2
    ball = trimesh.creation.icosphere(subdivisions=4, radius=rg)
    ball.apply_translation(c)
    parts = [(ball, "#5aa0ff")]
    rz = core.get("riser_mm", 0.0)
    if core.get("mount") == "sleeve":
        bd = float(p["core_stand_mm"]) or 1.6 * rg
        top = c[2] - 0.75 * rg
        if top > rz + 1:
            b = trimesh.creation.cylinder(radius=bd / 2, height=top - rz, sections=64)
            b.apply_translation([c[0], c[1], rz + (top - rz) / 2])
            parts.append((b, "#3a3d44"))
        if rz > 0:
            rd = min(bd, 2 * core.get("channel_r", bd / 2) - 3)
            r = trimesh.creation.cylinder(radius=rd / 2, height=rz, sections=64)
            r.apply_translation([c[0], c[1], rz / 2])
            parts.append((r, "#3fb950"))
    return parts


def spinning_pieces(code):
    try:
        src = _fetch(f"scripts/Units/{code}.bos").decode("utf-8", "replace")
    except Exception:
        return set()
    return set(re.findall(r"\bspin\s+(\w+)\s+around", src))


def split_with_pins(f, lo, voxel, zc, min_feature, pin_r=1.75, pin_h=4.0, clearance=0.2):
    """Cut field f at Z=zc into lower/upper fields; add pins on the lower part (one per cut region big enough)
    and matching holes (+clearance) in the upper part."""
    from scipy import ndimage

    X, Y, Z = np.meshgrid(*(lo[i] + np.arange(f.shape[i]) * voxel for i in range(3)), indexing="ij")
    k = int(round((zc - lo[2]) / voxel))
    sl = f[:, :, k] > 0
    lab, n = ndimage.label(sl)
    inner = ndimage.distance_transform_edt(sl) * voxel
    lower = np.minimum(f, zc - Z)
    upper = np.minimum(f, Z - zc)
    pins = 0
    for i in range(1, n + 1):
        reg = lab == i
        best = np.unravel_index(np.argmax(np.where(reg, inner, 0)), reg.shape)
        if inner[best] < pin_r + clearance + min_feature:            # too thin for a pin
            continue
        cx, cy = lo[0] + best[0] * voxel, lo[1] + best[1] * voxel
        rho = np.hypot(X - cx, Y - cy)
        pin = np.minimum(pin_r - rho, np.minimum(Z - (zc - 1), zc + pin_h - 0.3 - Z))
        hole = np.minimum(pin_r + clearance - rho, np.minimum(Z - (zc - 1), zc + pin_h - Z))
        lower = np.maximum(lower, pin)
        upper = np.minimum(upper, -hole)
        pins += 1
    return (lower, lo, voxel), (upper, lo, voxel), pins


# ---------- colour: game texture -> <= N filament colours -> painted 3MF ----------
TEAM_COLORS = {"arm": "#1238c8", "cor": "#d42020", "leg": "#2fae3c"}   # arm: game renders ~(5,45,220) royal blue

ORB_UNITS = {"corafus": "emit", "armafus": "emit"}          # buildings whose glowing ball is a shader effect at this marker piece

# "game" colour style: map texture brightness to how BAR actually renders the unit. Per unit, the curve is fitted to
# its own render on beyondallreason.info (luminance quantiles of the texture over the model vs of the render, glow
# excluded; cached). Without a reference: the average of armpw/armcom/corcom/corgol/armfig (roughly identity, a
# brighter top end from metal highlights). Matching happens in that rendered look; printing uses filament colours.
TONE_X = [0, 25, 32, 65, 97, 146, 255]
TONE_Y = [0, 16, 32, 63, 118, 179, 240]
TONE_Q = [5, 10, 25, 50, 75, 90, 97]
GAME_LOOK = {"black": "#0e0c0a", "gunmetal": "#444444", "silver": "#a3a2a0"}
GAME_FILAMENTS = {"black": "#1c1c1e", "gunmetal": "#55585d", "silver": "#b4b8be"}
GAME_SETS = {2: ["black", "team"], 3: ["black", "gunmetal", "team"], 4: ["black", "gunmetal", "team", "silver"]}


def _accent_color(cols, team_hex, min_share=0.03):
    """A saturated texture colour that isn't the team colour (gold rings, warning stripes) covering >= min_share of
    the surface -> its filament hex, else None."""
    c = np.asarray(cols, float) / 255.0
    mx, mn = c.max(1), c.min(1)
    sat = np.where(mx > 0, (mx - mn) / np.maximum(mx, 1e-6), 0)
    def hue(rgb):
        r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
        mx_, mn_ = rgb.max(-1), rgb.min(-1)
        d = np.maximum(mx_ - mn_, 1e-6)
        h = np.where(mx_ == r, ((g - b) / d) % 6, np.where(mx_ == g, (b - r) / d + 2, (r - g) / d + 4))
        return h / 6.0
    h = hue(c)
    th = float(hue(_hex(team_hex)[None] / 255.0)[0])
    dh = np.minimum(np.abs(h - th), 1 - np.abs(h - th))
    acc = (sat > 0.45) & (mx > 0.35) & (dh > 0.08)
    if acc.mean() < min_share:
        return None
    m = np.median(np.asarray(cols, float)[acc], axis=0)
    hsv_max = m.max()
    if hsv_max > 0:                                                   # filament: a clean, bright version of it
        m = m * (235.0 / hsv_max)
    return _to_hex(np.clip(m, 0, 255))


def _ref_render_lum(code):
    """Luminance quantiles (TONE_Q) of the unit's render on beyondallreason.info (grey body pixels; team colour and
    glow excluded). Cached in exports/designs/.cache/bar_ref/<code>.json; None if unavailable."""
    import json
    import re
    import urllib.request

    cdir = os.path.join(os.environ.get("EXPORTS_DIR", "/exports"), "designs", ".cache", "bar_ref")
    cp = os.path.join(cdir, f"{code}.json")
    if os.path.isfile(cp):
        return json.load(open(cp)).get("q")
    q = None
    try:
        from PIL import Image

        ua = {"User-Agent": "Mozilla/5.0 (homelab 3d studio)"}
        html = urllib.request.urlopen(urllib.request.Request(f"https://www.beyondallreason.info/unit/{code}", headers=ua),
                                      timeout=20).read().decode("utf-8", "replace")
        urls = sorted(set(re.findall(r"https://cdn\.prod\.website-files\.com/[^\"' ]+_" + re.escape(code) +
                                     r"\.(?:webp|png)", html)))
        best = None
        for u in urls:
            im = Image.open(io.BytesIO(urllib.request.urlopen(urllib.request.Request(u, headers=ua), timeout=30).read()))
            ok = max(im.size) <= 450                                   # the unit page's main render is 400 px
            if best is None or (ok, im.size[0] * im.size[1]) > (max(best.size) <= 450, best.size[0] * best.size[1]):
                best = im
        if best is not None and best.size[0] >= 200:
            a = np.asarray(best.convert("RGBA")).astype(float)
            rgb, al = a[..., :3], a[..., 3]
            mx, mn = rgb.max(-1), rgb.min(-1)
            sat = (mx - mn) / np.maximum(mx, 1)
            lum = rgb @ [0.2126, 0.7152, 0.0722]
            m = (al > 200) & (sat < 0.15) & (lum < 248)                # neutral body: no team colour, no tinted glow
            if m.sum() > 2000:
                q = np.percentile(lum[m], TONE_Q).round(1).tolist()
    except Exception as e:
        print("bar ref render unavailable:", code, e, flush=True)
        return None
    os.makedirs(cdir, exist_ok=True)
    json.dump({"q": q}, open(cp, "w"))
    return q


def tone_curve(code, raw_cols):
    """(X, Y) brightness curve for this unit: texture quantiles -> its render's quantiles, else the default."""
    q = _ref_render_lum(code) if code else None
    if not q:
        return TONE_X, TONE_Y
    c = np.asarray(raw_cols, float)
    sat = (c.max(1) - c.min(1)) / np.maximum(c.max(1), 1)
    lum = c @ [0.2126, 0.7152, 0.0722]
    t = np.percentile(lum[sat < 0.15] if (sat < 0.15).sum() > 500 else lum, TONE_Q)
    X, Y = [0.0], [0.0]
    for x, y in zip(t, q):
        if x > X[-1] + 1:                                            # strictly increasing X, monotone Y
            X.append(float(x)); Y.append(float(max(y, Y[-1])))
    X.append(255.0); Y.append(float(max(min(255.0, Y[-1] * 1.1), Y[-1])))
    return X, Y


def tone_game(cols, curve=None):
    """Texture colours -> roughly how BAR renders them (saturated team colour keeps its hue)."""
    cols = np.asarray(cols, float)
    lum = cols @ [0.2126, 0.7152, 0.0722]
    sat = (cols.max(1) - cols.min(1)) / np.maximum(cols.max(1), 1)
    X, Y = curve or (TONE_X, TONE_Y)
    k = np.interp(lum, X, Y) / np.maximum(lum, 1)
    out = cols * k[:, None]
    team = sat > 0.35
    out[team] = cols[team]
    return np.clip(out, 0, 255)


def _add_orb(f, lo, voxel, orb, s, dz):
    """Fuse a solid ball into the field at the marker, just touching the cage around it (so it braces it)."""
    c = orb["center_model"] * s + [0, 0, dz]
    R = orb["r_model"] * s + 0.6
    orb["center_final"], orb["r_final"] = c, R
    a = np.clip(np.floor((c - R - lo) / voxel).astype(int) - 1, 0, None)
    b = np.minimum(np.ceil((c + R - lo) / voxel).astype(int) + 2, f.shape)
    ax = [(lo[i] + np.arange(a[i], b[i]) * voxel - c[i]) ** 2 for i in range(3)]
    sub = R - np.sqrt(ax[0][:, None, None] + ax[1][None, :, None] + ax[2][None, None, :])
    f[a[0]:b[0], a[1]:b[1], a[2]:b[2]] = np.maximum(f[a[0]:b[0], a[1]:b[1], a[2]:b[2]], sub)
    return f


def _hex(c):
    c = c.lstrip("#")
    return np.array([int(c[i:i + 2], 16) for i in (0, 2, 4)], float)


def _to_hex(rgb):
    return "#" + "".join(f"{int(round(min(255, max(0, v)))):02x}" for v in rgb)


def _lab(rgb):
    """sRGB 0-255 -> CIE Lab (for perceptual colour distances)."""
    c = np.asarray(rgb, float) / 255
    c = np.where(c > 0.04045, ((c + 0.055) / 1.055) ** 2.4, c / 12.92)
    xyz = c @ np.array([[0.4124, 0.2126, 0.0193], [0.3576, 0.7152, 0.1192], [0.1805, 0.0722, 0.9505]])
    xyz /= [0.95047, 1.0, 1.08883]
    f = np.where(xyz > 0.008856, np.cbrt(xyz), 7.787 * xyz + 16 / 116)
    return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], -1)


_TEX_CACHE = {}


def _texture_names():
    p = os.path.join(CACHE, BAR_REF[:12], "_textures.json")
    if not os.path.isfile(p):
        req = urllib.request.Request(f"https://api.github.com/repos/{BAR_REPO}/git/trees/{BAR_REF}?recursive=1",
                                     headers={"User-Agent": "ai3d-studio"})
        with urllib.request.urlopen(req, timeout=60) as r:
            tree = json.load(r)["tree"]
        names = sorted(t["path"][len("unittextures/"):] for t in tree if t["path"].startswith("unittextures/")
                       and t["type"] == "blob")
        os.makedirs(os.path.dirname(p), exist_ok=True)
        json.dump(names, open(p, "w"))
    return json.load(open(p))


def load_texture(name):
    if name not in _TEX_CACHE and os.path.isabs(name):                # a generated model's own texture (no team colour)
        from PIL import Image

        im = np.asarray(Image.open(name).convert("RGBA")).copy()
        im[..., 3] = 0
        _TEX_CACHE[name] = im
    if name not in _TEX_CACHE:
        from PIL import Image

        try:
            data = _fetch(f"unittextures/{name}")
        except urllib.error.HTTPError as e:      # models name textures case-insensitively (Spring's VFS ignores case)
            real = {n.lower(): n for n in _texture_names()}.get(name.lower())
            if e.code != 404 or not real or real == name:
                raise
            data = _fetch(f"unittextures/{real}")
        im = Image.open(io.BytesIO(data)).convert("RGBA")
        _TEX_CACHE[name] = np.asarray(im)
    return _TEX_CACHE[name]


def color_samples(pieces, texture, team_hex, spacing, flip_v=True):
    """Points on the (posed, scaled) model surface with their in-game colour (team colour blended by alpha)."""
    tex = load_texture(texture)
    H, W = tex.shape[:2]
    team = _hex(team_hex)
    P, C = [], []
    for q in pieces:
        V, F, UV = q["verts"], q["tris"], q.get("uv")
        if UV is None or not len(F):
            continue
        A, B, Cc = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]
        longest = np.max(np.stack([np.linalg.norm(B - A, axis=1), np.linalg.norm(Cc - B, axis=1),
                                   np.linalg.norm(A - Cc, axis=1)]), axis=0)
        n = np.clip(np.ceil(longest / spacing).astype(int), 1, 200)
        for k in np.unique(n):
            sel = n == k
            i, j = np.meshgrid(np.arange(k + 1), np.arange(k + 1), indexing="ij")
            m = (i + j) <= k
            u, v = i[m] / k, j[m] / k
            w = 1 - u - v
            tri = F[sel]
            pts = (V[tri[:, 0]][:, None] * w[None, :, None] + V[tri[:, 1]][:, None] * u[None, :, None]
                   + V[tri[:, 2]][:, None] * v[None, :, None])
            uvs = (UV[tri[:, 0]][:, None] * w[None, :, None] + UV[tri[:, 1]][:, None] * u[None, :, None]
                   + UV[tri[:, 2]][:, None] * v[None, :, None])
            uvs = uvs.reshape(-1, 2) % 1.0
            px = np.clip((uvs[:, 0] * W).astype(int), 0, W - 1)
            py = np.clip(((1 - uvs[:, 1]) if flip_v else uvs[:, 1]) * H, 0, H - 1).astype(int)
            rgba = tex[py, px].astype(float)
            a = rgba[:, 3:4] / 255
            a = np.where(a >= 0.4, 1.0, a)           # Cortex masks are ~0.5-0.75 but the game paints them full team colour
            P.append(pts.reshape(-1, 3))
            C.append(rgba[:, :3] * (1 - a) + team * a)
    return np.concatenate(P), np.concatenate(C)


def _smooth_labels(mesh, labels, rounds=4):
    """Majority vote over face neighbours (removes speckle that would cost tool changes)."""
    adj = mesh.face_adjacency
    k = labels.max() + 1
    for _ in range(rounds):
        votes = np.zeros((len(labels), k))
        np.add.at(votes, (np.arange(len(labels)), labels), 1.5)       # a face's own colour counts a bit more
        np.add.at(votes, (adj[:, 0], labels[adj[:, 1]]), 1)
        np.add.at(votes, (adj[:, 1], labels[adj[:, 0]]), 1)
        labels = votes.argmax(1)
    return labels


def colorize(final, pts, cols, max_colors=4, palette=None, base_color=None, base_top=None, smooth=4, look=None):
    """Assign each face of `final` one of <= max_colors filament colours. Returns (labels, palette_hex, stats)."""
    from scipy.cluster.vq import kmeans2
    from scipy.spatial import cKDTree

    cent = final.triangles_center
    d, idx = cKDTree(pts).query(cent, workers=-1)
    face_rgb = cols[idx]
    on_base = np.zeros(len(cent), bool)
    if base_top is not None:                                          # the display base, not part of the unit
        on_base = cent[:, 2] <= base_top + 0.05
        on_base &= d > 0.6
    area = final.area_faces
    if palette:
        pal = np.array([_hex(c) for c in palette[:max_colors]])
    else:
        X = _lab(face_rgb[~on_base])
        wts = area[~on_base]
        rng = np.random.default_rng(0)
        pick = rng.choice(len(X), size=min(len(X), 60000), replace=True, p=wts / wts.sum())
        k = max(1, max_colors - (1 if base_color else 0))
        best = None
        for seed in range(4):                                         # a few restarts, keep the tightest
            cen, lab = kmeans2(X[pick], k, minit="++", seed=seed)
            err = ((X[pick] - cen[lab]) ** 2).sum()
            if best is None or err < best[0]:
                best = (err, cen, lab)
        cen, lab = best[1], best[2]
        # representative sRGB per cluster: area-weighted mean of the member colours
        pal = np.array([face_rgb[~on_base][pick][lab == i].mean(0) if (lab == i).any() else [128, 128, 128]
                        for i in range(k)])
        if base_color:
            pal = np.vstack([pal, _hex(base_color)])
    L = _lab(np.array([_hex(c) for c in look]) if look else pal)     # match against how each filament *looks*
    if look:                                    # majority of the nearest samples: texture scratches don't speckle
        sl = np.argmin(((_lab(cols)[:, None] - L[None]) ** 2).sum(-1), axis=1)
        dk, ik = cKDTree(pts).query(cent, k=16, workers=-1)
        votes = np.zeros((len(cent), len(L)))
        np.add.at(votes, (np.repeat(np.arange(len(cent)), 16), sl[ik].ravel()), (1.0 / (dk + 0.2)).ravel())
        labels = votes.argmax(1)
    else:
        labels = np.argmin(((_lab(face_rgb)[:, None] - L[None]) ** 2).sum(-1), axis=1)
    if on_base.any():
        bc = _lab(_hex(base_color)) if base_color else L[np.argmin(L[:, 0])][None]  # default: darkest colour
        labels[on_base] = int(np.argmin(((L - bc.reshape(1, 3)) ** 2).sum(-1)))
    labels = _smooth_labels(final, labels, smooth)
    used = np.unique(labels)                                          # drop colours that vanished; reindex
    remap = {u: i for i, u in enumerate(used)}
    labels = np.vectorize(remap.get)(labels)
    pal = pal[used]
    order = np.argsort(-np.bincount(labels, weights=area))           # filament 1 = most used colour
    rank = np.empty_like(order)
    rank[order] = np.arange(len(order))
    labels, pal = rank[labels], pal[order]
    share = np.bincount(labels, weights=area) / area.sum()
    stats = [{"filament": i + 1, "color": _to_hex(c), "surface_share": round(float(sh), 3)} for i, (c, sh) in
             enumerate(zip(pal, share))]
    return labels, [_to_hex(c) for c in pal], stats


def _paint_code(state):
    """OrcaSlicer/PrusaSlicer TriangleSelector serialisation for an unsplit triangle painted with extruder `state`."""
    if state <= 0:
        return ""
    if state < 3:
        return f"{state << 2:X}"
    return f"{state - 3:X}C"


def write_painted_3mf(mesh, labels, palette, path, name="model"):
    """3MF with per-triangle filament painting (Orca/Bambu `paint_color`), readable by OrcaSlicer and its CLI."""
    import zipfile

    V, F = mesh.vertices, mesh.faces
    verts = "".join(f'<vertex x="{x:.6f}" y="{y:.6f}" z="{z:.6f}"/>' for x, y, z in V)
    tris = "".join(f'<triangle v1="{a}" v2="{b}" v3="{c}"' + (f' paint_color="{_paint_code(int(l) + 1)}"' if l else "")
                   + "/>" for (a, b, c), l in zip(F, labels))
    model = ('<?xml version="1.0" encoding="UTF-8"?>\n'
             '<model unit="millimeter" xml:lang="en-US" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02" '
             'xmlns:slic3rpe="http://schemas.slic3r.org/3mf/2017/06">\n'
             f'<metadata name="Title">{name}</metadata>\n<resources>\n'
             f'<object id="1" type="model"><mesh><vertices>{verts}</vertices><triangles>{tris}</triangles></mesh></object>\n'
             '</resources>\n<build><item objectid="1"/></build>\n</model>\n')
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml",
                   '<?xml version="1.0" encoding="UTF-8"?>\n<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                   '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                   '<Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/></Types>')
        z.writestr("_rels/.rels",
                   '<?xml version="1.0" encoding="UTF-8"?>\n<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                   '<Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>')
        z.writestr("3D/3dmodel.model", model)
        z.writestr("Metadata/filament_colors.json", json.dumps(palette))


def write_color_glb(mesh, labels, palette, path):
    """Per-face coloured GLB for the web viewer (millimetres, Z up)."""
    import trimesh

    def lin(c):                                                      # glTF COLOR_0 is linear, not sRGB
        x = _hex(c) / 255.0
        return np.round(np.where(x <= 0.04045, x / 12.92, ((x + 0.055) / 1.055) ** 2.4) * 255)
    rgba = np.array([np.append(lin(c), 255) for c in palette], np.uint8)
    V = mesh.vertices[mesh.faces].reshape(-1, 3)                     # unmerged: crisp colour borders
    F = np.arange(len(V)).reshape(-1, 3)
    m = trimesh.Trimesh(V, F, process=False)
    m.visual = trimesh.visual.ColorVisuals(m, vertex_colors=np.repeat(rgba[labels], 3, axis=0))
    m.export(path)


def _relabel(labels, mesh, palette, pts, cols):
    """colorize() reorders its palette by usage; map its labels back onto the shared palette order."""
    _, pal2, _ = colorize(mesh, pts, cols, len(palette), palette)
    idx = {c: i for i, c in enumerate(palette)}
    return np.array([idx[pal2[l]] for l in labels])
