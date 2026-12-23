"""Squad plates: everything one BAR factory builds, at one scale, in formation on a labelled display base."""
import json
import os
import re
import tempfile
from concurrent.futures import ProcessPoolExecutor

import numpy as np

import bar

FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
BED = 262.0
FACTION = {"arm": "ARMADA", "cor": "CORTEX", "leg": "LEGION"}


def factory_units(factory):
    paths = _unit_paths()
    if factory not in paths:
        raise ValueError(f"unknown factory {factory!r}")
    src = bar._fetch(paths[factory]).decode("utf-8", "replace")
    m = re.search(r"buildoptions\s*=\s*\{(.*?)\}", src, re.S)
    if not m:
        raise ValueError(f"{factory} has no build options (not a factory?)")
    return re.findall(r'"(\w+)"', m.group(1))


def _unit_paths():
    bar.unit_def_flags("armpw")                                     # makes sure the path index is cached
    return json.load(open(os.path.join(bar.CACHE, bar.BAR_REF[:12], "_unit_paths.json")))


def list_factories():
    paths = _unit_paths()
    names, _ = bar.unit_names()
    out = []
    for code, path in sorted(paths.items()):
        if "/Scavengers/" in path or not code.startswith(("arm", "cor", "leg")):
            continue
        try:
            src = bar._fetch(path).decode("utf-8", "replace")
        except Exception:
            continue
        if re.search(r"buildoptions\s*=", src) and "builder = true" in src.lower().replace("\t", " ") \
                and re.search(r"yardmap", src):
            out.append((code, names.get(code, code)))
    return out


def _build_one(args):
    """Build one unit. With unit_palette (3 hex colours: dark, metal, team) also returns per-face colour indices."""
    code, scale, min_feature, unit_palette = args
    import trimesh

    bar.RENDER = False
    try:
        flags = bar.unit_def_flags(code)
        prm = {"unit": code, "mm_per_elmo": scale, "min_feature": min_feature,
               "base": "round" if flags["can_fly"] else "none", "base_diameter": 16.0 if flags["can_fly"] else 0.0}
        if unit_palette:
            prm.update(colors=len(unit_palette), palette=",".join(unit_palette), base_color=unit_palette[0])
        with tempfile.TemporaryDirectory(dir="/tmp") as d:
            try:
                r = bar.build_miniature(prm, d, "u")
            except Exception:
                if not unit_palette:
                    raise
                # colour failed (e.g. texture missing upstream): keep the unit, paint it all metal
                r = bar.build_miniature({k: v for k, v in prm.items() if k not in ("colors", "palette", "base_color")},
                                        d, "u")
                m = trimesh.load(os.path.join(d, "u.stl"))
                return code, m.vertices, m.faces, flags["can_fly"], None, np.ones(len(m.faces), int)
            if unit_palette and r.get("_color_faces"):
                V, F, lab, pal = r["_color_faces"]
                idx = {c.lower(): i for i, c in enumerate(unit_palette)}
                lab = np.array([idx.get(pal[l].lower(), 0) for l in lab])   # colorize reorders; back to ours
                return code, V, F, flags["can_fly"], None, lab
            m = trimesh.load(os.path.join(d, "u.stl"))
        return code, m.vertices, m.faces, flags["can_fly"], None, None
    except Exception as e:  # a unit that fails is left off the plate, not fatal
        return code, None, None, False, f"{type(e).__name__}: {e}", None


# Squad colour scheme (4 filaments = the U1's 4 toolheads): plate/dark details, metal, team colour, lettering.
DARK, METAL, TEXT = "#2b2d31", "#9aa0a6", "#f2f2f2"


def _paint_fused(fused, t, sources, smooth=2):
    """Per-face filament index for the fused plate. sources: list of (mesh, per-face labels). Plate faces (sides,
    bottom, top surface) are dark by rule; everything else takes the label of the nearest source surface sample."""
    from scipy.spatial import cKDTree

    pts, labs = [], []
    for m, lab in sources:
        for k in np.unique(lab):
            sub = np.flatnonzero(lab == k)
            sp = bar._surface_samples(m.vertices, m.faces[sub], 0.35)
            pts.append(sp)
            labs.append(np.full(len(sp), k))
    pts, labs = np.concatenate(pts), np.concatenate(labs)
    cent = fused.triangles_center
    _, i = cKDTree(pts).query(cent, workers=-1)
    out = labs[i]
    n = fused.face_normals
    plate = (cent[:, 2] < t - 1e-3) | ((np.abs(cent[:, 2] - t) < 1e-3) & (n[:, 2] > 0.9))
    out[plate] = 0
    out = bar._smooth_labels(fused, out, smooth)
    out[plate] = 0
    return out


