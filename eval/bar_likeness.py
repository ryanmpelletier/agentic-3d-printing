"""DINOv3 game-likeness: score every coloured version of BAR minis against the beyondallreason.info render.
Run inside the studio container: python bar_likeness.py  -> designs/.dev/likeness/<unit>.png/.json"""
import glob, json, os, sys, urllib.request
E = "/exports"
L = "designs/.dev/likeness"
UNITS = {"armpw": ["armada_pawn"], "armcom": ["armada_commander", "trellis_armcom"], "corcom": ["cortex_commander"],
         "corgol": ["cortex_goliath", "trellis_corgol"], "armfig": ["bar_falcon"],
         "armafus": ["bar_advanced_fusion_reactor"]}
for u, designs in UNITS.items():
    if len(sys.argv) > 1 and u not in sys.argv[1:]:
        continue
    ref = sorted(glob.glob(f"{E}/{L}/allrefs/69ca*_{u}.png"))[0]
    meshes, labels, clip = [], [], []
    for d in designs:
        meta = json.load(open(f"{E}/designs/{d}/design.json"))
        for v in meta["versions"]:
            f = os.path.join(E, v["dir"], os.path.basename(v["stl"])[:-4] + "_color.glb")
            if not os.path.isfile(f):
                continue
            base = (v.get("bar") or {}).get("base") or (v.get("gen") or {}).get("base")
            meshes.append(os.path.relpath(f, E)); labels.append(f"{d} v{v['v']}")
            clip.append(base.get("thickness_mm", 3.0) if base else None)
    job = {"ref": os.path.relpath(ref, E), "meshes": meshes, "labels": labels, "clip_z": clip, "linear_colors": True,
           "out": f"{L}/{u}.png", "title": f"Game likeness: {u} (display base removed)"}
    req = urllib.request.Request("http://trellis:8000/judge", json.dumps(job).encode(), {"Content-Type": "application/json"})
    res = json.load(urllib.request.urlopen(req, timeout=7200))
    json.dump(res, open(f"{E}/{L}/{u}.json", "w"), indent=1)
    if not res["ok"]:
        print(u, res); continue
    for s in res["scores"]:
        print(f"{u:8s} {s['label']:34s} {s['final']:.3f}  dino {s['dino']:.2f} layout {s['layout']:.2f} "
              f"shape {s['shape']:.2f} colour {s['colour']:.2f}", flush=True)
