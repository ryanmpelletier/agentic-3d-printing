"""DINOv3 judge: how much does a 3D model look like a reference picture?

The model is rendered (nvdiffrast, textured or vertex-coloured) from a ring of viewpoints; the view that best matches the
reference picture is kept and scored on
  dino   - DINOv3 global likeness (cosine of the CLS tokens), "is it the same kind of thing, same parts"
  layout - DINOv3 patch-by-patch likeness, "are the parts in the same places"
  shape  - silhouette overlap (IoU), "are the proportions right"
  colour - colour difference where both images have the object
and the model itself is checked for loose pieces (share of surface in the largest connected piece).
Meshes are Z up with the front facing +Y (studio convention). Everything runs on the TRELLIS GPU and reuses the
pipeline's own DINOv3 and BiRefNet, so it costs no extra memory.
"""
import math

import numpy as np
import torch
import torch.nn.functional as F
from PIL import Image, ImageDraw, ImageFont

RES = 512                       # DINOv3 input size (32x32 patches of 16 px)
BG = 0.5                        # both images are composited on mid grey: black and white parts both stay visible
WEIGHTS = {"dino": 0.45, "layout": 0.25, "shape": 0.2, "colour": 0.1}
_ctx = {}


# ---------- reference picture ----------
def reference(img, rembg=None):
    """PIL image -> (rgb float HxWx3, mask bool HxW) cropped to the object; uses its alpha or BiRefNet."""
    a = np.array(img.convert("RGBA")).astype(np.float32) / 255
    if rembg is None:
        if not (a[..., 3] < 0.999).any():
            raise ValueError("reference has no alpha and no background remover")
        return _crop(a[..., :3], a[..., 3])
    # cut-outs often keep a drop shadow in their alpha: put them on white and let BiRefNet find the object itself
    flat = a[..., :3] * a[..., 3:] + (1 - a[..., 3:])
    obj = np.array(rembg(Image.fromarray((flat * 255).astype(np.uint8))).convert("RGBA"))[..., 3] / 255
    return _crop(a[..., :3], np.minimum(a[..., 3], obj.astype(np.float32)))


def _crop(rgb, alpha):
    """Square crop around the object (like TRELLIS's own preprocessing), resized to RES; returns rgb on grey + mask."""
    ys, xs = np.nonzero(alpha > 0.5)
    if len(ys) == 0:
        return np.full((RES, RES, 3), BG, np.float32), np.zeros((RES, RES), bool)
    cy, cx = (ys.min() + ys.max()) / 2, (xs.min() + xs.max()) / 2
    h = max(ys.max() - ys.min(), xs.max() - xs.min()) / 2 * 1.04 + 1
    box = (cx - h, cy - h, cx + h, cy + h)
    comp = rgb * alpha[..., None] + BG * (1 - alpha[..., None])
    im = Image.fromarray((comp * 255).astype(np.uint8)).transform((RES, RES), Image.EXTENT, box, Image.BICUBIC,
                                                                   fillcolor=(128, 128, 128))
    m = Image.fromarray((alpha * 255).astype(np.uint8)).transform((RES, RES), Image.EXTENT, box, Image.BILINEAR)
    return np.asarray(im).astype(np.float32) / 255, np.asarray(m) > 127


