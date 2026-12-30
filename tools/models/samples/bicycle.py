"""Builds samples/vehicles/sample_bicycle/model.glb. Original work for this project.

Run: python3 tools/models/samples/bicycle.py   (needs: pip install bpy)
Written in the app's axes (metres, Y up, front +Z) and converted for Blender on the way in.
"""
import math
import os

import bpy
from mathutils import Matrix, Vector

OUT = os.path.join(os.path.dirname(__file__), "../../../samples/vehicles/sample_bicycle/model.glb")
bpy.ops.wm.read_factory_settings(use_empty=True)
col = bpy.context.scene.collection


def P(x, y, z):
    return Vector((x, -z, y))


def material(name, rgb, metal, rough, coat=0.0, alpha=1.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = (*rgb, 1)
    b.inputs["Metallic"].default_value = metal
    b.inputs["Roughness"].default_value = rough
    b.inputs["Coat Weight"].default_value = coat
    b.inputs["Alpha"].default_value = alpha
    return m


PAINT = material("paint", (0.03, 0.10, 0.16), 0.3, 0.35, coat=1.0)
RUBBER = material("rubber", (0.018, 0.018, 0.02), 0.0, 0.85)
ALLOY = material("alloy", (0.72, 0.73, 0.75), 1.0, 0.28)
STEEL = material("steel", (0.42, 0.42, 0.44), 1.0, 0.38)
LEATHER = material("leather", (0.16, 0.07, 0.03), 0.0, 0.55)
BLACK = material("black", (0.03, 0.03, 0.035), 0.1, 0.5)
LENS = material("lens", (0.9, 0.9, 0.85), 0.1, 0.15)


def empty(name, at=(0, 0, 0), parent=None):
    o = bpy.data.objects.new(name, None)
    col.objects.link(o)
    o.location = P(*at) - (P(*parent["at"]) if parent else Vector())
    o["at"] = at
    o.parent = parent
    return o


def finish(o, mat, parent, smooth=True):
    o.data.materials.clear()
    o.data.materials.append(mat)
    if smooth:
        for p in o.data.polygons:
            p.use_smooth = True
    if parent:
        o.parent = parent
        o.matrix_parent_inverse = Matrix.Translation(-P(*parent["at"]))
    return o


def tube(points, r, mat, parent, name="body_tube", res=16, closed=False):
    c = bpy.data.curves.new(name, "CURVE")
    c.dimensions = "3D"
    c.bevel_depth = r
    c.bevel_resolution = res // 4
    c.use_fill_caps = True
    s = c.splines.new("POLY")
    s.points.add(len(points) - 1)
    for sp, p in zip(s.points, points):
        sp.co = (*P(*p), 1)
    s.use_cyclic_u = closed
    o = bpy.data.objects.new(name, c)
    col.objects.link(o)
    bpy.context.view_layer.objects.active = o
    o.select_set(True)
    bpy.ops.object.convert(target="MESH")
    o = bpy.context.view_layer.objects.active
    o.select_set(False)
    return finish(o, mat, parent)


def disc(center, r, thick, mat, parent, name="body_disc", n=48, bevel=0.0):
    """Cylinder whose axis runs across the bike (X)."""
    bpy.ops.mesh.primitive_cylinder_add(vertices=n, radius=r, depth=thick, location=P(*center), rotation=(0, math.pi / 2, 0))
    o = bpy.context.object
    o.name = name
    bevelled(o, bevel or thick * 0.2)
    return finish(o, mat, parent)


def bevelled(o, width, segments=3):
    bpy.ops.object.select_all(action="DESELECT")
    o.select_set(True)
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    m = o.modifiers.new("b", "BEVEL")
    m.width, m.segments, m.limit_method, m.harden_normals = width, segments, "ANGLE", False
    bpy.ops.object.modifier_apply(modifier="b")
    o.select_set(False)


def box(center, size, mat, parent, name="body_box", bevel=0.01, tilt=0.0):
    bpy.ops.mesh.primitive_cube_add(size=1, location=P(*center), rotation=(tilt, 0, 0))
    o = bpy.context.object
    o.name = name
    o.scale = (size[0], size[2], size[1])
    bevelled(o, bevel)
    return finish(o, mat, parent)


def torus(center, big, small, mat, parent, name, n=96, m=16):
    bpy.ops.mesh.primitive_torus_add(major_radius=big, minor_radius=small, major_segments=n, minor_segments=m,
                                     location=P(*center), rotation=(0, math.pi / 2, 0))
    o = bpy.context.object
    o.name = name
    return finish(o, mat, parent)


R = 0.345
REAR, FRONT, CRANK = (0, R, -0.52), (0, R, 0.53), (0, 0.29, -0.08)
SEAT, HEAD_T, HEAD_B = (0, 0.80, -0.25), (0, 0.83, 0.33), (0, 0.70, 0.375)

# Frame
for a, b, r in [(CRANK, SEAT, 0.017), (SEAT, HEAD_T, 0.016), (CRANK, HEAD_B, 0.020)]:
    tube([a, b], r, PAINT, None)
tube([(0, 0.86, 0.32), (0, 0.67, 0.385)], 0.022, PAINT, None)
for s in (-1, 1):
    tube([(0.012 * s, 0.77, -0.255), (0.05 * s, 0.70, -0.31), (0.062 * s, REAR[1], REAR[2])], 0.009, PAINT, None)
    tube([(0.02 * s, 0.29, -0.10), (0.055 * s, 0.30, -0.22), (0.062 * s, REAR[1], REAR[2])], 0.010, PAINT, None)
    tube([(0.0, 0.69, 0.38), (0.045 * s, 0.665, 0.39), (0.055 * s, 0.50, 0.44), (0.055 * s, FRONT[1], FRONT[2])], 0.012, PAINT, None)
disc(CRANK, 0.026, 0.075, STEEL, None)

# Wheels
for side, c in (("front", FRONT), ("rear", REAR)):
    torus(c, R - 0.021, 0.021, RUBBER, empty(f"part_tire_{side}"), f"tire_{side}_mesh")
    torus(c, R - 0.047, 0.010, ALLOY, None, "body_rim")
    disc(c, 0.024, 0.09, ALLOY, None, "body_hub")
    disc(c, 0.007, 0.15, STEEL, None, "body_axle", n=16)
    for i in range(28):
        a = i / 28 * math.tau
        x = 0.03 if i % 2 else -0.03
        t = a + (0.35 if i % 4 < 2 else -0.35)
        tube([(x, c[1] + 0.022 * math.sin(a), c[2] + 0.022 * math.cos(a)),
              (0, c[1] + (R - 0.05) * math.sin(t), c[2] + (R - 0.05) * math.cos(t))], 0.0011, STEEL, None, "body_spoke", res=4)
    # Brake: rotor and caliper
    rotor = empty(f"part_brake_{side}")
    disc((0.043, c[1], c[2]), 0.08, 0.004, STEEL, rotor, f"rotor_{side}", bevel=0.0008)
    box((0.045, c[1] + 0.078, c[2] - 0.02), (0.034, 0.055, 0.05), BLACK, rotor, f"caliper_{side}", bevel=0.007)

# Drivetrain
chain = empty("part_chain")
X, r1, r2, zr, zc = -0.052, 0.078, 0.036, REAR[2], CRANK[2]
yr, yc = REAR[1], CRANK[1]
loop = []
for i in range(17):
    a = math.pi / 2 - i / 16 * math.pi
    loop.append((X, yc + r1 * math.sin(a), zc + r1 * math.cos(a)))
for i in range(13):
    a = -math.pi / 2 - i / 12 * math.pi
    loop.append((X, yr + r2 * math.sin(a), zr + r2 * math.cos(a)))
tube(loop, 0.0055, STEEL, chain, "chain_mesh", closed=True)
sprockets = empty("part_sprockets")
disc((X, yc, zc), r1 - 0.004, 0.004, ALLOY, sprockets, "chainring", bevel=0.0008)
disc((X, yr, zr), r2 - 0.002, 0.022, ALLOY, sprockets, "cassette", bevel=0.002)
guard = empty("cover_chain_guard")
box((X - 0.012, 0.325, -0.29), (0.006, 0.20, 0.62), PAINT, guard, "guard_plate", bevel=0.0028)
for s, a in ((-1, 0.6), (1, 0.6 + math.pi)):
    end = (s * 0.095, yc + 0.17 * math.sin(a), zc + 0.17 * math.cos(a))
    tube([(s * 0.07, yc, zc), end], 0.010, ALLOY, None, "body_crank")
    box((end[0] + s * 0.05, end[1], end[2]), (0.09, 0.022, 0.085), BLACK, None, "body_pedal", bevel=0.006)

# Saddle, handlebar, light
tube([(0, 0.78, -0.255), (0, 0.93, -0.30)], 0.0135, ALLOY, None, "body_post")
bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=24, radius=1, location=P(0, 0.955, -0.29))
saddle = bpy.context.object
for v in saddle.data.vertices:
    z = -v.co.y                      # -1 back .. 1 front
    width = 0.075 if z < -0.3 else 0.075 - 0.055 * min(1, (z + 0.3) / 0.9)
    v.co = Vector((v.co.x * width, v.co.y * 0.14, v.co.z * 0.028 + (0.012 * z * z)))
