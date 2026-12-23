import sys, numpy as np
from PIL import Image
sys.path.insert(0,"/app"); import bar
im=np.asarray(Image.open("/eval/ref/69ca89038dd1d064e10ef1fe_corafus.png").convert("RGBA")).astype(float)
a=im[...,3]>200; rgb=im[...,:3][a]
r,g,b=rgb.T; mx=rgb.max(1); mn=rgb.min(1); sat=(mx-mn)/np.maximum(mx,1); lum=0.2126*r+0.7152*g+0.0722*b
orb=(r>150)&(g>60)&(sat<0.75)&(lum>110)   # pinkish/white glow
red=(sat>0.5)&(r>90)&(r>1.8*g)&~orb
grey=~orb&~red
print("ref pixels",len(rgb),"orb %.2f red %.2f grey %.2f"%(orb.mean(),red.mean(),grey.mean()))
L=lum[grey]; print("ref body lum quantiles", np.percentile(L,[10,25,50,75,90,97]).round())
print("ref red median", np.median(rgb[red],0).round())
for lo,hi in [(0,40),(40,70),(70,110),(110,160),(160,256)]:
    s=(L>=lo)&(L<hi); print(f"  lum {lo}-{hi}: {s.mean():.2f}", np.median(rgb[grey][s],0).round() if s.any() else "")
# texture over the model
pieces,meta=bar.load_unit("corafus"); pieces=bar.finalize(pieces)
P,C=bar.color_samples([{"verts":q["verts"],"tris":q["tris"],"uv":q.get("uv")} for q in pieces], meta["texture"], "#d42020", 1.0)
r,g,b=C.T; lum=0.2126*r+0.7152*g+0.0722*b; mx=C.max(1); mn=C.min(1); sat=(mx-mn)/np.maximum(mx,1)
red=(sat>0.35)&(r>1.5*g); print("texture samples",len(C),"red %.2f"%red.mean())
print("tex body lum quantiles", np.percentile(lum[~red],[10,25,50,75,90,97]).round(), "red median", np.median(C[red],0).round())