# ---------- mesh rendering ----------
def load_mesh(path, linear_colors=False, clip_z=None):
    """GLB/STL -> dict of cuda tensors (normalised to the unit sphere) + host-side piece check.
    clip_z: drop the faces below this height (e.g. a miniature's display base, which the game render lacks)."""
    import trimesh

    m = trimesh.load(path, force="mesh", process=False)
    if clip_z is not None:
        keep = np.asarray(m.vertices)[np.asarray(m.faces)][:, :, 2].mean(1) > float(clip_z) + 0.05
        m.update_faces(keep)
        m.remove_unreferenced_vertices()
    v = np.asarray(m.vertices, np.float64)
    lo, hi = v.min(0), v.max(0)
    v = (v - (lo + hi) / 2) / (np.linalg.norm(hi - lo) / 2)
    out = {"v": torch.tensor(v, dtype=torch.float32, device="cuda"),
           "f": torch.tensor(np.asarray(m.faces), dtype=torch.int32, device="cuda")}
    vis = m.visual
    if vis.kind == "texture" and getattr(vis, "uv", None) is not None:
        mat = vis.material
        tex = getattr(mat, "baseColorTexture", None) or getattr(mat, "image", None)
        if tex is not None:
            t = np.asarray(tex.convert("RGB")).astype(np.float32) / 255
            uv = np.asarray(vis.uv, np.float32).copy()
            uv[:, 1] = 1 - uv[:, 1]                                  # trimesh flips V; the image's row 0 is the top
            out["tex"] = torch.tensor(t, device="cuda")[None].contiguous()
            out["uv"] = torch.tensor(uv, device="cuda")
    if "tex" not in out:
        try:
            c = np.asarray(vis.vertex_colors, np.float32)[:, :3] / 255
        except Exception:
            c = np.full((len(v), 3), 0.7, np.float32)
        if linear_colors:                                            # glTF COLOR_0 is linear; show it as sRGB
            c = np.where(c <= 0.0031308, c * 12.92, 1.055 * np.power(c, 1 / 2.4) - 0.055)
        out["col"] = torch.tensor(c, dtype=torch.float32, device="cuda")
    out["pieces"] = _pieces(m)
    return out


def _pieces(m):
    """Share of the surface in the largest connected piece, and the number of pieces with >= 1% of it."""
    import trimesh

    try:
        mm = trimesh.Trimesh(m.vertices, m.faces, process=True)    # weld seams so UV islands are not "pieces"
        labels = trimesh.graph.connected_component_labels(mm.face_adjacency, node_count=len(mm.faces))
        area = np.bincount(labels, weights=mm.area_faces)
        share = area / area.sum()
        return {"largest": round(float(share.max()), 3), "count": int((share >= 0.01).sum())}
    except Exception:
        return {"largest": 1.0, "count": 1}


def _mvp(yaw, elev, dist=3.2, fov=30.0):
    """Camera on a sphere around the origin; yaw 0 = in front (+Y), positive yaw towards +X, elev up."""
    y, e = math.radians(yaw), math.radians(elev)
    eye = np.array([math.sin(y) * math.cos(e), math.cos(y) * math.cos(e), math.sin(e)]) * dist
    f = -eye / np.linalg.norm(eye)
    r = np.cross(f, [0, 0, 1.0])
    r /= np.linalg.norm(r)
    u = np.cross(r, f)
    view = np.eye(4)
    view[0, :3], view[1, :3], view[2, :3] = r, u, -f
    view[:3, 3] = -view[:3, :3] @ eye
    n, fa = 0.1, 10.0
    t = 1 / math.tan(math.radians(fov) / 2)
    proj = np.array([[t, 0, 0, 0], [0, t, 0, 0], [0, 0, -(fa + n) / (fa - n), -2 * fa * n / (fa - n)], [0, 0, -1, 0]])
    return proj @ view, -f


