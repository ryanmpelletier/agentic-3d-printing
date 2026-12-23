"""TRELLIS.2 image -> textured mesh on the GPU. POST /generate, one job at a time; only the studio calls it.

Request:  {"out_dir": "designs/.gen/<key>", "image": "<png under /exports>", "seed": 1234,
           "pipeline": "1024_cascade" | "512" | "1536_cascade", "best_of": 1}
Writes:   <out_dir>/source_cutout.png, raw.glb (Z up, facing +Y, UVs + base-colour texture) and raw.stl.
          best_of > 1: tries seeds seed, seed+1, ...; DINOv3 judges each against the picture (judge.py) and the
          winner becomes raw.glb; also writes cand_<seed>.glb, judge.json and judge.png (contact sheet).
Reply:    {"ok": true, "seconds": ..., "faces": ..., "judge": [...]} or {"ok": false, "error": ...}

POST /judge {"ref": "<png>", "meshes": ["<glb/stl>", ...], "labels": [...], "linear_colors": false, "clip_z": [...],
             "out": "<png contact sheet>", "title": "..."} -> {"ok": true, "scores": [...]}
"""
import json
import os
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

EXPORTS = os.path.realpath(os.environ.get("EXPORTS_DIR", "/exports"))
LOCK = threading.Lock()
_models = {}
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
BIREFNET = "ZhengPeng7/BiRefNet"          # MIT; the pipeline config asks for briaai/RMBG-2.0 (non-commercial, gated)


def _inside(rel, must_exist=False):
    p = os.path.realpath(os.path.join(EXPORTS, rel))
    if not p.startswith(EXPORTS + os.sep):
        raise ValueError(f"path outside exports: {rel}")
    if must_exist and not os.path.isfile(p):
        raise ValueError(f"not found: {rel}")
    return p


def pipeline():
    if "p" not in _models:
        from trellis2.pipelines import rembg as t2rembg
        from trellis2.pipelines import Trellis2ImageTo3DPipeline

        base = t2rembg.BiRefNet

        class OpenBiRefNet(base):
            def __init__(self, model_name=None, **kw):
                super().__init__(BIREFNET)
                self.model.float()                   # the open checkpoint loads as fp16; TRELLIS feeds fp32 images

        t2rembg.BiRefNet = OpenBiRefNet
        from transformers import DINOv3ViTModel                  # transformers 5 moved the blocks to .model.layer
        if "layer" not in DINOv3ViTModel.__dict__:
            DINOv3ViTModel.layer = property(lambda self: self.model.layer)
        p = Trellis2ImageTo3DPipeline.from_pretrained("microsoft/TRELLIS.2-4B")
        p.cuda()
        _models["p"] = p
    return _models["p"]


