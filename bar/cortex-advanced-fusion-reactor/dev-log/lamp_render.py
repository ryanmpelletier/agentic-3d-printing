"""Photo-style preview of a printable model, rendered with Cycles on the GPU.

blender -b --factory-startup -P render_scene.py -- <in.glb|in.stl> <out.png> <view_from:+y|-y> <hex colour> [samples]

Models are millimetres, Z up, sitting on Z=0. GLB files carry per-face filament colours (studio *_color.glb);
STL files get one filament colour. The camera looks at the model's face: BAR units face +Y, everything else
(CAD parts, squad plates) faces -Y.
"""
import math
import sys

import bpy
from mathutils import Matrix, Vector

argv = sys.argv[sys.argv.index("--") + 1:]
src, out, view_from, color = argv[0], argv[1], argv[2], argv[3]
samples = int(argv[4]) if len(argv) > 4 else 96


def hex_rgb(h):
    h = h.lstrip("#")
    srgb = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in srgb]   # sRGB -> linear


bpy.ops.wm.read_factory_settings(use_empty=True)

# ---- GPU ----
prefs = bpy.context.preferences.addons["cycles"].preferences
device = "CPU"
for kind in ("OPTIX", "CUDA"):
    try:
        prefs.compute_device_type = kind
    except TypeError:
        continue
    prefs.get_devices()
    if any(d.type == kind for d in prefs.devices):
        for d in prefs.devices:
            d.use = d.type == kind
        device = kind
        break

scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.device = "GPU" if device != "CPU" else "CPU"
scene.cycles.samples = samples
scene.cycles.use_denoising = True
if device == "OPTIX":
    scene.cycles.denoiser = "OPTIX"          # the CPU denoiser (OIDN) needs AVX, which this VM lacks
else:
    scene.cycles.use_denoising = False
scene.render.resolution_x, scene.render.resolution_y = 1400, 1050
scene.render.film_transparent = False
scene.view_settings.view_transform = "AgX"
scene.view_settings.look = "AgX - Medium High Contrast"
scene.unit_settings.scale_length = 0.001

# ---- model ----
if src.lower().endswith(".glb"):
    bpy.ops.import_scene.gltf(filepath=src)
    objs = [o for o in bpy.context.selected_objects if o.type == "MESH"]
    undo = Matrix.Rotation(-math.pi / 2, 4, "X")   # trimesh writes Z-up mm as-is; the importer assumed Y-up
    for o in objs:
        mw = o.matrix_world.copy()
        o.parent = None
        o.matrix_world = undo @ mw
else:
    bpy.ops.wm.stl_import(filepath=src)
    objs = list(bpy.context.selected_objects)

mat = bpy.data.materials.new("filament")
nt = mat.node_tree
bsdf = nt.nodes["Principled BSDF"]
bsdf.inputs["Roughness"].default_value = 0.42          # PLA: satin
bsdf.inputs["Specular IOR Level"].default_value = 0.45
has_vcol = any(o.data.color_attributes for o in objs)
if has_vcol:
    attr = nt.nodes.new("ShaderNodeVertexColor")
    attr.layer_name = objs[0].data.color_attributes[0].name
    nt.links.new(attr.outputs["Color"], bsdf.inputs["Base Color"])
else:
    bsdf.inputs["Base Color"].default_value = (*hex_rgb(color), 1)
for o in objs:
    o.data.materials.clear()
    o.data.materials.append(mat)
    for p in o.data.polygons:
        p.use_smooth = False

# bounds
pts = [o.matrix_world @ Vector(c) for o in objs for c in o.bound_box]
lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
center = (lo + hi) / 2
radius = (hi - lo).length / 2
center_x0, center_y0, lo_z0 = center.x, center.y, lo.z
for o in objs:                          # centre on the origin, resting on the floor
    o.location -= Vector((center.x, center.y, lo.z))
center = Vector((0, 0, (hi.z - lo.z) / 2))

# ---- plasma bulb (glass + glowing core + tendrils) ----
import random
mode = argv[5] if len(argv) > 5 else "lit"
K = (hi.z - lo.z) / 166.086                      # glTF import unit scale (model is in mm)
bc = Vector((0.0, 0.0, 114.0)) * K - Vector((center_x0, center_y0, lo_z0))
R = 38.1 * K
print("DBG bc", tuple(bc), "lo", tuple(lo), "hi", tuple(hi), "objs", [(o.name, tuple(o.location), tuple(o.dimensions)) for o in objs])
bpy.ops.mesh.primitive_uv_sphere_add(radius=R, location=bc, segments=96, ring_count=48)
glass = bpy.context.object
gm = bpy.data.materials.new("glass")
gb = gm.node_tree.nodes["Principled BSDF"]
gb.inputs["Transmission Weight"].default_value = 1.0
gb.inputs["Roughness"].default_value = 0.02
gb.inputs["IOR"].default_value = 1.45
gb.inputs["Base Color"].default_value = (0.95, 0.95, 1.0, 1)
glass.data.materials.append(gm)
for p in glass.data.polygons: p.use_smooth = True
def emit_mat(name, rgb, strength):
    m = bpy.data.materials.new(name)
    nt_ = m.node_tree
    for n in list(nt_.nodes):
        if n.type != "OUTPUT_MATERIAL": nt_.nodes.remove(n)
    e = nt_.nodes.new("ShaderNodeEmission")
    e.inputs["Color"].default_value = (*rgb, 1)
    e.inputs["Strength"].default_value = strength
    nt_.links.new(e.outputs[0], nt_.nodes["Material Output"].inputs[0])
    return m
