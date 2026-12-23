import re, sys, numpy as np, matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection
G = "/exports/designs/cortex_afus/v021_test/cortex_afus_v21_base_green_shell_u1.gcode"
PAL = ["#9a9ea6", "#50545b", "#0b0c0f", "#39FF14"]
want = [12.0, 40.0, 76.4]
segs = {z: [] for z in want}; z = None; t = 0; x = y = 0.0; feat = ""
num = re.compile(r"([XYE])(-?[\d.]+)")
for l in open(G):
    if l.startswith(";Z:"): z = round(float(l[3:]), 2); continue
    if l.startswith(";TYPE:"): feat = l[6:].strip(); continue
    if re.match(r"^T\d\s*$", l): t = int(l[1]); continue
    if l[:3] in ("G0 ", "G1 ", "G2 ", "G3 "):
        d = dict((k, float(v)) for k, v in num.findall(l.split(";")[0]))
        nx, ny = d.get("X", x), d.get("Y", y)
        zz = min(want, key=lambda w: abs(w - (z or -9)))
        if z is not None and abs(zz - z) < 0.11 and d.get("E", 0) > 0 and "tower" not in feat.lower() and "Support" not in feat:
            segs[zz].append(((x, y), (nx, ny), t))
        x, y = nx, ny
fig, ax = plt.subplots(1, 3, figsize=(18, 6.4), facecolor="#f4f1ea")
for a, zz in zip(ax, want):
    s = segs[zz]; L = [(p, q) for p, q, _ in s]; C = [PAL[k] for *_, k in s]
    a.add_collection(LineCollection(L, colors=C, linewidths=1.1)); a.autoscale(); a.set_aspect("equal"); a.axis("off")
    a.set_title(f"layer at z = {zz} mm", fontsize=13)
fig.suptitle("G-code cross-sections: colour only on the outer 1.6 mm, black inside (prime tower and supports hidden)", fontsize=14)
plt.tight_layout(); plt.savefig("/exports/designs/cortex_afus/v021_test/v21g_layers.png", dpi=110, facecolor=fig.get_facecolor())
print({k: len(v) for k, v in segs.items()})
