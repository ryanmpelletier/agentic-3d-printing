import trimesh, numpy as np, manifold3d as mf
from PIL import Image, ImageDraw
b=trimesh.load("/exports/designs/cortex_afus/v010/cortex_afus_v10_base.stl")
man=mf.Manifold(mf.Mesh(vert_properties=np.asarray(b.vertices,np.float32),tri_verts=np.asarray(b.faces,np.uint32)))
S=5; W=150*S
ims=[]
for z in (1.5,6,10,15):
    im=Image.new("RGB",(W,W),"white"); d=ImageDraw.Draw(im)
    for P in man.slice(z).to_polygons():
        pts=[(W/2+x*S, W/2-y*S) for x,y in P]
        d.polygon(pts, outline="black")
    # fill via even-odd: draw with mask
    mask=Image.new("1",(W,W),0); dm=ImageDraw.Draw(mask)
    for P in man.slice(z).to_polygons():
        m2=Image.new("1",(W,W),0); ImageDraw.Draw(m2).polygon([(W/2+x*S, W/2-y*S) for x,y in P], fill=1)
        mask=Image.fromarray(np.asarray(mask)^np.asarray(m2))
    im.paste((230,140,60),mask=mask)
    r=47.6*S; d.ellipse([W/2-r,W/2-r,W/2+r,W/2+r],outline=(0,0,255),width=3)
    for a in (90,210,330):
        x,y=40*np.cos(np.radians(a)),40*np.sin(np.radians(a)); d.ellipse([W/2+x*S-8,W/2-y*S-8,W/2+x*S+8,W/2-y*S+8],outline=(0,0,255),width=2)
    for g in range(-70,71,10):
        d.line([(W/2+g*S,0),(W/2+g*S,W)],fill=(220,220,220)); d.line([(0,W/2-g*S),(W,W/2-g*S)],fill=(220,220,220))
    d.text((10,10),f"z={z} mm  (top=front +y, bottom=back -y), blue=disc",fill="black")
    ims.append(im.resize((W//2,W//2)))
out=Image.new("RGB",(W,W),"white")
for i,im in enumerate(ims): out.paste(im,((i%2)*W//2,(i//2)*W//2))
out.save("/exports/designs/.dev/afus_slices.png")
