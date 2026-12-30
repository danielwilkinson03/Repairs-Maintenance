"""Builds content/vehicles/sedan: a generic four-door petrol car with tappable parts.

  pip install bpy==5.3.1 pillow numpy
  python3 tools/models/vehicles/sedan.py [--work FOLDER]

Downloads the source car once (see SOURCE), checks it is the expected file, removes its
branding, adds the parts it lacks and writes model.glb, model.json and upkeep.json. About two minutes.
"""
import argparse
import hashlib
import json
import math
import re
import sys
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import bpy  # must come before bmesh
import bmesh
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

import sedan_body
import sedan_info
import sedan_parts
import textures
from kit import Kit

SOURCE = "https://huggingface.co/datasets/allenai/objaverse/resolve/main/glbs/000-124/9462b07c10244fd4a28d86846dc9e3a9.glb"
SHA256 = "ac2f84301000f80e57db091ed0c84b5e0a964e6db1461518a88354dac4ab7927"
OUT = HERE.parents[2] / "content/vehicles/sedan"

SAME_AS = {"null.002": "Plastic", "null": "Plastic", "chrome.001": "Chrome", "tailpipes": "Chrome", "Metal_Rough.001": "metal_rough.002",
           "Metal_Turnsignal": "metal_rough.002", "Metal_Rough": "metal_rough.002", "Plastic.001": "Plastic",
           "Metal_Black_Rough": "Plastic", "Black_Glass": "Black_Glossy", "Translucent_Glass.001": "Translucent_Glass",
           "crystal": "Chrome", "Turn_signaltaillight": "Translucent_Glass", "emission": "metal_rough.002"}
GLASS = {"Glass", "Glass_headlights", "Glass_Taillight", "Glass_wavey", "GlassRunninglight", "turnsignal"}

# name: (colour or texture, metallic, roughness, normal texture, normal strength, texture repeats per metre)
NEW_MATERIALS = {
    "plastic": ((.022, .022, .024), 0, .62, "grain_n", .7, 7), "plastic_gloss": ((.02, .02, .022), 0, .30, None, 0, 4),
    "cast": ("cast_c", .85, .48, "cast_n", .8, 5), "steel": ((.62, .62, .63), 1, .30, None, 0, 4),
    "steel_dark": ((.045, .046, .05), .6, .42, None, 0, 4), "shield": ((.075, .077, .082), 0, .60, "grain_n", .6, 5), "rotor": ((.27, .268, .265), 1, .50, None, 0, 4),
    "pad": ((.55, .46, .34), 0, .55, None, 0, 4),
    "hot_metal": ("hot_c", .8, .52, "cast_n", .5, 4), "exhaust_steel": ((.42, .40, .38), 1, .36, None, 0, 4),
    "rubber_hose": ((.018, .018, .019), 0, .72, "grain_n", .4, 9), "belt": ((.012, .012, .013), 0, .80, None, 0, 4),
    "tire_rubber": ((.020, .020, .021), 0, .85, "grain_n", .5, 6), "loom": ((.012, .012, .013), 0, .55, None, 0, 4),
    "bay_paint": ((.15, .155, .165), .5, .45, None, 0, 4), "insulation": ("carpet_c", 0, .95, "carpet_n", .8, 3),
    "carpet": ("carpet_c", 0, .97, "carpet_n", .8, 4), "chassis": ((.028, .028, .030), .3, .55, "grain_n", .5, 5),
    "spring_paint": ((.05, .055, .065), .3, .38, None, 0, 4), "fins": ("fins_c", .7, .5, "fins_n", .6, 5),
    "filter_paint": ((.72, .73, .74), .1, .35, None, 0, 4), "filter_orange": ((.80, .30, .05), 0, .85, None, 0, 4),
    "filter_white": ((.72, .71, .66), 0, .92, None, 0, 4), "tank_white": ((.66, .66, .60), 0, .42, None, 0, 4),
    "coolant_tank": ((.74, .72, .68), 0, .35, None, 0, 4), "coolant_pink": ((.70, .16, .20), 0, .30, None, 0, 4),
    "yellow": ((.85, .52, .02), 0, .40, None, 0, 4), "red": ((.55, .02, .02), 0, .45, None, 0, 4),
    "blue": ((.03, .14, .48), 0, .42, None, 0, 4),
    "lead": ((.35, .35, .37), .9, .50, None, 0, 4), "labels": ("labels", 0, .45, None, 0, 1),
}


