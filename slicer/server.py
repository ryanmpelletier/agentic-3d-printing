"""Slicer MCP server: mesh checks + headless OrcaSlicer slicing for the Snapmaker U1.

Tools
  printer_info      what the printer/materials/qualities are
  check_mesh        is a file printable as-is? (watertight, size, fits bed, units)
  slice_for_print   slice to G-code with OrcaSlicer, report time/filament/warnings
  send_to_printer   upload G-code to Klipper/Moonraker (only if MOONRAKER_URL is set)

All file arguments are paths relative to the shared exports folder.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import tempfile
import functools
import threading
import urllib.parse
from pathlib import Path

import trimesh
import anyio
from mcp.server.fastmcp import FastMCP
from mcp.server.transport_security import TransportSecuritySettings

EXPORTS = Path(os.environ.get("EXPORTS_DIR", "/exports")).resolve()
PRINT_DIR = EXPORTS / "print"
PROFILES = Path(os.environ.get("PROFILES_DIR", "/profiles"))
ORCA = os.environ.get("ORCA_BIN", "/opt/orcaslicer/bin/orca-slicer")
FILES_URL = os.environ.get("PUBLIC_FILES_URL", "").rstrip("/")
MOONRAKER_URL = os.environ.get("MOONRAKER_URL", "").rstrip("/")
SLICE_TIMEOUT = int(os.environ.get("SLICE_TIMEOUT", "600"))

PRINTER = "Snapmaker U1 (0.4 nozzle)"
BED = (270.0, 270.0, 270.0)  # mm, from the U1 machine profile
MATERIALS = {
    "PLA": "Generic PLA @U1 0.4 nozzle",
    "PETG": "Generic PETG @U1 0.4 nozzle",
    "TPU": "Generic TPU @U1 0.4 nozzle",
    "PLA_SILK": "Generic PLA Silk @U1 0.4 nozzle",
}
QUALITIES = {
    "draft": "0.24 Draft @Snapmaker U1 (0.4 nozzle)",
    "standard": "0.20 Standard @Snapmaker U1 (0.4 nozzle)",
    "strength": "0.20 Strength @Snapmaker U1 (0.4 nozzle)",
    "optimal": "0.16 Optimal @Snapmaker U1 (0.4 nozzle)",
    "fine": "0.12 Fine @Snapmaker U1 (0.4 nozzle)",
}
MESH_EXT = {".stl", ".3mf", ".obj", ".step", ".stp"}

_slice_lock = threading.Lock()

mcp = FastMCP(
    "slicer",
    host="0.0.0.0",
    port=int(os.environ.get("PORT", "8000")),
    stateless_http=True,   # no per-client session to lose when the container restarts
    transport_security=TransportSecuritySettings(
        enable_dns_rebinding_protection=True,
        allowed_hosts=[h for h in os.environ.get("ALLOWED_HOSTS", "slicer:8000").split(",") if h],
        allowed_origins=[],
    ),
)



def tool():
    """Register a blocking tool so it runs on a worker thread. FastMCP calls plain functions directly on the event
    loop, so one multi-minute slice would freeze the server (no tool listing, no other callers) until it finished."""
    def deco(fn):
        @functools.wraps(fn)
        async def run(*a, **kw):
            return await anyio.to_thread.run_sync(functools.partial(fn, *a, **kw))
        return mcp.tool()(run)
    return deco

def _resolve(filename: str) -> Path:
    """Resolve a user-supplied path inside EXPORTS (rejects traversal/symlink escapes)."""
    p = Path(filename)
    if not p.is_absolute():
        p = EXPORTS / p
    # Accept the paths the other tools use for the same folder.
    for alias in ("/config/exports", "/exports"):
        if str(p).startswith(alias + "/"):
            p = EXPORTS / str(p)[len(alias) + 1 :]
    p = p.resolve()
    if p != EXPORTS and EXPORTS not in p.parents:
        raise ValueError(f"'{filename}' is outside the exports folder")
    return p


def _rel(p: Path) -> str:
    return str(p.relative_to(EXPORTS))


def _link(p: Path) -> str:
    rel = _rel(p)
    return f"{FILES_URL}/{urllib.parse.quote(rel)}" if FILES_URL else rel


def _load_3mf(path: Path):
    """Minimal 3MF mesh reader (all objects merged) without lxml."""
    import re as _re
    import zipfile

    import numpy as np

    with zipfile.ZipFile(path) as z:
        xml = z.read("3D/3dmodel.model").decode("utf-8", "replace")
    V = np.array(_re.findall(r'<vertex x="([^"]+)" y="([^"]+)" z="([^"]+)"', xml), float)
    F = np.array(_re.findall(r'<triangle v1="(\d+)" v2="(\d+)" v3="(\d+)"', xml), int)
    return trimesh.Trimesh(V, F, process=True)


TOWER_W, EDGE, GAP = 30.0, 3.0, 5.0      # prime_tower_width; model margin to the bed edge; model <-> tower anchor gap
TOWER_REACH = 45.5                        # bed needed from the tower anchor to the far edge (ribs + brim; measured)
BED_X, BED_Y = (0.5, 270.5), (1.0, 271.0)  # U1 printable_area


def _tower_plans(src: Path):
    """Model + prime tower placements to try (best first) for a single painted 3MF, or an error string."""
    import re as _re
    import zipfile

    with zipfile.ZipFile(src) as z:
        xml = z.read("3D/3dmodel.model").decode("utf-8", "replace")
    if len(_re.findall(r"<item\b", xml)) != 1 or "transform=" in xml.split("<build>")[-1]:
        return [None]                                     # not a plain studio export: let Orca arrange
    import numpy as np

    V = _load_3mf(src).vertices
    lo, hi = V.min(0), V.max(0)
    w, d = hi[0] - lo[0], hi[1] - lo[1]
    plans = []
    if w <= 180 and d <= 180:
        plans.append(None)                                # small: Orca's default spot is usually free
    tx_max, ty_max = BED_X[1] - TOWER_REACH, BED_Y[1] - TOWER_REACH
    max_side = tx_max - GAP - (BED_X[0] + EDGE)
    if w <= max_side:                                     # model against the left edge, tower in the right strip
        x0, y0 = BED_X[0] + EDGE, (BED_Y[0] + BED_Y[1]) / 2 - d / 2
        tx_min = x0 + w + GAP                             # tall prints get a bigger tower base: try further in too
        for tx in sorted({tx_max, max(tx_min, tx_max - 12), tx_min}, reverse=True):
            for ty in (120, 100, 140, 80):
                plans.append({"obj": (x0 - lo[0], y0 - lo[1], -lo[2]), "tower": (tx, ty)})
        h = hi[2] - lo[2]                                 # tall: the profile's 15 deg stabilising cone gets too wide
        for ang in (5, 0):
            ext = h * np.tan(np.radians(ang))
            tx = tx_min + ext + 2
            if tx + TOWER_W + ext + 12 <= BED_X[1]:
                for ty in (120, 100):
                    plans.append({"obj": (x0 - lo[0], y0 - lo[1], -lo[2]), "tower": (tx, ty), "cone": ang})
    if d <= ty_max - GAP - (BED_Y[0] + EDGE):              # model against the front edge, tower in the back strip
        x0, y0 = (BED_X[0] + BED_X[1]) / 2 - w / 2, BED_Y[0] + EDGE
        for tx in (120, 100, 140, 80):
            plans.append({"obj": (x0 - lo[0], y0 - lo[1], -lo[2]), "tower": (tx, ty_max)})
    if plans:
        return plans
    return (f"Error: {w:.0f} x {d:.0f} mm is too big for a multi-colour print: the prime tower needs a strip of "
            f"about {TOWER_REACH + GAP:.0f} mm beside the model. Make one side at most {max_side:.0f} mm "
            "(e.g. plate_size_mm=210 for a squad plate) or print it in one colour.")


def _place_3mf(src: Path, dst: Path, t):
    """Copy a studio 3MF, translating its single build item by t (Orca keeps item transforms when not arranging)."""
    import re as _re
    import zipfile

    with zipfile.ZipFile(src) as z, zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED) as o:
        for n in z.namelist():
            data = z.read(n)
            if n == "3D/3dmodel.model":
                data = _re.sub(r'<item objectid="(\d+)"\s*/>',
                               lambda m: f'<item objectid="{m.group(1)}" transform="1 0 0 0 1 0 0 0 1 '
                                         f'{t[0]:.3f} {t[1]:.3f} {t[2]:.3f}"/>', data.decode()).encode()
            o.writestr(n, data)


def _mesh_report(path: Path) -> dict:
    if path.suffix.lower() in {".step", ".stp"}:
        return {"file": _rel(path), "note": "STEP file: solid B-rep, slicer will mesh it; mesh checks skipped"}
    if path.suffix.lower() == ".3mf":
        mesh = _load_3mf(path)
    else:
        mesh = trimesh.load(path, force="mesh")
    ext = [round(float(x), 2) for x in mesh.extents]
    bodies = mesh.split(only_watertight=False)
    rep = {
        "file": _rel(path),
        "triangles": int(len(mesh.faces)),
        "size_mm": {"x": ext[0], "y": ext[1], "z": ext[2]},
        "watertight": bool(mesh.is_watertight),
        "consistent_normals": bool(mesh.is_winding_consistent),
        "separate_bodies": int(len(bodies)),
        "volume_cm3": round(float(abs(mesh.volume)) / 1000, 2) if mesh.is_watertight else None,
        "fits_bed": all(e <= b for e, b in zip(sorted(ext), sorted(BED))),
        "problems": [],
    }
    prob = rep["problems"]
    if max(ext) < 2:
        prob.append(
            f"Model is only {max(ext)} mm across: it was almost certainly exported in METERS. "
            "Re-export with scale 1000 (Blender: bpy.ops.wm.stl_export(..., global_scale=1000))."
        )
    elif max(ext) < 5:
        prob.append(f"Model is tiny ({max(ext)} mm). Check units.")
    if not rep["fits_bed"]:
        prob.append(f"Too big for the U1 build volume {BED} mm; scale it down or split it.")
    if not mesh.is_watertight:
        prob.append(
            "Mesh is not watertight (holes/non-manifold edges). Slicers may print it wrong. "
            "Blender fix: join parts and apply a voxel Remesh modifier; CAD fix: fuse into one solid."
        )
    if len(bodies) > 1:
        prob.append(
            f"{len(bodies)} separate bodies. Fine if intended (multi-part plate); otherwise "
            "union/join them so they print as one piece."
        )
    rep["printable"] = not any(
        k in " ".join(prob) for k in ("METERS", "Too big", "not watertight")
    )
    return rep


@tool()
def printer_info() -> str:
    """Describe the target 3D printer, materials and quality presets available for slicing."""
    return json.dumps(
        {
            "printer": PRINTER,
            "build_volume_mm": {"x": BED[0], "y": BED[1], "z": BED[2]},
            "nozzle_mm": 0.4,
            "materials": list(MATERIALS),
            "qualities": {
                "draft": "0.24 mm layers, fastest",
                "standard": "0.20 mm layers, default",
                "strength": "0.20 mm, more walls/infill for functional parts",
                "optimal": "0.16 mm, nicer surfaces",
                "fine": "0.12 mm, decorative detail, slow",
            },
            "design_rules": [
                "Units are millimetres.",
                "Minimum wall ~1.2 mm (3 perimeters); minimum feature ~0.8 mm.",
                "Overhangs beyond ~45 degrees need supports; prefer chamfers over fillets on downward faces.",
                "Holes print ~0.2-0.3 mm undersize; add clearance (e.g. M3 clearance hole = 3.4 mm).",
                "Mating parts: 0.2-0.3 mm clearance per side.",
                "Give the part a large flat face to sit on the bed.",
            ],
            "printer_connected": bool(MOONRAKER_URL),
        },
        indent=1,
    )


@tool()
def check_mesh(filename: str) -> str:
    """Check whether a model file in the exports folder is printable: watertight, size in mm,
    fits the build volume, number of separate bodies, likely unit mistakes.

    filename: path relative to the exports folder, e.g. "bracket.stl".
    """
    try:
        path = _resolve(filename)
        if not path.exists():
            return f"Error: {filename} not found. Files: {_list_models()}"
        return json.dumps(_mesh_report(path), indent=1)
    except Exception as e:  # noqa: BLE001
        return f"Error: {e}"


def _list_models() -> list[str]:
    return sorted(
        _rel(p) for p in EXPORTS.rglob("*") if p.suffix.lower() in MESH_EXT and "print" not in p.parts
    )[:50]


def _fmt_time(sec: float) -> str:
    sec = int(round(sec))
    h, rem = divmod(sec, 3600)
    m = rem // 60
    return f"{h}h {m:02d}m" if h else f"{m}m"


def _filament_files(tmpd, mat, colors):
    """One filament profile per toolhead, each tinted with its colour (so the G-code preview matches)."""
    base = PROFILES / "filament" / f"{mat}.json"
    if not colors:
        return [str(base)]
    out = []
    for i, c in enumerate(colors):
        prof = json.loads(base.read_text())
        prof["filament_colour"] = [c]
        prof["name"] = f"{prof.get('name', mat)} T{i + 1}"
        f = tmpd / f"filament_{i + 1}.json"
        f.write_text(json.dumps(prof))
        out.append(str(f))
    return out


@tool()
def slice_for_print(
    filename: str,
    material: str = "PLA",
    quality: str = "standard",
    supports: str = "auto",
    infill_percent: int | None = None,
    auto_orient: bool = True,
    copies: int = 1,
    filament_colors: str = "",
    prime_tower: bool = True,
) -> str:
    """Slice a model for the Snapmaker U1 with OrcaSlicer and report print time, filament use
    and warnings. Writes G-code (for the printer) and a .3mf project into exports/print/.

    filename: model in the exports folder (.stl, .3mf, .obj, .step).
    material: PLA | PETG | TPU | PLA_SILK.
    quality: draft | standard | strength | optimal | fine.
    supports: auto (only where needed) | on | off.
    infill_percent: override sparse infill density (e.g. 15 decorative, 40 strong parts).
    auto_orient: let the slicer pick the orientation with least overhang. Set False when the
                 model was deliberately designed to sit on its Z=0 face.
    copies: number of copies on the plate.
    filament_colors: comma-separated hex colours, one per toolhead (max 4), for multi-colour prints. Painted
                     3MF files from the design studio (*_color.3mf) carry their own colours; leave this empty.
    prime_tower: False turns the prime tower off (only when the user OKs it; frees bed space on multi-colour prints).
    """
    try:
        src = _resolve(filename)
        if not src.exists():
            return f"Error: {filename} not found. Files: {_list_models()}"
        mat = MATERIALS.get(material.upper())
        qual = QUALITIES.get(quality.lower())
        if not mat or not qual:
            return f"Error: material must be one of {list(MATERIALS)}, quality one of {list(QUALITIES)}"

        colors = [c.strip() for c in filament_colors.split(",") if c.strip()]
        if src.suffix.lower() == ".3mf" and not colors:
            import zipfile
            try:
                with zipfile.ZipFile(src) as z:
                    if "Metadata/filament_colors.json" in z.namelist():
                        colors = json.loads(z.read("Metadata/filament_colors.json"))
            except zipfile.BadZipFile:
                pass
        if len(colors) > 4:
            return "Error: the U1 has 4 toolheads; use at most 4 colours."
        report = _mesh_report(src)
        if any("METERS" in p or "Too big" in p for p in report.get("problems", [])):
            return "Not sliced; fix these first:\n" + json.dumps(report, indent=1)

        process = json.loads((PROFILES / "process" / f"{qual}.json").read_text())
        if supports == "on" or supports == "auto":
            process["enable_support"] = "1"
            process["support_type"] = "tree(auto)"
            process["support_threshold_angle"] = process.get("support_threshold_angle", "30")
        if supports == "off":
            process["enable_support"] = "0"
        if supports == "auto":
            process["support_on_build_plate_only"] = "1"
        if not prime_tower:
            process["enable_prime_tower"] = "0"
        if infill_percent is not None:
            process["sparse_infill_density"] = f"{max(0, min(100, int(infill_percent)))}%"

        # Versioned designs keep their G-code next to the version; everything else goes to exports/print/.
        in_design = len(src.parts) >= 3 and src.parent.parent.parent == EXPORTS / "designs"
        out_dir = src.parent if in_design else PRINT_DIR
        out_dir.mkdir(parents=True, exist_ok=True)
        stem = src.stem
        with _slice_lock, tempfile.TemporaryDirectory(dir="/tmp") as tmp:
            tmpd = Path(tmp)
            proc_path = tmpd / "process.json"
            proc_path.write_text(json.dumps(process))
            inputs = []
            for i in range(max(1, min(int(copies), 25))):
                link = tmpd / f"{stem}_{i}{src.suffix}"
                shutil.copy(src, link)
                inputs.append(str(link))
            out = tmpd / "out"
            # Multi-colour prints need a prime tower. Orca's arrange ignores it and centres the model, so on a big
            # model the tower lands on top of it ("path conflicts") or off the bed. Place both ourselves instead.
            plans = [None]
            cone_used = None
            if prime_tower and len(colors) > 1 and int(copies) <= 1 and src.suffix.lower() == ".3mf":
                plans = _tower_plans(src)
                if isinstance(plans, str):
                    return plans
            env = {**os.environ, "HOME": str(tmpd), "XDG_RUNTIME_DIR": str(tmpd)}
            for n_try, plan in enumerate(plans):
                model_inputs, arrange = inputs, "1"
                if plan is not None:
                    placed = tmpd / f"{stem}_placed.3mf"
                    _place_3mf(src, placed, plan["obj"])
                    model_inputs, arrange = [str(placed)], "0"
                    process["wipe_tower_x"], process["wipe_tower_y"] = (f"{v:.1f}" for v in plan["tower"])
                    if "cone" in plan:
                        process["wipe_tower_cone_angle"] = str(plan["cone"])
                        cone_used = plan["cone"]
                    proc_path.write_text(json.dumps(process))
                shutil.rmtree(out, ignore_errors=True)
                cmd = [
                    ORCA, "--datadir", str(tmpd / "data"), "--debug", "1",
                    "--load-settings", f"{PROFILES / 'machine' / (PRINTER + '.json')};{proc_path}",
                    "--load-filaments", ";".join(_filament_files(tmpd, mat, colors)),
                    "--arrange", arrange, "--orient", "1" if auto_orient and plan is None else "0",
                    "--slice", "0", "--export-statistics", "--outputdir", str(out),
                    "--export-3mf", f"{stem}.gcode.3mf", *model_inputs,
                ]
                try:
                    run = subprocess.run(cmd, capture_output=True, text=True, timeout=SLICE_TIMEOUT, env=env, cwd=tmp)
                except subprocess.TimeoutExpired:
                    return f"Error: slicing took longer than {SLICE_TIMEOUT}s"
                # 155 = -101 slicing result conflict (tower overlaps model), 192 = -64 tower outside the bed
                if run.returncode not in (155, 192) or n_try == len(plans) - 1:
                    break
            result = {}
            if (out / "result.json").exists():
                result = json.loads((out / "result.json").read_text())
            if run.returncode != 0 or not (out / "plate_1.gcode").exists():
                tail = "\n".join(
                    l for l in (run.stdout + run.stderr).splitlines()[-15:] if not l.startswith("orientation")
                )
                return f"Slicing FAILED ({result.get('error_string') or run.returncode}).\n{tail}"

            stats = json.loads((out / "plate_1.statistics.json").read_text())["summary"]
            gcode = out_dir / f"{stem}.gcode"
            threemf = out_dir / f"{stem}.gcode.3mf"
            shutil.copy(out / "plate_1.gcode", gcode)
            tool_changes = 0
            if colors:
                import re as _re
                with open(gcode, errors="replace") as gf:
                    tools = [l[:3] for l in gf if _re.match(r"T[0-3]\b", l)]
                tool_changes = sum(1 for a_, b_ in zip(tools, tools[1:]) if a_ != b_)
            if (out / f"{stem}.gcode.3mf").exists():
                shutil.copy(out / f"{stem}.gcode.3mf", threemf)

        support_g = sum(f.get("support", {}).get("weight", 0) for f in stats.get("filaments", []))
        warnings = list(result.get("warnings") or [])
        if cone_used is not None:
            warnings.append(f"Tall multi-colour print: prime tower base cone reduced to {cone_used} deg so it fits "
                            "beside the model; watch the tower on the last third of the print.")
        for p in result.get("sliced_plates", []):
            if p.get("warning_message"):
                warnings.append(p["warning_message"])
        summary = {
            "status": "SLICED OK",
            "printer": PRINTER,
            "material": material.upper(),
            "quality": quality,
            "copies": copies,
            "print_time": _fmt_time(stats["time"]),
            "filament_g": round(stats["weight"], 1),
            **({"toolheads": [{"tool": i + 1, "color": c, "grams": round(f.get("weight", 0), 1)}
                              for i, (c, f) in enumerate(zip(colors, stats.get("filaments", []) + [{}] * 4))],
                "tool_changes": tool_changes} if colors else {}),
            "filament_m": round(sum(f.get("length", 0) for f in stats.get("filaments", [])) / 1000, 2),
            "support_material_g": round(support_g, 1),
            "layers": stats.get("layer_count"),
            "est_cost_usd": stats.get("filament_cost"),
            "slicer_warnings": warnings,
            "mesh_check": {k: report.get(k) for k in ("size_mm", "watertight", "separate_bodies", "problems")},
            "gcode": _link(gcode),
            "project_3mf": _link(threemf) if threemf.exists() else None,
        }
        if in_design:  # the viewer shows these numbers in the version timeline
            (out_dir / "print.json").write_text(json.dumps(
                {k: summary[k] for k in ("material", "quality", "print_time", "filament_g", "support_material_g",
                                         "gcode", "project_3mf", "slicer_warnings")}
                | {k: summary[k] for k in ("toolheads", "tool_changes") if k in summary}
                | {"infill_percent": infill_percent,
                                                                                         "supports": supports}))
        return json.dumps(summary, indent=1)
    except Exception as e:  # noqa: BLE001
        return f"Error: {type(e).__name__}: {e}"


@tool()
def send_to_printer(gcode_filename: str, start_print: bool = False) -> str:
    """Upload sliced G-code (from exports/print/) to the printer via Moonraker.
    Only start the print if the user explicitly asked to start it.
    """
    if not MOONRAKER_URL:
        return "No printer is connected yet (MOONRAKER_URL not configured). The G-code is ready to download."
    import urllib.request
    import uuid

    path = _resolve(gcode_filename)
    if path.suffix != ".gcode" or not path.exists():
        return f"Error: {gcode_filename} is not an existing .gcode file"
    boundary = uuid.uuid4().hex
    body = (
        f"--{boundary}\r\nContent-Disposition: form-data; name=\"print\"\r\n\r\n{'true' if start_print else 'false'}\r\n"
        f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"{path.name}\"\r\n"
        "Content-Type: application/octet-stream\r\n\r\n"
    ).encode() + path.read_bytes() + f"\r\n--{boundary}--\r\n".encode()
    req = urllib.request.Request(
        f"{MOONRAKER_URL}/server/files/upload", data=body,
        headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
    )
    with urllib.request.urlopen(req, timeout=120) as r:
        return f"Uploaded {path.name} (HTTP {r.status}); print {'STARTED' if start_print else 'not started'}."


if __name__ == "__main__":
    if not MOONRAKER_URL:
        mcp.remove_tool("send_to_printer")
    mcp.run(transport="streamable-http")
