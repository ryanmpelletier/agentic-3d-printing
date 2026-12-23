#!/usr/bin/env bash
# Run a python snippet in the studio image with studio/ on the path:  eval/bar_dev.sh script.py [args]
set -euo pipefail
cd "$(dirname "$0")/.."
docker run --rm -i -e KIT_DEBUG=${KIT_DEBUG:-} -u 1000:1000 -e HOME=/tmp -e MPLCONFIGDIR=/tmp/mpl --network ai3d_ai3d -v "$PWD/studio:/app:ro" -v "$PWD/exports:/exports" -v "$PWD/eval:/eval" \
  -w /app --entrypoint python ai3d/studio:1 "$@"
