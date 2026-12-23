#!/usr/bin/env bash
cd "$(dirname "$0")/.."
out=exports/designs/.dev/genbatch; mkdir -p $out
g() { echo "=== $1 $(date +%T)" >> $out/log.txt
  MCP_CALL_TIMEOUT=3000 eval/mcp.sh studio generate_model "$2" 2>&1 | grep -v "^\[image" | cut -c1-700 >> $out/log.txt; }
g owl '{"prompt":"a cute owl with big round eyes perched on a branch","name":"owl_color","height_mm":80,"colors":4,"engine":"trellis"}'
g dragon '{"prompt":"small friendly dragon","name":"dragon_color","height_mm":80,"colors":4,"engine":"trellis"}'
g fox '{"prompt":"red fox sitting","name":"fox_color","height_mm":70,"colors":4,"engine":"trellis"}'
g armcom_img '{"image":"designs/.dev/ref_armcom.png","name":"trellis_armcom","height_mm":75,"colors":4,"engine":"trellis"}'
g corgol_img '{"image":"designs/.dev/ref_corgol.png","name":"trellis_corgol","height_mm":40,"colors":4,"engine":"trellis"}'
echo "=== done $(date +%T)" >> $out/log.txt
