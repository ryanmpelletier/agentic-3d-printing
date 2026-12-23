"""Design studio MCP server: versioned, re-buildable parametric designs.

Every design is stored as plain build123d code whose top-level `name = <number>` assignments are its
tweakable parameters. Each save/tweak makes a new immutable version folder:

  /exports/designs/<name>/design.json                 history (versions, params, notes, size)
  /exports/designs/<name>/v003/source.py              exact code that produced this version
  /exports/designs/<name>/v003/<name>_v3.stl/.step    print-ready mesh + CAD
  /exports/designs/<name>/v003/preview_*.png          renders (iso, front, in-use)

Tweaks are deterministic: change parameter values in the source and rebuild, no LLM rewriting.
"""
import ast
import base64
import io
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import tokenize

import anyio.to_thread
from mcp.server.mcpserver import MCPServer
from mcp.types import ImageContent, TextContent

EXPORTS = os.environ.get("EXPORTS_DIR", "/exports")
DESIGNS = os.path.join(EXPORTS, "designs")
LIBRARY = os.environ.get("STUDIO_LIBRARY", "/library")
PUBLIC = os.environ.get("PUBLIC_FILES_URL", "").rstrip("/")
RENDER_URL = os.environ.get("RENDER_URL", "http://render:8000/render")


def _photo_render(vdir_rel, stem, mode, summary):
    """Ask the GPU render service for preview_render.png (filament colours, studio lighting). Best effort: a
    missing or failing renderer never fails a build."""
    import urllib.request

    vdir = os.path.join(EXPORTS, vdir_rel)
    glb = f"{stem}_color.glb"
    src = f"{vdir_rel}/{glb}" if os.path.isfile(os.path.join(vdir, glb)) else f"{vdir_rel}/{stem}.stl"
    job = {"src": src, "out": f"{vdir_rel}/preview_render.png", "view_from": "+y" if mode in ("bar", "gen") else "-y",
           "color": "#e8893f"}
    try:
        req = urllib.request.Request(RENDER_URL, data=json.dumps(job).encode(),
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=330) as r:
            res = json.load(r)
        if not res.get("ok"):
            print("photo render failed:", res.get("error", "")[-300:], flush=True)
    except Exception as e:
        print("photo render unavailable:", e, flush=True)
BUILD_TIMEOUT = int(os.environ.get("STUDIO_BUILD_TIMEOUT", "600"))
WORKER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "build_worker.py")
NAME_RE = re.compile(r"^[a-z][a-z0-9_]{0,47}$")
_lock = threading.Lock()

mcp = MCPServer(
    "studio",
    instructions="Versioned parametric designs: save_design to create/revise, tweak_design to change parameters, "
                 "get_design / list_designs to recall earlier work.",
)


# ---------- parameters ----------
def _comments(code):
    out = {}
    try:
        for tok in tokenize.generate_tokens(io.StringIO(code).readline):
            if tok.type == tokenize.COMMENT:
                out[tok.start[0]] = tok.string.lstrip("#").strip()
    except (tokenize.TokenError, IndentationError):
        pass
    return out


def extract_params(code):
    """Top-level single-line `name = <literal number/bool/str>` assignments, in source order."""
    tree = ast.parse(code)
    comments = _comments(code)
    found, seen = {}, {}
    for node in tree.body:
        targets = []
        if isinstance(node, ast.Assign):
            targets = [t.id for t in node.targets if isinstance(t, ast.Name)]
        elif isinstance(node, (ast.AugAssign, ast.AnnAssign)) and isinstance(node.target, ast.Name):
            targets = [node.target.id]
        for t in targets:
            seen[t] = seen.get(t, 0) + 1
        if not (isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name)):
            continue
        if node.lineno != node.end_lineno:
            continue
        try:
            val = ast.literal_eval(node.value)
        except (ValueError, SyntaxError, TypeError):
            continue
        if isinstance(val, (bool, int, float, str)):
            name = node.targets[0].id
            found[name] = {"value": val, "line": node.value.lineno, "col": node.value.col_offset,
                           "end": node.value.end_col_offset, "note": comments.get(node.lineno, "")}
    return {k: v for k, v in found.items() if seen.get(k) == 1 and k not in ("result",) and not k.startswith("_")}


def _coerce(old, new, name):
    if isinstance(old, bool):
        if isinstance(new, bool):
            return new
        if isinstance(new, str) and new.lower() in ("true", "false"):
            return new.lower() == "true"
        raise ValueError(f"{name} is a true/false parameter")
    if isinstance(old, (int, float)):
        if isinstance(new, str):
            new = float(new)
        if isinstance(new, bool) or not isinstance(new, (int, float)):
            raise ValueError(f"{name} must be a number")
        if isinstance(old, int) and float(new).is_integer():
            return int(new)
        return float(new)
    return str(new)


def apply_params(code, changes):
    params = extract_params(code)
    unknown = [k for k in changes if k not in params]
    if unknown:
        raise ValueError(f"Unknown parameter(s) {unknown}. Tweakable parameters: {list(params)}")
    lines = code.split("\n")
    edits = sorted(((params[k], _coerce(params[k]["value"], v, k)) for k, v in changes.items()),
                   key=lambda e: (e[0]["line"], e[0]["col"]), reverse=True)
    for p, val in edits:
        i = p["line"] - 1
        text = repr(round(val, 6)) if isinstance(val, float) else repr(val)
        lines[i] = lines[i][:p["col"]] + text + lines[i][p["end"]:]
    return "\n".join(lines)


def _template_info(name):
    path = os.path.join(LIBRARY, f"{name}.py")
    if not NAME_RE.match(name) or not os.path.isfile(path):
        avail = sorted(f[:-3] for f in os.listdir(LIBRARY) if f.endswith(".py"))
        raise ValueError(f"Unknown template {name!r}. Available: {avail}")
    for node in ast.parse(open(path).read()).body:
        if isinstance(node, ast.Assign) and any(getattr(t, "id", "") == "PART_INFO" for t in node.targets):
            return ast.literal_eval(node.value)
    raise ValueError(f"Template {name} has no PART_INFO")


def template_code(name, overrides):
    info = _template_info(name)
    spec = info.get("parameters", {})
    unknown = [k for k in overrides if k not in spec]
    if unknown:
        raise ValueError(f"Unknown parameters for {name}: {unknown}. Expected: {list(spec)}")
    lines = ["from build123d import *", f"# Template: {name}. {info.get('description', '')[:200]}", ""]
    for k, s in spec.items():
        v = overrides.get(k, s.get("default"))
        if s.get("type") == "float" and isinstance(v, (int, float)) and not isinstance(v, bool):
            v = float(v)
        lines.append(f"{k} = {v!r}  # {s.get('description', '')}")
    args = ", ".join(f"{k}={k}" for k in spec)
    lines += ["", f"result = template({name!r}, {args})", ""]
    return "\n".join(lines)


# ---------- storage ----------
def _ddir(name):
    return os.path.join(DESIGNS, name)