def fetch(work, source=SOURCE, sha=SHA256, name="source.glb"):
    path = work / name
    if not path.exists():
        print("Downloading a source car")
        with urllib.request.urlopen(source) as r:
            data = r.read()
        if hashlib.sha256(data).hexdigest() != sha:
            raise SystemExit("The downloaded car is not the expected file; stopping.")
        path.write_bytes(data)
    elif hashlib.sha256(path.read_bytes()).hexdigest() != sha:
        raise SystemExit(f"{path} is not the expected file. Delete it and run again.")
    return path


# ------------------------------------------------------------------ materials
def bsdf(m):
    return next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")


def new_materials(tex):
    out, images = {}, {}

    def image(name, colour):
        if name not in images:
            images[name] = bpy.data.images.load(f"{tex}/{name}.png")
            images[name].colorspace_settings.name = "sRGB" if colour else "Non-Color"
        return images[name]
    for name, (col, metal, rough, nrm, strength, _) in NEW_MATERIALS.items():
        m = bpy.data.materials.new(f"sedan_{name}")
        m.use_nodes = True
        nt, b = m.node_tree, bsdf(m)
        b.inputs["Metallic"].default_value, b.inputs["Roughness"].default_value = metal, rough
        if isinstance(col, str):
            t = nt.nodes.new("ShaderNodeTexImage"); t.image = image(col, True)
            nt.links.new(t.outputs[0], b.inputs["Base Color"])
        else:
            b.inputs["Base Color"].default_value = (*col, 1)
        if nrm:
            t = nt.nodes.new("ShaderNodeTexImage"); t.image = image(nrm, False)
            n = nt.nodes.new("ShaderNodeNormalMap"); n.inputs["Strength"].default_value = strength
            nt.links.new(t.outputs[0], n.inputs["Color"]); nt.links.new(n.outputs[0], b.inputs["Normal"])
        m.use_backface_culling = False
        out[name] = m
    return out


# Makers' names and emblems drawn into the source's textures, as fractions (left, top, right, bottom).
# (material, only its bump map?, places)
HIDDEN_NAMES = [
    ("Headlight_Insides", False, [(0, .830, .032, .930)]),
    ("Taillight", False, [(.510, .285, .630, .340)]),
    ("Front_Seat", True, [(.835, .425, .900, .450), (.300, .900, .345, .945)]),
    ("DoorPanelRear", False, [(.920, .617, .957, .693)]),
    ("DoorPanelFront", False, [(.232, .026, .262, .050), (.027, .528, .050, .554)]),
    ("Rims.001", False, [(.075, .885, .145, .960)]),
    ("Tire.001", True, [(.370, 0, 1, .498)]),            # the lettered outer sidewall
]


def rub_out(material, normals_only, rects):
    nt = material.node_tree
    for n in [n for n in nt.nodes if n.type == "TEX_IMAGE"]:
        bump = any(l.to_node.type == "NORMAL_MAP" for l in n.outputs[0].links)
        if normals_only and not bump:
            continue
        im = n.image
        w, h = im.size
        px = np.empty(w * h * 4, np.float32); im.pixels.foreach_get(px); px = px.reshape(h, w, 4)
        for x0, y0, x1, y1 in rects:
            area = px[h - round(y1 * h):h - round(y0 * h), round(x0 * w):round(x1 * w)]
            area[..., :3] = (.5, .5, 1) if bump else np.median(area[..., :3].reshape(-1, 3), 0)
        im.pixels.foreach_set(px.ravel()); im.update(); im.pack()


