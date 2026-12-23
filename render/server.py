"""Tiny GPU render service: POST /render {"src", "out", "view_from", "color", "samples"} (paths under /exports).

Runs Blender headless (Cycles on the GPU) one job at a time; replies {"ok", "seconds", "device"} or {"ok": false,
"error"}. Only the studio calls it, on the internal Docker network.
"""
import json
import os
import re
import subprocess
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

EXPORTS = os.path.realpath(os.environ.get("EXPORTS_DIR", "/exports"))
SCRIPT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "render_scene.py")
TIMEOUT = int(os.environ.get("RENDER_TIMEOUT", "300"))
LOCK = threading.Lock()
HEX = re.compile(r"^#[0-9a-fA-F]{6}$")


def _inside(rel, must_exist):
    p = os.path.realpath(os.path.join(EXPORTS, rel))
    if not p.startswith(EXPORTS + os.sep):
        raise ValueError(f"path outside exports: {rel}")
    if must_exist and not os.path.isfile(p):
        raise ValueError(f"not found: {rel}")
    return p


def render(job):
    src = _inside(job["src"], True)
    out = _inside(job["out"], False)
    if not src.lower().endswith((".glb", ".stl")) or not out.lower().endswith(".png"):
        raise ValueError("src must be .glb/.stl and out .png")
    view = job.get("view_from", "-y")
    color = job.get("color", "#e8893f")
    if view not in ("+y", "-y") or not HEX.match(color):
        raise ValueError("view_from must be +y/-y and color #rrggbb")
    samples = str(max(8, min(int(job.get("samples", 96)), 1024)))
    tmp = out[:-4] + ".tmp.png"
    t0 = time.time()
    with LOCK:
        r = subprocess.run(["blender", "-b", "--factory-startup", "-P", SCRIPT, "--", src, tmp, view, color, samples],
                           capture_output=True, text=True, timeout=TIMEOUT)
    m = re.search(r"RENDERED .* device (\w+)", r.stdout)
    if r.returncode != 0 or not m or not os.path.isfile(tmp):
        tail = "\n".join((r.stdout + r.stderr).splitlines()[-12:])
        raise RuntimeError(f"blender failed ({r.returncode}): {tail}")
    os.replace(tmp, out)
    return {"ok": True, "seconds": round(time.time() - t0, 1), "device": m.group(1)}


class Handler(BaseHTTPRequestHandler):
    def _reply(self, code, obj):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        self._reply(200, {"ok": True, "service": "render"})

    def do_POST(self):
        if self.path != "/render":
            return self._reply(404, {"ok": False, "error": "POST /render"})
        try:
            job = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0)) or 0))
            self._reply(200, render(job))
        except subprocess.TimeoutExpired:
            self._reply(200, {"ok": False, "error": f"render took longer than {TIMEOUT}s"})
        except Exception as e:
            self._reply(200, {"ok": False, "error": f"{type(e).__name__}: {e}"})

    def log_message(self, fmt, *args):
        print("render:", fmt % args, flush=True)


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", int(os.environ.get("PORT", "8000"))), Handler).serve_forever()
