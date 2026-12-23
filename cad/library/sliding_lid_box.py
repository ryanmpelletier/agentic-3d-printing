PART_INFO = {
    "description": "Storage box with a sliding lid (small parts, SD cards, batteries, screws, beads, jewelry). Lid slides "
                   "in grooves along the length and stops at the far end. Returns BOTH parts side by side, each flat on "
                   "the bed (box open side up, lid flat). Dimensions are the usable INNER space. No supports.",
    "tags": ["box", "container", "storage", "lid", "sliding", "case", "organizer", "sd card", "battery"],
    "parameters": {
        "inner_length": {"type": "float", "default": 60.0, "description": "inner length along the slide direction (mm)"},
        "inner_width": {"type": "float", "default": 40.0, "description": "inner width (mm)"},
        "inner_height": {"type": "float", "default": 20.0, "description": "inner height below the lid (mm)"},
        "wall": {"type": "float", "default": 2.4, "description": "wall thickness (mm)"},
        "floor": {"type": "float", "default": 2.0, "description": "floor thickness (mm)"},
        "lid_thickness": {"type": "float", "default": 2.0, "description": "lid thickness (mm)"},
        "clearance": {"type": "float", "default": 0.3, "description": "lid fit clearance (mm)"},
        "dividers": {"type": "int", "default": 0, "description": "number of internal dividers across the width"},
    },
}


def make(inner_length=60.0, inner_width=40.0, inner_height=20.0, wall=2.4, floor=2.0, lid_thickness=2.0,
         clearance=0.3, dividers=0):
    from build123d import Align, Box, BuildPart, Cylinder, Locations, Mode, Pos, Compound

    g = 1.2                                   # groove depth into each side wall
    lip = 1.2                                 # material above the groove
    L, W = inner_length, inner_width
    oL, oW = L + 2 * wall, W + 2 * wall
    gh = lid_thickness + clearance            # groove height
    H = floor + inner_height + gh + lip
    z_groove = floor + inner_height
    MIN = (Align.CENTER, Align.CENTER, Align.MIN)
    with BuildPart() as box:
        Box(oW, oL, H, align=MIN)
        with Locations((0, 0, floor)):
            Box(W, L, H, align=MIN, mode=Mode.SUBTRACT)                                   # cavity
        # grooves: start inside the far (-Y) wall as a stop, run out through the near (+Y) wall
        y0, y1 = -L / 2 - g, oL / 2 + 1
        with Locations(((0, (y0 + y1) / 2, z_groove))):
            Box(W + 2 * g, y1 - y0, gh, align=MIN, mode=Mode.SUBTRACT)
        # open the near end wall above the groove floor so the lid can slide in
        with Locations((0, L / 2 + wall / 2, z_groove)):
            Box(W + 2 * g, wall + 2, H, align=MIN, mode=Mode.SUBTRACT)
        if dividers > 0:
            step = L / (dividers + 1)
            for i in range(1, dividers + 1):
                with Locations((0, -L / 2 + i * step, floor)):
                    Box(W, 1.2, inner_height * 0.85, align=MIN)
    lid_w = W + 2 * g - 2 * clearance
    lid_l = (oL / 2) - y0 - clearance
    with BuildPart() as lid:
        Box(lid_w, lid_l, lid_thickness, align=MIN)
        # finger grip: shallow slots near the pull end (+Y)
        for k in range(3):
            with Locations((0, lid_l / 2 - 5 - k * 2.5, lid_thickness - 0.6)):
                Box(lid_w * 0.4, 1.2, 1, align=MIN, mode=Mode.SUBTRACT)
    return Compound([box.part, Pos(oW / 2 + 8 + lid_w / 2, 0, 0) * lid.part])
