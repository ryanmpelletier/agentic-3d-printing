"""Top-down layout check: real screw holes (measured), jack and switch, against the base footprint."""
import sys; sys.path.insert(0, "/app")
import trimesh, numpy as np, matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
D = "/exports/designs/.dev/afus_ports"
b = trimesh.load(f"{D}/afus_base.stl")
R, RD = 41.74, 95.5 / 2
JACK = 336.0; DELTA = 15.0                     # jack angle (aimed at back-right block); A is DELTA clockwise of it
A = JACK - DELTA; Bh = A - 116.1; C = Bh - 114.2
fig, ax = plt.subplots(figsize=(8, 8))
for z, col, lab in ((0.5, "#bbb", "base footprint"), (8, "#e88", "inside wall at z=8")):
    s = b.section(plane_origin=[0, 0, z], plane_normal=[0, 0, 1])
    if s is None: continue
    for e in s.discrete: ax.plot(e[:, 0], e[:, 1], color=col, lw=1.5)
    ax.plot([], [], color=col, label=lab)
t = np.linspace(0, 2 * np.pi, 200)
ax.plot(RD * np.cos(t), RD * np.sin(t), "k--", lw=1, label="disc 95.5")
for nm, a in (("A", A), ("B", Bh), ("C", C)):
    p = R * np.array([np.cos(np.radians(a)), np.sin(np.radians(a))])
    ax.add_patch(plt.Circle(p, 3.5, color="tab:blue")); ax.text(*(p * 0.8), f"{nm}\n{a % 360:.0f}°", ha="center", va="center", fontsize=11)
u = np.array([np.cos(np.radians(JACK)), np.sin(np.radians(JACK))])
ax.annotate("", xy=u * 66, xytext=u * 44, arrowprops=dict(arrowstyle="<-", color="tab:green", lw=3))
ax.text(*(u * 70), "power\ncable", color="tab:green", ha="center")
v = np.array([np.cos(np.radians(C)), np.sin(np.radians(C))])
ax.plot(*np.array([v * RD, v * (RD + 15)]).T, color="tab:orange", lw=6, label="switch lever (+15 mm)")
ax.set_aspect("equal"); ax.grid(alpha=.3); ax.legend(loc="lower left", fontsize=8)
ax.set_title("AFUS base from above: measured holes, jack aimed at back-right block\n(+y = front)")
fig.savefig(f"{D}/layout_v11.png", dpi=110, bbox_inches="tight")
print(A % 360, Bh % 360, C % 360)
