# agentic-3d-printing

Describe a thing in plain words and an AI agent designs it, checks its own work with renders and
printability checks, slices it for your printer, shows you exactly what the G-code will print,
and (with your go-ahead) sends it to the printer and watches it.

This repo is a working home lab setup, not a product. It runs on one Linux box with Docker and an
NVIDIA GPU, a Klipper/Moonraker printer on the LAN (built around a **Snapmaker U1**, 4 toolheads), and
an agent: **Claude Code** in a terminal (the main way it's used today), or a local LLM through
Open WebUI using the same tools over MCP.

![Made with it: a 4-colour Beyond All Reason fusion reactor desk lamp](bar/cortex-advanced-fusion-reactor/photos/lamps_3in_and_6in.jpg)

## What the agent can do
- **Parametric CAD** (build123d) for functional parts, starting from a verified template library
  (`cad/library`: hooks, clips, boxes, knobs, brackets, vase).
- **Mesh work** (manifold3d, trimesh): booleans, hollowing, clearance and overlap checks,
  sections, per-face multi-colour painting into Orca-compatible 3MFs.
- **Versioned designs** (`studio`): every change is a new `vNNN/` with source, STL, previews and
  G-code; tweak by parameter; a three.js viewer to compare versions and cut sections.
- **Photo-style previews** (`render`): headless Blender Cycles on the GPU.
- **Slicing** (`slicer`): OrcaSlicer CLI with flattened Snapmaker U1 profiles; reports time,
  grams per toolhead and tool-change count.
- **G-code checks** (`tools/`): a full-bed picture drawn from the real G-code (supports, brims,
  prime tower), tool/slot remapping of proven G-code, prime-tower clearance checks.
- **Printer control** (`tools/printer.sh`): upload, start (only after a human confirms the bed is
  clear), cancel, status and camera stills over Moonraker.
- Optional, GPU-heavy: text/image-to-mesh (`gen3d`: SDXL + Hunyuan3D 2.1; `trellis`: TRELLIS.2 with
  a DINOv3 "which attempt looks most like the reference" judge).
- **Game models** (`studio/bar.py`): pulls unit models from the open-source RTS
  [Beyond All Reason](https://github.com/beyond-all-reason/Beyond-All-Reason), poses them, makes
  them printable and paints them from the game textures. Check each model's licence: many BAR
  models are for personal printing only.

## How it works
The agent runs the whole loop. You stay in charge of the two steps that matter: saying what you want, and saying the bed is clear.

```mermaid
flowchart LR
    you(["🧑 You<br/>describe it"]):::human
    design["✏️ Design<br/>CAD or mesh"]
    check{"🔍 Check<br/>renders, fits,<br/>overlaps"}
    slice["🧮 Slice<br/>OrcaSlicer"]
    show["🗺️ Show the bed<br/>drawn from the G-code"]
    ok(["🧑 You<br/>bed is clear, go"]):::human
    print["🖨️ Print"]
    watch["📷 Watch<br/>status and camera"]

    you --> design --> check
    check -- "not right" --> design
    check -- "looks good" --> slice --> show --> ok --> print --> watch
    watch -. "tweak and reprint" .-> design

    classDef human fill:#ffe9a8,stroke:#c99a00,color:#3a2a00
    classDef step fill:#e8f1ff,stroke:#3b82f6,color:#0b2545
    class design,check,slice,show,print,watch step
```

## Architecture
```mermaid
flowchart TB
    subgraph you_side["You"]
        phone["📱 Phone or laptop<br/>(over Tailscale)"]
    end

    subgraph agents["Agent: pick one"]
        cc["🤖 Claude Code<br/>terminal · reads CLAUDE.md"]
        owui["💬 Open WebUI + local LLM<br/>(optional)"]
    end

    subgraph docker["🐳 Docker host (Linux, GPU)"]
        direction LR
        cad["🧱 cad<br/>build123d sandbox"]
        studio["🗂️ studio<br/>versioned designs ·<br/>BAR pipeline · paint"]
        render["🎨 render<br/>Blender Cycles · GPU"]
        slicer["🧮 slicer<br/>OrcaSlicer CLI ·<br/>U1 profiles"]
        files["🌐 files<br/>3D viewer · downloads"]
        gen["✨ gen3d · trellis<br/>text/image → mesh<br/>(optional, GPU)"]
        exports[("📁 ./exports<br/>every design version")]
        cad & studio & render & slicer & gen --- exports
        files -. "read-only" .- exports
    end

    subgraph lan["🏠 Your LAN"]
        printer["🖨️ Printer<br/>Klipper + Moonraker<br/>(Snapmaker U1)"]
    end

    phone --> cc & owui
    phone -- "view and download" --> files
    cc -- "docker exec · tools/" --> docker
    owui -- "MCP tools" --> docker
    cc -- "tools/printer.sh<br/>upload · start · watch" --> printer

    classDef svc fill:#e8f1ff,stroke:#3b82f6,color:#0b2545
    classDef opt fill:#f3e8ff,stroke:#9333ea,color:#2e1065,stroke-dasharray: 4 3
    classDef agent fill:#dcfce7,stroke:#16a34a,color:#052e16
    classDef hw fill:#ffe9a8,stroke:#c99a00,color:#3a2a00
    class cad,studio,render,slicer,files svc
    class gen,owui opt
    class cc agent
    class printer,phone hw
    class exports svc
    style docker fill:#f8fafc,stroke:#64748b
    style agents fill:#f8fafc,stroke:#64748b
    style lan fill:#fffbeb,stroke:#c99a00
    style you_side fill:#fffbeb,stroke:#c99a00
```

Each service:
- runs as non-root with `cap_drop: ALL` and a read-only root filesystem;
- can only write to `./exports`.

Web ports bind to `BIND_IP` (default `127.0.0.1`). Expose them with `tailscale serve` or your own reverse proxy, never to the open internet. Every host-specific value (addresses, passwords, tokens) lives in `.env`.

## Quick start
See [docs/setup.md](docs/setup.md) for the details and gotchas.
```bash
git clone https://github.com/ryanmpelletier/agentic-3d-printing && cd agentic-3d-printing
cp .env.example .env          # fill it in; .env is gitignored
git config core.hooksPath .githooks   # leak scan before every commit
docker compose build
docker compose up -d          # cad, studio, render, slicer, files
# optional GPU / chat services:
docker compose --profile extra up -d open-webui blender mcp gen3d trellis
```
Then open Claude Code in this folder (it reads [CLAUDE.md](CLAUDE.md)) and ask for something:
"a wall hook for a 26 mm rod", "make this STL print in 4 colours", "slice it and show me the bed".

## Layout
| Path | What |
|---|---|
| `compose.yaml`, `Dockerfile`, `*/Dockerfile` | the services |
| `.env.example` | every host-specific setting (copy to `.env`) |
| `CLAUDE.md` | working rules for the Claude Code agent |
| `system_prompt.md`, `eval/servers.json` | the Open WebUI agent's prompt and tool allowlists (push with `scripts/apply-owui-config.sh`) |
| `studio/` | design studio MCP server, BAR pipeline (`bar.py`), lamp kits (`lamp_kit.py`), squad plates |
| `slicer/` | OrcaSlicer MCP server and U1 profiles (`flatten_profiles.py` regenerates them) |
| `render/`, `gen3d/`, `trellis/`, `cad/`, `files/`, `mcp/`, `blender/` | the other services |
| `tools/` | agent-side helpers: G-code bed view, slot remap, tower check, printer control |
| `eval/` | headless replica of the chat agent for testing prompts, plus check scripts |
| `bar/` | Beyond All Reason prints, one folder per unit, with build guides |
| `scripts/leak_scan.sh` | blocks LAN addresses, tokens, emails and `.env` values from commits |

Not included: AI model weights for the optional `gen3d`/`trellis` services (they download on first use into `./models`, ~30 GB) and `exports/` (your own designs).

## Made with it: Beyond All Reason prints
[`bar/`](bar/) has printable models from the open-source RTS Beyond All Reason, one folder per unit.
Each folder has a plain "How can I build this myself?" guide covering your printer, the parts to buy, the files, slicer settings and assembly.

The first one is the [Cortex Advanced Fusion Reactor lamp](bar/cortex-advanced-fusion-reactor/): a 4-colour desk lamp for a 3" or 6" glowing globe.

## Licences
- Code in this repo: MIT ([LICENSE](LICENSE)).
- `bar/` models: CC BY-SA 4.0 remixes of Beyond All Reason models; credits in each unit's folder.
- `studio/fonts/Orbitron*`: SIL Open Font License (`OFL-Orbitron.txt`).
- `slicer/profiles`: derived from OrcaSlicer's Snapmaker U1 profiles (AGPL-3.0, OrcaSlicer project).
- Models fetched by `studio/bar.py` keep their own licences, recorded per design.

Fan-made; not affiliated with Beyond All Reason, Snapmaker, or Anthropic.
