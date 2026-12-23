import re, sys, numpy as np
from PIL import Image, ImageDraw
from scipy.spatial import cKDTree
src = sys.argv[1]; out = sys.argv[2]; maxl = int(sys.argv[3]) if len(sys.argv) > 3 else 4
im = Image.new('RGB', (1100, 1100), 'white'); d = ImageDraw.Draw(im); S = 4
d.rectangle([0.5 * S, (270 - 271) * S, 270.5 * S, (270 - 1) * S], outline='black')
tower = False; layer = 0; x = y = None; tw = []; md = []
for line in open(src):
    if line.startswith(';LAYER_CHANGE'): layer += 1
    if layer > maxl: break
    if line.startswith(';TYPE:'): tower = 'Prime tower' in line
    if line.startswith(('G1', 'G0')):
        mX = re.search(r' X([-\d.]+)', line); mY = re.search(r' Y([-\d.]+)', line)
        nx = float(mX.group(1)) if mX else x; ny = float(mY.group(1)) if mY else y
        if line.startswith('G1') and ' E' in line and ' E-' not in line and x is not None and nx is not None:
            n = max(2, int(np.hypot(nx - x, ny - y) / 0.5)); seg = np.c_[np.linspace(x, nx, n), np.linspace(y, ny, n)]
            (tw if tower else md).append(seg); d.line([x * S, (270 - y) * S, nx * S, (270 - ny) * S], fill=(0, 160, 0) if tower else (200, 0, 0), width=1)
        x, y = nx, ny
tw = np.concatenate(tw); md = np.concatenate(md)
far = ~((tw[:, 0] > 220) & (tw[:, 1] > 220)); print('tower-tagged points outside the corner box:', int(far.sum()), 'of', len(tw), 'x', tw[far, 0].min().round(1) if far.any() else '-', tw[far, 0].max().round(1) if far.any() else '-')
md = np.r_[md, tw[far]]; tw = tw[~far]
dist = cKDTree(md).query(tw)[0]
print('tower x', tw[:, 0].min().round(1), tw[:, 0].max().round(1), 'y', tw[:, 1].min().round(1), tw[:, 1].max().round(1))
print('model x', md[:, 0].min().round(1), md[:, 0].max().round(1), 'y', md[:, 1].min().round(1), md[:, 1].max().round(1))
print('closest model/support line to any tower line:', round(float(dist.min()), 2), 'mm')
im.save(out)
