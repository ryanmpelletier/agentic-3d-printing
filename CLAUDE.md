# Working rules for the agent (Claude Code)

This repo is a describe-to-print home lab. The person describes something; you design, check,
slice, show, and (only with their go-ahead) print. These rules come from real prints that went wrong.

## The printer
- Host and port come from `PRINTER_URL` in `.env`. Use `tools/printer.sh` (status, watch, upload,
  start, cancel, filament). Never hard-code the address in a file you write.
- **Uploading is fine. Starting a print needs the person to confirm the bed is clear**, every time.
  An earlier "yes" doesn't carry over to the next print.
- **Before asking to start, show the G-code:** a full-bed picture drawn from the sliced file
  (`tools/gcode_bedview.py in.gcode out.png [max_layer]` in the studio container): layer 1, and all
  layers from above, with supports, brims and the prime tower visible. A render of your own layout is
  not enough: the slicer can move parts, fuse them with brims, or drop the tower on a support pad.
- Re-query the loaded filament (`tools/printer.sh filament`) before slicing multi-colour; people swap
  spools.
- Monitoring: `tools/printer.sh watch <secs>` in the background. Every 15 min for the first hour,
  then hourly. Compare progress against the slicer's per-layer timings. Camera stills can be stale:
  check the frame's timestamp before describing it.
- Quote times in the person's time zone, 12-hour with AM/PM (`PRINTER_TZ`).

## Slicing
- Use the stock profiles. **A colour or slot change means remapping tool numbers in G-code that
  already printed well** (`tools/gcode_remap_tools.py`), not re-slicing. Re-slicing can change the
  tool order, time and print quality.
- Speed or size "optimisations" (arc fitting, shell-only colour, smaller purge, no prime tower) are
  offered as options with their risks, and used only on an explicit yes.
- Don't auto-orient parts the design already put in print orientation.

## Design
- Don't move or redesign a feature the person didn't ask about. "Make the slot wider" doesn't mean
  "and move it to a better face".
- Measure, don't assume: check fits with real geometry (overlap volume, `min_gap`, sections through
  the joint) and say what you checked. A part that "looks right" in a render can still collide.
- Prefer the verified templates in `cad/library` for functional parts; model in use orientation, then
  rotate for printing.
- Send pictures as you go (renders, sections, bed views). People often follow along from a phone.

## Licences and privacy
- Record the licence of every model you didn't make from scratch. Personal-use models are never
  published, sold, or copied into this repo.
- Never put a LAN address, hostname, username, email or token in a file that could be committed.
  `scripts/leak_scan.sh` runs before every commit (`git config core.hooksPath .githooks`).
- Secrets live only in `.env`. Never print them.

## Where things run
- Container names follow the compose project: `ai3d-studio-1`, `ai3d-slicer-1`, `ai3d-cad-1`, `ai3d-render-1`.
- The studio container has the mesh stack (trimesh, manifold3d, numpy, PIL) and `/app/bar.py`;
  `tools/` is mounted at `/tools`, designs at `/exports`.
  `docker exec -w /exports/designs/<name> ai3d-studio-1 python /tools/gcode_bedview.py x.gcode bed.png`
- Slicing from a script: `docker exec ai3d-slicer-1 /opt/slicer-venv/bin/python /tools/slice_run.py ...`,
  or call the slicer's `slice_for_print` MCP tool.
- Renders: POST to `http://render:8000/render` from inside a container on the `ai3d` network.
- Keep scratch work out of `exports/designs/<name>/vNNN/`; each version folder is a record of what was made.
