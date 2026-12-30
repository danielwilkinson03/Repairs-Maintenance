"""Builds content/vehicles/compact_suv: a compact SUV set out like a 2022 Nissan Rogue.

  pip install bpy==5.3.1 pillow numpy
  python3 tools/models/vehicles/suv.py [--work FOLDER] [--out FOLDER] [--cache]

No reusable model of that car exists, so the body starts from a similar free SUV, stretched to
published measurements. The cabin and wheels come from the same source as the sedan.
"""
import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import bpy  # must come before bmesh
import bmesh
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

import sedan
import sedan_body
import sedan_parts
import suv_body
import suv_info
import suv_parts
import textures
from kit import Kit
from suv_parts import V, at_wheel, cabin, move

SOURCE = "https://huggingface.co/datasets/allenai/objaverse/resolve/main/glbs/000-030/0ca0354c7b2a41bbb84c835ff046e8e5.glb"
SHA256 = "dd683a90f09d1f20ee367db67b6022d6869f5e5324de84b223158d48cd33774c"
OUT = HERE.parents[2] / "content/vehicles/compact_suv"
EXTRA = {
    "lens": ((.55, .60, .66), .2, .06, None, 0, 4), "lamp_white": ((.86, .88, .90), 0, .30, None, 0, 4),
    "lamp_red": ((.55, .012, .012), 0, .25, None, 0, 4), "lamp_dark": ((.030, .031, .034), .3, .28, None, 0, 4),
}
CABIN = {"Dashboard", "Vents", "Shell", "Driver Seat", "Passenger Seat", "Rear Seats", "CenterConsole", "Stalks", "CeilingConsole",
         "Floor", "Gas/Brake Pedal", "Rear Carpet", "PlasticTrim", "Knobs", "SteeringColumn", "Shifterknob", "Shifterknob Crystal",
         "Driver Carpet", "PassengerCarpet", "RearviewMirror", "RearviewMirrorHolder", "SpeedoScreen", "SpeedoGlass",
         "InfoTainment Screen", "Plane.049", "Glovebox Handle", "SeatBelts Front", "SeatBelts Rear", "SteeringWheel"}
HINGE_SLACK = 0.004


def tree(objs):
    vs, fs = [], []
    for o in objs:
        k = len(vs)
        vs += [v.co.copy() for v in o.data.vertices]
        fs += [[k + i for i in p.vertices] for p in o.data.polygons]
    return BVHTree.FromPolygons(vs, fs)


def copy_of(o, material):
    c = o.copy(); c.data = o.data.copy(); c.data.materials.clear(); c.data.materials.append(material)
    bpy.context.scene.collection.objects.link(c)
    return c


