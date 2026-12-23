src=open("/exports/designs/.dev/ports_mock.py").read().split("disc = ")[0]
exec(src)
SX=13
s1=base - box(SX - 7.03, SX + 7.03, -75, -39.97, 7.51, 12.49); print("slot", s1.status(), s1.volume())
s2=base - box(SX - 9.01, SX + 9.01, -47.49, -30, 3.02, 19); print("clear", s2.status(), s2.volume())
s3=s2 - box(SX - 7.03, SX + 7.03, -75, -39.97, 7.51, 12.49); print("both", s3.status(), s3.volume())
s4=base - (box(SX - 7.03, SX + 7.03, -75, -39.97, 7.51, 12.49) + box(SX - 9.01, SX + 9.01, -47.49, -30, 3.02, 19)); print("union", s4.status(), s4.volume())
