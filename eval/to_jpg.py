import sys
from PIL import Image
out = sys.argv[1]
for pair in sys.argv[2:]:
    src, name, w = pair.split("::")
    im = Image.open(src).convert("RGB"); w = int(w)
    if im.width > w: im = im.resize((w, int(im.height * w / im.width)), Image.LANCZOS)
    im.save(f"{out}/{name}.jpg", quality=84, optimize=True)
