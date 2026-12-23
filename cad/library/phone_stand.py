PART_INFO = {
    "description": "Desk stand for a phone, small tablet or e-reader. Leaning back support, front lip that holds the "
                   "device's bottom edge, triangular brace ribs. Works in portrait or landscape (set width). Optional "
                   "charging-cable slot through the lip. Returned in print orientation: lying on its side (profile on "
                   "the bed), no supports.",
    "tags": ["phone", "stand", "holder", "tablet", "desk", "dock", "ipad", "kindle", "display", "easel"],
    "parameters": {
        "device_thickness": {"type": "float", "default": 10.0, "description": "device thickness INCLUDING case (mm)"},
        "angle": {"type": "float", "default": 65.0, "description": "lean angle of the back support from horizontal (degrees)"},
        "support_length": {"type": "float", "default": 80.0, "description": "length of the back support (mm)"},
        "width": {"type": "float", "default": 70.0, "description": "stand width (mm)"},
        "lip_height": {"type": "float", "default": 10.0, "description": "front lip height above the ledge (mm)"},
        "thickness": {"type": "float", "default": 5.0, "description": "wall thickness (mm)"},
        "cable_slot": {"type": "float", "default": 0.0, "description": "width of a charging cable slot in the lip (mm, 0 = none, ~12 for USB-C)"},
    },
}


def make(device_thickness=10.0, angle=65.0, support_length=80.0, width=70.0, lip_height=10.0, thickness=5.0,
         cable_slot=0.0):
    import math
    from build123d import Align, Box, BuildPart, BuildSketch, Locations, Mode, Plane, Polygon, Pos, Rectangle, Rot, extrude

    t = thickness
    a = math.radians(angle)
    T = device_thickness + 1.0
    us = 0.0                                             # where the support's front face meets the ground
    corner_u = us + t / math.tan(a)                      # device back/bottom corner on the ledge (v = t)
    lip_back = corner_u - T / math.sin(a)                # device front/bottom corner
    lip_front = lip_back - t
    top_u = us + support_length * math.cos(a)
    top_v = support_length * math.sin(a)
    base_end = top_u + t * 0.6
    def clip_below_bed():
        with Locations((lip_front - 50, -100)):
            Rectangle(base_end - lip_front + 200, 100, align=(Align.MIN, Align.MIN), mode=Mode.SUBTRACT)

    rib = t
    rib_zs = [0.0, width - rib] + ([width / 2 - rib / 2] if width > 60 else [])
    with BuildPart() as bp:
        with BuildSketch():                              # main profile: X = front->back, Y = up (in use)
            with Locations((lip_front, 0)):
                Rectangle(base_end - lip_front, t, align=(Align.MIN, Align.MIN))          # base / ledge
            with Locations((lip_front, 0)):
                Rectangle(t, t + lip_height, align=(Align.MIN, Align.MIN))                # front lip
            with Locations(Pos(us, 0) * Rot(0, 0, angle)):
                Rectangle(support_length, t, align=(Align.MIN, Align.MAX))                # back support
            clip_below_bed()
        extrude(amount=width)
        for z in rib_zs:                                 # triangular brace ribs (not full width: saves plastic)
            with BuildSketch(Plane.XY.offset(z)):
                Polygon((us + t * 0.5, 0), (top_u, top_v - t), (top_u, 0), align=None)
                clip_below_bed()
            extrude(amount=rib)
        if cable_slot > 0:
            with Locations((lip_front - 1, 0, width / 2)):
                Box(corner_u - lip_front + 2, t + lip_height + 2, cable_slot, align=(Align.MIN, Align.MIN, Align.CENTER),
                    mode=Mode.SUBTRACT)
    return bp.part
