#!/usr/bin/env bash
# Run one agent eval prompt in a throwaway container on the stack's network.
set -euo pipefail
cd "$(dirname "$0")/.."
source <(grep -E '^(LLM_HOSTNAME|LLM_HOST_IP|LLM_BASE_URL|LLM_MODEL)=' .env)
docker run --rm --network ai3d_ai3d --add-host "${LLM_HOSTNAME}:${LLM_HOST_IP}" \
  -u 1000:1000 -v "$PWD:/repo" -e MAX_STEPS="${MAX_STEPS:-45}" -e LLM_BASE_URL="${LLM_BASE_URL}" -e LLM_MODEL="${LLM_MODEL:-}" \
  --entrypoint python ai3d/blender-mcp:2.3.1 /repo/eval/agent_eval.py "$@"
