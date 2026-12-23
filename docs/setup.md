# Setting it up

## What you need
- **A Linux box with Docker** (Compose v2). Developed on Ubuntu 24.04 in a Proxmox VM.
- **An NVIDIA GPU** for the `render` service (Blender Cycles) and the optional mesh generators.
  - 24 GB (an RTX 3090) runs everything one at a time. `trellis` wants a whole 24 GB card.
  - Without a GPU, CAD, the mesh pipeline and slicing still work. Renders fall back to the CPU and are slow.
- **RAM:** 32 GB minimum, 64 GB comfortable. High-detail BAR builds peak around 18 GB in `studio`.
- **Disk:** about 30 GB for images, plus 15-30 GB for model weights if you use `gen3d` or `trellis`.
- **A printer** running Klipper + Moonraker on your LAN.
  - Built around the Snapmaker U1 (4 toolheads, 270 mm bed), so the slicer profiles are for it.
  - For another printer, export its OrcaSlicer profiles and run `slicer/flatten_profiles.py`.
- **An agent:**
  - [Claude Code](https://claude.com/claude-code) in a terminal in this folder. It reads `CLAUDE.md`.
  - Optionally a local OpenAI-compatible LLM (vLLM, llama.cpp, Ollama) for the Open WebUI chat. It needs a model with tool calling and vision.

## 1. Configure
```bash
cp .env.example .env
$EDITOR .env
git config core.hooksPath .githooks
```
Every host-specific value lives in `.env`: bind IP, URLs, LLM endpoint, passwords, printer address and the HF token. Nothing else in the repo should need editing for your network.

## 2. Build
Two images are reused by other services, so build them first:
```bash
docker compose build cad                                   # studio builds FROM ai3d/cad
docker compose --profile extra build blender               # render runs the ai3d/blender image
docker compose build                                       # studio, slicer, ...
docker compose --profile extra build                       # only if you want the optional services
```

## 3. Run
```bash
docker compose up -d            # cad, studio, render, slicer, files
docker compose ps
```
- Optional services: `docker compose --profile extra up -d <open-webui|blender|mcp|gen3d|trellis>`.
- `trellis` is pinned to `NVIDIA_VISIBLE_DEVICES: "1"` in `compose.yaml` (it was the second GPU). On a one-GPU machine, change it to `"0"`.

**Model weights:**
- `gen3d`: SDXL and Hunyuan3D 2.1 download into `./models` on first use.
- `trellis`: TRELLIS.2's DINOv3 image encoder is gated on Hugging Face. Request access with your HF account, then put a read token in `HF_TOKEN`.

## 4. Reach the web pages
Ports bind to `BIND_IP`:
- `3200`: files and the design viewer at `/files/_view/`.
- `3100`: Open WebUI.
- `3001`: Blender desktop.

To reach them from your other devices without opening them to the internet, use Tailscale:
```bash
tailscale serve --bg --set-path /files http://127.0.0.1:3200/files
tailscale serve --bg http://127.0.0.1:3100
tailscale serve --bg --https=8443 https+insecure://127.0.0.1:3001
tailscale serve status
```
Then set `PUBLIC_URL` to your tailnet name, so download links point there.

## 5. Connect the printer
- Set `PRINTER_URL` in `.env` (for a Snapmaker U1, `http://<printer-ip>`; Moonraker is on port 80).
- Check it with `tools/printer.sh status` and `tools/printer.sh filament`.
- **U1 camera:** in LAN mode a still is served at `/server/files/camera/monitor.jpg`, but only while the Snapmaker app is paired. It can go stale for hours, so check the timestamp.
- **Optional, chat agent uploads:** to let the Open WebUI agent upload directly:
  1. Set `MOONRAKER_URL`.
  2. Add `send_to_printer` to the slicer allowlist in `eval/servers.json`.
  3. Run `scripts/apply-owui-config.sh`.

## 6. Open WebUI (optional)
- The first account you create becomes admin.
- The agent's instructions and tool allowlists live in `system_prompt.md` and `eval/servers.json`.
- Push changes with `scripts/apply-owui-config.sh`. Open WebUI only reads its env vars on first boot.
- Test prompts headlessly with `eval/run.sh "a hook for my headphones"`.

## Host gotchas we hit
- **Snap Docker:**
  - `security_opt: no-new-privileges` breaks every `docker exec`, so it isn't used.
  - `--gpus` is unsupported. Use `runtime: nvidia` plus `/dev/nvidia-uvm` and `/dev/nvidia-uvm-tools` as devices (already in `compose.yaml`). Without them, CUDA init fails with error 999.
  - Snap Docker can't see the host's `/tmp`. Mount from `$HOME`.
- **After a reboot**, `/dev/nvidia-uvm` can be missing and the GPU services won't start. Fix it without sudo with `nvidia-modprobe -u -c=0`.
- **Blender 5.3 Cycles needs NVIDIA driver 580 or newer.** On older drivers it silently renders on the CPU. Check with `nvidia-smi` during a render.
- **Proxmox VMs:** set the CPU type to `host`. The default QEMU CPU has no AVX2, and Cycles crashes with SIGILL.
- **Slicer code** is baked into its image. Run `docker compose build slicer` after editing `slicer/server.py`.

## Keeping your fork clean
- `scripts/leak_scan.sh` runs before each commit and in CI.
  - It flags private and tailnet IPs, token formats, personal email addresses and `/home/<user>/` paths.
  - It also flags every value in your `.env`.
  - It also flags each line of a gitignored `.leak-patterns` file. Put your hostnames and usernames there.
- If you keep a private working tree with real designs, `scripts/export_public.sh` builds a public copy from an allowlist. Run `scripts/leak_scan.sh <dir>` on the result before pushing.