def _load(name):
    p = os.path.join(_ddir(name), "design.json")
    return json.load(open(p)) if os.path.isfile(p) else None


def _save_meta(name, meta):
    p = os.path.join(_ddir(name), "design.json")
    tmp = p + ".tmp"
    json.dump(meta, open(tmp, "w"), indent=1)
    os.replace(tmp, p)
    _write_index()


def _write_index():
    items = []
    for n in sorted(os.listdir(DESIGNS)):
        m = _load(n) if os.path.isdir(_ddir(n)) else None
        if m and m.get("versions"):
            last = m["versions"][-1]
            items.append({"name": n, "kind": m.get("kind"), "versions": len(m["versions"]),
                          "updated": last["created"], "latest": last["dir"], "size_mm": last.get("size_mm"),
                          "title": m.get("title", n)})
    items.sort(key=lambda x: x["updated"], reverse=True)
    tmp = os.path.join(DESIGNS, "index.json.tmp")
    json.dump(items, open(tmp, "w"), indent=1)
    os.replace(tmp, os.path.join(DESIGNS, "index.json"))


def _url(rel):
    return f"{PUBLIC}/{rel}" if PUBLIC else rel


def _build(name, mode, notes, code=None, stl_in=None, parent=None, origin=None, extra=None, params=None):
    """Build a new version folder; returns (meta, version) or raises RuntimeError with the build error."""
    with _lock:
        os.makedirs(_ddir(name), exist_ok=True)
        meta = _load(name) or {"name": name, "kind": mode, "created": time.time(), "versions": []}
        n = len(meta["versions"]) + 1
        vdir_rel = f"designs/{name}/v{n:03d}"
        vdir = os.path.join(EXPORTS, vdir_rel)
        stage = tempfile.mkdtemp(prefix=f".{name}_v{n}_", dir=_ddir(name))
        stem = f"{name}_v{n}"
        job = {"mode": mode, "code": code, "stl_in": stl_in, "out_dir": stage, "stem": stem, "library": LIBRARY,
               "params": params}
        jp = os.path.join(stage, "_job.json")
        json.dump(job, open(jp, "w"))
        try:
            proc = subprocess.run([sys.executable, "-I", WORKER, jp], capture_output=True, text=True,
                                  timeout=BUILD_TIMEOUT, cwd=stage)
            line = next((l for l in reversed(proc.stdout.splitlines()) if l.startswith("{")), "")
            res = json.loads(line) if line else {"ok": False, "error": (proc.stderr or "no output")[-2000:]}
        except subprocess.TimeoutExpired:
            res = {"ok": False, "error": f"Build timed out after {BUILD_TIMEOUT}s; simplify the geometry."}
        os.remove(jp)
        if not res.get("ok"):
            shutil.rmtree(stage, ignore_errors=True)
            raise RuntimeError(res.get("error", "build failed"))
        if code is not None:
            open(os.path.join(stage, "source.py"), "w").write(code)
        if params is not None:
            json.dump(params, open(os.path.join(stage, "recipe.json"), "w"), indent=1)
        os.rename(stage, vdir)
        os.chmod(vdir, 0o755)
        _photo_render(vdir_rel, stem, mode, res)
        files = sorted(os.listdir(vdir))
        ver = {
            "v": n, "dir": vdir_rel, "created": time.time(), "notes": notes, "parent": parent, "origin": origin,
            "stl": f"{vdir_rel}/{stem}.stl", "step": f"{vdir_rel}/{stem}.step" if f"{stem}.step" in files else None,
            "previews": [f"{vdir_rel}/{f}" for f in files if f.startswith(("preview_", "step"))],
            "params": {k: {"value": p["value"], "note": p["note"]} for k, p in extract_params(code).items()}
            if code is not None else {k: {"value": v, "note": {**SQUAD_PARAM_NOTES, **BAR_PARAM_NOTES,
                                                               **({"squad": SQUAD_PARAM_NOTES, "gen": GEN_PARAM_NOTES}
                                                                  .get(mode, {}))}.get(k, "")}
                                      for k, v in (params or {}).items()
                                      if k not in ("unit", "factory", "mesh_path", "source_image")},
            **{k: res.get(k) for k in ("size_mm", "watertight", "bodies", "volume_cm3", "valid", "solids",
                                       "triangles", "warnings", "bar", "squad", "gen")},
            **(extra or {}),
        }
        meta["versions"].append(ver)
        _save_meta(name, meta)
        return meta, ver


def _fmt_size(s):
    return " x ".join(f"{v:g}" for v in s) + " mm" if s else "?"


