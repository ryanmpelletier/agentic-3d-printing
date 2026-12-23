import sys; sys.path.insert(0,"/app")
import bar, trimesh, numpy as np
import manifold3d as mf
d=sys.argv[1]
A=trimesh.load(d+"/afus_inside_space.stl"); b=trimesh.load(d+"/afus_base.stl")
print("inside space cm3", round(A.volume/1000,1), "bounds", A.bounds.round(1).tolist(), "parts", len(A.split(only_watertight=False)))
def cut(m, y0):
    man=mf.Manifold(mf.Mesh(vert_properties=np.asarray(m.vertices,np.float32),tri_verts=np.asarray(m.faces,np.uint32)))
    box=mf.Manifold.cube([400,200,400]).translate([-200,y0,-10])
    o=(man^box).to_mesh(); return trimesh.Trimesh(np.asarray(o.vert_properties)[:,:3],np.asarray(o.tri_verts),process=False)
bar.render_meshes([(A,"#4f8cff")], d+"/x_air.png", force=True, direction="front", azimuth=200, elevation=25)
bar.render_meshes([(cut(b,0.0),"#e8893f"),(cut(A,0.0),"#4f8cff")], d+"/x_air_section.png", force=True, direction="front", azimuth=0, elevation=10)
# headroom map: height of the inside space per column
H=np.zeros((25,25)); xs=np.linspace(-60,60,25); ys=np.linspace(-50,65,25)
T=A.triangles
for i,x in enumerate(xs):
  for j,y in enumerate(ys):
    a_,b_,c_=T[:,0],T[:,1],T[:,2]
    v0=b_[:,:2]-a_[:,:2]; v1=c_[:,:2]-a_[:,:2]; v2=np.array([x+0.013,y+0.017])-a_[:,:2]
    den=v0[:,0]*v1[:,1]-v1[:,0]*v0[:,1]; ok=np.abs(den)>1e-12
    u=np.where(ok,(v2[:,0]*v1[:,1]-v1[:,0]*v2[:,1])/np.where(ok,den,1),-1)
    v=np.where(ok,(v0[:,0]*v2[:,1]-v2[:,0]*v0[:,1])/np.where(ok,den,1),-1)
    h=ok&(u>=0)&(v>=0)&(u+v<=1)
    z=np.sort((a_[:,2]+u*(b_[:,2]-a_[:,2])+v*(c_[:,2]-a_[:,2]))[h])
    H[i,j]=z[1] if len(z)>=2 and z[0]<1.0 else 0
r=np.hypot(*np.meshgrid(xs,ys,indexing="ij"))
for R_ in (15,25,35,45):
    m=(r<R_)&(r>=R_-10)
    print(f"ring {R_-10}-{R_} mm: inside height min {H[m].min():.1f} median {np.median(H[m]):.1f} max {H[m].max():.1f}")