def _cutout(pipe, img):
    """TRELLIS's preprocess_image, but also keeps the alpha mask for the judge. -> (cutout RGB, RGBA crop)."""
    import numpy as np
    from PIL import Image

    img = img.copy()
    if max(img.size) > 1024:
        s = 1024 / max(img.size)
        img = img.resize((int(img.width * s), int(img.height * s)), Image.Resampling.LANCZOS)
    a = np.array(img.convert("RGBA"))
    if (a[..., 3] < 255).any():
        rgba = img.convert("RGBA")
    else:
        pipe.rembg_model.to("cuda")                  # low_vram pipelines park it on the CPU
        rgba = pipe.rembg_model(img.convert("RGB"))
        if getattr(pipe, "low_vram", False):
            pipe.rembg_model.cpu()
    al = np.array(rgba)[:, :, 3]
    ys, xs = np.nonzero(al > 0.8 * 255)
    cx, cy = (xs.min() + xs.max()) / 2, (ys.min() + ys.max()) / 2
    size = max(xs.max() - xs.min(), ys.max() - ys.min())
    rgba = rgba.crop((cx - size // 2, cy - size // 2, cx + size // 2, cy + size // 2))
    o = np.array(rgba).astype(np.float32) / 255
    return Image.fromarray((o[:, :, :3] * o[:, :, 3:4] * 255).astype(np.uint8)), rgba


def _mesh_glb(pipe, cut, seed, job):
    """One TRELLIS run -> trimesh (Z up, facing +Y, textured)."""
    import numpy as np
    import torch
    import trimesh
    import o_voxel

    mesh = pipe.run(cut, seed=seed, preprocess_image=False, pipeline_type=job.get("pipeline") or "1024_cascade")[0]
    mesh.simplify(16777216)
    glb = o_voxel.postprocess.to_glb(vertices=mesh.vertices, faces=mesh.faces, attr_volume=mesh.attrs,
                                     coords=mesh.coords, attr_layout=mesh.layout, voxel_size=mesh.voxel_size,
                                     aabb=[[-0.5, -0.5, -0.5], [0.5, 0.5, 0.5]],
                                     decimation_target=int(job.get("faces", 400000)), texture_size=2048,
                                     remesh=True, remesh_band=1, remesh_project=0, verbose=False)
    del mesh
    torch.cuda.empty_cache()
    m = glb.dump(concatenate=True) if isinstance(glb, trimesh.Scene) else glb
    # glTF is Y up with the subject facing +Z; the studio wants Z up, facing +Y (like BAR units)
    v = np.asarray(m.vertices)
    m.vertices = v[:, [0, 2, 1]] * [-1, 1, 1]                     # (x, y, z) -> (-x, z, y): a proper rotation
    return m


def _judge_rows(pipe, ref_img, paths, labels, linear_colors=False, clip=None):
    """Score meshes against a picture -> (ref (rgb, mask), [(label, scores, best_rgb, back_rgb)])."""
    import judge

    import torch

    dino = pipe.image_cond_model
    dino.to("cuda")                                     # low_vram pipelines park these on the CPU between uses
    try:
        pipe.rembg_model.to("cuda")
        ref = judge.reference(ref_img, pipe.rembg_model)
        ref_f = judge._feats(dino, [ref[0]])
        rows = []
        for i, (path, label) in enumerate(zip(paths, labels)):
            mesh = judge.load_mesh(path, linear_colors, (clip or [None] * len(paths))[i])
            s, (yaw, elev) = judge.judge(mesh, ref, ref_f, dino)
            best = judge._crop(*judge.render(mesh, yaw, elev))[0]
            back = judge._crop(*judge.render(mesh, yaw + 180, elev))[0]
            rows.append((label, s, best, back))
            del mesh
    finally:
        if getattr(pipe, "low_vram", False):
            dino.cpu()
            pipe.rembg_model.cpu()
        torch.cuda.empty_cache()
    return ref, rows


def judge_job(job):
    from PIL import Image
    import judge

    t0 = time.time()
    paths = [_inside(m, True) for m in job["meshes"]]
    labels = job.get("labels") or [os.path.basename(p) for p in paths]
    with LOCK:
        pipe = pipeline()
        ref, rows = _judge_rows(pipe, Image.open(_inside(job["ref"], True)), paths, labels,
                                bool(job.get("linear_colors")), job.get("clip_z"))
    if job.get("out"):
        top = max(range(len(rows)), key=lambda i: rows[i][1]["final"])
        judge.sheet(ref[0], [(l, s, b, k, i == top and len(rows) > 1) for i, (l, s, b, k) in enumerate(rows)],
                    _inside(job["out"]), job.get("title", ""))
    return {"ok": True, "seconds": round(time.time() - t0, 1),
            "scores": [{"label": l, **s} for l, s, _, _ in rows]}


def generate(job):
    import shutil
    import trimesh
    from PIL import Image

    out_dir = _inside(job["out_dir"])
    os.makedirs(out_dir, exist_ok=True)
    seed = int(job.get("seed", 1234))
    n = max(1, min(int(job.get("best_of", 1)), 8))
    t0 = time.time()
    res = {"ok": True}
    with LOCK:
        pipe = pipeline()
        cut, rgba = _cutout(pipe, Image.open(_inside(job["image"], True)))
        cut.save(os.path.join(out_dir, "source_cutout.png"))
        if n == 1:
            m = _mesh_glb(pipe, cut, seed, job)
            m.export(os.path.join(out_dir, "raw.glb"))
        else:
            import judge

            paths, labels, times = [], [], []
            for i in range(n):
                t1 = time.time()
                p = os.path.join(out_dir, f"cand_{seed + i}.glb")
                _mesh_glb(pipe, cut, seed + i, job).export(p)
                paths.append(p)
                labels.append(f"seed {seed + i}")
                times.append(round(time.time() - t1, 1))
            t1 = time.time()
            ref, rows = _judge_rows(pipe, rgba, paths, labels)
            top = max(range(n), key=lambda i: rows[i][1]["final"])
            judge.sheet(ref[0], [(l, s, b, k, i == top) for i, (l, s, b, k) in enumerate(rows)],
                        os.path.join(out_dir, "judge.png"), f"DINOv3 judge: best of {n}")
            scores = [{"label": l, "seed": seed + i, "gen_seconds": times[i], **s}
                      for i, (l, s, _, _) in enumerate(rows)]
            with open(os.path.join(out_dir, "judge.json"), "w") as f:
                json.dump({"winner": seed + top, "judge_seconds": round(time.time() - t1, 1), "candidates": scores},
                          f, indent=1)
            shutil.copyfile(paths[top], os.path.join(out_dir, "raw.glb"))
            m = trimesh.load(paths[top], force="mesh", process=False)
            res.update(judge=scores, winner=seed + top, judge_seconds=round(time.time() - t1, 1))
    trimesh.Trimesh(m.vertices, m.faces, process=False).export(os.path.join(out_dir, "raw.stl"))
    res.update(seconds=round(time.time() - t0, 1), faces=int(len(m.faces)))
    return res


class Handler(BaseHTTPRequestHandler):
    def _reply(self, obj):
        body = json.dumps(obj).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        self._reply({"ok": True, "service": "trellis", "loaded": sorted(_models)})

    def do_POST(self):
        if self.path not in ("/generate", "/judge"):
            return self._reply({"ok": False, "error": "POST /generate or /judge"})
        try:
            job = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0)) or 0))
            self._reply(generate(job) if self.path == "/generate" else judge_job(job))
        except Exception as e:
            import traceback

            traceback.print_exc()
            self._reply({"ok": False, "error": f"{type(e).__name__}: {e}"})

    def log_message(self, fmt, *args):
        print("trellis:", fmt % args, flush=True)


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", int(os.environ.get("PORT", "8000"))), Handler).serve_forever()