def _report(meta, ver, header, prev=None):
    name = meta["name"]
    lines = [header,
             f"Size: {_fmt_size(ver.get('size_mm'))}" +
             (f" (was {_fmt_size(prev.get('size_mm'))})" if prev and prev.get("size_mm") != ver.get("size_mm") else ""),
             f"Watertight: {ver.get('watertight')}, bodies: {ver.get('bodies')}, volume: {ver.get('volume_cm3')} cm3"]
    if ver.get("warnings"):
        lines.append("Warnings: " + "; ".join(ver["warnings"]))
    if ver["params"]:
        lines.append("Tweakable parameters: " + ", ".join(
            f"{k}={p['value']!r}" + (f" ({p['note'][:60]})" if p["note"] else "") for k, p in ver["params"].items()))
    lines += [f"STL (slice this path): {ver['stl']}",
              f"Links: STL {_url(ver['stl'])}" + (f" · STEP {_url(ver['step'])}" if ver.get("step") else "") +
              f" · Versions/3D view {_url('_view/')}?d={name}&v={ver['v']}"]
    q = ver.get("squad")
    if q:
        lines.insert(1, f"Squad plate: {q['title']} — {len(q['units'])} units: " + ", ".join(u["name"] for u in q["units"])
                     + f". Scale {q['scale_mm_per_elmo']} mm/elmo. Model licences: {', '.join(q['licenses'])}"
                     " (awaiting licence/CLA = personal printing only).")
        if q.get("color"):
            lines.insert(2, "COLOUR: " + ", ".join(f"T{f['filament']} {f['color']} {f['role']} ({f['surface_share']:.0%})"
                                                     for f in q["color"]["filaments"])
                         + f". Slice the painted file: {ver['dir']}/{os.path.basename(ver['stl'])[:-4]}_color.3mf")
    g = ver.get("gen")
    if g:
        lines.insert(1, "AI-generated from " + (f"prompt {g['prompt']!r}" if g.get("prompt") else f"image {g.get('image')}")
                     + f" (seed {g.get('seed')}); " + (f"round base {g['base']['diameter_mm']} mm" if g.get("base") else
                                                     "no base needed") + f"; tips over only past "
                     f"{g['stability']['tip_angle_deg']} deg. " + ("TRELLIS.2 (Microsoft, MIT licence)."
                     if g.get("engine") == "trellis" else "Hunyuan3D 2.1 (Tencent community licence; not "
                     "licensed in the EU/UK/South Korea).") + " Check the source picture: the shape follows it.")
        if g.get("color"):
            lines.insert(2, "COLOUR: " + ", ".join(f"T{f['filament']} {f['color']} ({f['surface_share']:.0%})"
                                                     for f in g["color"]["filaments"])
                         + f". Slice the painted file: {ver['dir']}/{os.path.basename(ver['stl'])[:-4]}_color.3mf")
        jl = _judge_line(ver)
        if jl:
            lines.insert(2, jl)
    b = ver.get("bar")
    if b:
        u = b["unit"]
        lines.insert(1, f"Unit: {u['name']} ({u['unit']}) — {u['description']}. Model by {u['author']}, licence: "
                        f"{u['license']} -> {u['license_note']}.")
        lines.insert(2, f"Scale {b['scale_mm_per_elmo']} mm/elmo; stability: tips over only past "
                        f"{b['stability']['tip_angle_deg']} deg; base {b['base'] or 'none'}"
                        + (f"; flying, raised {b['lift_mm']:.0f} mm on a post" if b["lift_mm"] else "")
                        + (f"; hidden pieces left out: {', '.join(b['dropped_pieces'])}" if b["dropped_pieces"] else ""))
        c = b.get("core")
        if c and c.get("mount") == "kit":
            st = os.path.basename(ver["stl"])[:-4]
            tb = c.get("tab") or {}
            if "sockets" in tb:
                joint = (f"the arch's {tb['sockets']} cable ends plug {tb['hole_depth_mm']:g} mm into holes in the tops of "
                         f"the {tb['brackets']} brackets on the base")
            elif "pins" in tb:
                joint = f"the arch's cable ends are {tb['pins']} pins into holes in the base"
            elif tb:
                joint = f"one {tb['length_mm']:g} x {tb['thickness_mm']:g} mm tab under the arch's back foot (slit in the foot)"
            else:
                joint = f"{c['pegs']} locating pegs"
            flipped = "sockets" in tb or "pins" in tb
            scr = c.get("screws") or []
            body = (f"hollow shell, {c['wall_mm']:g} mm walls, "
                    + (f"closed {c['floor_mm']:g} mm floor (the disc fills its centre hole; inside ceilings are 45-degree "
                       "self-supporting)" if c.get("floor_mm") else "open bottom")
                    + f"; the {c['disc_mm'][0]:g} mm driver disc sits flush "
                    f"in a {c['disc_mm'][1]:g} mm recess, held by {len(scr)} screws into bosses on a "
                    f"{2 * math.hypot(scr[0]['x'], scr[0]['y']) if scr else 0:.0f} mm circle"
                    if c.get("wall_mm") else
                    f"driver bay {c['driver_bay_mm'][0]:g} mm wide x {c['driver_bay_mm'][1]:g} mm tall (open bottom), "
                    f"spring hole {c['spring_hole_mm']:g} mm, plinth {c['plinth_mm']:g} mm, {c['vents']} vents")
            lines.insert(3, f"LAMP KIT: 2 prints - {st}_base (+ _base_color.3mf) and {st}_arch (+ _arch_color.3mf, print "
                            + ("upside down on its cap" if flipped else "upright on its 3 feet") + f"). Globe "
                            f"{c['ball_diameter_mm']:g} mm, centre {c['globe_center_height_mm']:g} mm up, on a seat ring at "
                            f"{c['seat_height_mm']:g} mm; {body}; {joint}; cable notch at the back.")
        if c and c.get("mount") == "sleeve":
            extra = (f"; print {os.path.basename(ver['stl'])[:-4]}_lamp_riser.stl ({c['riser_mm']} mm) and stand the lamp "
                     "on it" if c.get("riser_mm") else "") + (f"; raised on a {c['plinth_mm']} mm hollow plinth to "
                     "match the lamp's height" if c.get("plinth_mm") else "")
            lines.insert(3, f"LAMP: open-bottom sleeve. Stand the lamp on the table and lower the print over it. "
                            f"Globe {c['ball_diameter_mm']:g} mm in a {c['cavity_diameter_mm']:g} mm cavity, channel "
                            f"{c['channel_diameter_mm']:g} mm, globe centre {c['globe_center_height_mm']:g} mm up"
                            + extra + (f"; cable notch {c['cable_notch_mm'][0]:g} x {c['cable_notch_mm'][1]:g} mm at "
                            "the back" if c.get("cable_notch_mm") else "") + ".")
        if b.get("color"):
            col = b["color"]
            lines.insert(3, "COLOUR: " + ", ".join(f"T{f['filament']} {f['color']} ({f['surface_share']:.0%} of surface)"
                                                     for f in col["filaments"])
                         + f". Slice the painted file: {ver['dir']}/{os.path.basename(ver['stl'])[:-4]}_color.3mf")
    out = [TextContent(type="text", text="\n".join(lines))]
    pics = ([p for p in ver["previews"] if p.endswith("preview_color.png")] if q and q.get("color") else []) \
        or [p for p in ver["previews"] if p.endswith(("preview_use.png", "preview_iso.png"))] or ver["previews"][:1]
    if g and os.path.isfile(os.path.join(EXPORTS, ver["dir"], "judge.png")):
        pics = pics[:1] + [f"{ver['dir']}/judge.png"]
    if b and os.path.isfile(os.path.join(EXPORTS, ver["dir"], "steps.png")):
        pics = [f"{ver['dir']}/steps.png"]
    photo = f"{ver['dir']}/preview_render.png"
    if os.path.isfile(os.path.join(EXPORTS, photo)):           # realistic render: show it, keep the BAR steps
        pics = ([pics[0]] if pics and pics[0].endswith("steps.png") else []) + [photo]
    for p in pics:
        data = open(os.path.join(EXPORTS, p), "rb").read()
        out.append(TextContent(type="text", text=f"[{os.path.basename(p).removeprefix('preview_')[:-4]} view of v{ver['v']}]"))
        out.append(ImageContent(type="image", data=base64.b64encode(data).decode(), mime_type="image/png"))
    return out


def _judge_line(ver):
    """'DINOv3 judge: ...' for a best-of-N generation; copies the contact sheet into the version folder."""
    import shutil

    try:
        mesh = json.load(open(os.path.join(EXPORTS, ver["dir"], "recipe.json"))).get("mesh_path", "")
        jdir = os.path.dirname(mesh)
        j = json.load(open(os.path.join(jdir, "judge.json")))
    except (OSError, ValueError):
        return ""
    sheet = os.path.join(jdir, "judge.png")
    if os.path.isfile(sheet):
        shutil.copyfile(sheet, os.path.join(EXPORTS, ver["dir"], "judge.png"))
    cands = sorted(j["candidates"], key=lambda c: -c["final"])
    return (f"DINOv3 JUDGE: made {len(cands)} versions, kept seed {j['winner']} (score {cands[0]['final']:.2f}: "
            f"likeness {cands[0]['dino']:.2f}, shape {cands[0]['shape']:.2f}, main piece "
            f"{cands[0]['pieces']['largest']:.0%}). Others: " + ", ".join(
                f"seed {c['seed']} {c['final']:.2f}" + (f" ({c['pieces']['count']} loose pieces)"
                                                        if c["penalty"] else "") for c in cands[1:])
            + ". Contact sheet: judge.png in the version folder.")


