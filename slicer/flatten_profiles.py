"""Flatten OrcaSlicer vendor presets (resolve `inherits`) into standalone JSON
files that `orca-slicer --load-settings/--load-filaments` accepts.

usage: python flatten_profiles.py <profiles_root> <out_dir>
"""
import json, os, sys

root, out = sys.argv[1], sys.argv[2]
VENDORS = ["Snapmaker", "OrcaFilamentLibrary"]
WANT = {
    "machine": ["Snapmaker U1 (0.4 nozzle)"],
    "process": [
        "0.20 Standard @Snapmaker U1 (0.4 nozzle)",
        "0.20 Strength @Snapmaker U1 (0.4 nozzle)",
        "0.16 Optimal @Snapmaker U1 (0.4 nozzle)",
        "0.12 Fine @Snapmaker U1 (0.4 nozzle)",
        "0.24 Draft @Snapmaker U1 (0.4 nozzle)",
    ],
    "filament": [
        "Generic PLA @U1 0.4 nozzle",
        "Generic PETG @U1 0.4 nozzle",
        "Generic TPU @U1 0.4 nozzle",
        "Generic PLA Silk @U1 0.4 nozzle",
    ],
}

index = {}  # (kind, name) -> data   (first vendor wins)
for vendor in VENDORS:
    for kind in ("machine", "process", "filament"):
        d = os.path.join(root, vendor, kind)
        if not os.path.isdir(d):
            continue
        for dirpath, _, files in os.walk(d):
            for f in files:
                if f.endswith(".json"):
                    data = json.load(open(os.path.join(dirpath, f)))
                    index.setdefault((kind, data.get("name", f[:-5])), data)


def resolve(kind, name, depth=0):
    if depth > 20:
        raise RuntimeError(f"inherits loop at {name}")
    data = index.get((kind, name))
    if data is None:
        raise KeyError(f"{kind} preset not found: {name}")
    parent = data.get("inherits")
    merged = resolve(kind, parent, depth + 1) if parent else {}
    merged.update({k: v for k, v in data.items() if k != "inherits"})
    return merged


os.makedirs(out, exist_ok=True)
for kind, names in WANT.items():
    for name in names:
        flat = resolve(kind, name)
        flat.update({"name": name, "type": kind, "from": "User", "is_custom_defined": "1"})
        flat.pop("instantiation", None)
        if kind == "process":
            # The U1 filament presets only define temps for the smooth PEI
            # ("High Temp Plate"); the CLI otherwise defaults to Cool Plate and aborts.
            flat["curr_bed_type"] = "High Temp Plate"
        path = os.path.join(out, kind, name + ".json")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        json.dump(flat, open(path, "w"), indent=1)
        print(f"{kind:8s} {name}  ({len(flat)} keys)")
