#!/usr/bin/env bash
# Rebuild the BAR minis with 4-filament game colours, one after another; log each report.
cd "$(dirname "$0")/.."
out=exports/designs/.dev/recolor; mkdir -p $out
run() { echo "=== $1 $(date +%T)" >> $out/log.txt
  MCP_CALL_TIMEOUT=3000 eval/mcp.sh studio tweak_design "{\"name\":\"$1\",\"changes\":\"$2\"}" 2>&1 | grep -v "^\[image" | cut -c1-900 >> $out/log.txt; }
run armada_pawn '{\"colors\":4,\"color_accent\":\"auto\",\"color_ref\":\"auto\",\"color_style\":\"game\",\"voxel_mm\":0.15,\"min_feature\":1.0}'
run armada_commander '{\"colors\":4,\"color_accent\":\"auto\",\"color_ref\":\"auto\",\"color_style\":\"game\",\"voxel_mm\":0.15,\"min_feature\":1.0,\"height_mm\":75}'
run cortex_commander '{\"colors\":4,\"color_accent\":\"auto\",\"color_ref\":\"auto\",\"color_style\":\"game\",\"voxel_mm\":0.15,\"min_feature\":1.0}'
run cortex_goliath '{\"colors\":4,\"color_accent\":\"auto\",\"color_ref\":\"auto\",\"color_style\":\"game\",\"voxel_mm\":0.2,\"min_feature\":1.0}'
run bar_falcon '{\"colors\":4,\"color_accent\":\"auto\",\"color_ref\":\"auto\",\"color_style\":\"game\",\"voxel_mm\":0.15,\"min_feature\":1.0}'
run bar_advanced_fusion_reactor '{\"colors\":4,\"color_accent\":\"auto\",\"color_ref\":\"auto\",\"color_style\":\"game\",\"voxel_mm\":0.25,\"min_feature\":0.8,\"orb\":\"auto\"}'
run cortex_afus '{\"color_ref\":\"auto\",\"color_accent\":\"auto\"}'
echo "=== done $(date +%T)" >> $out/log.txt
