import sys,re,zipfile,numpy as np,trimesh
p=sys.argv[1]
xml=zipfile.ZipFile(p).read("3D/3dmodel.model").decode()
print(xml[:600]); print(len(re.findall(r'<object ',xml)),"objects", xml.count("<vertex "),"vertex tags", xml.count("<triangle "),"tri tags")
V=np.array(re.findall(r'<vertex x="([^"]+)" y="([^"]+)" z="([^"]+)"',xml),float)
F=np.array(re.findall(r'<triangle v1="(\d+)" v2="(\d+)" v3="(\d+)"',xml),int)
m=trimesh.Trimesh(V,F,process=True); print(len(V),len(F),m.is_watertight,len(m.split(only_watertight=False)))
