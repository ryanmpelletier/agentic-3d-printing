# 6" arch v5: stretch the two straight cable runs by RAISE total (seat gauge: lip-to-ball-top 158 -> raise = 158 + 1.5 - 147)
import json, os, numpy as np, trimesh
K = 78.2 / 40.1; RAISE = float(os.environ.get("RAISE", 12.5)); L = RAISE / 2
a = trimesh.load("/exports/designs/.dev/c6_arch_slots_assembled.stl"); a.apply_translation([0, 0, -28])   # paint frame (no platform)
cuts = [(82.0 - 14) * K, (101.5 - 14) * K]
v = a.vertices.copy()
for z in cuts:
    tri = a.vertices[a.faces][:, :, 2]; st = (tri.min(1) < z) & (tri.max(1) > z)
    print(f"cut {z:.1f}: {st.sum()} faces straddle, max |nz| {np.abs(a.face_normals[st, 2]).max():.3f}")
    v[a.vertices[:, 2] > z, 2] += L
out = trimesh.Trimesh(v, a.faces, process=False)
print("z", np.round(out.bounds[:, 2], 2), "watertight", out.is_watertight, "vol", round(out.volume / 1000, 2))
out.export("/exports/designs/.dev/c6_arch5_assembled.stl")
P = json.load(open("/exports/designs/.dev/c6_arch_panels.json"))
for p in P:
    z = p["c"][2] - 28; p["c"][2] = z + sum(L for c in cuts if z > c)
json.dump(P, open("/exports/designs/.dev/c6_arch5_panels.json", "w")); json.dump({"cuts": cuts, "L": L}, open("/exports/designs/.dev/c6_arch5_raise.json", "w"))
print("panel z", sorted(round(p["c"][2], 1) for p in P))
