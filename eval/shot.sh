#!/usr/bin/env bash
# Screenshot a page of the files/viewer service:  eval/shot.sh "_view/?d=name&v=2" out.png [width] [height] [js-to-run]
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p eval/shots
docker run --rm --network ai3d_ai3d -u 1000:1000 -e HOME=/tmp -v "$PWD/eval:/eval" -w /eval \
  mcr.microsoft.com/playwright:v1.48.0-jammy node /eval/shot.js "http://files:8080/files/$1" "/eval/shots/$2" "${3:-1400}" "${4:-860}" "${5:-}"
