import sys, json, os
sys.path.insert(0, "/app")
import bar
r = json.load(open("/exports/designs/cortex_afus/v010/recipe.json"))
r.update(core_cable_mm=0, colors=0, core_floor_mm=3.0)
out = "/exports/designs/.dev/afus_ports"; os.makedirs(out, exist_ok=True)
res = bar.build_miniature(r, out, "afus")
print(json.dumps({k: res.get(k) for k in ("size_mm", "watertight", "warnings")}, default=str))
