# usage: run.py <3mf> <tag> <json process overrides> <colors>
import sys, json, os, shutil, asyncio, subprocess
src, tag, mods, colors = sys.argv[1], sys.argv[2], json.loads(sys.argv[3]), sys.argv[4]
pd = f"/tmp/prof_{tag}"; shutil.rmtree(pd, ignore_errors=True); shutil.copytree("/profiles", pd)
p = f"{pd}/process/0.20 Standard @Snapmaker U1 (0.4 nozzle).json"; d = json.load(open(p)); d.update(mods); json.dump(d, open(p, "w"))
os.environ["PROFILES_DIR"] = pd
dst = os.path.join(os.path.dirname(src), f"{tag}.3mf"); 
if os.path.abspath(src) != os.path.abspath(dst): shutil.copy(src, dst)
sys.path.insert(0, "/opt/slicer"); os.chdir("/opt/slicer"); import server
r = json.loads(asyncio.run(server.slice_for_print(dst, supports='auto', auto_orient=False, filament_colors=colors)))
g = dst.replace(".3mf", ".gcode")
hdr = subprocess.run(f"grep -E '^; (filament used \\[g\\]|estimated printing time \\(normal|total filament change|mmu_segmented_region_max_width|enable_arc_fitting|flush_volumes_matrix) =' '{g}' | cut -c1-120; wc -l < '{g}'; ls -la '{g}' | awk '{{print $5}}'", shell=True, capture_output=True, text=True).stdout
print(tag, r.get('print_time'), r.get('filament_g'), r.get('tool_changes'), r.get('slicer_warnings')); print(hdr)
