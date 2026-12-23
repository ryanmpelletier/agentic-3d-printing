#!/usr/bin/env bash
# Build the public repo (agentic-3d-printing) from this private working tree.
# Allowlist only: anything not named here stays private. Re-run to refresh; then scripts/leak_scan.sh on the output.
#   scripts/export_public.sh [DEST]   (default ~/workspace/agentic-3d-printing)
set -euo pipefail
SRC="$(cd "$(dirname "$0")/.." && pwd)"
DEST="${1:-$HOME/workspace/agentic-3d-printing}"
DEV="$SRC/exports/designs/.dev"
AFUS="$SRC/exports/designs/cortex_afus/makerworld"
mkdir -p "$DEST"
rm -rf "$DEST/examples" "$DEST/bar"   # regenerated below
R() { rsync -a --exclude '__pycache__' --exclude '*.bak*' --exclude '*.log' --exclude '*.pyc' "$@"; }

# --- the stack
R "$SRC/compose.yaml" "$SRC/Dockerfile" "$SRC/system_prompt.md" "$DEST/"
for d in blender cad files gen3d mcp render slicer studio trellis; do R "$SRC/$d" "$DEST/"; done
mkdir -p "$DEST/scripts"; R "$SRC/scripts/apply-owui-config.sh" "$SRC/scripts/apply_owui_config.py" \
  "$SRC/scripts/export_public.sh" "$SRC/scripts/leak_scan.sh" "$DEST/scripts/"
# eval harness: code and config only (no run transcripts, screenshots or reference images)
mkdir -p "$DEST/eval"
R --include '*.py' --include '*.sh' --include '*.js' --include 'servers.json' --include 'prompts.txt' \
  --exclude 'system_prompt.prev.md' --exclude '*/' --exclude '*' "$SRC/eval/" "$DEST/eval/"

# --- agent-side tools (Claude Code)
mkdir -p "$DEST/tools"
R "$SRC/tools/" "$DEST/tools/"

# --- BAR prints: one folder per unit (CC BY-SA 4.0 remixes only)
EX="$DEST/bar/cortex-advanced-fusion-reactor"; mkdir -p "$EX/3in" "$EX/6in" "$EX/images" "$EX/dev-log"
R "$AFUS/CREDITS.txt" "$EX/"
for sz in 3in 6in; do for part in base arch; do
  R "$AFUS/files/bar_fusion_lamp_${sz}_${part}.stl" "$EX/$sz/$part.stl"
  R "$AFUS/files/bar_fusion_lamp_${sz}_${part}_painted.3mf" "$EX/$sz/${part}_painted.3mf"
done; done
R "$AFUS/images/" "$EX/images/"
mkdir -p "$EX/photos"; R "$AFUS/photos/" "$EX/photos/"   # metadata-stripped, faces blurred
# dev log: every top-level .py/.json in .dev except other projects (personal-use licences) and the tools above
R --exclude 'box_*' --exclude 'vader_*' --exclude 'hen_*' --exclude 'photo_*' --exclude 'gear_spinner*' \
  --exclude 'bar_likeness.py' --exclude 'sdxl_try.py' --exclude 'judge_call.py' \
  --exclude 'gcode_*' --exclude 'remap_gcode_slots.py' --exclude 'split_black.py' --exclude 'tower_check.py' \
  --exclude 'slice_run.py' --exclude 'bambu3mf_to_painted.py' --exclude 'zsplit.py' \
  --include '*.py' --include '*.json' --exclude '*/' --exclude '*' "$DEV/" "$EX/dev-log/"

# --- repo-only files kept in scripts/public/ (README, CLAUDE.md, .env.example, docs, CI)
R "$SRC/scripts/public/" "$DEST/"
echo "exported to $DEST: $(find "$DEST" -type f -not -path '*/.git/*' | wc -l) files, $(du -sh --exclude .git "$DEST" | cut -f1)"
