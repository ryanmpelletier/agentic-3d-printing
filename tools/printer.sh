#!/usr/bin/env bash
# Moonraker helper for the agent (Claude Code) side of the stack. Reads PRINTER_URL from .env.
#   tools/printer.sh status                 one-line status (state, layer, %, time, filament), local time
#   tools/printer.sh watch <secs>           wait up to <secs> (returns early when the print stops), save camera frames, print status
#   tools/printer.sh upload <file.gcode>    upload only (never starts a print)
#   tools/printer.sh start <name.gcode>     start a print: ONLY after a person confirms the bed is clear
#   tools/printer.sh cancel
#   tools/printer.sh filament               loaded filament colours per slot
# Env: PRINTER_TZ (default America/New_York), CAM_DIR (default ./exports/print/cam), CAM_PATH (default /server/files/camera/monitor.jpg)
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
[ -n "${PRINTER_URL:-}" ] || PRINTER_URL="$(grep -E '^PRINTER_URL=' "$root/.env" 2>/dev/null | cut -d= -f2- || true)"
[ -n "${PRINTER_URL:-}" ] || { echo "PRINTER_URL is not set (add it to .env)" >&2; exit 2; }
P="${PRINTER_URL%/}"; TZ_OUT="${PRINTER_TZ:-America/New_York}"
CAM_DIR="${CAM_DIR:-$root/exports/print/cam}"; CAM_PATH="${CAM_PATH:-/server/files/camera/monitor.jpg}"

st() { curl -s -m 10 "$P/printer/objects/query?print_stats&virtual_sdcard" | python3 -c "
import json,sys; r=json.load(sys.stdin)['result']['status']; p=r['print_stats']; v=r['virtual_sdcard']
i=p.get('info') or {}
print(p['state'], f\"layer {i.get('current_layer')}/{i.get('total_layer')}\", f\"{v['progress']*100:.0f}%\", f\"{p['print_duration']/60:.0f} min printing\", f\"{p['filament_used']/1000:.1f} m\", p.get('filename',''))" 2>/dev/null; }
now() { TZ="$TZ_OUT" date '+%-I:%M %p %Z'; }

case "${1:-status}" in
  status) echo "$(now) $(st)";;
  watch)
    end=$((SECONDS + ${2:?seconds}))
    while [ $SECONDS -lt $end ]; do case "$(st)" in printing*|"") sleep 60;; *) break;; esac; done
    mkdir -p "$CAM_DIR"; for k in 1 2 3; do curl -s -m 15 -o "$CAM_DIR/cam_$k.jpg" "$P$CAM_PATH" || true; sleep 3; done
    echo "$(now) $(st)";;
  upload) curl -sf -F root=gcodes -F "file=@${2:?file}" "$P/server/files/upload" >/dev/null && echo "uploaded $(basename "$2") ($(stat -c %s "$2") bytes)";;
  start) curl -sf -X POST "$P/printer/print/start?filename=$(python3 -c 'import sys,urllib.parse;print(urllib.parse.quote(sys.argv[1]))' "${2:?name}")" >/dev/null && echo "started $2";;
  cancel) curl -sf -X POST "$P/printer/print/cancel" >/dev/null && echo cancelled;;
  filament) curl -s -m 10 "$P/printer/objects/query?print_task_config" | python3 -c "
import json,sys; c=json.load(sys.stdin)['result']['status']['print_task_config']
for i,x in enumerate(c.get('filament_color_rgba',[])): print(f'slot {i+1}: #{x[:6]}', (c.get('filament_type') or ['']*4)[i] if c.get('filament_type') else '')";;
  *) sed -n '2,10p' "$0"; exit 2;;
esac