def _text_mesh(text, size, height=0.8):
    import trimesh
    from build123d import Text, extrude

    sk = Text(text, font_size=size, font_path=FONT)
    v, t = extrude(sk, amount=height).tessellate(0.02)
    m = trimesh.Trimesh(np.array([(p.X, p.Y, p.Z) for p in v]), np.array(t), process=True)
    m.apply_translation([-m.bounds[:, 0].mean(), -m.bounds[:, 1].mean(), -m.bounds[0, 2]])
    return m


def _plate_mesh(w, d, t, chamfer=1.2, corner=6):
    import trimesh
    from build123d import Box, BuildPart, Axis, chamfer as bchamfer, fillet

    with BuildPart() as bp:
        Box(w, d, t)
        fillet(bp.edges().filter_by(Axis.Z), radius=corner)
        bchamfer(bp.edges().sort_by(Axis.Z)[-1:] if False else bp.faces().sort_by(Axis.Z)[-1].edges(), length=chamfer)
    v, tr = bp.part.tessellate(0.05)
    m = trimesh.Trimesh(np.array([(p.X, p.Y, p.Z) for p in v]), np.array(tr), process=True)
    m.apply_translation([0, 0, -m.bounds[0, 2]])
    return m


def _union(meshes):
    import manifold3d as mf
    import trimesh

    parts = []
    for m in meshes:
        man = mf.Manifold(mf.Mesh(vert_properties=np.asarray(m.vertices, np.float32),
                                  tri_verts=np.asarray(m.faces, np.uint32)))
        if man.status() != mf.Error.NoError or man.is_empty():
            # repair: merge near-duplicate verts and retry; voxel-built units are already manifold
            m = m.copy()
            m.merge_vertices(digits_vertex=4)
            m.update_faces(m.nondegenerate_faces())
            man = mf.Manifold(mf.Mesh(vert_properties=np.asarray(m.vertices, np.float32),
                                      tri_verts=np.asarray(m.faces, np.uint32)))
            if man.status() != mf.Error.NoError:
                _union.skipped = getattr(_union, "skipped", []) + [f"{len(m.faces)} tris: {man.status()}"]
                continue
        parts.append(man)
    out = mf.Manifold.batch_boolean(parts, mf.OpType.Add).to_mesh()
    V = _unpinch(np.asarray(out.vert_properties, np.float64)[:, :3], np.asarray(out.tri_verts))
    return trimesh.Trimesh(V, np.asarray(out.tri_verts), process=False)


def _unpinch(V, F, eps=0.01):
    """Manifold keeps surfaces that merely touch as separate vertices at the same spot; an STL welds them back
    into a non-manifold edge ("not watertight"). Pull each such vertex 0.01 mm toward its own neighbours."""
    key = np.round(V, 5)
    _, inv, cnt = np.unique(key, axis=0, return_inverse=True, return_counts=True)
    dup = np.flatnonzero(cnt[inv.ravel()] > 1)
    if not len(dup):
        return V
    V = V.copy()
    E = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
    for i in dup:
        nb = E[E[:, 0] == i, 1]
        if len(nb):
            d = V[nb].mean(0) - V[i]
            n = np.linalg.norm(d)
            if n > 0:
                V[i] += d / n * min(eps, n * 0.25)
    _unpinch.moved = len(dup)
    return V


