# Cortex AFUS for a 6" ball on the square 123.8 mm tray (user measurements 2026-12-02)
import sys, json, os, time
sys.path.insert(0, "/app")
import bar
tag = sys.argv[1] if len(sys.argv) > 1 else "c6a"
r = json.load(open("/exports/designs/cortex_afus/v010/recipe.json"))
C6 = dict(core_ball_mm=152.4, core_neck_mm=64.0, core_neck_len_mm=45.0, core_clearance_mm=2.0,
          core_cable_mm=0, core_plate_mm=124.2, core_plate_angle=330, core_driver_mm=124.2, core_disc_t_mm=6.0,
          core_screws=4, core_screw_circle_mm=131.52, core_screw_angles="15,105,195,285", core_screw_hole_mm=2.5,
          core_screw_boss_mm=9.0, core_post_mm=13.5, core_inner_wall_mm=2.5,
          core_jack_angle=330, core_jack_z_mm=13.6, core_jack_mm=14.0, core_jack_notch_w_mm=16, core_jack_bay_w_mm=26, core_jack_bay_h_mm=28,
          core_switch_angle=240, core_switch_w_mm=30, core_switch_reach_mm=20, core_switch_h_mm=20,
          core_socket_depth_mm=10, core_socket_peg_mm=6.0, core_rib_mm=1.4, core_rib_pitch_mm=5.2,
          core_text="BEYOND|ALL|REASON", core_text_at="hoses", core_text_cap_mm=12.0, core_text_depth_mm=1.2,
          core_platform_mm=28, core_platform_margin_mm=4, kit_voxel_mm=0.5)
C6.update(json.loads(sys.argv[2]) if len(sys.argv) > 2 else {})
r.update(C6, colors=0)
out = f"/exports/designs/.dev/{tag}"; os.makedirs(out, exist_ok=True)
json.dump(C6, open(f"{out}/params.json", "w"))
t = time.time()
res = bar.build_miniature(r, out, "afus")
print(round(time.time() - t), json.dumps({k: res.get(k) for k in ("size_mm", "watertight", "warnings", "core")}, default=str)[:4000])