finish(saddle, LEATHER, empty("part_saddle"))
tube([(0, 0.86, 0.32), (0, 0.93, 0.297), (0, 0.945, 0.36)], 0.014, ALLOY, None, "body_stem")
tube([(-0.29, 0.955, 0.26), (-0.20, 0.96, 0.33), (-0.08, 0.945, 0.36), (0.08, 0.945, 0.36), (0.20, 0.96, 0.33), (0.29, 0.955, 0.26)],
     0.0115, ALLOY, None, "body_bar")
grips = empty("part_grips")
for s in (-1, 1):
    tube([(s * 0.21, 0.96, 0.322), (s * 0.295, 0.955, 0.256)], 0.0165, LEATHER, grips, "grip")
light = empty("part_light")
bpy.ops.mesh.primitive_cylinder_add(vertices=40, radius=0.032, depth=0.06, location=P(0, 0.90, 0.415), rotation=(math.pi / 2, 0, 0))
o = bpy.context.object
bevelled(o, 0.01)
finish(o, BLACK, light)
bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=0.026, location=P(0, 0.90, 0.438))
finish(bpy.context.object, LENS, light)
tube([(0, 0.93, 0.36), (0, 0.90, 0.40)], 0.006, STEEL, None, "body_bracket")

# Rear box with a hinged lid, and a repair kit inside it
for s in (-1, 1):
    tube([(0.075 * s, REAR[1], REAR[2]), (0.075 * s, 0.735, -0.50)], 0.005, STEEL, None, "body_rack")