def render(mesh, yaw, elev, size=RES):
    """One shaded view -> (rgb HxWx3 float, alpha HxW float), uncropped."""
    import nvdiffrast.torch as dr

    if "ctx" not in _ctx:
        _ctx["ctx"] = dr.RasterizeCudaContext()
    mvp, look = _mvp(yaw, elev)
    v, f = mesh["v"], mesh["f"]
    vh = torch.cat([v, torch.ones_like(v[:, :1])], 1)
    clip = (vh @ torch.tensor(mvp.T, dtype=torch.float32, device="cuda"))[None].contiguous()
    rast, _ = dr.rasterize(_ctx["ctx"], clip, f, (size, size))
    if "tex" in mesh:
        uv, _ = dr.interpolate(mesh["uv"][None], rast, f)
        alb = dr.texture(mesh["tex"], uv, filter_mode="linear")
    else:
        alb, _ = dr.interpolate(mesh["col"][None], rast, f)
    tri = rast[..., 3].long() - 1                                    # -1 = background
    fv = v[f.long()]
    fn = F.normalize(torch.cross(fv[:, 1] - fv[:, 0], fv[:, 2] - fv[:, 0], dim=1), dim=1)
    look_t = torch.tensor(look, dtype=torch.float32, device="cuda")
    light = F.normalize(-look_t + torch.tensor([0.0, 0.0, 0.6], device="cuda") +
                        0.3 * torch.cross(look_t, torch.tensor([0.0, 0.0, 1.0], device="cuda"), dim=0), dim=0)
    n = fn[tri.clamp(min=0)]
    n = torch.where((n @ look_t)[..., None] > 0, -n, n)               # two-sided: face the camera
    shade = (0.62 + 0.45 * (n @ light).clamp(min=0)).clamp(max=1.0)
    alpha = (tri >= 0).float()
    rgb = (alb * shade[..., None]).clamp(0, 1)
    rgb, alpha = dr.antialias(torch.cat([rgb, alpha[..., None]], -1), rast, clip, f).split([3, 1], -1)
    rgb = rgb[0].flip(0).cpu().numpy()                               # nvdiffrast row 0 is the bottom
    alpha = alpha[0, ..., 0].flip(0).cpu().numpy()
    return rgb, alpha


# ---------- scoring ----------
@torch.no_grad()
def _feats(dino, imgs):
    """list of HxWx3 float -> (cls (B,D), patches (B,32,32,D)), unit length."""
    x = torch.tensor(np.stack(imgs), device="cuda").permute(0, 3, 1, 2)
    out = []
    for i in range(0, len(x), 12):
        out.append(dino(x[i:i + 12]))
    t = torch.cat(out).float()
    g = RES // 16
    cls = F.normalize(t[:, 0], dim=-1)
    pt = F.normalize(t[:, -g * g:], dim=-1).reshape(len(t), g, g, -1)
    return cls, pt


def _compare(ref, ref_f, views, view_f):
    """Score each rendered view against the reference. Returns list of dicts."""
    rrgb, rmask = ref
    rcls, rpt = ref_f
    vcls, vpt = view_f
    g = rpt.shape[1]
    rm_small = _small(rmask, g)
    res = []
    for i, (rgb, mask) in enumerate(views):
        dino = float(vcls[i] @ rcls[0])
        vm_small = _small(mask, g)
        union = rm_small | vm_small
        layout = float((vpt[i] * rpt[0]).sum(-1)[union].mean()) if union.any() else 0.0
        inter, uni = (mask & rmask).sum(), (mask | rmask).sum()
        shape = float(inter / uni) if uni else 0.0
        colour = _hist_match(rgb, mask, rrgb, rmask)
        s = {"dino": dino, "layout": layout, "shape": shape, "colour": colour}
        s["score"] = sum(WEIGHTS[k] * s[k] for k in WEIGHTS)
        res.append(s)
    return res


def _hist_match(a, am, b, bm, levels=6):
    """Colour palette overlap (histogram intersection of the object pixels): ignores pose and placement."""
    def h(rgb, m):
        q = np.clip((rgb[m] * levels).astype(int), 0, levels - 1)
        c = np.bincount(q[:, 0] * levels * levels + q[:, 1] * levels + q[:, 2], minlength=levels ** 3).astype(float)
        return c / max(c.sum(), 1)
    if not am.any() or not bm.any():
        return 0.0
    return float(np.minimum(h(a, am), h(b, bm)).sum())


def _small(mask, g):
    m = Image.fromarray(mask.astype(np.uint8) * 255).resize((g, g), Image.BOX)
    return torch.tensor(np.asarray(m) > 0, device="cuda")


