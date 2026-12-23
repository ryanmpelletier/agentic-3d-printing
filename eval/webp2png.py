import sys,glob
from PIL import Image
for f in glob.glob("/eval/ref/*.webp"):
    im=Image.open(f); print(f,im.size,im.mode); im.convert("RGBA").save(f[:-5]+".png")
