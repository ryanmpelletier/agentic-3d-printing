"""Re-render preview PNGs of every bar design version from its recipe; STL/3MF/gcode untouched."""
import glob, json, os, shutil, sys, tempfile
sys.path.insert(0, "/app")
import bar, trimesh
for rec in sorted(glob.glob("/exports/designs/*/v*/recipe.json")):
    vdir = os.path.dirname(rec)
    meta = json.load(open(os.path.join(os.path.dirname(vdir), "design.json")))
    if meta.get("kind") != "bar":
        continue
    tmp = tempfile.mkdtemp()
    try:
        res = bar.build_miniature(json.load(open(rec)), tmp, "x")
    except Exception as e:
        print("FAIL", vdir, e); continue
    old = glob.glob(os.path.join(vdir, "*.stl"))
    same = old and abs(trimesh.load_mesh(old[0]).volume - trimesh.load_mesh(f"{tmp}/x.stl").volume) < 1.0
    n = 0
    for png in glob.glob(f"{tmp}/*.png"):
        shutil.copyfile(png, os.path.join(vdir, os.path.basename(png))); n += 1
    print(vdir, "pngs", n, "geometry same" if same else "GEOMETRY DIFFERS", flush=True)
    shutil.rmtree(tmp)
