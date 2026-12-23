PART_INFO = {
    "description": "Cable organiser clip with N snap-in C-slots side by side (USB/charging/HDMI cables, wires, small "
                   "tubes). Mount the flat base under a desk, on a wall or behind a TV with double-sided tape or the "
                   "countersunk screw holes at both ends. Returned in print orientation: base on the bed, slots open "
                   "upward (in use they open away from the mounting surface). No supports.",
    "tags": ["cable", "clip", "organizer", "management", "desk", "usb", "wire", "cord", "holder", "tidy"],
    "parameters": {
        "cable_diameter": {"type": "float", "default": 4.0, "description": "cable diameter (mm)"},
        "count": {"type": "int", "default": 3, "description": "number of cable slots"},
        "length": {"type": "float", "default": 15.0, "description": "clip length along the cables (mm)"},
        "wall": {"type": "float", "default": 1.6, "description": "C-slot wall thickness (mm)"},
        "opening_ratio": {"type": "float", "default": 0.75, "description": "slot opening as fraction of cable diameter"},
        "base_thickness": {"type": "float", "default": 2.4, "description": "base thickness (mm)"},
        "screw_tabs": {"type": "bool", "default": True, "description": "add end tabs with countersunk screw holes"},
        "screw_diameter": {"type": "float", "default": 3.5, "description": "screw shank diameter (mm)"},
    },
}


def make(cable_diameter=4.0, count=3, length=15.0, wall=1.6, opening_ratio=0.75, base_thickness=2.4,
         screw_tabs=True, screw_diameter=3.5):
    from build123d import Align, Box, BuildPart, Cone, Cylinder, Locations, Mode, Pos, Rot

    ri = cable_diameter / 2 + 0.3
    ro = ri + wall
    t = base_thickness
    pitch = 2 * ro - wall * 0.5
    span = pitch * (count - 1) + 2 * ro
    hole_r, sink_r = (screw_diameter + 0.4) / 2, screw_diameter + 0.3
    tab = 2 * sink_r + 6 if screw_tabs else 0
    MIN = (Align.CENTER, Align.CENTER, Align.MIN)
    zc = t + ri
    xs = [-(span / 2) + ro + i * pitch for i in range(count)]
    with BuildPart() as bp:
        Box(span + 2 * tab, length, t, align=MIN)
        for x in xs:
            with Locations((x, 0, t)):
                Box(2 * ro, length, ri, align=MIN)                              # fill between base and ring centre
            with Locations(Pos(x, 0, zc) * Rot(90, 0, 0)):
                Cylinder(ro, length)
        for x in xs:
            with Locations(Pos(x, 0, zc) * Rot(90, 0, 0)):
                Cylinder(ri, length + 2, mode=Mode.SUBTRACT)
            with Locations((x, 0, zc)):
                Box(cable_diameter * opening_ratio, length + 2, ro + 2, align=MIN, mode=Mode.SUBTRACT)
        if screw_tabs:
            for x in (-(span / 2 + tab / 2), span / 2 + tab / 2):
                with Locations((x, 0, 0)):
                    Cylinder(hole_r, t * 3, mode=Mode.SUBTRACT)
                with Locations((x, 0, t - (sink_r - hole_r))):
                    Cone(hole_r, sink_r, sink_r - hole_r + 0.01, align=MIN, mode=Mode.SUBTRACT)
    return bp.part
