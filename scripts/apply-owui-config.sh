#!/usr/bin/env bash
# Sync system_prompt.md and eval/servers.json into the running Open WebUI, then restart it.
set -euo pipefail
cd "$(dirname "$0")/.."
payload=$(mktemp)
trap 'rm -f "$payload"' EXIT
python3 - <<'PY' > "$payload"
import json
servers = json.load(open("eval/servers.json"))
meta = {"blender": ("Blender", "Live Blender scene (decorative/organic modelling)"),
        "cad": ("CAD", "build123d parametric CAD (functional parts)"),
        "slicer": ("Slicer", "Mesh checks and OrcaSlicer slicing for the Snapmaker U1")}
for k, (n, d) in meta.items():
    if k in servers: servers[k].update(name=n, description=d)
print(json.dumps({"system": open("system_prompt.md").read().strip(), "servers": servers}))
PY
docker compose exec -T open-webui sh -c 'cat > /tmp/apply.py' < scripts/apply_owui_config.py
docker compose exec -T open-webui python /tmp/apply.py < "$payload"
docker compose restart open-webui >/dev/null && echo "open-webui restarted"
