import sys, json, os, time
sys.path.insert(0, "/app")
import bar
r = json.load(open("/exports/designs/cortex_afus/v010/recipe.json"))
d = -59.0                                                     # rotate the disc layout: jack (329) -> 270 (back face)
ang = lambda a: round((a + d) % 360, 1)
ARM = dict(unit="armafus", core_joint="one",
           core_cable_mm=0, core_driver_mm=95.5, core_disc_t_mm=2.0, core_screw_circle_mm=83.5,
           core_screw_angles=",".join(str(ang(a)) for a in (314, 197.9, 83.7)), core_screw_hole_mm=2.0, core_post_mm=8.5,
           core_inner_wall_mm=2.5, core_jack_angle=ang(329), core_jack_z_mm=6.5, core_jack_mm=10, core_jack_notch_w_mm=12,
           core_jack_bay_w_mm=16, core_jack_bay_h_mm=22, core_switch_angle=ang(56), core_switch_w_mm=16,
           core_switch_reach_mm=14, core_switch_h_mm=17, core_platform_mm=14, core_platform_margin_mm=6,
           core_text="BEYOND|ALL|REASON", core_text_at="0,90,180", core_fill_mm=30)
r.update(ARM, colors=0)
tag = sys.argv[1] if len(sys.argv) > 1 else "arm1"
json.dump(ARM, open(f"/exports/designs/.dev/{tag}_params.json", "w"))
out = f"/exports/designs/.dev/{tag}"; os.makedirs(out, exist_ok=True)
t = time.time()
res = bar.build_miniature(r, out, "armafus")
print(round(time.time() - t), json.dumps({k: res.get(k) for k in ("size_mm", "watertight", "warnings", "core", "bodies")}, default=str)[:4000])
