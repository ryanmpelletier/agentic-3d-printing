# Slot remap only (no re-slice): python3 gcode_remap_tools.py IN OUT "0:0,1:3,2:2,3:1" "#c1,#c2,#c3,#c4"
# Rewrites T<n>, INDEX=<n>, EXTRUDER=<n> in commands, the colour header lines and the per-tool filament-used lists.
import re, sys
src, dst = sys.argv[1], sys.argv[2]
M = {int(a): int(b) for a, b in (p.split(":") for p in sys.argv[3].split(","))}
newcol = sys.argv[4].split(",")
pat = re.compile(r"\bT([0-3])\b|(INDEX=|EXTRUDER=)([0-3])\b")
sub = lambda m: f"T{M[int(m.group(1))]}" if m.group(1) else f"{m.group(2)}{M[int(m.group(3))]}"
def perm(vals):
    out = [None] * 4
    for o, n in M.items(): out[n] = vals[o]
    return out
with open(src) as f, open(dst, "w") as o:
    for l in f:
        if not l.startswith(";"):
            code, sc, cm = l.partition(";"); l = pat.sub(sub, code) + sc + cm
        elif l.startswith(("; extruder_colour = ", "; filament_colour = ")):
            l = l.split(" = ")[0] + " = " + ";".join(newcol) + "\n"
        elif re.match(r"^; filament used \[(g|mm|cm3)\] = ", l):
            k, v = l.rstrip("\n").split(" = "); vals = [x.strip() for x in v.split(",")]
            if len(vals) == 4: l = f"{k} = {', '.join(perm(vals))}\n"
        o.write(l)