by, bz, bw, bh, bd = 0.745, -0.52, 0.26, 0.15, 0.30
box((0, by, bz), (bw, 0.012, bd), BLACK, None, bevel=0.004)
for x in (-1, 1):
    box((x * (bw / 2 - 0.005), by + bh / 2, bz), (0.010, bh, bd), PAINT, None, bevel=0.004)
for z in (-1, 1):
    box((0, by + bh / 2, bz + z * (bd / 2 - 0.005)), (bw, bh, 0.010), PAINT, None, bevel=0.004)
lid = empty("cover_box_lid", (0, by + bh, bz + bd / 2))
box((0, by + bh + 0.010, bz), (bw + 0.012, 0.022, bd + 0.012), PAINT, lid, "lid_mesh", bevel=0.009)
box((0, by + bh * 0.42, bz), (0.17, 0.085, 0.19), LEATHER, empty("part_repair_kit"), "kit_mesh", bevel=0.02)

lid.rotation_mode = "QUATERNION"
bpy.context.scene.render.fps = 30
for frame, deg in ((0, 0), (18, 100)):
    lid.rotation_quaternion = Matrix.Rotation(math.radians(deg), 4, "X").to_quaternion()
    lid.keyframe_insert("rotation_quaternion", frame=frame)
lid.animation_data.action.name = "open_box_lid"
lid.rotation_quaternion = (1, 0, 0, 0)

bpy.ops.export_scene.gltf(filepath=OUT, export_format="GLB", export_yup=True, export_apply=True, export_animations=True,
                          export_animation_mode="ACTIONS", export_optimize_animation_size=False)
print(os.path.getsize(OUT), sum(len(p.vertices) - 2 for m in bpy.data.objects if m.type == "MESH" for p in m.data.polygons))
