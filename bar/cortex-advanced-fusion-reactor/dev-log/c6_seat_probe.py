import trimesh, numpy as np
m = trimesh.load('/exports/designs/cortex_afus_6in/v004_test/cortex_afus_6in_v4_base.stl')
print('bounds', m.bounds.round(1))
import manifold3d as mf
M = mf.Manifold(mesh=mf.Mesh(vert_properties=np.asarray(m.vertices,np.float32), tri_verts=np.asarray(m.faces,np.uint32)))
for z in np.arange(60,126,2.5):
    polys = M.slice(z).to_polygons()
    # radius of innermost hole around axis: min distance of any vertex to axis, and outer max
    rs = [np.hypot(p[:,0],p[:,1]) for p in polys]
    allr = np.concatenate(rs) if rs else np.array([0])
    inner = [r.min() for r in rs]
    print(f"z {z:5.1f} loops {len(polys)} r_min {allr.min():6.1f} r_max {allr.max():6.1f} inner-loop mins {sorted(np.round(inner,1))[:4]}")