def judge(mesh, ref, ref_f, dino, coarse=None):
    """Find the view that best matches the reference and score it. Returns (scores, best (yaw, elev))."""
    def shoot(cams):
        views = [_crop(*render(mesh, y, e)) for y, e in cams]
        return views, _compare(ref, ref_f, views, _feats(dino, [v[0] for v in views]))

    cams = coarse or [(y, e) for e in (0, 20, 40) for y in range(0, 360, 30)]
    views, sc = shoot(cams)
    best = max(range(len(sc)), key=lambda i: sc[i]["score"])
    y0, e0 = cams[best]
    fine = [(y0 + dy, min(80, max(-10, e0 + de))) for dy in (-10, 0, 10) for de in (-10, 0, 10)]
    views2, sc2 = shoot(fine)
    j = max(range(len(sc2)), key=lambda i: sc2[i]["score"])
    s = sc2[j] if sc2[j]["score"] > sc[best]["score"] else sc[best]
    cam = fine[j] if s is sc2[j] else (y0, e0)
    pieces = mesh["pieces"]
    s = {k: round(v, 3) for k, v in s.items()}
    s["pieces"] = pieces
    s["penalty"] = round(max(0.0, 0.9 - pieces["largest"]), 3)
    s["final"] = round(s["score"] - s["penalty"], 3)
    s["view"] = [round(cam[0] % 360, 1), round(cam[1], 1)]
    return s, cam


# ---------- contact sheet ----------
def _font(px):
    try:
        return ImageFont.load_default(size=px)
    except TypeError:
        return ImageFont.load_default()


def sheet(ref_rgb, rows, path, title=""):
    """ref | per candidate: best view, back view, scores. rows = [(label, scores, best_rgb, back_rgb, winner)]."""
    T, pad, txt = 256, 10, 92
    W = pad + (T + pad) * 3
    H = 44 + (T + txt + pad) * len(rows) + pad
    im = Image.new("RGB", (W, H), (250, 250, 248))
    d = ImageDraw.Draw(im)
    d.text((pad, 12), title, fill=(20, 20, 20), font=_font(20))
    ref_t = Image.fromarray((ref_rgb * 255).astype(np.uint8)).resize((T, T))
    for r, (label, s, best, back, win) in enumerate(rows):
        y = 44 + r * (T + txt + pad)
        if win:
            d.rectangle([pad - 4, y - 4, W - pad + 4, y + T + txt - 4], outline=(30, 160, 70), width=4)
        im.paste(ref_t, (pad, y))
        im.paste(Image.fromarray((best * 255).astype(np.uint8)).resize((T, T)), (pad * 2 + T, y))
        im.paste(Image.fromarray((back * 255).astype(np.uint8)).resize((T, T)), (pad * 3 + T * 2, y))
        f = _font(15)
        head = f"{label}   score {s['final']:.3f}" + ("   WINNER" if win else "")
        d.text((pad, y + T + 6), head, fill=(30, 130, 60) if win else (20, 20, 20), font=_font(17))
        d.text((pad, y + T + 30), f"DINOv3 {s['dino']:.2f}   layout {s['layout']:.2f}   shape {s['shape']:.2f}   "
                                  f"colour {s['colour']:.2f}", fill=(60, 60, 60), font=f)
        p = s["pieces"]
        d.text((pad, y + T + 52), f"main piece {p['largest'] * 100:.0f}% of surface, {p['count']} pieces"
                                  + (f"  (penalty -{s['penalty']:.2f})" if s["penalty"] else "")
                                  + f"   view yaw {s['view'][0]:.0f}, elev {s['view'][1]:.0f}",
               fill=(60, 60, 60), font=f)
        d.text((pad + T + pad, y + 4), "best-matching view", fill=(90, 90, 90), font=_font(13))
        d.text((pad * 3 + T * 2, y + 4), "opposite side", fill=(90, 90, 90), font=_font(13))
        d.text((pad, y + 4), "reference", fill=(90, 90, 90), font=_font(13))
    im.save(path)
