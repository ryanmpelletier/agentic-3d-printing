"""Image/text -> raw 3D mesh on the GPU. POST /generate, one job at a time; only the studio calls it.

Request:  {"out_dir": "designs/.gen/<key>", "prompt": "...", "image": "<path under /exports>", "seed": 1234,
           "steps": 30, "octree": 256}
          Exactly one of prompt / image. A prompt is first turned into a picture with SDXL.
          "image_only": true stops after source.png (the studio then sends it to TRELLIS.2).
Writes:   <out_dir>/source.png (the picture the shape came from) and <out_dir>/raw.stl (Z up, model units).
Reply:    {"ok": true, "seconds": ..., "faces": ...} or {"ok": false, "error": ...}
"""
import json
import os
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

EXPORTS = os.path.realpath(os.environ.get("EXPORTS_DIR", "/exports"))
LOCK = threading.Lock()
_models = {}

PROMPT_TMPL = ("{p}, a single object, whole object in view, centered, plain white background, soft studio lighting, "
               "3d model, matte light grey clay material, clear silhouette")
COLOR_TMPL = ("{p}, a single object, whole object in view, centered, plain white background, soft studio lighting, "
              "3d model, painted vinyl toy figurine in natural colours, clear silhouette")
COLOR_NEG = ", character sheet, turnaround, multiple views, collage, grid, two, pair, group, pattern, wallpaper, illustration, 2d, drawing, leaves, scenery, monochrome, grey clay"
NEGATIVE = ("multiple objects, cropped, cut off, text, watermark, frame, busy background, ground shadow, blurry, "
            "low detail")


def _inside(rel, must_exist=False):
    p = os.path.realpath(os.path.join(EXPORTS, rel))
    if not p.startswith(EXPORTS + os.sep):
        raise ValueError(f"path outside exports: {rel}")
    if must_exist and not os.path.isfile(p):
        raise ValueError(f"not found: {rel}")
    return p


def shape_model():
    if "shape" not in _models:
        from hy3dshape import Hunyuan3DDiTFlowMatchingPipeline
        from hy3dshape.rembg import BackgroundRemover

        _models["rembg"] = BackgroundRemover()
        _models["shape"] = Hunyuan3DDiTFlowMatchingPipeline.from_pretrained(
            "tencent/Hunyuan3D-2.1", subfolder="hunyuan3d-dit-v2-1", use_safetensors=False, device="cuda")
    return _models["shape"], _models["rembg"]


def image_model():
    if "sdxl" not in _models:
        import torch
        from diffusers import StableDiffusionXLPipeline

        pipe = StableDiffusionXLPipeline.from_pretrained("stabilityai/stable-diffusion-xl-base-1.0",
                                                         torch_dtype=torch.float16, variant="fp16",
                                                         use_safetensors=True)
        _models["sdxl"] = pipe.to("cuda")
    return _models["sdxl"]


def _single_object_score(img):
    """1.0 = one whole object on a plain background (not cropped, sensible size); lower = groups / crops / tiny."""
    import numpy as np

    if "rembg_light" not in _models:
        from hy3dshape.rembg import BackgroundRemover

        _models["rembg_light"] = BackgroundRemover()
    cut = _models["rembg_light"](img.convert("RGB").resize((512, 512)))
    m = np.asarray(cut.convert("RGBA"))[..., 3] > 128
    try:
        from scipy import ndimage

        m = ndimage.binary_opening(m, iterations=2)
        lab, n = ndimage.label(m)
        sizes = np.bincount(lab.ravel())[1:] / m.size if n else np.array([])
    except Exception:
        sizes = np.array([m.mean()])
    big = int((sizes > 0.015).sum())
    _single_object_score.last = (m, lab if "lab" in dir() else None, sizes)
    area = float(m.mean())
    edge = float(np.concatenate([m[0], m[-1], m[:, 0], m[:, -1]]).mean())
    score = 1.0
    if big != 1:
        score -= 0.4 * min(3, abs(big - 1))
    if edge > 0.01:
        score -= min(0.6, edge * 4)
    if not 0.06 < area < 0.65:
        score -= 0.3
    return score, f"objects={big} area={area:.2f} edge={edge:.3f} score={score:.2f}"


def _crop_largest(img):
    """Cut the largest object out of a multi-object picture onto a plain background (square, with margin)."""
    import numpy as np
    from PIL import Image

    _single_object_score(img)
    m, lab, sizes = _single_object_score.last
    if lab is None or not len(sizes):
        return img
    k = int(np.argmax(sizes)) + 1
    ys, xs = np.where(lab == k)
    sx, sy = img.width / m.shape[1], img.height / m.shape[0]
    x0, x1, y0, y1 = xs.min() * sx, (xs.max() + 1) * sx, ys.min() * sy, (ys.max() + 1) * sy
    side = max(x1 - x0, y1 - y0) * 1.15
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    mask = Image.fromarray(((lab == k) * 255).astype(np.uint8)).resize(img.size)
    bg = Image.new("RGB", img.size, (245, 245, 245))
    bg.paste(img.convert("RGB"), (0, 0), mask)
    box = tuple(int(round(v)) for v in (cx - side / 2, cy - side / 2, cx + side / 2, cy + side / 2))
    out = Image.new("RGB", (box[2] - box[0], box[3] - box[1]), (245, 245, 245))
    out.paste(bg.crop((max(0, box[0]), max(0, box[1]), min(img.width, box[2]), min(img.height, box[3]))),
              (max(0, -box[0]), max(0, -box[1])))
    print("gen3d: several objects in every try -> kept the largest one", flush=True)
    return out.resize((1024, 1024))