def _check_name(name):
    name = name.strip().lower()
    if not NAME_RE.match(name):
        raise ValueError("name must be snake_case: lowercase letters, digits, underscores, max 48 chars")
    return name


def _pick(meta, version):
    vs = meta["versions"]
    if not version:
        return vs[-1]
    for v in vs:
        if v["v"] == int(version):
            return v
    raise ValueError(f"{meta['name']} has versions 1..{len(vs)}")


# ---------- tools ----------
def _friendly(fn):
    """Return user errors as readable text (MCP otherwise hides the message from the agent)."""
    import functools, inspect

    if inspect.iscoroutinefunction(fn):
        @functools.wraps(fn)
        async def w(*a, **k):
            try:
                return await fn(*a, **k)
            except (ValueError, json.JSONDecodeError, OSError) as e:
                return [TextContent(type="text", text=f"ERROR: {e}")]
    else:
        @functools.wraps(fn)
        def w(*a, **k):
            try:
                return fn(*a, **k)
            except (ValueError, json.JSONDecodeError, OSError) as e:
                return f"ERROR: {e}"
    return w


@mcp.tool()
@_friendly
async def save_design(name: str, code: str = "", template: str = "", params: str = "{}", notes: str = "") -> list:
    """Build and save a NEW VERSION of a design (creates the design if `name` is new). This is how every
    CAD part should be finalised: it re-runs the full code from scratch, exports STL+STEP, renders previews,
    and keeps history so the person can compare versions and you can tweak parameters later.

    Either pass `code` (complete standalone build123d script: `from build123d import *`, tweakable
    parameters as top-level `name = number  # meaning` lines at the top, final printable shape assigned to
    `result` in print orientation on Z=0; optionally define `use_part` for an in-use preview; a library
    template can be called inside code as `template("wall_hook", arm_length=60)`)
    OR pass `template` (library name) with `params` as a JSON string of overrides.
    `notes`: one line on what this version is / what changed.
    Returns size, checks, parameter list, the STL path to slice, links and preview images."""
    name = _check_name(name)
    if template:
        code = template_code(template.strip(), json.loads(params or "{}"))
        origin = f"template:{template.strip()}"
    elif code.strip():
        origin = "code"
    else:
        raise ValueError("Pass either code or template.")
    prev_meta = _load(name)
    prev = prev_meta["versions"][-1] if prev_meta and prev_meta["versions"] else None
    try:
        meta, ver = await anyio.to_thread.run_sync(
            lambda: _build(name, "code", notes or ("first version" if not prev else "revised"), code=code,
                           parent=prev["v"] if prev else None, origin=origin))
    except RuntimeError as e:
        return [TextContent(type="text", text=f"BUILD FAILED (no version saved):\n{e}")]
    return _report(meta, ver, f"Saved {name} v{ver['v']}" + (f" (previous v{prev['v']})" if prev else " (new design)"),
                   prev)


@mcp.tool()
@_friendly
async def tweak_design(name: str, changes: str, notes: str = "", base_version: int = 0) -> list:
    """Change parameter values of an existing design and rebuild it as a new version, without rewriting
    code. Use this for requests like "make it 10 mm taller", "thicker walls", "fit a 30 mm rod".
    `changes` is a JSON object of parameter -> new value, e.g. '{"height": 130, "wall": 3}'
    (see get_design for the parameter names). `base_version` = version to start from (0 = latest), so you can
    branch from an older version ("go back to v2 but wider"). For structural changes that parameters can't
    express, call get_design, edit the code, and save_design it instead."""
    name = _check_name(name)
    meta = _load(name)
    if not meta:
        raise ValueError(f"No design named {name}. list_designs shows existing ones.")
    base = _pick(meta, base_version)
    if meta.get("kind") in ("bar", "squad", "gen"):
        params = json.load(open(os.path.join(EXPORTS, base["dir"], "recipe.json")))
        ch = json.loads(changes)
        known = {"bar": BAR_PARAM_NOTES, "squad": SQUAD_PARAM_NOTES, "gen": GEN_PARAM_NOTES}[meta["kind"]]
        bad = [k for k in ch if (k not in params and k not in known) or k in ("unit", "factory", "mesh_path",
                                                                             "source_image")]
        if bad:
            raise ValueError(f"Unknown parameter(s) {bad}. Tweakable: {list(known)}")
        params.update(ch)
        if meta["kind"] == "gen":
            try:
                params = await anyio.to_thread.run_sync(lambda: _ensure_raw(params))
            except RuntimeError as e:
                return [TextContent(type="text", text=f"GENERATION FAILED: {e}")]
        diff = ", ".join(f"{k} {base['params'].get(k, {}).get('value')!r} -> {v!r}" for k, v in ch.items())
        try:
            meta, ver = await anyio.to_thread.run_sync(
                lambda: _build(name, meta["kind"], notes or diff, params=params, parent=base["v"],
                               origin=f"tweak of v{base['v']}", extra={"changes": ch}))
        except RuntimeError as e:
            return [TextContent(type="text", text=f"BUILD FAILED with {diff}:\n{e}")]
        return _report(meta, ver, f"Tweaked {name}: v{base['v']} -> v{ver['v']} ({diff})", base)
    if meta.get("kind") != "code" or not os.path.isfile(os.path.join(EXPORTS, base["dir"], "source.py")):
        raise ValueError(f"{name} is a mesh design (Blender); regenerate it in Blender and record_mesh_design.")
    src = open(os.path.join(EXPORTS, base["dir"], "source.py")).read()
    ch = json.loads(changes)
    code = apply_params(src, ch)
    diff = ", ".join(f"{k} {base['params'].get(k, {}).get('value')!r} -> {v!r}" for k, v in ch.items())
    try:
        meta, ver = await anyio.to_thread.run_sync(
            lambda: _build(name, "code", notes or diff, code=code, parent=base["v"], origin=f"tweak of v{base['v']}",
                           extra={"changes": ch}))
    except RuntimeError as e:
        return [TextContent(type="text", text=f"BUILD FAILED with {diff} (no version saved):\n{e}")]
    return _report(meta, ver, f"Tweaked {name}: v{base['v']} -> v{ver['v']} ({diff})", base)