def fix_source_materials(tex):
    def setv(name, **kw):
        b = bsdf(bpy.data.materials[name])
        for k, v in kw.items():
            s = b.inputs[k.replace("_", " ")]
            for l in list(s.links):
                bpy.data.materials[name].node_tree.links.remove(l)
            s.default_value = v
    # A neutral silver, so the green-to-red status colours stand out against it.
    setv("Car_Paint", Base_Color=(.36, .375, .395, 1), Metallic=.85, Roughness=.36, Coat_Weight=1.0, Coat_Roughness=.03)
    setv("Glass", Base_Color=(.012, .014, .015, 1), Alpha=.50, Roughness=.02)
    setv("Glass_headlights", Base_Color=(.05, .05, .055, 1), Alpha=.16, Roughness=.02, Transmission_Weight=0)
    setv("Glass_Taillight", Base_Color=(.20, .003, .004, 1), Alpha=.72, Roughness=.05, Transmission_Weight=0)
    setv("GlassRunninglight", Base_Color=(.85, .87, .9, 1))
    setv("Translucent_Glass", Base_Color=(.42, .012, .012, 1), Alpha=1.0, Roughness=.22)
    setv("rubber", Base_Color=(.012, .012, .013, 1), Roughness=.6)
    setv("Plastic", Base_Color=(.018, .018, .020, 1), Roughness=.6)
    setv("heaxagon_glass", Base_Color=(.70, .32, .05, 1), Roughness=.4)
    for m in bpy.data.materials:
        if m.use_nodes and m.name not in GLASS and not m.name.startswith("sedan_"):
            a = bsdf(m).inputs["Alpha"]
            if not a.is_linked:
                a.default_value = 1.0
    # Plain cast calipers: the source's surface map carried a brake maker's name.
    setv("caliper", Base_Color=(.16, .165, .17, 1), Metallic=.75, Roughness=.42)
    nt = bpy.data.materials["caliper"].node_tree
    for l in list(bsdf(bpy.data.materials["caliper"]).inputs["Normal"].links):
        nt.links.remove(l)
    for mat, normals_only, rects in HIDDEN_NAMES:
        rub_out(bpy.data.materials[mat], normals_only, rects)
    for mat, name in (("infotainmentScreen", "screen_centre"), ("Speedometer", "screen_driver")):
        im = bpy.data.images.load(f"{tex}/{name}.png")
        for n in bpy.data.materials[mat].node_tree.nodes:
            if n.type == "TEX_IMAGE":
                n.image = im
        bsdf(bpy.data.materials[mat]).inputs["Emission Strength"].default_value = .6
    # Paint over the small flag tag sewn into the front seats.
    im = next(n.image for n in bpy.data.materials["Front_Seat"].node_tree.nodes
              if n.type == "TEX_IMAGE" and n.image.colorspace_settings.name == "sRGB")
    px = np.empty(im.size[0] * im.size[1] * 4, np.float32); im.pixels.foreach_get(px); px = px.reshape(-1, 4)
    r, g, b = px[:, 0], px[:, 1], px[:, 2]
    flag = (b > r + .06) | ((r > b + .30) & (g > b + .22)) | ((r > g + .25) & (r > b + .25))
    grid = flag.reshape(im.size[1], im.size[0])
    for _ in range(4):
        grid = grid | np.roll(grid, 1, 0) | np.roll(grid, -1, 0) | np.roll(grid, 1, 1) | np.roll(grid, -1, 1)
    px[grid.ravel(), :3] = np.median(px[:, :3], 0)
    im.pixels.foreach_set(px.ravel()); im.update(); im.pack()


# ------------------------------------------------------------------ sorting source objects into nodes
SIDE = {"L": "left", "R": "right", "FL": "front_left", "FR": "front_right", "RL": "rear_left", "RR": "rear_right"}


def node_for(base, mat, side):
    s = SIDE.get(side, "")
    if side in ("FL", "FR", "RL", "RR"):
        if base == "Tire":
            return f"part_tire_{s}"
        if base == "Caliper":
            return f"part_brake_pads_{s}"
        return f"cover_wheel_{s}" if base.startswith("Rim") else f"body_hub_{s}"
    glass = mat in GLASS
    if re.match(r"Door Front|FrontDoorGlass|Plane\.057|MIrror|Mirror", base):
        return f"cover_door_front_{s}"
    if re.match(r"Door Rear|RearDoorGlass|Plane\.027", base):
        return f"cover_door_rear_{s}"
    if base == "Hood":
        return "cover_hood"
    if base == "Trunk" or "Trunk" in base:
        return "cover_trunk"
    if re.search(r"Headlight|Runninglight|Turnsignal|Highbeam", base):
        return f"body_headlight_glass_{s}" if glass else f"part_headlight_{s}"
    if re.search(r"Taillight|ReverseLight", base):
        return f"body_taillight_glass_{s}" if glass else f"part_taillight_{s}"
    if base.startswith("WindsheildWiper"):
        return "part_wiper_" + ("left" if "Left" in base else "right")
    if base.startswith("SeatBelts"):
        return "part_seat_belts"
    if base == "SteeringWheel":
        return "part_airbags"
    if base.startswith("Exhaust System"):
        return "part_exhaust" if mat in ("Chrome", "tailpipes") else "body_exhaust_trim"
    if glass:
        return "body_glass"
    interior = {"Dashboard", "Vents", "Shell", "Driver Seat", "Passenger Seat", "Rear Seats", "CenterConsole", "Stalks",
                "CeilingConsole", "Floor", "Gas/Brake Pedal", "Rear Carpet", "RearShelf", "PlasticTrim", "Knobs",
                "SteeringColumn", "Shifterknob", "Shifterknob Crystal", "Driver Carpet", "PassengerCarpet",
                "RearviewMirror", "RearviewMirrorHolder", "SpeedoScreen", "InfoTainment Screen", "Plane.049", "Glovebox Handle"}
    return "body_interior" if base in interior else "body_shell"


