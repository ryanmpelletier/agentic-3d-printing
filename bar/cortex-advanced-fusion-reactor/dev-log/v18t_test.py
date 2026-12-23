import sys, json, os, time
sys.path.insert(0, "/app")
import bar
r = json.load(open("/exports/designs/cortex_afus/v010/recipe.json"))
V13 = dict(core_cable_mm=0, core_driver_mm=95.5, core_disc_t_mm=2.0, core_screw_circle_mm=83.5,
           core_screw_angles="314,197.9,83.7", core_screw_hole_mm=2.0, core_post_mm=8.5, core_inner_wall_mm=2.5,
           core_jack_angle=329, core_jack_z_mm=6.5, core_jack_mm=10, core_jack_notch_w_mm=12, core_jack_bay_w_mm=16, core_jack_bay_h_mm=22, core_socket_depth_mm=10, core_rib_mm=0.7, core_rib_pitch_mm=2.6, core_text="BEYOND|ALL|REASON", core_text_at="hoses",
           core_switch_angle=56, core_switch_w_mm=16, core_switch_reach_mm=14, core_switch_h_mm=17,
           core_platform_mm=14, core_platform_margin_mm=6)
V13.update(json.loads(os.environ.get("EXTRA", "{}"))); r.update(V13, colors=4)
json.dump(V13, open(os.environ.get("OUTDIR", "/exports/designs/.dev/v17c") + "_params.json", "w"))
out = os.environ.get("OUTDIR", "/exports/designs/.dev/v17c"); os.makedirs(out, exist_ok=True)
t = time.time()
res = bar.build_miniature(r, out, "afus")
print(round(time.time() - t), json.dumps({k: res.get(k) for k in ("size_mm", "watertight", "warnings", "color")}, default=str)[:3000])