def inner_skin(o, material, by, most=700, shrink=0.965):
    """A lighter second layer inside a panel, moved by the given amount, so an open door is not paper thin.

    It is a little smaller than the panel so its edge stays hidden, and it faces the way it moved.
    """
    c = copy_of(o, material)
    c.modifiers.new("w", "WELD").merge_threshold = 1e-4
    c.modifiers.new("d", "DECIMATE").ratio = min(1.0, most / len(c.data.polygons))
    me = bpy.data.meshes.new_from_object(c.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    c.modifiers.clear(); c.data = me
    lo, hi = (Vector([f(v.co[i] for v in me.vertices) for i in range(3)]) for f in (min, max))
    mid, thin = (lo + hi) / 2, max(range(3), key=lambda i: abs(by[i]))
    for v in me.vertices:
        for i in range(3):
            if i != thin:
                v.co[i] = mid[i] + (v.co[i] - mid[i]) * shrink
        v.co += by
    me.update()
    if sum((p.normal.dot(by) * p.area for p in me.polygons)) < 0:
        me.flip_normals()
    return c


def keep_inside(objs, skin, gap=0.022):
    """Pull anything in the cabin that would stick out through the roof, pillars or doors back in."""
    for o in objs:
        for v in o.data.vertices:
            p = v.co
            c = Vector((0, min(1.5, max(-0.55, p.y)), min(1.15, p.z)))
            d = p - c
            far = d.length
            if far < 0.05:
                continue
            d.normalize()
            hit = skin.ray_cast(c, d, far + gap)
            if hit[0]:
                v.co = c + d * max(0.05, hit[3] - gap)
        o.data.update()


def door_panel(o, front):
    """Fit the sedan's door lining to the SUV's door."""
    a, b = ((-0.89, 0.12), (-0.79, 0.25)) if front else ((0.20, 1.06), (0.26, 1.13))

    def f(p):
        t = (p.y - a[0]) / (a[1] - a[0])
        s = 1 if p.x > 0 else -1
        z = 0.44 + (p.z - 0.35) * 0.965
        return V(p.x - s * (0.075 + 0.03 * max(0, z - 0.75)), b[0] + t * (b[1] - b[0]), z)
    move([o], f)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", default="/tmp/sedan-build"); ap.add_argument("--out", default=str(OUT))
    ap.add_argument("--cache", action="store_true", help="reuse the prepared cabin from the last run")
    a = ap.parse_args()
    work, out = Path(a.work), Path(a.out)
    work.mkdir(parents=True, exist_ok=True); out.mkdir(parents=True, exist_ok=True)
    textures.make(str(work / "textures"))
    stage1 = work / "stage1.blend"
    if not (a.cache and stage1.exists()):
        sedan_body.build(str(sedan.fetch(work)))
        bpy.ops.file.pack_all(); bpy.ops.wm.save_as_mainfile(filepath=str(stage1))
    suv_blend = work / "suv_body.blend"
    suv_body.build(str(sedan.fetch(work, SOURCE, SHA256, "suv_source.glb")))
    bpy.ops.wm.save_as_mainfile(filepath=str(suv_blend))

    bpy.ops.wm.open_mainfile(filepath=str(stage1))
    donor = {tuple(o.name.split("|")): o for o in bpy.data.objects}
    with bpy.data.libraries.load(str(suv_blend)) as (src, dst):
        dst.objects = [n for n in src.objects if "|" in n]
    skin = {}
    for o in dst.objects:
        bpy.context.scene.collection.objects.link(o)
        node, mat, _ = o.name.split("|")
        skin.setdefault((node, mat), []).append(o)

    sedan.fix_source_materials(work / "textures")
    sedan.NEW_MATERIALS.update(EXTRA)
    mats = sedan.new_materials(work / "textures")
    source = lambda m: bpy.data.materials[m]
    named = {"mirror": source("Chrome"), "Plastic": source("Plastic"), "Translucent_White": mats["lamp_white"], "Translucent_Glass": mats["lamp_red"]}
    nodes = {}

    # The steering wheel pad is placed on the sedan's wheel first, then both move together.
    pad = Kit(mats, {k: v[5] for k, v in sedan.NEW_MATERIALS.items()})
    sedan_parts.wheel_pad(pad)
    sedan.place_pad(pad, donor[("SteeringWheel", "Steeringwheel", "")])
    move(pad.nodes["part_airbags"], cabin)
    nodes["part_airbags"] = pad.nodes["part_airbags"]

    # Cabin, wheels and wipers from the sedan's source; the rest of that car is not used.
    for (base, mat, side), o in donor.items():
        o.data.materials[0] = source(sedan.SAME_AS.get(mat, mat))
        if side in ("FL", "FR", "RL", "RR"):
            move([o], at_wheel); node = sedan.node_for(base, mat, side)
        elif base in CABIN:
            move([o], cabin); node = sedan.node_for(base, mat, side)
        elif base in ("Plane.057", "Plane.027"):
            door_panel(o, base == "Plane.057"); node = sedan.node_for(base, mat, side)
        elif base.startswith("WindsheildWiper"):
            move([o], lambda p: V(p.x, p.y + 0.012, p.z + 0.072)); node = sedan.node_for(base, mat, side)
        else:
            bpy.data.objects.remove(o); continue
        nodes.setdefault(node, []).append(o)

    # Outer body
    hood = tree(skin[("cover_hood", "Car_Paint")])
    kit = Kit(mats, {k: v[5] for k, v in sedan.NEW_MATERIALS.items()})
    for (node, mat), objs in skin.items():
        if mat == "lamp":
            side = node.split("_")[1]
            head = node.startswith("head")
            t = tree(objs)
            for o in objs:
                back = inner_skin(o, mats["lamp_dark" if head else "lamp_red"], Vector((-0.030 if side == "left" else 0.030, 0.050, 0)) if head else Vector((-0.016 if side == "left" else 0.016, -0.006, 0)))
                back.data.flip_normals()
                nodes.setdefault(f"part_{node}", []).append(back)
                o.data.materials.append(source("Glass_headlights" if head else "Glass_Taillight"))
                nodes.setdefault("body_" + node.replace("light_", "light_glass_"), []).append(o)
            (suv_parts.lamp if head else suv_parts.tail)(kit, side, t, f"part_{node}")
            continue
        for o in objs:
            o.data.materials.append(named.get(mat) or source(mat))
            nodes.setdefault(node, []).append(o)
            if mat == "Car_Paint" and len(o.data.polygons) > 400 and node.startswith("cover_") and node != "cover_hood":
                if "door" in node:
                    inward = -0.04 if node.endswith("left") else 0.04
                    if max(abs(v.co.x) for v in o.data.vertices) < 0.93:      # the door itself, not its mirror
                        nodes[node].append(inner_skin(o, mats["bay_paint"], Vector((inward, 0, 0))))
                elif max(v.co.z for v in o.data.vertices) < 1.3:
                    nodes[node].append(inner_skin(o, mats["plastic"], Vector((0, -0.045, 0))))
    shut = [o for (n, m), v in skin.items() if m != "lamp" and n not in ("cover_hood",) for o in v]
    keep_inside([o for n in ("body_interior", "part_seat_belts") for o in nodes[n]], tree(shut))
    suv_parts.everything(kit, hood)
    roof = tree([o for (n, m), v in skin.items() if m == "Car_Paint" and n == "body_shell" for o in v])
    suv_parts.roof_rails(kit, [roof])
    suv_parts.rear_wiper(kit, tree(skin[("cover_tailgate", "Glass")]))
    console = tree(nodes["body_interior"])
    top = console.ray_cast(V(-0.03, -0.27, 1.2), V(0, 0, -1))[0]
    suv_parts.key_fob(kit, top + V(0, 0, 0.009))

    # Plate, in the recess of the tailgate
    sedan_parts.plate(kit)
    gate = tree(skin[("cover_tailgate", "Car_Paint")])
    p, q = (gate.ray_cast(V(0, 4, z), V(0, -1, 0))[0] for z in (0.83, 0.92))
    up = (q - p).normalized(); face = V(1, 0, 0).cross(up); face = face if face.y > 0 else -face
    m = Matrix.Identity(4); m.col[1][:3], m.col[2][:3] = face, up; m.translation = (p + q) / 2 + face * 0.006
    for o in kit.nodes["part_license_plate"]:
        o.data.transform(m)

    rows = []
    for i in range(12):
        y, row = -2.05 + i * 0.075, []
        edge = max((x / 100 for x in range(30, 80) if hood.ray_cast(V(x / 100, y, -1), V(0, 0, 1))[0]), default=0.5) - 0.10
        for j in range(13):
            x = (j - 6) / 6 * edge
            h = hood.ray_cast(V(x, y, -1), V(0, 0, 1))[0]
            row.append((x, y, (h.z if h else 0.95) - 0.020))
        rows.append(row)
    kit.sheet("cover_hood", "insulation", rows, 0.006)

    for n, objs in kit.nodes.items():
        nodes.setdefault(n, []).extend(objs)
    for o in [o for o in bpy.data.objects if o.name.startswith("unused")]:
        bpy.data.objects.remove(o)
    nodes = {n: sedan.join(objs, n) for n, objs in nodes.items()}
    sedan.shade_corners(nodes)
    low = min(v.co.z for n, o in nodes.items() if n.startswith("part_tire") for v in o.data.vertices)
    for o in nodes.values():
        o.data.transform(Matrix.Translation((0, 0, -low)))

    for s, side in ((1, "left"), (-1, "right")):
        for end, y in (("front", -0.82), ("rear", 0.245)):
            o = nodes[f"cover_door_{end}_{side}"]
            sedan.set_origin(o, (s * 0.85, y, 0.8)); sedan.animate(o, end_rot=(0, 0, -s * 62))
        for end, y in (("front", suv_body.AXLE_F), ("rear", suv_body.AXLE_R)):
            o, t = nodes[f"cover_wheel_{end}_{side}"], nodes[f"part_tire_{end}_{side}"]
            c = (s * 0.775, y, suv_body.HUB_Z - low)
            sedan.set_origin(o, c); sedan.set_origin(t, c)
            t.parent = o; t.location = (0, 0, 0)
            sedan.roll_away(o, s * 0.42, -0.86 if end == "front" else 0.86)
    sedan.set_origin(nodes["cover_hood"], (0, -1.11, 1.10)); sedan.animate(nodes["cover_hood"], end_rot=(-56, 0, 0))
    hinge = (0, 1.56, 1.585)
    sedan.set_origin(nodes["cover_tailgate"], hinge)
    for n in ("part_license_plate", "part_wiper_rear"):
        sedan.set_origin(nodes[n], hinge)
        nodes[n].parent = nodes["cover_tailgate"]; nodes[n].location = (0, 0, 0)
    sedan.animate(nodes["cover_tailgate"], end_rot=(78, 0, 0))

    tris = sum(len(p.vertices) - 2 for o in nodes.values() for p in o.data.polygons)
    print(f"{len(nodes)} nodes, {tris} triangles, {len({m for o in nodes.values() for m in o.data.materials})} materials")
    bpy.ops.wm.save_as_mainfile(filepath=str(work / "suv.blend"))
    sedan.export(out / "model.glb")
    (out / "upkeep.json").write_text(suv_info.upkeep())
    (out / "model.json").write_text(json.dumps(suv_info.info(nodes), indent=2, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