def cut_underbody(obj):
    """The source hides the whole engine space behind one plastic sheet. Keep only its outer edges."""
    bm = bmesh.new(); bm.from_mesh(obj.data)
    for x in (-0.63, 0.63):
        bmesh.ops.bisect_plane(bm, geom=list(bm.verts) + list(bm.edges) + list(bm.faces), plane_co=(x, 0, 0), plane_no=(1, 0, 0))
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if abs(f.calc_center_median().x) < 0.63], context="FACES")
    bm.to_mesh(obj.data); bm.free()


def move_inner_lamps(nodes):
    """The inner ends of the taillights sit on the trunk lid, so they must open with it."""
    for name in [n for n in nodes if "taillight" in n]:
        for o in list(nodes[name]):
            me, x = o.data, 0.632
            bm = bmesh.new(); bm.from_mesh(me)
            inner = [f for f in bm.faces if abs(f.calc_center_median().x) < x and f.calc_center_median().z > 0.855]
            if not inner:
                bm.free(); continue
            c = o.copy(); c.data = me.copy(); bpy.context.scene.collection.objects.link(c)
            b2 = bm.copy(); b2.faces.ensure_lookup_table()
            keep = {f.index for f in inner}
            bmesh.ops.delete(b2, geom=[f for f in b2.faces if f.index not in keep], context="FACES")
            bmesh.ops.delete(bm, geom=inner, context="FACES")
            b2.to_mesh(c.data); bm.to_mesh(me); b2.free(); bm.free()
            nodes["cover_trunk"].append(c)
            if not me.polygons:
                nodes[name].remove(o); bpy.data.objects.remove(o)


def hood_liner(kit, hood):
    """Insulation pad on the underside of the hood."""
    rows = []
    for i in range(12):
        y = -2.20 + i * 0.085
        row = []
        for j in range(13):
            x = (j - 6) / 6 * (0.60 + 0.012 * i)
            ok, p, _, _ = hood.ray_cast(Vector((x, y, -1)), Vector((0, 0, 1)))
            row.append((x, y, (p.z if ok else 0.9) - 0.012))
        rows.append(row)
    kit.sheet("cover_hood", "insulation", rows, 0.006)


def place_plate(kit, bumper):
    """Lay the plate in the recess of the rear bumper."""
    hits = []
    for z in (0.44, 0.50):
        best = None
        for o in bumper:
            ok, p, _, _ = o.ray_cast(Vector((0.0, 4, z)), Vector((0, -1, 0)))
            if ok and (best is None or p.y > best.y):
                best = p.copy()
        hits.append(best)
    a, b = hits
    up = (b - a).normalized()
    out = Vector((1, 0, 0)).cross(up); out = out if out.y > 0 else -out
    m = Matrix((( 1, 0, 0), (0, 1, 0), (0, 0, 1))).to_4x4()
    m.col[1][:3], m.col[2][:3] = out, up
    m.translation = (a + b) / 2 + out * 0.006
    for o in kit.nodes["part_license_plate"]:
        o.data.transform(m)
    print("plate at", tuple(round(c, 3) for c in m.translation))


def place_pad(kit, wheel):
    ok, p, n, _ = wheel.ray_cast(Vector((0.385, 0.3, 1.05)), (Vector((0.385, -0.54, 0.85)) - Vector((0.385, 0.3, 1.05))).normalized())
    n = Vector((0, 0.94, 0.34))                    # tilt of the steering column
    right = Vector((-1, 0, 0)); up = n.cross(right)
    m = Matrix.Identity(4)
    m.col[0][:3], m.col[1][:3], m.col[2][:3] = right, up, n
    m.translation = p + n * 0.003
    for o in kit.nodes["part_airbags"]:
        o.data.transform(m)
    print("pad at", tuple(round(c, 3) for c in p), ok)


