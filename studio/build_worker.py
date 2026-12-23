"""Build one design version in a fresh process (called by server.py).

argv[1] = job.json: {"mode": "code"|"mesh", "code"?, "stl_in"?, "out_dir", "stem", "library"}
Writes <out_dir>/<stem>.stl (+ .step for code), preview_iso.png, preview_front.png
(+ preview_use.png when the code defines `use_part`), and prints a JSON summary on stdout.
Design code runs in build123d-mcp's sandbox (AST allowlist + restricted builtins).
"""
import ast
import json
import os
import sys


def load_template_factory(library):
    from build123d_mcp.security import check_ast, make_restricted_builtins

    def template(name, **params):
        path = os.path.join(library, f"{name}.py")
        if not name.isidentifier() or not os.path.isfile(path):
            avail = sorted(f[:-3] for f in os.listdir(library) if f.endswith(".py"))
            raise ValueError(f"Unknown template {name!r}. Available: {avail}")
        src = open(path).read()
        check_ast(src)
        ns = {"__builtins__": make_restricted_builtins()}
        exec(compile(src, path, "exec"), ns)  # noqa: S102 - trusted, AST-checked library file
        info = ns.get("PART_INFO", {}).get("parameters", {})
        unknown = set(params) - set(info)
        if unknown:
            raise ValueError(f"Unknown parameters for {name}: {sorted(unknown)}. Expected: {list(info)}")
        final = {k: params.get(k, v.get("default")) for k, v in info.items()}
        return ns["make"](**final)

    return template


def mesh_stats(path):
    import trimesh

    m = trimesh.load_mesh(path, force="mesh")
    lo, hi = m.bounds
    return m, {
        "size_mm": [round(float(v), 2) for v in (hi - lo)],
        "watertight": bool(m.is_watertight),
        "bodies": int(len(m.split(only_watertight=False))) if len(m.faces) < 400000 else None,
        "volume_cm3": round(float(m.volume) / 1000, 2) if m.is_watertight else None,
        "triangles": int(len(m.faces)),
    }


def render_mesh(m, out_dir, views):
    from build123d_mcp.tools.render import _vtk_render_tesselated

    m = m.copy()
    lo, hi = m.bounds
    m.apply_translation([-(lo[0] + hi[0]) / 2, -(lo[1] + hi[1]) / 2, -lo[2]])
    data = [("model", [tuple(v) for v in m.vertices.tolist()], [tuple(f) for f in m.faces.tolist()], None)]
    for fname, direction, az, el in views:
        png = _vtk_render_tesselated(data, direction, "", None, az, el)
        open(os.path.join(out_dir, fname), "wb").write(png)


