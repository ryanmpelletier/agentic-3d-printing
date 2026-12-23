import sys, time, resource, json, os
sys.path.insert(0, "/app")
import bar
t=time.time()
out="/exports/designs/.dev/afus_kit"; os.makedirs(out, exist_ok=True)
P=json.loads(sys.argv[1])
r=bar.build_miniature({"unit":"corafus","min_feature":0.8,"core_mount":"kit",**P},out,"afus")
print("secs",round(time.time()-t,1),"maxrss_GB",round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1e6,2))
print(json.dumps({k:r.get(k) for k in ("size_mm","scale_mm_per_elmo","watertight","bodies","volume_cm3","stability","core","color","warnings")},default=str))
