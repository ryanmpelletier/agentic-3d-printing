import sys; sys.path.insert(0,"/app")
import bar, trimesh, numpy as np
import manifold3d as mf
d=sys.argv[1]; st=sys.argv[2]
b=trimesh.load(f"{d}/{st}_base.stl")
disc=trimesh.creation.cylinder(radius=95.25/2, height=3.0, sections=96); disc.apply_translation([0,0,1.5])
screws=[]
for a in (90,210,330):
    x,y=40*np.cos(np.radians(a)),40*np.sin(np.radians(a))
    sc=trimesh.creation.cylinder(radius=1.4,height=13,sections=24); sc.apply_translation([x,y,13/2-1.5]); screws.append((sc,"#c0c0c0"))
    hd=trimesh.creation.cylinder(radius=2.8,height=1.5,sections=24); hd.apply_translation([x,y,-0.75]); screws.append((hd,"#c0c0c0"))
bar.render_meshes([(b,"#e8893f")], f"{d}/bottom_view.png", force=True, direction="front", azimuth=180, elevation=-70)
bar.render_meshes([(b,"#e8893f"),(disc,"#2b2b2b")]+screws, f"{d}/bottom_with_disc.png", force=True, direction="front", azimuth=180, elevation=-70)
def cut(m, y0):
    man=mf.Manifold(mf.Mesh(vert_properties=np.asarray(m.vertices,np.float32),tri_verts=np.asarray(m.faces,np.uint32)))
    box=mf.Manifold.cube([400,200,400]).translate([-200,y0,-10])
    o=(man^box).to_mesh(); return trimesh.Trimesh(np.asarray(o.vert_properties)[:,:3],np.asarray(o.tri_verts),process=False)
# section through the front screw (x=0 plane is better: cut at x... use y-cut through y=-20 back screws)
bar.render_meshes([(cut(b,-20.0),"#e8893f"),(cut(disc,-20.0),"#2b2b2b")]+[(cut(m,-20.0),c) for m,c in screws if len(cut(m,-20.0).faces)], f"{d}/section_screws.png", force=True, direction="front", azimuth=0, elevation=8)
bar.render_meshes([(cut(b,0.0),"#e8893f"),(cut(disc,0.0),"#2b2b2b")], f"{d}/section_centre.png", force=True, direction="front", azimuth=0, elevation=8)
bar.render_meshes([(cut(b,0.0),"#e8893f"),(cut(disc,0.0),"#2b2b2b")], f"{d}/section_centre_low.png", force=True, direction="front", azimuth=20, elevation=-25)
