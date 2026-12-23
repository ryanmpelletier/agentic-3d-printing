import sys; sys.path.insert(0,"/app")
import bar, trimesh, numpy as np
d=sys.argv[1]; o=sys.argv[2]
b=trimesh.load(d+"/afus_base.stl"); a=trimesh.load(d+"/afus_arch.stl")
# arch file is printed upside down: flip back to assembled pose and sit it on the base
a.apply_transform(trimesh.transformations.rotation_matrix(np.pi,[1,0,0]))
zf=float(sys.argv[3]); pin=float(sys.argv[4])          # zf: top of the joint; pin: how far the arch reaches below it
a.apply_translation([0,0,(zf-pin)-a.bounds[0][2]])
up=a.copy(); up.apply_translation([0,0,30])
bar.render_meshes([(b,"#e8893f"),(up,"#3fb950")], o+"/x_exploded.png", force=True, direction="front", azimuth=200, elevation=18)
import manifold3d as mf
def crop(m,cx,cy,z0,z1,r=13):
    man=mf.Manifold(mf.Mesh(vert_properties=np.asarray(m.vertices,np.float32),tri_verts=np.asarray(m.faces,np.uint32)))
    box=mf.Manifold.cube([2*r,2*r,z1-z0]).translate([cx-r,cy-r,z0])
    out=(man^box).to_mesh()
    return trimesh.Trimesh(np.asarray(out.vert_properties)[:,:3],np.asarray(out.tri_verts),process=False)
up2=a.copy(); up2.apply_translation([0,0,12])
bar.render_meshes([(crop(b,0,-45.5,zf-14,zf+1),"#e8893f"),(crop(up2,0,-45.5,zf+12-pin-1,zf+12+10),"#3fb950")], o+"/x_foot.png", force=True, direction="front", azimuth=205, elevation=30)
bar.render_meshes([(crop(b,0,-45.5,zf-14,zf+1),"#e8893f")], o+"/x_holes.png", force=True, direction="front", azimuth=200, elevation=60)
ap=trimesh.load(d+"/afus_arch.stl")
bar.render_meshes([(ap,"#3fb950")], o+"/x_arch_print.png", force=True, direction="front", azimuth=200, elevation=15)
