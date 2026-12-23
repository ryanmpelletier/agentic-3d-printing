# Probe the game texture on the red buttress facets: map per-pixel colour onto each facet's plane
exec(open("/exports/designs/.dev/paint4.py").read().split("# ---------------- base")[0])
from PIL import Image
print("texture", tex.shape)
A = gm.area_faces
fa = np.bincount(fid, weights=np.r_[A, np.zeros(max(0, fid.max()+1-len(A)))][:len(fid)] if False else A, minlength=fid.max()+1)
red = np.flatnonzero(FACE_LAB == RED)
order = red[np.argsort(-fa[red])]
fn = np.zeros((fid.max()+1, 3)); np.add.at(fn, fid, gm.face_normals * A[:, None]); fn /= np.linalg.norm(fn, axis=1, keepdims=True)
fc = np.zeros((fid.max()+1, 3)); np.add.at(fc, fid, gm.triangles_center * A[:, None]); fc /= fa[:, None]
for g in order[:16]:
    print(g, round(fa[g], 1), "n", np.round(fn[g], 2), "c", np.round(fc[g], 1), "ang", round(np.degrees(np.arctan2(fc[g][1], fc[g][0])), 0))
json.dump({"order": order[:16].tolist()}, open("/tmp/probe.json", "w"))
# image of samples for top facets, in facet-plane coords (true colour, 0.25mm sample spacing -> 8px/mm)
tiles = []
for g in order[:8]:
    s = np.flatnonzero(fid[TID] == g); p = P[s]; n = fn[g]
    u = np.cross(n, [0, 0, 1]); u = u / np.linalg.norm(u) if np.linalg.norm(u) > 1e-3 else np.array([1.0, 0, 0]); v = np.cross(n, u)
    uv = np.c_[(p - fc[g]) @ u, (p - fc[g]) @ v]; k = 8
    ij = ((uv - uv.min(0)) * k).astype(int); W, H = ij.max(0) + 1
    im = np.zeros((H, W, 3), np.uint8); im[H - 1 - ij[:, 1], ij[:, 0]] = np.clip(C[s], 0, 255).astype(np.uint8)
    tiles.append(Image.fromarray(im).resize((W * 3, H * 3), Image.NEAREST))
Wt = sum(t.width for t in tiles) + 10 * len(tiles); Ht = max(t.height for t in tiles)
out = Image.new("RGB", (Wt, Ht), (40, 60, 40)); x = 0
for t in tiles: out.paste(t, (x, 0)); x += t.width + 10
out.save("/exports/designs/.dev/tex_probe.png"); print(out.size)
