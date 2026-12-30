"""Render check pictures of model.glb.

Usage: python render_views.py <model.glb> <out_dir> <name:tx,ty,tz:distance:yaw:pitch[:in]> ...
yaw 0 looks at the front, 90 at the +X side. ':in' hides the covers, like "See inside" in the app.
"""
import math
import os
import sys

import bpy
from mathutils import Vector

glb, out, views = sys.argv[1], os.path.abspath(sys.argv[2]), sys.argv[3:]
W, H, SPP = (int(v) for v in os.environ.get("RES", "900,900,40").split(","))
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=glb)
S = bpy.context.scene
S.render.engine = "CYCLES"
S.cycles.samples = SPP
S.cycles.use_denoising = True
S.render.resolution_x, S.render.resolution_y = W, H
S.view_settings.view_transform = "AgX"
S.view_settings.look = "AgX - Medium High Contrast"
w = bpy.data.worlds.new("w")
S.world = w
w.use_nodes = True
nt = w.node_tree
sky = nt.nodes.new("ShaderNodeTexSky")
sky.sun_disc = False
sky.sun_elevation = math.radians(42)
sky.sun_rotation = math.radians(200)
bg = nt.nodes["Background"]
bg.inputs[1].default_value = float(os.environ.get("SKY", "0.22"))
nt.links.new(sky.outputs[0], bg.inputs[0])
sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
sun.data.energy, sun.data.angle, sun.data.color = 3.2, 0.02, (1, 0.94, 0.85)
S.collection.objects.link(sun)
fill = bpy.data.objects.new("fill", bpy.data.lights.new("fill", "SUN"))
fill.data.energy, fill.data.angle = 1.6, 0.6
S.collection.objects.link(fill)
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
cam.data.clip_start = 0.02
cam.data.sensor_fit = "HORIZONTAL"
cam.data.angle = math.radians(40)
S.collection.objects.link(cam)
S.camera = cam
aim = lambda o, d: setattr(o, "rotation_euler", Vector(d).to_track_quat("-Z", "Y").to_euler())
for v in views:
    name, t, dist, yaw, pitch, *flag = v.split(":")
    x, y, z = (float(a) for a in t.split(","))
    yw, p = math.radians(float(yaw)), math.radians(float(pitch))
    d = Vector((math.sin(yw) * math.cos(p), -math.cos(yw) * math.cos(p), math.sin(p)))
    cam.location = Vector((x, -z, y)) + d * float(dist)
    aim(cam, -d)
    inside = "in" in flag
    for o in bpy.data.objects:
        if o.name.startswith("cover_"):
            o.hide_render = inside
    front = Vector((-0.55, 0.75, -0.8)) if math.cos(yw) > 0 else Vector((0.5, -0.8, -0.7))
    aim(sun, front)
    aim(fill, -d + Vector((0, 0, -0.2)))
    fill.data.energy = 1.6 if inside else 0.3
    S.render.filepath = f"{out}/{name}.png"
    bpy.ops.render.render(write_still=True)
