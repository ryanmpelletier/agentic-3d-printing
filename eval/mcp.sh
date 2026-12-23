#!/usr/bin/env bash
# Call one MCP tool on the stack:  eval/mcp.sh <blender|cad|slicer> [tool] [json-args] [--b64]
set -euo pipefail
cd "$(dirname "$0")/.."
url=$(python3 -c "import json,sys;print(json.load(open('eval/servers.json'))[sys.argv[1]]['url'])" "$1"); shift
docker run --rm -i -e MCP_CALL_TIMEOUT --network ai3d_ai3d -u 1000:1000 -v "$PWD/eval:/eval:ro" \
  --entrypoint python ai3d/blender-mcp:2.3.1 /eval/mcpcall.py "$url" "$@"
