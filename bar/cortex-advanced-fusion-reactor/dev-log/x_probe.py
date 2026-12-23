exec(open("/exports/designs/.dev/paint4.py").read().split("def tex_labels")[0])
from PIL import Image, ImageDraw
comp = np.load("/exports/designs/.dev/game_comp.npy")
A = gm.area_faces
fn = np.zeros((fid.max()+1, 3)); np.add.at(fn, fid, gm.face_normals * A[:, None]); fn /= np.linalg.norm(fn, axis=1, keepdims=True)
fc = np.zeros((fid.max()+1, 3)); fa = np.bincount(fid, weights=A); np.add.at(fc, fid, gm.triangles_center * A[:, None]); fc /= fa[:, None]
gcomp = np.zeros(fid.max()+1, int); gcomp[fid] = comp
tiles = []
for c, ang in ((16, 30), (12, 150), (34, -90)):
    out = np.array([np.cos(np.radians(ang)), np.sin(np.radians(ang)), 0])
    cand = [g for g in np.flatnonzero(gcomp == c) if fn[g] @ out > 0.5 and fa[g] > 20]
    for g in cand: print(c, g, round(fa[g], 1), np.round(fn[g], 2), np.round(fc[g], 1))
    if c != 16: continue
    for g in cand:
        tr = np.flatnonzero(fid == g); uv = (GUV[GF[tr]].reshape(-1, 2)) % 1.0
        x0, x1 = int(uv[:, 0].min() * TW), int(uv[:, 0].max() * TW) + 1; y0, y1 = int((1 - uv[:, 1].max()) * TH), int((1 - uv[:, 1].min()) * TH) + 1
        im = Image.fromarray(tex[y0:y1, x0:x1, :3].astype(np.uint8)).copy(); ImageDraw.Draw(im).text((2, 2), str(g), fill=(0, 255, 0))
        tiles.append(im.resize((im.width * 4, im.height * 4), Image.NEAREST))
W = sum(t.width for t in tiles) + 20 * len(tiles); H = max(t.height for t in tiles)
o = Image.new("RGB", (W, H), (40, 60, 40)); x = 0
for t in tiles: o.paste(t, (x, 0)); x += t.width + 20
o.save("/exports/designs/.dev/x_probe.png")
