from PIL import Image, ImageDraw, ImageFont
D = "/exports/designs/.dev/v11"
f = ImageFont.load_default(size=30)
tiles = []
for k, lab in (("now", "NOW (v11): looks right, but only ~10.5 mm inside for electronics"),
               ("opt1", "OPTION 1: whole base 12 mm taller (bottom band stretched)"),
               ("opt2", "OPTION 2: same height; open space under the bowl filled to a flat deck")):
    row = []
    for v in ("front", "side", "my"):
        im = Image.open(f"{D}/{k}_{v}.png").convert("RGB")
        row.append(im.crop((300, 330, 1100, 1050)).resize((600, 540)))
    t = Image.new("RGB", (600 * 3, 540 + 50), (24, 24, 26))
    for i, im in enumerate(row): t.paste(im, (600 * i, 50))
    ImageDraw.Draw(t).text((16, 8), lab, fill=(240, 240, 240), font=f)
    tiles.append(t)
out = Image.new("RGB", (1800, sum(t.height for t in tiles)))
y = 0
for t in tiles: out.paste(t, (0, y)); y += t.height
out.save(f"{D}/options_compare.png")
