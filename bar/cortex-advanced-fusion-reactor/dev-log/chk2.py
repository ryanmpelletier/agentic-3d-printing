src=open("/exports/designs/.dev/ports_mock.py").read().split("OR = ")[0]
exec(src)
for nm,o in [("base",base),("A",baseA),("B",baseB)]:
    print(nm,o.status(),o.volume(), o.num_tri())
