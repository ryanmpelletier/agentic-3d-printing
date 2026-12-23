exec(open("/exports/designs/.dev/paint4.py").read().split("# ---------------- base")[0])
from PIL import Image, ImageDraw
tiles = []
for g in (483, 482, 481):
    tr = np.flatnonzero(fid == g)
    uv = (GUV[GF[tr]].reshape(-1, 2)) % 1.0
    x0, x1 = (uv[:, 0].min() * TW).astype(int), (uv[:, 0].max() * TW).astype(int) + 1
    y0, y1 = ((1 - uv[:, 1].max()) * TH).astype(int), ((1 - uv[:, 1].min()) * TH).astype(int) + 1
    im = Image.fromarray(tex[y0:y1, x0:x1, :3].astype(np.uint8)).copy()
    d = ImageDraw.Draw(im)
    for t in tr:
        q = (GUV[GF[t]] % 1.0) * [TW, -TH] + [-x0, TH - y0]
        d.polygon([tuple(p) for p in q], outline=(0, 255, 0))
    print(g, "px", im.size, "mm", np.round(np.ptp(GV[GF[tr]].reshape(-1, 3), 0), 1))
    tiles.append(im.resize((im.width * 4, im.height * 4), Image.NEAREST))
W = sum(t.width for t in tiles) + 20 * len(tiles); H = max(t.height for t in tiles)
out = Image.new("RGB", (W, H), (40, 60, 40)); x = 0
for t in tiles: out.paste(t, (x, 0)); x += t.width + 20
out.save("/exports/designs/.dev/tex_crop.png")
