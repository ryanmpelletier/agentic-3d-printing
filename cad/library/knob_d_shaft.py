PART_INFO = {
    "description": "Replacement control knob for a D-shaft (stoves, potentiometers, appliances, radios). Grippy fluted "
                   "edge, blind D-shaped bore with a flat. Returned in print orientation: top face down on the bed, "
                   "bore opening upward (no supports).",
    "tags": ["knob", "dial", "d-shaft", "shaft", "potentiometer", "stove", "replacement", "grip", "cap"],
    "parameters": {
        "diameter": {"type": "float", "default": 30.0, "description": "knob outer diameter (mm)"},
        "height": {"type": "float", "default": 16.0, "description": "knob height (mm)"},
        "shaft_diameter": {"type": "float", "default": 6.0, "description": "shaft diameter (mm)"},
        "flat_depth": {"type": "float", "default": 4.5, "description": "distance from flat to opposite side of shaft (mm); 6 mm D-shafts are usually 4.5"},
        "bore_depth": {"type": "float", "default": 11.0, "description": "how deep the shaft goes in (mm)"},
        "clearance": {"type": "float", "default": 0.2, "description": "bore clearance (mm)"},
        "flutes": {"type": "int", "default": 18, "description": "number of grip grooves around the edge (0 = smooth)"},
        "pointer": {"type": "bool", "default": True, "description": "add a raised pointer line on the top"},
    },
}


def make(diameter=30.0, height=16.0, shaft_diameter=6.0, flat_depth=4.5, bore_depth=11.0, clearance=0.2,
         flutes=18, pointer=True):
    import math
    from build123d import Align, Box, BuildPart, Cylinder, Locations, Mode, Pos, chamfer, Axis

    R = diameter / 2
    MIN = (Align.CENTER, Align.CENTER, Align.MIN)
    rb = shaft_diameter / 2 + clearance
    with BuildPart() as bp:
        Cylinder(R, height, align=MIN)
        chamfer(bp.edges().group_by(Axis.Z)[0], length=0.8)          # bed edge (knob top), avoids elephant foot
        chamfer(bp.edges().group_by(Axis.Z)[-1], length=1.2)         # back edge
        if flutes:
            fr = max(1.0, math.pi * diameter / flutes * 0.22)
            for i in range(flutes):
                a = 2 * math.pi * i / flutes
                with Locations((R * math.cos(a), R * math.sin(a), height * 0.5)):
                    Cylinder(fr, height - 2.5, mode=Mode.SUBTRACT)
        # D bore from the back face (z = height) downward
        with Locations((0, 0, height - bore_depth)):
            Cylinder(rb, bore_depth + 1, align=MIN, mode=Mode.SUBTRACT)
        flat_off = flat_depth + clearance - rb                       # flat plane offset from centre
        with Locations((0, flat_off, height - bore_depth)):
            Box(2 * rb + 2, rb, bore_depth, align=(Align.CENTER, Align.MIN, Align.MIN))   # adds the flat back
        if pointer:
            with Locations((0, -R * 0.55, 0)):
                Box(1.6, R * 0.6, 0.6, align=(Align.CENTER, Align.CENTER, Align.MIN), mode=Mode.SUBTRACT)
    return bp.part
