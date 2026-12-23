PART_INFO = {
    "description": "Wall-mounted snap-in C-clip for a rod, broom/mop handle, pipe, dowel, tool handle or cable bundle. "
                   "Back plate screws to the wall with countersunk wood screws; the clip runs PARALLEL to the wall and "
                   "opens AWAY from the wall so the rod snaps in from the front. Returned in print orientation "
                   "(back plate flat on the bed, opening facing up). No supports needed.",
    "tags": ["wall", "mount", "holder", "clip", "broom", "mop", "handle", "rod", "pipe", "dowel", "tool", "snap"],
    "parameters": {
        "rod_diameter": {"type": "float", "default": 26.0, "description": "diameter of the rod/handle (mm)"},
        "clearance": {"type": "float", "default": 0.4, "description": "extra bore diameter over the rod (mm)"},
        "clip_length": {"type": "float", "default": 25.0, "description": "length of the clip along the rod (mm)"},
        "clip_wall": {"type": "float", "default": 4.0, "description": "thickness of the C-ring (mm); thicker = stiffer snap"},
        "opening_ratio": {"type": "float", "default": 0.82, "description": "snap opening width as fraction of rod diameter (0.75 tight .. 0.9 loose)"},
        "standoff": {"type": "float", "default": 3.0, "description": "gap between wall plate and rod surface (mm)"},
        "plate_thickness": {"type": "float", "default": 5.0, "description": "back plate thickness (mm)"},
        "screw_count": {"type": "int", "default": 2, "description": "1 = single screw below clip, 2 = one above and one below"},
        "screw_diameter": {"type": "float", "default": 4.0, "description": "wood screw shank diameter (mm); #8 = 4 mm"},
    },
}


def make(rod_diameter=26.0, clearance=0.4, clip_length=25.0, clip_wall=4.0, opening_ratio=0.82,
         standoff=3.0, plate_thickness=5.0, screw_count=2, screw_diameter=4.0):
    from build123d import Align, Box, BuildPart, CounterSinkHole, Cylinder, Locations, Mode, Pos, Rot

    ri = (rod_diameter + clearance) / 2
    ro = ri + clip_wall
    t = plate_thickness
    zc = t + standoff + ri                      # rod axis height above the bed
    hole_r = (screw_diameter + 0.5) / 2
    sink_r = screw_diameter * 1.05 + 0.3
    margin = sink_r + 5
    plate_w = max(2 * ro, 2 * sink_r + 10)
    plate_l = clip_length + (2 * (2 * margin) if screw_count >= 2 else 2 * margin)
    clip_y = 0.0 if screw_count >= 2 else margin

    with BuildPart() as bp:
        Box(plate_w, plate_l, t, align=(Align.CENTER, Align.CENTER, Align.MIN))
        # standoff block joins plate to the ring
        with Locations((0, clip_y, t)):
            Box(ro * 1.3, clip_length, zc - t, align=(Align.CENTER, Align.CENTER, Align.MIN))
        # ring with its axis along Y (parallel to the wall)
        with Locations(Pos(0, clip_y, zc) * Rot(90, 0, 0)):
            Cylinder(ro, clip_length)
            Cylinder(ri, clip_length + 2, mode=Mode.SUBTRACT)
        # snap opening at the top (away from the wall)
        opening = rod_diameter * opening_ratio
        with Locations((0, clip_y, zc)):
            Box(opening, clip_length + 2, ro + 2, align=(Align.CENTER, Align.CENTER, Align.MIN), mode=Mode.SUBTRACT)
        # countersunk screw holes, heads on the face away from the wall
        ys = [clip_length / 2 + margin, -(clip_length / 2 + margin)] if screw_count >= 2 else [-(plate_l / 2 - margin)]
        with Locations(*[(0, y, t) for y in ys]):
            CounterSinkHole(radius=hole_r, counter_sink_radius=sink_r, depth=t)
    return bp.part
