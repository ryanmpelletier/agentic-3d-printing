import sys; sys.path.insert(0,"/exports/designs/.dev")
import numpy as np, trimesh, manifold3d as mf
b=trimesh.load("/exports/designs/.dev/afus_ports/afus_base.stl")
base=mf.Manifold(mf.Mesh(vert_properties=np.asarray(b.vertices,np.float32),tri_verts=np.asarray(b.faces,np.uint32)))
print(base.status(), base.volume())
def box(x0, x1, y0, y1, z0, z1): return mf.Manifold.cube([x1 - x0, y1 - y0, z1 - z0]).translate([x0, y0, z0])
SX=13
for nm,k in [("clear",box(SX - 9, SX + 9, -47.5, -30, 3, 19)),("slot",box(SX - 7, SX + 7, -75, -40, 7.5, 12.5))]:
    r=base-k; print(nm, r.status(), r.volume(), k.volume())
