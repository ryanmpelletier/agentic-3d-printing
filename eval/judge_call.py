"""POST a job to the trellis service from inside the studio container: judge_call.py <endpoint> '<json>'"""
import json, sys, urllib.request
req = urllib.request.Request(f"http://trellis:8000/{sys.argv[1]}", data=sys.argv[2].encode(),
                             headers={"Content-Type": "application/json"})
print(json.dumps(json.load(urllib.request.urlopen(req, timeout=7200)), indent=1))