@mcp.tool()
@_friendly
async def record_mesh_design(name: str, stl: str, notes: str = "", blender_code: str = "") -> list:
    """Save an exported mesh (e.g. a Blender sculpt exported to the exports folder) as a new version of a
    design, with previews and history. `stl` = path relative to the exports folder (e.g. "cat.stl").
    `blender_code`: optionally the key Blender code used, kept for reference."""
    name = _check_name(name)
    rel = stl.strip().removeprefix("/config/exports/").removeprefix("/exports/").lstrip("/")
    src = os.path.realpath(os.path.join(EXPORTS, rel))
    if not src.startswith(os.path.realpath(EXPORTS) + os.sep) or not os.path.isfile(src):
        raise ValueError(f"STL not found in exports: {stl}")
    prev_meta = _load(name)
    prev = prev_meta["versions"][-1] if prev_meta and prev_meta["versions"] else None
    try:
        meta, ver = await anyio.to_thread.run_sync(
            lambda: _build(name, "mesh", notes or "mesh version", stl_in=src, parent=prev["v"] if prev else None,
                           origin=f"mesh:{rel}"))
    except RuntimeError as e:
        return [TextContent(type="text", text=f"RECORD FAILED:\n{e}")]
    if blender_code:
        open(os.path.join(EXPORTS, ver["dir"], "blender_code.py"), "w").write(blender_code)
    return _report(meta, ver, f"Recorded {name} v{ver['v']}", prev)


BAR_PARAM_NOTES = {
    "height_mm": "total height in mm (0 = use mm_per_elmo)",
    "mm_per_elmo": "scale: mm per game unit (1.0 = 'army scale', all units consistent)",
    "min_feature": "thinnest printable feature in mm; everything thinner is thickened",
    "base": "auto | round | none",
    "base_diameter": "base diameter in mm (0 = auto, widened until it resists a 20 deg tilt)",
    "lift_mm": "flying units: height of the stand post (-1 = auto)",
    "exclude_pieces": "comma-separated model piece names to leave out",
    "width_mm": "widest side in mm (0 = unused)",
    "pose": "rest | walk:<n> | JSON piece turns",
    "core_ball_mm": "lamp mode: plasma/LED ball diameter (0 = off)",
    "core_stand_mm": "lamp mode: ball base diameter for the channel below (0 = small cable hole)",
    "core_mount": "lamp mode: auto | sleeve (print slides down over the whole lamp, base and all) | split (ball drops into a 2-part cage) | kit (bare bulb + driver board built in; separate arch)",
    "core_neck_mm": "kit: bulb neck diameter in mm",
    "core_neck_len_mm": "kit: bulb neck length below the globe incl. the glass nub, mm",
    "core_spring_hole_mm": "kit: hole for the HV spring through the socket floor, mm",
    "core_driver_mm": "kit: driver base disc diameter, mm",
    "core_driver_h_mm": "kit: tallest part on the driver board above the disc, mm",
    "core_disc_t_mm": "kit: driver disc thickness, mm",
    "core_peg_mm": "kit: locating peg diameter for the arch feet, mm",
    "core_screws": "kit: number of screws holding the driver disc to the bottom (0 = none), evenly spaced",
    "core_screw_circle_mm": "kit: diameter of the circle the disc's screw holes sit on, mm",
    "core_screw_hole_mm": "kit: pilot hole diameter in the bosses, mm (2.5 for #4 / M3 self-tappers)",
    "core_screw_boss_mm": "kit: screw boss diameter, mm",
    "core_screw_angle": "kit: angle of the first screw (90 = front), degrees",
    "core_wall_mm": "kit: hollow shell wall thickness under every outside surface, mm (open bottom for the driver; 0 = solid body + driver bay/plinth)",
    "core_floor_mm": "kit, hollow: closed bottom plate this thick under the whole footprint; the driver disc fills the hole in its centre (0 = open bottom)",
    "core_screw_angles": "kit: explicit screw angles, comma-separated degrees (overrides even spacing), e.g. 314,198,84",
    "core_post_mm": "kit: height of the disc's own screw posts (+ anything stacked on them); bosses start this far above the disc",
    "core_inner_wall_mm": "kit, hollow: above the disc, thin the inside to this wall for the driver's parts (0 = off)",
    "core_jack_angle": "kit, hollow: power jack direction on the disc edge, degrees (90 = front; -1 = no cable hole); a sleeved round hole runs straight out through the outside",
    "core_jack_z_mm": "kit: height of the cable hole's centre above the table, mm",
    "core_jack_mm": "kit: cable hole diameter (passes the plug's moulded part), mm",
    "core_plate_mm": "kit, hollow: square driver tray side in mm (0 = round disc of core_driver_mm); recess, headroom, jack bay and switch pocket follow its edges",
    "core_plate_angle": "kit: direction of the square tray's first edge normal, degrees (screws at +45 + k*90 on core_screw_circle_mm = spacing*sqrt2)",
    "core_switch_angle": "kit, hollow: hidden finger pocket under the base for the switch, degrees (-1 = none); open only at the bottom",
    "core_switch_w_mm": "kit: switch pocket width, mm",
    "core_switch_reach_mm": "kit: how far the switch pocket reaches past the disc edge, mm",
    "core_switch_h_mm": "kit: switch pocket height above the table, mm",
    "core_platform_mm": "kit, hollow: stand the unit on a platform this tall (more room inside for the driver; 0 = none)",
    "core_platform_margin_mm": "kit: how far the platform sticks out past the unit's footprint, mm",
    "core_jack_notch_w_mm": "kit (hollow, jack): width of the bay where it meets the face (at least the hole + 2 mm)",
    "core_jack_bay_w_mm": "kit (hollow, jack): width of the open-bottom bay round the jack and plug",
    "core_jack_bay_h_mm": "kit (hollow, jack): height of the bay round the jack and plug",
    "core_socket_depth_mm": "kit (sockets joint): length of the arch's pegs / depth of the holes in the base brackets",
    "core_rib_mm": "kit: ribs on the thin hoses down the body, how far each ring stands out (0 = smooth)",
    "core_rib_pitch_mm": "kit: spacing of the hose ribs",
    "core_socket_peg_mm": "kit (sockets joint): diameter of the round pegs under the arch's cable ends (default 4; holes get +0.25 mm clearance)",
    "core_fill_mm": "kit (hollow): fill any recess over the driver disc up to this height, so the hollow under it has room for the electronics (0 = off)",
    "core_text": "kit (platform): words engraved round the front of the platform, one per face, '|' between faces (e.g. 'BEYOND|ALL|REASON'); Orbitron Bold",
    "core_text_at": "kit: where core_text goes: front (once, centred on the front face) | hoses (once per group of ribbed hoses, the middle word on the face under them) | a list of angles, e.g. '0,90,180' (once per angle, the middle word on the face facing it; 90 = the unit's front)",
    "core_text_cap_mm": "kit: largest letter height for core_text (shrinks so each word fits its face)",
    "core_text_depth_mm": "kit: engraving depth of core_text",
    "core_text_fill": "kit: fraction of each face's length a word may span (0.88; up to ~0.95)",
    "core_text_tracking": "kit: extra letter spacing as a fraction of letter width (0.08)",
    "core_joint": "kit: how the arch locates on the base: sockets (brackets stay on the base, the arch's cables plug into holes in their tops) | cables (cable ends as pins below the arch's feet) | slit (one tab under the back foot) | pegs (a peg per foot) | none",
    "core_center_mm": "lamp mode: real lamp's globe-centre height above the table in mm (adds a riser or plinth to match; 0 = ignore)",
    "core_clearance_mm": "lamp mode: gap between the globe and the print in mm (3+ for plasma balls: the glass gets warm)",
    "core_cable_mm": "lamp mode (sleeve): width of the cable notch at the back of the floor (0 = none)",
    "colors": "number of filament colours (0 = single colour, max 4)",
    "palette": "your filament colours as hex list (empty = pick from the game texture)",
    "team_color": "team colour hex (empty = faction default)",
    "voxel_mm": "detail: solid grid cell size in mm (0 = auto ~0.3; 0.15-0.2 = high detail, slower)",
    "orb": "auto | on | off: add the glowing ball the game draws as an effect (fusion reactors), fused to its cage",
    "color_style": "game (match how BAR renders it: black/gunmetal/team/silver filaments) | texture (raw texture average)",
    "color_accent": "game style, 4 colours: auto (a saturated non-team colour on >= 3% of the surface, e.g. gold rings, takes the place of gunmetal or silver) | off | a hex colour",
    "color_ref": "game style: auto (fit brightness to the unit's own render on beyondallreason.info; cached) | off (generic curve)",
    "color_smooth": "colour clean-up rounds (higher = fewer small colour islands and tool changes)",
}


