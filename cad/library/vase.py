PART_INFO = {
    "description": "Parametric vase / planter / pen cup / pot: round or polygonal (hexagonal etc.), optional twist, "
                   "taper and belly bulge, hollow with a solid base. Good for decorative geometric prints, dried "
                   "flowers, pencils, plant pots (add drain_hole). Prints upright, no supports. For a watertight "
                   "flower vase print with 3+ walls or use vase mode.",
    "tags": ["vase", "planter", "pot", "cup", "pen holder", "pencil", "twisted", "spiral", "hexagonal", "decorative", "container"],
    "parameters": {
        "height": {"type": "float", "default": 120.0, "description": "total height (mm)"},
        "bottom_radius": {"type": "float", "default": 35.0, "description": "outer radius at the base (mm, polygon circumradius)"},
        "top_radius": {"type": "float", "default": 30.0, "description": "outer radius at the top (mm)"},
        "bulge": {"type": "float", "default": 0.0, "description": "extra radius at mid-height for a belly shape (mm, negative = waist)"},
        "sides": {"type": "int", "default": 6, "description": "number of sides (0 = round)"},
        "twist": {"type": "float", "default": 60.0, "description": "total twist from bottom to top (degrees)"},
        "wall": {"type": "float", "default": 2.0, "description": "wall thickness (mm)"},
        "base_thickness": {"type": "float", "default": 3.0, "description": "floor thickness (mm)"},
        "drain_hole": {"type": "float", "default": 0.0, "description": "drain hole diameter in the floor (mm, 0 = none)"},
        "sections": {"type": "int", "default": 16, "description": "number of loft sections (more = smoother twist)"},
    },
}


def make(height=120.0, bottom_radius=35.0, top_radius=30.0, bulge=0.0, sides=6, twist=60.0, wall=2.0,
         base_thickness=3.0, drain_hole=0.0, sections=16):
    import math
    from build123d import BuildPart, BuildSketch, Circle, Cylinder, Locations, Mode, Plane, RegularPolygon, Rot, loft, Align

    n = max(2, int(sections))
    poly = sides >= 3
    shrink = wall / math.cos(math.pi / sides) if poly else wall      # circumradius offset for a constant wall

    def radius(f):
        return bottom_radius + (top_radius - bottom_radius) * f + bulge * math.sin(math.pi * f)

    def shell(r_off, z0):
        with BuildPart() as p:
            for i in range(n + 1):
                f = i / n
                z = z0 + (height - z0) * f
                with BuildSketch(Plane.XY.offset(z) * Rot(0, 0, twist * f)):
                    r = radius(f) - r_off
                    RegularPolygon(r, sides) if poly else Circle(r)
            loft(ruled=poly)
        return p.part

    outer = shell(0.0, 0.0)
    inner = shell(shrink, base_thickness)
    body = outer - inner
    if drain_hole > 0:
        body = body - Cylinder(drain_hole / 2, base_thickness * 3)
    return body
