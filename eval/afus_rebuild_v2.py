import sys; sys.path.insert(0,"/app"); import bar, json
r=bar.build_miniature({"unit":"corafus","width_mm":140,"min_feature":0.8,"voxel_mm":0.2,"colors":4},"/exports/designs/.dev/afus_v2fix","cortex_afus_v2")
print(r["size_mm"], r["watertight"])
