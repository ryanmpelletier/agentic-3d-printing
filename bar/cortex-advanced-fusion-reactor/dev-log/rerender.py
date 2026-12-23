import json, sys, urllib.request
for vrel in sys.argv[1:]:
    name = vrel.split("/")[1]; v = int(vrel.split("/v")[-1])
    stem = f"{name}_v{v}"
    job = {"src": f"{vrel}/{stem}_color.glb", "out": f"{vrel}/preview_render.png", "view_from": "+y", "color": "#e8893f"}
    r = urllib.request.urlopen(urllib.request.Request("http://render:8000/render", json.dumps(job).encode(),
                               {"Content-Type": "application/json"}), timeout=400).read().decode()
    print(vrel, r[:120], flush=True)
