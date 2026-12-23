import sys; sys.path.insert(0,"/app")
import trimesh, zipfile, re, numpy as np, glob
d=sys.argv[1]
for f in sorted(glob.glob(d+"/*_base.stl")+glob.glob(d+"/*_arch.stl")):
    m=trimesh.load(f); print(f.split("/")[-1], m.is_watertight, len(m.split(only_watertight=False)))
for f in sorted(glob.glob(d+"/*_color.3mf")):
    xml=zipfile.ZipFile(f).read("3D/3dmodel.model").decode()
    V=np.array(re.findall(r'<vertex x="([^"]+)" y="([^"]+)" z="([^"]+)"',xml),float)
    F=np.array(re.findall(r'<triangle v1="(\d+)" v2="(\d+)" v3="(\d+)"',xml),int)
    m=trimesh.Trimesh(V,F,process=True); print(f.split("/")[-1], m.is_watertight, len(m.split(only_watertight=False)))