# ------------------------------------------------------------------ joining, shading, hinges
def join(objs, name):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    if len(objs) > 1:
        bpy.ops.object.join()
    o = bpy.context.view_layer.objects.active
    o.name = o.data.name = name
    o.data.validate()
    return o


def shade_corners(nodes, rays=20, reach=0.30):
    """Darken creases (ambient occlusion) in the vertex colours, so the engine bay and cabin have depth."""
    def tree(objs):
        vs, fs = [], []
        for o in objs:
            k = len(vs)
            vs += [v.co.copy() for v in o.data.vertices]
            fs += [[k + i for i in p.vertices] for p in o.data.polygons]
        return BVHTree.FromPolygons(vs, fs)
    rng = np.random.default_rng(3)
    d = rng.normal(size=(rays, 3)); d /= np.linalg.norm(d, axis=1, keepdims=True)
    dirs = [Vector(q) for q in d]
    moving = lambda n: n.startswith("cover_") or "glass" in n
    fixed = tree([o for n, o in nodes.items() if not moving(n) and "tire_front" not in n and "tire_rear" not in n])
    for name, o in nodes.items():
        if "glass" in name or name in ("cover_hood", "cover_trunk", "part_license_plate") or "light_" in name:
            continue
        bvh = tree([o]) if moving(name) or "part_tire" in name else fixed
        me = o.data
        lit = {i for i, m in enumerate(me.materials) if m.name == "Car_Paint" or m.name in GLASS}
        shade = np.ones(len(me.vertices), np.float32)
        paint = {v for p in me.polygons if p.material_index in lit for v in p.vertices}
        for v in me.vertices:
            if v.index in paint:
                continue
            p, open_ = v.co + v.normal * 0.0025, 0.0
            n = 0.0
            for q in dirs:
                c = q.dot(v.normal)
                q2 = q if c > 0 else -q
                w = abs(c); n += w
                hit = bvh.ray_cast(p, q2, reach)
                open_ += w if hit[0] is None else w * min(1.0, hit[3] / reach) ** 1.0
            shade[v.index] = 0.32 + 0.68 * (open_ / max(n, 1e-6)) ** 1.1
        col = me.color_attributes.new("ao", "BYTE_COLOR", "CORNER")
        loops = np.empty(len(me.loops), np.int32); me.loops.foreach_get("vertex_index", loops)
        rgba = np.ones((len(loops), 4), np.float32); rgba[:, :3] = shade[loops][:, None]
        col.data.foreach_set("color", rgba.ravel())
        me.color_attributes.active_color = col


def set_origin(o, p):
    p = Vector(p)
    o.data.transform(Matrix.Translation(-p))
    o.location = p


def animate(o, end_loc=None, end_rot=None):
    o.rotation_mode = "XYZ"
    act = bpy.data.actions.new("open_" + o.name.removeprefix("cover_"))
    o.animation_data_create().action = act
    path = "location" if end_loc is not None else "rotation_euler"
    start = Vector(getattr(o, path))
    delta = Vector(end_loc) if end_loc is not None else Vector(math.radians(a) for a in end_rot)
    for i in range(7):                       # eased, 0.6 s at 30 frames a second
        t = i / 6
        e = t * t * (3 - 2 * t)
        setattr(o, path, start + delta * e)
        o.keyframe_insert(path, frame=1 + i * 3)
    setattr(o, path, start)


def roll_away(o, out, along):
    """A wheel comes straight off, then rolls clear so the brake behind it can be seen."""
    act = bpy.data.actions.new("open_" + o.name.removeprefix("cover_"))
    o.animation_data_create().action = act
    o.rotation_mode = "XYZ"
    home = Vector(o.location)
    for i in range(13):
        t = i / 12
        a, b = min(1, t / 0.4), max(0, (t - 0.3) / 0.7)
        a, b = a * a * (3 - 2 * a), b * b * (3 - 2 * b)
        o.location = home + Vector((out * a, along * b, 0))
        o.rotation_euler = (-along * b / 0.36, 0, 0)
        o.keyframe_insert("location", frame=1 + i * 2); o.keyframe_insert("rotation_euler", frame=1 + i * 2)
    o.location, o.rotation_euler = home, (0, 0, 0)


