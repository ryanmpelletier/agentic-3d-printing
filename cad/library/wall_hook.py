PART_INFO = {
    "description": "Wall hook (coats, bags, towels, headphones, keys, tools). Vertical back plate with two countersunk "
                   "wood-screw holes, an arm angled upward and a raised tip so items don't slide off. Returned in print "
                   "orientation: lying on its side (strongest; layers run along the hook). No supports needed.",
    "tags": ["wall", "hook", "hanger", "coat", "towel", "bag", "headphone", "key", "mount"],
    "parameters": {
        "arm_length": {"type": "float", "default": 45.0, "description": "how far the hook reaches out from the wall (mm)"},
        "arm_angle": {"type": "float", "default": 15.0, "description": "upward angle of the arm (degrees)"},
        "tip_height": {"type": "float", "default": 12.0, "description": "height of the raised tip (mm)"},
        "thickness": {"type": "float", "default": 6.0, "description": "thickness of plate/arm (mm); 6+ for coats"},
        "width": {"type": "float", "default": 20.0, "description": "width of the hook (mm)"},
        "plate_height": {"type": "float", "default": 60.0, "description": "back plate height (mm)"},
        "screw_diameter": {"type": "float", "default": 4.0, "description": "wood screw shank diameter (mm)"},
    },
}


def make(arm_length=45.0, arm_angle=15.0, tip_height=12.0, thickness=6.0, width=20.0, plate_height=60.0,
         screw_diameter=4.0):
    import math
    from build123d import (Align, BuildPart, BuildSketch, Cone, Cylinder, Locations, Mode, Pos, Rectangle, Rot,
                           extrude, fillet, Axis)

    t = thickness
    a = math.radians(arm_angle)
    # profile in XY (X = out from wall, Y = up in use); extruded along Z = width (print on side)
    with BuildPart() as bp:
        with BuildSketch():
            Rectangle(t, plate_height, align=(Align.MIN, Align.MIN))                         # back plate
            with Locations(Pos(t * 0.5, t * 0.5) * Rot(0, 0, arm_angle)):
                Rectangle(arm_length, t, align=(Align.MIN, Align.CENTER))                   # arm
            tip_x = t * 0.5 + arm_length * math.cos(a)
            tip_y = t * 0.5 + arm_length * math.sin(a)
            with Locations((tip_x, tip_y - t / 2)):
                Rectangle(t, tip_height + t / 2, align=(Align.MAX, Align.MIN))             # raised tip
        extrude(amount=width)
        # countersunk holes through the plate along X, heads on the front (x = t) face
        hole_r, sink_r = (screw_diameter + 0.5) / 2, screw_diameter * 1.05 + 0.3
        for y in (plate_height - sink_r - 6, plate_height * 0.45 + t):
            with Locations(Pos(t, y, width / 2) * Rot(0, -90, 0)):
                Cylinder(hole_r, t * 3, mode=Mode.SUBTRACT)
                Cone(sink_r, hole_r, sink_r - hole_r, align=(Align.CENTER, Align.CENTER, Align.MIN), mode=Mode.SUBTRACT)
    return bp.part
