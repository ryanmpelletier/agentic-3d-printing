#!/usr/bin/env bash
# Run every prompt in eval/prompts.txt sequentially (the CAD/Blender sessions are shared,
# so never run evals in parallel). Summary lines go to eval/runs/batch_<time>.txt
set -uo pipefail
cd "$(dirname "$0")/.."
summary="eval/runs/batch_$(date +%m%d_%H%M%S).txt"
while IFS= read -r prompt; do
  [ -z "$prompt" ] && continue
  start=$(date +%s)
  out=$(./eval/run.sh "$prompt" 2>&1)
  dur=$(( $(date +%s) - start ))
  errs=$(grep -c '\] ERR ' <<<"$out")
  status=$(grep -q '=== FINAL' <<<"$out" && echo done || echo INCOMPLETE)
  sliced=$(grep -q 'SLICED OK' <<<"$out" && echo sliced || echo NOT-sliced)
  dir=$(grep -o '/repo/eval/runs/[^ ]*' <<<"$out" | tail -1)
  printf '%-10s %-10s %4ss errs=%-2s %s | %s\n' "$status" "$sliced" "$dur" "$errs" "${dir#/repo/}" "$prompt" | tee -a "$summary"
done < "${1:-eval/prompts.txt}"
echo "summary: $summary"
