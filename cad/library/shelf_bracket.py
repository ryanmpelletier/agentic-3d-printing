PART_INFO = {
    "description": "L-shaped shelf bracket / corner brace with a triangular gusset. Vertical leg screws to the wall, "
                   "horizontal leg screws up into the shelf; countersunk holes on the correct faces. Returned in print "
                   "orientation: lying on its side so layers follow the L (much stronger). No supports.",
    "tags": ["bracket", "shelf", "l-bracket", "corner", "brace", "angle", "support", "wall", "gusset"],
    "parameters": {
        "horizontal_leg": {"type": "float", "default": 80.0, "description": "length of the shelf (horizontal) leg (mm)"},
        "vertical_leg": {"type": "float", "default": 80.0, "description": "length of the wall (vertical) leg (mm)"},
        "width": {"type": "float", "default": 25.0, "description": "bracket width (mm)"},
        "thickness": {"type": "float", "default": 6.0, "description": "leg thickness (mm)"},
        "gusset": {"type": "float", "default": 0.55, "description": "gusset size as fraction of the legs (0 = none)"},
        "screw_diameter": {"type": "float", "default": 4.0, "description": "screw shank diameter (mm)"},
    },
}


def make(horizontal_leg=80.0, vertical_leg=80.0, width=25.0, thickness=6.0, gusset=0.55, screw_diameter=4.0):
    from build123d import Align, BuildPart, BuildSketch, Cone, Cylinder, Locations, Mode, Polygon, Pos, Rectangle, Rot, extrude

    t, A, B = thickness, horizontal_leg, vertical_leg
    hole_r, sink_r = (screw_diameter + 0.5) / 2, screw_diameter * 1.05 + 0.3
    with BuildPart() as bp:
        with BuildSketch():                    # X = out from wall (shelf leg), Y = up (wall leg)
            Rectangle(A, t, align=(Align.MIN, Align.MIN))
            Rectangle(t, B, align=(Align.MIN, Align.MIN))
            if gusset > 0:
                Polygon((t, t), (t + (A - t) * gusset, t), (t, t + (B - t) * gusset), align=None)
        extrude(amount=width)
        # wall leg holes: axis X, countersink on the x = t face (head away from wall)
        for y in (B * 0.82, ):
            with Locations(Pos(t, y, width / 2) * Rot(0, -90, 0)):
                Cylinder(hole_r, 3 * t, mode=Mode.SUBTRACT)
                Cone(sink_r, hole_r, sink_r - hole_r, align=(Align.CENTER, Align.CENTER, Align.MIN), mode=Mode.SUBTRACT)
        # shelf leg holes: axis Y, countersink on the y = 0 face (underside, head away from shelf)
        for x in (A * 0.82, ):
            with Locations(Pos(x, 0, width / 2) * Rot(-90, 0, 0)):
                Cylinder(hole_r, 3 * t, mode=Mode.SUBTRACT)
                Cone(sink_r, hole_r, sink_r - hole_r, align=(Align.CENTER, Align.CENTER, Align.MIN), mode=Mode.SUBTRACT)
    return bp.part
