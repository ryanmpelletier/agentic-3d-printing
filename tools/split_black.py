# Split one tool's filament across two slots by height, in already-sliced G-code.
# Before the split point, tool tokens 1<->2 are swapped (black T2 -> T1 = slot 2; the unused T1 start-up lines go to T2).
# From the split point on, nothing changes (black stays T2 = slot 3). Split point = the preheat line of the first
# change back to T2 after layer SPLIT_LAYER, so the handoff happens during a normal tool change.
# usage: split_black.py <src> <dst> <split_layer> <colours e.g. #E2DEDB;#080A0D;#000000;#39FF14>
import re, sys
src, dst, split_layer, cols = sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4]
lines = open(src).read().split("\n")
lc = [i for i, l in enumerate(lines) if l.startswith(";LAYER_CHANGE")]
start = lc[split_layer]
t2 = next(i for i in range(start, len(lines)) if lines[i] == "T2")
pre = next(i for i in range(t2, start - 1, -1) if re.match(r"^M104 S\d+ T2 ; preheat", lines[i]))
split = pre
pat = re.compile(r"\bT([12])\b|(INDEX=|EXTRUDER=)([12])\b")
sw = {"1": "2", "2": "1"}
sub = lambda m: f"T{sw[m.group(1)]}" if m.group(1) else f"{m.group(2)}{sw[m.group(3)]}"
# grams per tool before / after the split (E sums, scaled to the slicer's grams)
tool, e = None, {}
for i, l in enumerate(lines):
    if re.match(r"^T[0-3]$", l): tool = int(l[1])
    elif l.startswith(("G1", "G2", "G3")) and " E" in l and tool is not None:
        m = re.search(r" E([-\d.]+)", l)
        if m and float(m.group(1)) > 0:
            k = (tool, i < split); e[k] = e.get(k, 0) + float(m.group(1))
g_hdr = next(l for l in lines if l.startswith("; filament used [g] = "))
g = [float(x) for x in g_hdr.split(" = ")[1].split(",")]
def grams(t, before): tot = e.get((t, True), 0) + e.get((t, False), 0); return g[t] * e.get((t, before), 0) / tot if tot else 0
new_g = [g[0], grams(2, True), grams(2, False), g[3]]
out = []
for i, l in enumerate(lines):
    if i < split and l and not l.startswith(";"):
        code, sc, cm = l.partition(";"); l = pat.sub(sub, code) + sc + cm
    elif l.startswith(("; extruder_colour = ", "; filament_colour = ")):
        l = l.split(" = ")[0] + " = " + cols
    elif l == "; filament: 1,3":
        l = "; filament: 1,2,3"
    elif l.startswith("; filament used [g] = "):
        l = "; filament used [g] = " + ", ".join(f"{x:.2f}" for x in new_g)
    elif re.match(r"^; filament used \[(mm|cm3)\] = ", l):
        k, v = l.split(" = "); v = [float(x) for x in v.split(",")]
        r = new_g[1] / g[2] if g[2] else 0
        v = [v[0], v[2] * r, v[2] * (1 - r), v[3]]; l = f"{k} = " + ", ".join(f"{x:.2f}" for x in v)
    out.append(l)
    if i == t2: out.append("SM_PRINT_PREEXTRUDE_FILAMENT INDEX=2 ; added: first use of slot 3 (its start-up prime went to slot 2)")
open(dst, "w").write("\n".join(out))
z = next(lines[i] for i in range(start, len(lines)) if lines[i].startswith(";Z:"))
print(f"split at line {split} (layer index {split_layer}, {z}); grams slot1..4 = {[round(x,1) for x in new_g]}")
