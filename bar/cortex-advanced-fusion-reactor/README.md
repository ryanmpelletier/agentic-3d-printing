# Cortex Advanced Fusion Reactor lamp

A desk lamp made from the Cortex **Advanced Fusion Reactor** in *Beyond All Reason*: a glowing globe
sits in the reactor's bowl under the arch. Four colours, no painting. Two sizes, for a **3"** or a
**6"** globe.

![The 6" and 3" lamps](photos/lamps_3in_and_6in.jpg)

## How can I build this myself?

### 1. Check your printer
| | 3" lamp | 6" lamp |
|---|---|---|
| Biggest part | 145 x 144 x 79 mm (base) | 265 x 259 x 126 mm (base) |
| Bed you need | about **220 x 220 mm** or bigger (room for a prime tower) | **270 x 270 mm**. Too big for 256 mm beds |
| Print time on a 4-toolhead printer | base ~18 h, arch ~4 h | base ~51 h, arch ~12 h |

**Colour:** the painted files need a printer that can do **4 filaments**.
- **A tool changer** is the easy way: Snapmaker U1 (what this was printed on), Prusa XL, or similar.
- **A single nozzle with a filament changer** also works (Bambu AMS, Prusa MMU3, and so on).
  - The 3" base has about 700 colour changes and the 6" about 1,200.
  - Expect much longer prints and a lot of purge waste.
- **One colour:** print the plain STLs and paint them, or print each part in a single colour you like.

### 2. Buy the parts
| | 3" lamp | 6" lamp |
|---|---|---|
| Globe lamp kit | [3" kit](https://www.amazon.com/dp/B087CM5GPN) | [6" kit](https://www.amazon.com/dp/B0BXCJC4WS) |
| Screws, switch, DC jack | come with the kit | come with the kit |

**Filament (PLA).** These totals include purge and the prime tower on a tool changer. A single-nozzle changer purges more.

| Slot | Colour | Used for | 3" | 6" |
|---|---|---|---|---|
| 1 | Red (any accent colour works) | bowl rim, buttress panels, crown | 40 g | 135 g |
| 2 | Dark grey / gunmetal | buttresses, top blocks, arch body | 105 g | 445 g |
| 3 | Light grey / silver | cable towers, pipe rails, lettering, arch panels | 45 g | 130 g |
| 4 | Black | bowl, platform, engraved details | 150 g | 445 g |

### 3. Pick your files
| Size | STL (any printer, one colour per part) | 4-colour files (Bambu Studio, OrcaSlicer, PrusaSlicer) |
|---|---|---|
| 3" | [base.stl](3in/base.stl) · [arch.stl](3in/arch.stl) | [base_painted.3mf](3in/base_painted.3mf) · [arch_painted.3mf](3in/arch_painted.3mf) |
| 6" | [base.stl](6in/base.stl) · [arch.stl](6in/arch.stl) | [base_painted.3mf](6in/base_painted.3mf) · [arch_painted.3mf](6in/arch_painted.3mf) |

Each link opens the file on GitHub (with a 3D preview where GitHub can show one). Use the download button at the top right to save it.

Have a Snapmaker U1? The exact sliced projects that were printed are attached to the
[GitHub release](https://github.com/ryanmpelletier/agentic-3d-printing/releases), ready to print.

### 4. Slice
- PLA, 0.4 mm nozzle, **0.2 mm layers**, 2 walls, 15% infill.
- **Tree supports (auto), 30° threshold, on the build plate only.**
- Prime/wipe tower on.
- **Don't auto-orient.** The parts are already in print orientation.
- When the slicer asks, map the colours to your filaments in the slot order above.
- **6" base:** it fills the bed.
  - Turn the brim off and centre the model.
  - Put the prime tower in a free back corner.
  - Check layer 1 in the preview: the supports reach almost to the bed edge, so make sure the tower doesn't land on them.

### 5. Assemble
> [!CAUTION]
> Building the lamp means opening the plasma ball, which the manufacturer says not to do ("risk of electric shock, do not open").
> Keep it **unplugged** the whole time it's open, **don't touch any exposed wire**, and only plug it in once it's fully closed up. You do this at your own risk.

**3":** follow the photo guide: **[Moving a 3" plasma ball into the printed base](3in-plasma-ball-guide.md)**.

**6":**
1. Remove the supports. The arch has supports inside its hoop, so take them out slowly.
2. Take the kit's square tray out of its stock base. Drop it into the recess underneath the printed base, and screw it to the four corner bosses with the kit's screws.
3. The plug goes through the hole in the front "X" hose box. The switch is reached through the pocket underneath.
4. Seat the globe in the bowl, then press the arch's pegs into the base.

![Four lamps lit: three 3" in different colours and a 6"](photos/lamps_lit_group.jpg)

## Credits and licence
- Original model "Advanced Fusion Reactor" (Cortex) by **Cremuss**, from
  [Beyond All Reason](https://github.com/beyond-all-reason/Beyond-All-Reason), CC BY-SA 4.0.
- Colours and panel details are traced from the Cortex texture by **Zagupi**. The 3" lettering uses Orbitron (SIL OFL).
- These files are a remix, shared under **CC BY-SA 4.0**. If you remix them, keep the credits and use the same licence. Full details are in [CREDITS.txt](CREDITS.txt).
- Fan-made. Not affiliated with or endorsed by Beyond All Reason.

## How it was made
An AI agent designed this lamp with the tools in this repo, over about 26 versions. The steps:
1. **The game model:** `studio/bar.py` pulled the game model and turned it into a watertight solid.
2. **The lamp fit:** `studio/lamp_kit.py` fitted it to the measured lamp kit. That covers the hollow body, the globe seat, the screw bosses, the jack hole and the switch pocket.
3. **Colour:** each panel was painted with its colour from the game texture, and the black panel lines were engraved.
4. **Checks before printing:** every fit was checked as real geometry first.

[`dev-log/`](dev-log/) has the raw scripts from that process, kept as they were. You don't need them to print the lamp.