def _layout(items, n_rows):
    """Split items (already sorted tall -> short) into n_rows rows of near-equal count."""
    n = len(items)
    per = -(-n // n_rows)
    return [items[i:i + per] for i in range(0, n, per)]


def _plan(units, n_rows, label_band, gap, margin, title_w, title_band):
    rows = _layout(units, n_rows)
    row_d = [max(u["d"] for u in r) + label_band + gap for r in rows]
    row_w = [sum(max(u["w"], u["label_w"]) + gap for u in r) - gap for r in rows]
    W = max(row_w + [title_w]) + 2 * margin
    D = sum(row_d) - gap + title_band + 2 * margin
    return rows, row_d, row_w, W, D


def build_squad(params, out_dir, stem):
    import trimesh

    p = {"factory": "", "mm_per_elmo": 0.0, "plate_size_mm": 200.0, "min_feature": 1.2, "plate_thickness": 4.0,
         "labels": True, "exclude_units": "", "colors": 0, "team_color": "", **params}
    factory = p["factory"].strip().lower()
    names, _ = bar.unit_names()
    excl = {u.strip() for u in str(p["exclude_units"]).split(",") if u.strip()}
    codes = [c for c in factory_units(factory) if c not in excl]
    fixed = float(p["mm_per_elmo"]) > 0
    scale = float(p["mm_per_elmo"]) if fixed else 1.0
    target = min(float(p["plate_size_mm"]) or BED, BED)
    warnings = []
    team = (p["team_color"] or bar.TEAM_COLORS.get(factory[:3], "#888888")).lower()
    unit_pal = [DARK, METAL, team] if p["colors"] else None
    palette = [DARK, METAL, team, TEXT]
    for attempt in range(3):
        with ProcessPoolExecutor(max_workers=min(4, os.cpu_count() or 2)) as ex:
            built = list(ex.map(_build_one, [(c, scale, float(p["min_feature"]), unit_pal) for c in codes]))
        units = []
        for code, V, F, fly, err, flab in built:
            if err:
                warnings.append(f"{code} left off: {err}")
                continue
            m = trimesh.Trimesh(V, F, process=False)
            m.apply_transform(trimesh.transformations.rotation_matrix(np.pi, [0, 0, 1]))   # units face +Y: turn to the front (-Y)
            m.apply_translation([-m.bounds[:, 0].mean(), -m.bounds[:, 1].mean(), -m.bounds[0, 2]])
            units.append({"code": code, "name": names.get(code, code), "mesh": m, "fly": fly, "labels": flab,
                          "w": m.extents[0], "d": m.extents[1], "h": m.extents[2]})
        # label size scales gently with the units
        lab_size = float(np.clip(np.median([u["w"] for u in units]) * 0.16, 3.2, 6.0))
        labels = {}
        for u in units:
            if p["labels"]:
                labels[u["code"]] = _text_mesh(u["name"], lab_size)
            u["label_w"] = labels[u["code"]].extents[0] if p["labels"] else 0.0
        units.sort(key=lambda u: -u["h"])                            # tall units at the back
        gap, margin = 6.0, 8.0
        label_band = lab_size + 3.0 if p["labels"] else 0.0
        fac, fname = FACTION.get(factory[:3], ""), names.get(factory, factory).upper()
        title = fname if fname.startswith(fac) else f"{fac} {fname}".strip()    # Legion names already say LEGION
        title_m = _text_mesh(title, lab_size * 1.6) if p["labels"] else None
        title_band = (title_m.extents[1] + 6.0) if title_m is not None else 0.0
        title_w = title_m.extents[0] if title_m is not None else 0.0
        best = min((_plan(units, r, label_band, gap, margin, title_w, title_band) for r in range(1, min(4, len(units)) + 1)),
                   key=lambda pl: max(pl[3], pl[4]) + 0.15 * abs(pl[3] - pl[4]))   # compact, roughly square
        rows, row_d, row_w, W, D = best
        lim = BED if fixed else target
        if fixed and W <= BED and D <= BED:
            break
        f = min(lim / W, lim / D)
        if not fixed and 0.93 <= f <= 1.0 + 0.07 * (attempt > 0) or attempt == 2:
            if W <= BED and D <= BED:
                break
        scale *= f * (0.98 if f < 1 else 1.0)
        if scale > 3.0:
            scale = 3.0
        if fixed:
            warnings.append(f"Scaled to {scale:.2f} mm/elmo so the whole squad fits the {BED:.0f} mm bed.")
    t = float(p["plate_thickness"])
    plate = _plate_mesh(W, D, t)
    parts, render_items = [plate], [(plate, "#3b4049")]
    sources = []                                                     # (mesh, per-face palette index) for colour
    y = D / 2 - margin                                               # back edge, rows go toward the front (-Y)
    placed = []
    for r, rd, rw in zip(rows, row_d, row_w):
        x = -rw / 2
        depth = max(u["d"] for u in r)
        for u in r:
            cw = max(u["w"], u["label_w"])
            cx, cy = x + cw / 2, y - depth / 2
            m = u["mesh"].copy()
            m.apply_translation([cx, cy, t - 0.6])                   # feet / stand disc sink into the plate
            parts.append(m)
            render_items.append((m, "#e8893f"))
            if u["labels"] is not None:
                sources.append((m, u["labels"]))
            if p["labels"]:
                lm = labels[u["code"]].copy()
                lm.apply_translation([cx, y - depth - lab_size / 2 - 2.0, t - 0.2])
                parts.append(lm)
                render_items.append((lm, "#f2f2f2"))
                sources.append((lm, np.full(len(lm.faces), 3)))
            placed.append({"unit": u["code"], "name": u["name"], "x": round(cx, 1), "y": round(cy, 1),
                           "size_mm": [round(float(v), 1) for v in u["mesh"].extents]})
            x += cw + gap
        y -= rd
    if title_m is not None:
        tm = title_m.copy()
        tm.apply_translation([0, -D / 2 + margin + title_m.extents[1] / 2, t - 0.2])
        parts.append(tm)
        render_items.append((tm, "#f2f2f2"))
        sources.append((tm, np.full(len(tm.faces), 3)))
    fused = _union(parts)
    shells = fused.split(only_watertight=False)
    if len(shells) > 1:                       # hollow feet sealed by the plate leave inverted inner shells: fill them
        solid = [sh for sh in shells if sh.volume > 0]
        fused = trimesh.util.concatenate(solid) if solid else fused
    z0 = fused.bounds[0, 2]
    fused.apply_translation([0, 0, -z0])
    fused.export(os.path.join(out_dir, stem + ".stl"))
    color = None
    if p["colors"]:
        for m, _ in sources:
            m.apply_translation([0, 0, -z0])
        flab = _paint_fused(fused, t - z0, sources)
        used = [i for i in range(len(palette)) if (flab == i).any()]
        remap = np.zeros(len(palette), int)
        remap[used] = np.arange(len(used))
        flab, pal = remap[flab], [palette[i] for i in used]
        area = fused.area_faces
        share = np.bincount(flab, weights=area, minlength=len(pal)) / area.sum()
        role = {DARK: "plate + dark details", METAL: "metal", team: "team colour", TEXT: "lettering"}
        color = {"palette": pal, "team_color": team,
                 "filaments": [{"filament": i + 1, "color": c, "role": role.get(c, ""),
                                "surface_share": round(float(sh), 3)} for i, (c, sh) in enumerate(zip(pal, share))]}
        bar.write_painted_3mf(fused, flab, pal, os.path.join(out_dir, stem + "_color.3mf"), stem)
        bar.write_color_glb(fused, flab, pal, os.path.join(out_dir, stem + "_color.glb"))
        col_items = [(fused.submesh([np.flatnonzero(flab == i)], append=True), c) for i, c in enumerate(pal)]
        bar.render_meshes(col_items, os.path.join(out_dir, "preview_color.png"), force=True, elevation=22,
                          azimuth=180.0)
        _crop(os.path.join(out_dir, "preview_color.png"))
    bar.render_meshes(render_items, os.path.join(out_dir, "preview_iso.png"), force=True, elevation=22,
                      azimuth=180.0)                                 # plate front (-Y) toward the camera
    bar.render_meshes(render_items, os.path.join(out_dir, "preview_front.png"), direction="front", force=True,
                      elevation=25, azimuth=0.0)
    for f in ("preview_iso.png", "preview_front.png"):
        _crop(os.path.join(out_dir, f))
    lic = bar.licenses()
    return {"factory": factory, "factory_name": names.get(factory, factory), "title": title, "units": placed,
            "scale_mm_per_elmo": round(scale, 3), "size_mm": [round(float(v), 1) for v in fused.extents],
            "watertight": bool(fused.is_watertight), "bodies": len(fused.split(only_watertight=False)),
            "volume_cm3": round(float(fused.volume) / 1000, 1), "triangles": int(len(fused.faces)),
            "licenses": sorted({lic.get(f"Units/{u['unit']}.s3o", ("unrecorded", ""))[0] for u in placed}),
            "warnings": warnings, "color": color}


def _crop(path, pad=16):
    from PIL import Image, ImageChops

    im = Image.open(path).convert("RGB")
    bbox = ImageChops.difference(im, Image.new("RGB", im.size, (255, 255, 255))).getbbox()
    if bbox:
        l, t, r, b = bbox
        im.crop((max(0, l - pad), max(0, t - pad), min(im.width, r + pad), min(im.height, b + pad))).save(path)
