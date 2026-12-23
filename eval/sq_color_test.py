import sys, json, time
sys.path.insert(0, "/app")
import squad
t = time.time()
r = squad.build_squad({"factory": sys.argv[1], "colors": 4}, "/exports/_sqtest", "t")
print(json.dumps({k: r[k] for k in ("color", "watertight", "size_mm", "warnings")}, indent=1), round(time.time() - t), "s")