def main():
    job = json.load(open(sys.argv[1]))
    out_dir, stem = job["out_dir"], job["stem"]
    stl = os.path.join(out_dir, stem + ".stl")
    summary = {"ok": True, "warnings": []}

    if job["mode"] == "squad":
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import squad

        res = squad.build_squad(job["params"], out_dir, stem)
        summary.update({k: res[k] for k in ("size_mm", "watertight", "bodies", "volume_cm3", "triangles")})
        summary["warnings"] += res["warnings"]
        summary["squad"] = {k: res.get(k) for k in ("factory", "factory_name", "title", "units", "scale_mm_per_elmo", "color",
                                                "licenses")}
        print(json.dumps(summary))
        return

    if job["mode"] == "gen":                       # AI-generated mesh -> printable solid (same pipeline as BAR units)
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import bar

        prm = {k: v for k, v in job["params"].items() if k in ("height_mm", "min_feature", "base", "base_diameter",
                                                                    "colors", "palette")}
        prm["mesh_path"] = job["params"]["mesh_path"]
        res = bar.build_miniature(prm, out_dir, stem)
        src_img = job["params"].get("source_image")
        if src_img and os.path.isfile(src_img):
            import shutil

            shutil.copyfile(src_img, os.path.join(out_dir, "preview_source.png"))
        summary.update({k: res[k] for k in ("size_mm", "watertight", "bodies", "volume_cm3", "triangles")})
        summary["warnings"] += res["warnings"]
        summary["gen"] = {k: job["params"].get(k) for k in ("prompt", "image", "seed", "source_image", "engine")}
        summary["gen"].update({k: res.get(k) for k in ("stability", "base", "voxel_mm", "color")})
        print(json.dumps(summary))
        return

    if job["mode"] == "bar":
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import bar

        res = bar.build_miniature(job["params"], out_dir, stem)
        summary.update({k: res[k] for k in ("size_mm", "watertight", "bodies", "volume_cm3", "triangles")})
        summary["warnings"] += res["warnings"]
        summary["bar"] = {k: res.get(k) for k in ("unit", "scale_mm_per_elmo", "dropped_pieces", "stability", "base",
                                                  "lift_mm", "voxel_mm", "pose", "core", "color")}
        print(json.dumps(summary))
        return

    if job["mode"] == "mesh":
        import shutil

        shutil.copyfile(job["stl_in"], stl)
        m, stats = mesh_stats(stl)
        summary.update(stats)
        render_mesh(m, out_dir, [("preview_iso.png", "iso", 0, 0), ("preview_front.png", "front", 0, 0)])
        print(json.dumps(summary))
        return

    from build123d import Shape, export_step, export_stl
    from build123d_mcp.session import Session
    from build123d_mcp.tools.render import render_view

    s = Session(exec_timeout=int(os.environ.get("STUDIO_EXEC_TIMEOUT", "120")))
    s.namespace["template"] = load_template_factory(job["library"])
    out = s.execute(job["code"])
    if out.startswith("Error"):
        print(json.dumps({"ok": False, "error": out[:3000]}))
        return

    def as_shape(v):
        if v is None:
            return None
        if isinstance(v, Shape):
            return v
        part = getattr(v, "part", None)  # BuildPart context
        return part if isinstance(part, Shape) else None

    shape = as_shape(s.namespace.get("result")) or as_shape(s.namespace.get("print_part"))
    if shape is None:
        print(json.dumps({"ok": False, "error": "The code must assign the final printable shape to `result` "
                                                "(in print orientation, sitting on Z=0)."}))
        return
    use_part = as_shape(s.namespace.get("use_part"))

    bb = shape.bounding_box()
    if abs(bb.min.Z) > 0.05:
        summary["warnings"].append(f"Part bottom is at Z={bb.min.Z:.2f} mm, not 0; it was moved onto the bed.")
        from build123d import Pos

        shape = Pos(0, 0, -bb.min.Z) * shape
    summary["valid"] = bool(shape.is_valid)
    if not summary["valid"]:
        summary["warnings"].append("Geometry is not a valid solid (OCC check failed); slicing may misbehave.")
    try:
        summary["solids"] = len(shape.solids())
    except Exception:
        pass

    export_stl(shape, stl, tolerance=0.01, angular_tolerance=0.1)
    try:
        export_step(shape, os.path.join(out_dir, stem + ".step"))
    except Exception as e:  # STEP is a bonus; never fail the build for it
        summary["warnings"].append(f"STEP export failed: {e}")
    _, stats = mesh_stats(stl)
    summary.update(stats)

    def snap(target, fname, **kw):
        s.objects.clear()
        s.current_shape = None
        s.register_object("part", target)
        r = render_view(s, objects="part", **kw)
        if "png" in r:
            open(os.path.join(out_dir, fname), "wb").write(r["png"])

    for fname, kw in (("preview_iso.png", {"direction": "iso"}), ("preview_front.png", {"direction": "front"})):
        try:
            snap(shape, fname, **kw)
        except Exception as e:
            summary["warnings"].append(f"render {fname} failed: {e}")
    if use_part is not None:
        try:
            snap(use_part, "preview_use.png", direction="iso")
        except Exception as e:
            summary["warnings"].append(f"render use view failed: {e}")
    print(json.dumps(summary))


if __name__ == "__main__":
    try:
        main()
    except Exception as e:  # report, don't traceback-spam the parent
        import traceback

        print(json.dumps({"ok": False, "error": f"{type(e).__name__}: {e}",
                          "trace": traceback.format_exc()[-2000:]}))