pink = hex_rgb("#d94cff"); core_c = hex_rgb("#ffd6ff")
bpy.ops.mesh.primitive_uv_sphere_add(radius=R * 0.13, location=bc)
core = bpy.context.object
core.data.materials.append(emit_mat("core", core_c, 25 if mode == "dark" else 12))
random.seed(7)
tm = emit_mat("tendril", pink, 18 if mode == "dark" else 8)
for i in range(9):
    d = Vector((random.gauss(0, 1), random.gauss(0, 1), random.gauss(0, 1) + 0.6)).normalized()
    pts = []
    n = 14
    side = d.orthogonal().normalized()
    for k in range(n + 1):
        t = k / n
        wob = side * math.sin(t * math.pi * (2 + i % 3)) * R * 0.08 * (1 - t * 0.3)
        pts.append(bc + d * (R * 0.12 + t * R * 0.84) + wob)
    cu = bpy.data.curves.new(f"t{i}", "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = R * 0.012
    sp = cu.splines.new("POLY")
    sp.points.add(len(pts) - 1)
    for k, pt in enumerate(pts):
        sp.points[k].co = (*pt, 1)
    ob = bpy.data.objects.new(f"t{i}", cu)
    bpy.context.collection.objects.link(ob)
    ob.data.materials.append(tm)
bpy.ops.object.light_add(type="POINT", location=bc)
pl = bpy.context.object
pl.data.color = pink
pl.data.energy = (R ** 2) * (6.0 if mode == "dark" else 2.0)
pl.data.shadow_soft_size = R * 0.3

# ---- floor: textured print bed look ----
bpy.ops.mesh.primitive_plane_add(size=radius * 200, location=(0, 0, 0))
floor = bpy.context.object
fm = bpy.data.materials.new("bed")
fb = fm.node_tree.nodes["Principled BSDF"]
fb.inputs["Base Color"].default_value = (*hex_rgb("#1d1f22"), 1)
fb.inputs["Roughness"].default_value = 0.55
floor.data.materials.append(fm)

# ---- world + lights ----
world = bpy.data.worlds.new("w")
scene.world = world
world.node_tree.nodes["Background"].inputs["Color"].default_value = (*hex_rgb("#c9ced6"), 1)
world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.6
if (argv[5] if len(argv) > 5 else "lit") == "dark":
    world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.04

sgn = 1.0 if view_from == "+y" else -1.0


def area(name, loc, size, energy, color=(1, 1, 1)):
    bpy.ops.object.light_add(type="AREA", location=loc)
    lt = bpy.context.object
    lt.data.size = size
    lt.data.energy = energy
    lt.data.color = color
    direction = center - lt.location
    lt.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    return lt


r = max(radius, 1.0)
LS = 0.08 if (argv[5] if len(argv) > 5 else "lit") == "dark" else 1.0
area("key", (r * 2.2 * -0.6, sgn * r * 2.2, r * 2.6), r * 2.0, (r ** 2) * 16.0 * LS)
area("fill", (r * 2.5, sgn * r * 1.2, r * 1.2), r * 2.5, (r ** 2) * 5.0 * LS, (0.85, 0.9, 1.0))
area("rim", (r * 0.8, -sgn * r * 2.5, r * 2.2), r * 1.5, (r ** 2) * 10.0 * LS, (1.0, 0.95, 0.88))

# ---- camera: 3/4 view of the model's face ----
bpy.ops.object.camera_add()
cam = bpy.context.object
scene.camera = cam
cam.data.lens = 60
cam.data.clip_start = r * 0.05
cam.data.clip_end = r * 400
az, el = math.radians(28), math.radians(24)
fov = 2 * math.atan(cam.data.sensor_width / (2 * cam.data.lens)) * (scene.render.resolution_y / scene.render.resolution_x)
dist = r / math.sin(fov / 2) * 0.86
d = Vector((math.sin(az) * math.cos(el), sgn * math.cos(az) * math.cos(el), math.sin(el)))
cam.location = center + d * dist
cam.rotation_euler = (center - cam.location).to_track_quat("-Z", "Y").to_euler()

scene.render.filepath = out
bpy.ops.render.render(write_still=True)
print("RENDERED", out, "device", device)