def generate(job):
    import torch
    from PIL import Image
    from hy3dshape.pipelines import export_to_trimesh

    out_dir = _inside(job["out_dir"])
    os.makedirs(out_dir, exist_ok=True)
    seed = int(job.get("seed", 1234))
    t0 = time.time()
    with LOCK:
        if job.get("prompt"):
            pipe = image_model()
            tmpl = COLOR_TMPL if job.get("style") == "color" else PROMPT_TMPL   # colour for textured TRELLIS.2 meshes
            best = None
            for k in range(4 if job.get("style") == "color" else 1):  # SDXL sometimes paints groups/crops: re-roll
                cand = pipe(prompt=tmpl.format(p=job["prompt"].strip()),
                            negative_prompt=NEGATIVE + (COLOR_NEG if job.get("style") == "color" else ""),
                            num_inference_steps=30, guidance_scale=6.0, width=1024, height=1024,
                            generator=torch.Generator("cuda").manual_seed(seed + k)).images[0]
                score, why = _single_object_score(cand)
                print(f"gen3d: seed {seed + k}: {why}", flush=True)
                if best is None or score > best[0]:
                    best = (score, cand)
                if score >= 1.0:
                    break
            img = best[1]
            if best[0] < 1.0:                                         # still a group/sheet: keep the biggest one
                img = _crop_largest(img)
        elif job.get("image"):
            img = Image.open(_inside(job["image"], True))
        else:
            raise ValueError("give a prompt or an image")
        img.convert("RGB").save(os.path.join(out_dir, "source.png"))
        if job.get("image_only"):                                    # TRELLIS.2 does the 3D on the other GPU
            torch.cuda.empty_cache()
            return {"ok": True, "seconds": round(time.time() - t0, 1), "faces": 0}
        shape, rembg = shape_model()
        if img.mode != "RGBA" or img.getextrema()[3][0] == 255:     # no real alpha: cut the object out
            img = rembg(img.convert("RGB"))
        img.save(os.path.join(out_dir, "source_cutout.png"))
        out = shape(image=img, num_inference_steps=int(job.get("steps", 30)), guidance_scale=5.0,
                    generator=torch.Generator().manual_seed(seed), octree_resolution=int(job.get("octree", 256)),
                    num_chunks=8000, output_type="mesh")
        mesh = export_to_trimesh(out)[0]
        mesh = _clean(mesh)
        # Hunyuan meshes are Y up with the subject facing +Z; the studio wants Z up, facing +Y (like BAR units)
        v = mesh.vertices.copy()
        mesh.vertices = v[:, [0, 2, 1]] * [-1, 1, 1]                 # (x, y, z) -> (-x, z, y): a proper rotation
        mesh.export(os.path.join(out_dir, "raw.stl"))
        torch.cuda.empty_cache()
    return {"ok": True, "seconds": round(time.time() - t0, 1), "faces": int(len(mesh.faces))}


def _clean(mesh):
    """Hunyuan's own clean-up, then drop flat sheet-like pieces (the floor of the picture can come back as a big
    thin plane under the model)."""
    import numpy as np
    import trimesh
    from hy3dshape.postprocessors import DegenerateFaceRemover, FloaterRemover

    mesh = DegenerateFaceRemover()(FloaterRemover()(mesh))
    V, z = mesh.vertices, mesh.vertices[:, 2]
    lo, h = z.min(), np.ptp(z)
    band, above = V[z < lo + 0.02 * h], V[z > lo + 0.06 * h]
    if len(above) and max(np.ptp(band[:, :2], axis=0)) > 1.5 * max(np.ptp(above[:, :2], axis=0)):
        floor = (z < lo + 0.025 * h)[mesh.faces].all(axis=1)       # the picture's floor came back as a sheet
        mesh = trimesh.Trimesh(V, mesh.faces[~floor], process=True)
        parts = sorted(mesh.split(only_watertight=False), key=lambda q: -len(q.faces))
        mesh = trimesh.util.concatenate([q for q in parts if len(q.faces) > 0.02 * len(parts[0].faces)])
    parts = mesh.split(only_watertight=False)
    if len(parts) > 1:
        size = mesh.extents.max()
        keep = [q for q in parts if not (sorted(q.extents)[0] < 0.03 * size and sorted(q.extents)[1] > 0.5 * size)]
        if keep:
            mesh = trimesh.util.concatenate(keep)
    return mesh


class Handler(BaseHTTPRequestHandler):
    def _reply(self, obj):
        body = json.dumps(obj).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        self._reply({"ok": True, "service": "gen3d", "loaded": sorted(_models)})

    def do_POST(self):
        if self.path != "/generate":
            return self._reply({"ok": False, "error": "POST /generate"})
        try:
            self._reply(generate(json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0)) or 0))))
        except Exception as e:
            import traceback

            traceback.print_exc()
            self._reply({"ok": False, "error": f"{type(e).__name__}: {e}"})

    def log_message(self, fmt, *args):
        print("gen3d:", fmt % args, flush=True)


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", int(os.environ.get("PORT", "8000"))), Handler).serve_forever()
