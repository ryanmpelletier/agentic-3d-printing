# Proven green AFUS G-code -> white accent. Tool swap only: T0 (light grey) <-> T3 (green->white). Motion untouched.
# Slots: 1 white, 2 metallic grey, 3 black, 4 light grey.
import re, sys
M = {0: 3, 1: 1, 2: 2, 3: 0}
src, dst = sys.argv[1], sys.argv[2]
newcol = ["#E2DEDB", "#50545B", "#0B0C0F", "#9A9EA6"]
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
