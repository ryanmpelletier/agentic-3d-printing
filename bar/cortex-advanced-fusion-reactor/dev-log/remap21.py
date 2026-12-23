# v21 base remapped to slots (user, 2026-12-13): T1 light grey, T2 dark gunmetal, T3 black, T4 green (replaces red)
import sys; sys.path.insert(0, "/app")
import numpy as np, trimesh, bar
D = "/exports/designs/cortex_afus/v021_test"
m = trimesh.load(f"{D}/cortex_afus_v21_base.stl", process=False)
ub = np.load(f"{D}/.labels_base_u1.npy")          # 0 red,1 gun,2 lgrey,3 black
print(len(m.faces), len(ub))
nl = np.array([3, 1, 0, 2])[ub]
PAL = ["#9a9ea6", "#50545b", "#0b0c0f", "#39FF14"]
bar.write_painted_3mf(m, nl, PAL, f"{D}/cortex_afus_v21_base_green_u1.3mf", "cortex_afus_v21_base_green")
print({n: round(float((nl == i).mean()), 3) for i, n in enumerate(["lgrey", "gun", "black", "green"])})
