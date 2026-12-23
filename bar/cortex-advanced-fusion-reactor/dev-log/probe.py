import trimesh, numpy as np, manifold3d as mf
b=trimesh.load("/exports/designs/cortex_afus/v010/cortex_afus_v10_base.stl")
man=mf.Manifold(mf.Mesh(vert_properties=np.asarray(b.vertices,np.float32),tri_verts=np.asarray(b.faces,np.uint32)))
def inside(polys, p):
    c=0
    for P in polys:
        P=np.asarray(P); A=P; B=np.roll(P,-1,0)
        cond=((A[:,1]>p[1])!=(B[:,1]>p[1]))
        xs=A[:,0]+(p[1]-A[:,1])*(B[:,0]-A[:,0])/(B[:,1]-A[:,1]+1e-12)
        c+=np.sum(cond&(p[0]<xs))
    return c%2==1
for z in (5,9,13,17,22):
    polys=man.slice(z).to_polygons()
    for x in (0,12,22):
        ys=np.arange(0,-63,-0.5); s=[inside(polys,(x,y)) for y in ys]
        runs=[];prev=False
        for y,v in zip(ys,s):
            if v!=prev: runs.append(round(-y,1)); prev=v
        print(f"z{z} x{x}: solid transitions at -y = {runs}")