GEN_PARAM_NOTES = {
    "height_mm": "model height in mm (rescales the same shape; fast)",
    "min_feature": "thinnest printable feature in mm",
    "base": "auto (only if it would tip over) | round | none",
    "base_diameter": "round base diameter in mm (0 = auto)",
    "seed": "different number = a different variation of the same prompt/image (regenerates, ~1 min)",
    "prompt": "text description (regenerates)",
    "image": "picture to build from: path in exports or an http(s) URL (regenerates)",
    "colors": "filament colours from the generated texture (0 = one colour, 2-4; trellis engine only)",
    "engine": "trellis (TRELLIS.2, textured) | hunyuan (Hunyuan3D 2.1, shape only) (regenerates)",
    "best_of": "1-4: TRELLIS makes that many versions and the DINOv3 judge keeps the one most like the picture "
               "(each extra version adds about 1.5 min; regenerates)",
}
TRELLIS_URL = os.environ.get("TRELLIS_URL", "http://trellis:8000/generate")
GEN_URL = os.environ.get("GEN3D_URL", "http://gen3d:8000/generate")


def _fetch_image(image):
    """Image argument -> path relative to EXPORTS (downloads URLs into designs/.gen/uploads)."""
    import hashlib
    import urllib.request

    if image.startswith(("http://", "https://")):
        rel = f"designs/.gen/uploads/{hashlib.sha1(image.encode()).hexdigest()[:16]}.png"
        dst = os.path.join(EXPORTS, rel)
        if not os.path.isfile(dst):
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            req = urllib.request.Request(image, headers={"User-Agent": "ai3d-studio"})
            with urllib.request.urlopen(req, timeout=60) as r:
                data = r.read(30_000_000)
            from PIL import Image

            Image.open(io.BytesIO(data)).save(dst)
        return rel
    p = os.path.realpath(os.path.join(EXPORTS, image))
    if not p.startswith(os.path.realpath(EXPORTS) + os.sep) or not os.path.isfile(p):
        raise ValueError(f"image {image!r} not found in exports (give a path there or an http(s) URL)")
    return os.path.relpath(p, os.path.realpath(EXPORTS))


