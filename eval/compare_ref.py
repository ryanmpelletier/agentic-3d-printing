import sys
from PIL import Image, ImageDraw, ImageFont
ref, ours, out = sys.argv[1:4]
H = 700
def fit(p, crop=None):
    im = Image.open(p).convert("RGBA")
    if crop: im = im.crop(crop)
    bg = Image.new("RGBA", im.size, (30, 31, 34, 255)); bg.alpha_composite(im)
    w = int(im.width * H / im.height); return bg.convert("RGB").resize((w, H), Image.LANCZOS)
a = fit(ref); b = fit(ours, (300, 120, 1100, 1000))
c = Image.new("RGB", (a.width + b.width + 30, H + 60), (30, 31, 34)); c.paste(a, (0, 60)); c.paste(b, (a.width + 30, 60))
try: f = ImageFont.truetype("DejaVuSans.ttf", 30)
except Exception: f = ImageFont.load_default()
d = ImageDraw.Draw(c); d.text((14, 14), "in game (beyondallreason.info)", fill="#ddd", font=f); d.text((a.width + 44, 14), "print, v3 (4 filaments)", fill="#ddd", font=f)
c.save(out)
