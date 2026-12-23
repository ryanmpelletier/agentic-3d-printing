import sys
from PIL import Image
fs=sys.argv[2:]; out=sys.argv[1]
c=Image.new('RGB',(1200,400*((len(fs)+2)//3)),(30,31,34))
for i,f in enumerate(fs):
    im=Image.open(f).convert('RGBA'); bg=Image.new('RGBA',im.size,(30,31,34,255)); bg.alpha_composite(im)
    c.paste(bg.convert('RGB').resize((400,400)),((i%3)*400,(i//3)*400))
c.save(out)