def export(path):
    bpy.ops.export_scene.gltf(filepath=str(path), export_format="GLB", export_yup=True,
                              export_image_format="JPEG", export_jpeg_quality=86, export_animation_mode="ACTIONS",
                              export_vertex_color="ACTIVE", export_all_vertex_colors=False, export_skins=False, export_morph=False,
                              export_optimize_animation_size=False, export_apply=False, export_frame_range=False)
    print(f"{path.name} {path.stat().st_size / 1e6:.1f} MB")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", default="/tmp/sedan-build"); ap.add_argument("--out", default=str(OUT))
    ap.add_argument("--cache", action="store_true", help="reuse stage 1 from the last run")
    a = ap.parse_args()
    work, out = Path(a.work), Path(a.out)
    work.mkdir(parents=True, exist_ok=True); out.mkdir(parents=True, exist_ok=True)
    textures.make(str(work / "textures"))
    stage1 = work / "stage1.blend"
    if not (a.cache and stage1.exists()):
        body = sedan_body.build(str(fetch(work)))
        bpy.ops.file.pack_all()
        bpy.ops.wm.save_as_mainfile(filepath=str(stage1))
    bpy.ops.wm.open_mainfile(filepath=str(stage1))
    body = {tuple(o.name.split("|")): o for o in bpy.data.objects}

    fix_source_materials(work / "textures")
    mats = new_materials(work / "textures")
    nodes = {}
    for (base, mat, side), o in body.items():
        if base == "Underbody":
            cut_underbody(o)
        o.data.materials[0] = bpy.data.materials[SAME_AS.get(mat, mat)]
        nodes.setdefault(node_for(base, mat, side), []).append(o)

    kit = Kit(mats, {k: v[5] for k, v in NEW_MATERIALS.items()})
    for f in sedan_parts.ALL:
        f(kit)
    bpy.context.view_layer.update()
    place_plate(kit, [o for k, o in body.items() if k[1] == "Car_Paint" and k[0] in ("Bumper Rear", "Trunk")])
    place_pad(kit, body[("SteeringWheel", "Steeringwheel", "")])
    hood_liner(kit, body[("Hood", "Car_Paint", "")])
    move_inner_lamps(nodes)
    for n, objs in kit.nodes.items():
        nodes.setdefault(n, []).extend(objs)
    nodes = {n: join(objs, n) for n, objs in nodes.items()}
    shade_corners(nodes)
    low = min(v.co.z for n, o in nodes.items() if n.startswith("part_tire") for v in o.data.vertices)
    for o in nodes.values():                      # stand the tyres on the ground
        o.data.transform(Matrix.Translation((0, 0, -low)))

    # Hinges. A cover's origin sits on its hinge, and it opens with a short animation.
    for s, side in ((1, "left"), (-1, "right")):
        for end, y in (("front", -0.87), ("rear", 0.17)):
            o = nodes[f"cover_door_{end}_{side}"]
            set_origin(o, (s * 0.86, y, 0.7)); animate(o, end_rot=(0, 0, -s * 62))
        for end, y in (("front", sedan_parts.WHEEL_F), ("rear", sedan_parts.WHEEL_R)):
            o, t = nodes[f"cover_wheel_{end}_{side}"], nodes[f"part_tire_{end}_{side}"]
            p = (s * 0.82, y, sedan_parts.HUB_Z - low)
            set_origin(o, p); set_origin(t, p)
            t.parent = o; t.location = (0, 0, 0)
            roll_away(o, s * 0.42, -0.86 if end == "front" else 0.86)
    set_origin(nodes["cover_hood"], (0, -1.02, 1.03)); animate(nodes["cover_hood"], end_rot=(-58, 0, 0))
    set_origin(nodes["cover_trunk"], (0, 1.88, 1.09)); animate(nodes["cover_trunk"], end_rot=(72, 0, 0))

    tris = sum(len(p.vertices) - 2 for o in nodes.values() for p in o.data.polygons)
    print(f"{len(nodes)} nodes, {tris} triangles, {len({m for o in nodes.values() for m in o.data.materials})} materials")
    bpy.ops.wm.save_as_mainfile(filepath=str(work / "sedan.blend"))
    export(out / "model.glb")
    (out / "upkeep.json").write_text(sedan_info.upkeep())
    (out / "model.json").write_text(json.dumps(sedan_info.info(nodes), indent=2, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