def _gen_call(url, job, timeout=1200):
    import urllib.request

    req = urllib.request.Request(url, data=json.dumps(job).encode(), headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            res = json.load(r)
    except Exception as e:
        raise RuntimeError(f"the 3D generator is unavailable ({e})")
    if not res.get("ok"):
        raise RuntimeError(res.get("error", "generation failed"))
    return res


def _ensure_raw(params):
    """Generate (or reuse) the raw AI mesh for prompt/image/seed/engine; returns params with mesh_path/source_image.
    engine "trellis" = TRELLIS.2 (textured, sharper); "hunyuan" = Hunyuan3D 2.1 shape only."""
    import hashlib
    import shutil

    params = dict(params)
    engine = params.get("engine") or "trellis"
    if engine not in ("trellis", "hunyuan"):
        raise RuntimeError("engine must be trellis or hunyuan")
    params["engine"] = engine
    if params.get("image"):
        params["image"] = _fetch_image(params["image"])
    ident = [params.get("prompt", ""), params.get("image", ""), int(params.get("seed", 1234))]
    best_of = max(1, min(int(params.get("best_of", 1) or 1), 4)) if engine == "trellis" else 1
    if engine != "hunyuan":
        ident += [engine, "color-v3"]                # hunyuan keys stay as before, so its old caches still hit
    if best_of > 1:
        ident.append(f"best_of-{best_of}")
    key = hashlib.sha1(json.dumps(ident).encode()).hexdigest()[:16]
    rel = f"designs/.gen/{key}"
    d = os.path.join(EXPORTS, rel)
    raw = os.path.join(d, "raw.glb" if engine == "trellis" else "raw.stl")
    if not os.path.isfile(raw):
        job = {"out_dir": rel, "prompt": params.get("prompt", ""), "image": params.get("image", ""),
               "seed": int(params.get("seed", 1234))}
        if engine == "hunyuan":
            _gen_call(GEN_URL, job)
        else:
            if params.get("prompt"):                 # SDXL (gen3d, GPU 0) paints the picture first
                _gen_call(GEN_URL, {**job, "image_only": True, "style": "color"})
            else:
                os.makedirs(d, exist_ok=True)
                shutil.copyfile(os.path.join(EXPORTS, params["image"]), os.path.join(d, "source.png"))
            _gen_call(TRELLIS_URL, {"out_dir": rel, "image": f"{rel}/source.png", "seed": job["seed"],
                                    "best_of": best_of}, timeout=1200 * best_of)
    params["mesh_path"] = raw
    params["source_image"] = os.path.join(d, "source.png")
    return params


SQUAD_PARAM_NOTES = {
    "plate_size_mm": "longest side of the plate in mm (units scale to fill it; max 262)",
    "mm_per_elmo": "fixed scale instead of plate_size_mm (0 = auto)",
    "min_feature": "thinnest printable feature in mm",
    "plate_thickness": "base plate thickness in mm",
    "labels": "raised unit names + title",
    "exclude_units": "comma-separated unit codes to leave off",
    "colors": "1 = 4-filament colour version (plate/dark, metal, team colour, white lettering); 0 = single colour",
    "team_color": "team colour hex, e.g. '#ffb000' (default: faction colour)",
}


@mcp.tool()
@_friendly
def bar_list_factories(query: str = "") -> str:
    """List BAR factories (bot labs, vehicle plants, aircraft plants, shipyards, ...) with what each builds.
    Use the factory code with bar_squad_plate."""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import bar
    import squad

    names, _ = bar.unit_names()
    q = query.lower().split()
    faction = {"armada": "arm", "cortex": "cor", "legion": "leg"}
    pre = [faction[w] for w in q if w in faction]
    words = [w for w in q if w not in faction]
    rows = []
    for code, nm in squad.list_factories():
        if pre and not code.startswith(tuple(pre)):
            continue
        if words and not all(w in f"{code} {nm}".lower() for w in words):
            continue
        try:
            units = squad.factory_units(code)
        except ValueError:
            continue
        rows.append(f"{code}: {nm} -> {', '.join(names.get(u, u) for u in units)}")
    return "\n".join(rows) or "No factories match."


@mcp.tool()
@_friendly
async def bar_squad_plate(factory: str, name: str = "", plate_size_mm: float = 200.0, mm_per_elmo: float = 0.0,
                          min_feature: float = 1.2, labels: bool = True, exclude_units: str = "",
                          colors: bool = False, team_color: str = "", notes: str = "") -> list:
    """Squad plate: every unit one BAR factory builds, at one consistent scale, standing in formation on a
    display plate with raised name labels and the factory title, fused into ONE printable solid (aircraft on
    flight posts). `factory`: code from bar_list_factories (e.g. armlab = Armada Bot Lab, corvp = Cortex
    Vehicle Plant). Units scale to fill `plate_size_mm` (longest side; <= 262 for the bed) unless `mm_per_elmo`
    is set. `colors=True` also makes a 4-filament painted 3MF (dark plate, metal, team colour from the game
    textures, white lettering; `team_color` overrides the faction colour) for a multi-toolhead printer: slice the
    _color.3mf it names. Takes ~1-2 minutes. Tweak with tweak_design (e.g. plate_size_mm, exclude_units, colors)."""
    params = {"factory": factory.strip().lower(), "plate_size_mm": float(plate_size_mm),
              "mm_per_elmo": float(mm_per_elmo), "min_feature": float(min_feature), "labels": bool(labels),
              "exclude_units": exclude_units, "colors": int(bool(colors)), "team_color": team_color.strip()}
    name = _check_name(name or f"squad_{params['factory']}")
    prev_meta = _load(name)
    if prev_meta and prev_meta.get("kind") not in (None, "squad"):
        raise ValueError(f"{name} already exists as a different kind of design; pick another name")
    prev = prev_meta["versions"][-1] if prev_meta and prev_meta["versions"] else None
    try:
        meta, ver = await anyio.to_thread.run_sync(
            lambda: _build(name, "squad", notes or f"squad plate {params['factory']}", params=params,
                           parent=prev["v"] if prev else None, origin=f"squad:{params['factory']}"))
    except RuntimeError as e:
        return [TextContent(type="text", text=f"BUILD FAILED:\n{e}")]
    return _report(meta, ver, f"Saved {name} v{ver['v']}", prev)


@mcp.tool()
@_friendly
async def generate_model(prompt: str = "", image: str = "", name: str = "", height_mm: float = 80.0,
                         base: str = "auto", seed: int = 1234, colors: int = 0, engine: str = "trellis",
                         best_of: int = 1, notes: str = "") -> list:
    """AI text/image -> 3D for ORGANIC or DECORATIVE things CAD can't do well: figurines, animals, creatures,
    busts, statues, sculptural ornaments ("a dragon", "a cute owl", "a knight figurine"). NOT for functional or
    dimensional parts (brackets, boxes, holders): use save_design for those. Give `prompt` (a short visual
    description of ONE object) or `image` (path in exports or an http(s) URL of a picture of one object).
    The mesh is made solid and watertight, scaled to `height_mm`, and gets a round base if it would tip over.
    `colors` (2-4) paints it in that many filament colours taken from the generated texture (0 = one colour).
    `engine`: "trellis" (default, TRELLIS.2: sharper, textured) or "hunyuan" (Hunyuan3D 2.1, shape only).
    `best_of` (2-4, trellis only): make that many versions and let the DINOv3 judge keep the one that looks most
    like the picture and is in one piece (about 1.5 min per extra version); use it when quality matters more than time.
    Takes 1-3 minutes. Tweak with tweak_design: height_mm/base/colors are fast; a new `seed` gives another variation."""
    if bool(prompt.strip()) == bool(image.strip()):
        raise ValueError("give exactly one of prompt or image")
    params = {"prompt": prompt.strip(), "image": image.strip(), "seed": int(seed), "height_mm": float(height_mm),
              "min_feature": 1.2, "base": base, "base_diameter": 0.0, "colors": int(colors),
              "engine": engine.strip().lower() or "trellis"}
    if int(best_of) > 1:
        params["best_of"] = max(1, min(int(best_of), 4))
    name = _check_name(name or re.sub(r"[^a-z0-9]+", "_", (prompt or os.path.basename(image)).lower())[:40].strip("_")
                       or "generated")
    prev_meta = _load(name)
    if prev_meta and prev_meta.get("kind") not in (None, "gen"):
        raise ValueError(f"{name} already exists as a different kind of design; pick another name")
    prev = prev_meta["versions"][-1] if prev_meta and prev_meta["versions"] else None
    try:
        params = await anyio.to_thread.run_sync(lambda: _ensure_raw(params))
        meta, ver = await anyio.to_thread.run_sync(
            lambda: _build(name, "gen", notes or (prompt or f"from image {image}"), params=params,
                           parent=prev["v"] if prev else None, origin="gen:" + ("text" if prompt else "image")))
    except RuntimeError as e:
        return [TextContent(type="text", text=f"GENERATION FAILED:\n{e}")]
    return _report(meta, ver, f"Saved {name} v{ver['v']}", prev)


@mcp.tool()
@_friendly
def bar_unit_info(unit: str) -> str:
    """List a BAR unit's model pieces (hierarchy, for custom poses or exclude_pieces) and how many keyframes its
    walk animation has (for pose="walk:<n>")."""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import bar

    meta, lines, n = bar.unit_info(unit)
    return (f"{meta['name']} ({meta['unit']}): {meta['description']}. Model by {meta['author']}, licence {meta['license']}.\n"
            f"Walk animation keyframes: {n or 'none'}\nPieces (indent = child of):\n" + "\n".join(lines))


@mcp.tool()
@_friendly
def bar_search_units(query: str = "") -> str:
    """Search Beyond All Reason (BAR) units/buildings by name, code or description (e.g. "commander",
    "fusion", "armada bot", "pawn"). Returns unit codes for bar_miniature, plus each model's licence."""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import bar

    hits = bar.search_units(query)
    lic = bar.licenses()
    rows = []
    for code, nm, desc in hits:
        l = lic.get(f"Units/{code}.s3o", ("unrecorded", ""))[0]
        rows.append(f"{code}: {nm} — {desc} [licence: {l}]")
    return "\n".join(rows) or f"No BAR units match {query!r}. Try one word (e.g. 'commander', 'tank', 'fusion')."


@mcp.tool()
@_friendly
async def bar_miniature(unit: str, name: str = "", height_mm: float = 0.0, mm_per_elmo: float = 1.0,
                        min_feature: float = 1.2, base: str = "auto", base_diameter: float = 0.0,
                        lift_mm: float = -1.0, exclude_pieces: str = "", width_mm: float = 0.0, pose: str = "rest",
                        core_ball_mm: float = 0.0, core_stand_mm: float = 0.0, colors: int = 0, palette: str = "",
                        team_color: str = "", voxel_mm: float = 0.0, notes: str = "") -> list:
    """Turn a Beyond All Reason unit/building model (from the game's source) into a sturdy, printable,
    free-standing miniature, saved as a versioned design. Pipeline: import the game model -> fuse all pieces
    and thicken anything thinner than `min_feature` -> add a base sized to resist a 20 degree tilt (flying units
    get a stand post) -> one watertight solid. Returns a 4-step picture strip, size, stability and licence.
    `unit`: code from bar_search_units (e.g. "armcom"). `name`: design name (default bar_<unit>).
    Scale with `height_mm` (exact height) or `mm_per_elmo` (1.0 default keeps all units in proportion:
    Pawn ~28 mm, Commander ~60 mm, Advanced Fusion ~112 mm wide), or `width_mm` (widest side).
    `pose`: "rest" (default), "walk:<n>" (a keyframe of the unit's own walk animation; bar_unit_info lists how many),
    or JSON piece rotations in degrees, e.g. '{"turn": {"ruparm": [-70, 0, 0], "torso": [0, 25, 0]}}'
    (x = pitch, negative raises a limb forward; y = turn left/right; z = roll; piece names from bar_unit_info).
    Lamp mode: `core_ball_mm` = diameter of a real plasma/LED ball to sit in the unit's energy core (e.g. the
    Advanced Fusion Reactor); the model is scaled so the ball fits, a spherical cavity is cut, spinning parts
    around the core are left out, and `core_stand_mm` (diameter of the ball's base, e.g. 60) adds a channel
    down through the bottom for the base and cable. With `core_stand_mm` or `core_center_mm` set the print is an
    open-bottom sleeve that slides down over the whole lamp (no splitting); `core_center_mm` = the lamp's globe
    centre height above the table, matched with a printed riser (lamp lower) or a hollow plinth (lamp taller).
    Use `core_clearance_mm` 3+ for plasma balls (the glass gets warm).
    Multi-colour (U1 has 4 toolheads): `colors` = number of filaments (2-4; 0 = single colour). Colours come from
    the game's own texture with the faction team colour (`team_color` hex to override, e.g. "#d42020").
    `palette` = comma-separated hex colours of the filaments the person actually has (e.g.
    "#111111,#888888,#d42020,#ffffff"): the model is mapped onto exactly those. Produces <name>_color.3mf
    (painted, slice THAT file for colour) and a colour preview. Every extra colour costs tool changes (each
    purges ~27 mm3): 2 colours roughly doubles print time of a small mini, 4 colours ~4-5x.
    Tweak later with tweak_design."""
    params = {"unit": unit.strip().lower(), "height_mm": float(height_mm), "mm_per_elmo": float(mm_per_elmo),
              "min_feature": float(min_feature), "base": base, "base_diameter": float(base_diameter),
              "lift_mm": float(lift_mm), "exclude_pieces": exclude_pieces, "width_mm": float(width_mm),
              "pose": pose or "rest", "core_ball_mm": float(core_ball_mm), "core_stand_mm": float(core_stand_mm),
              "colors": int(colors), "palette": palette, "team_color": team_color, "voxel_mm": float(voxel_mm)}
    if base not in ("auto", "round", "none"):
        raise ValueError("base must be auto, round or none")
    name = _check_name(name or f"bar_{params['unit']}")
    prev_meta = _load(name)
    if prev_meta and prev_meta.get("kind") not in (None, "bar"):
        raise ValueError(f"{name} already exists as a different kind of design; pick another name")
    prev = prev_meta["versions"][-1] if prev_meta and prev_meta["versions"] else None
    try:
        meta, ver = await anyio.to_thread.run_sync(
            lambda: _build(name, "bar", notes or f"BAR {params['unit']}", params=params,
                           parent=prev["v"] if prev else None, origin=f"bar:{params['unit']}"))
    except RuntimeError as e:
        return [TextContent(type="text", text=f"BUILD FAILED:\n{e}")]
    return _report(meta, ver, f"Saved {name} v{ver['v']}", prev)


@mcp.tool()
@_friendly
def get_design(name: str, version: int = 0) -> str:
    """Show a design's source code, tweakable parameters and version history (version 0 = latest).
    Use before tweaking or revising a design from an earlier conversation."""
    name = _check_name(name)
    meta = _load(name)
    if not meta:
        raise ValueError(f"No design named {name}. list_designs shows existing ones.")
    ver = _pick(meta, version)
    hist = "\n".join(f"  v{v['v']}: {v['notes']} | {_fmt_size(v.get('size_mm'))}" for v in meta["versions"])
    srcp = os.path.join(EXPORTS, ver["dir"], "source.py")
    src = open(srcp).read() if os.path.isfile(srcp) else "(mesh design: no source)"
    params = "\n".join(f"  {k} = {p['value']!r}  # {p['note']}" for k, p in ver["params"].items()) or "  (none)"
    return (f"{name} v{ver['v']} ({meta.get('kind')}), STL path: {ver['stl']}\nParameters:\n{params}\n"
            f"History:\n{hist}\nSource of v{ver['v']}:\n```python\n{src}\n```")


@mcp.tool()
@_friendly
def list_designs(query: str = "") -> str:
    """List saved designs (newest first) with version counts and sizes. `query` filters by name."""
    _write_index()  # cheap; picks up designs deleted by hand
    idx_p = os.path.join(DESIGNS, "index.json")
    items = json.load(open(idx_p)) if os.path.isfile(idx_p) else []
    q = query.strip().lower()
    items = [i for i in items if q in i["name"]]
    if not items:
        return "No designs yet." if not q else f"No designs matching {q!r}."
    return "\n".join(f"{i['name']}: {i['versions']} version(s), latest {_fmt_size(i.get('size_mm'))}, "
                     f"{time.strftime('%Y-%m-%d %H:%M', time.gmtime(i['updated']))} UTC" for i in items[:50])


if __name__ == "__main__":
    import uvicorn
    from mcp.server.transport_security import TransportSecuritySettings

    os.makedirs(DESIGNS, exist_ok=True)
    _write_index()
    hosts = [h for h in os.environ.get("ALLOWED_HOSTS", "studio:8000").split(",") if h]
    sec = TransportSecuritySettings(enable_dns_rebinding_protection=True,
                                    allowed_hosts=hosts + ["127.0.0.1:8000", "localhost:8000"],
                                    allowed_origins=[])
    app = mcp.streamable_http_app(stateless_http=True, transport_security=sec)
    uvicorn.run(app, host="0.0.0.0", port=8000)
