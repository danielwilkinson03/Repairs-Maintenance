"""Checks that every part of a model can be seen, and so tapped, from some angle.

  python3 tools/models/vehicles/check_tappable.py content/vehicles/compact_suv

For each part it opens the covers listed in hiddenBy, looks from 74 directions and counts how much
of the part is in plain view. See-through surfaces don't block, as in the app. Fails if a part
never shows at least 1.5 square centimetres, or if the view the app flies to for it shows
under 8% of its surface and under 60 square centimetres.
"""
import json
import math
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

MIN_CM2 = 1.5
VIEW_SHARE, VIEW_CM2 = 0.08, 60


def main(folder):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(folder / "model.glb"))
    spec = json.loads((folder / "model.json").read_text())
    objs = [o for o in bpy.data.objects if o.type == "MESH"]
    scene = bpy.context.scene

    def geometry():
        bpy.context.view_layer.update()
        out = {}
        for o in objs:
            see_through = [m is not None and next((n.inputs["Alpha"].is_linked or n.inputs["Alpha"].default_value < .99
                           for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), False) for m in o.data.materials]
            vs = [o.matrix_world @ v.co for v in o.data.vertices]
            fs = [tuple(p.vertices) for p in o.data.polygons if not (see_through and see_through[p.material_index])]
            out[o.name] = (vs, fs)
        return out
    # The importer parks each animation on its own muted track. Play them all together.
    for o in objs:
        if o.animation_data:
            for t in o.animation_data.nla_tracks:
                strip = t.strips[0]
                action, slot = strip.action, strip.action_slot
            for t in list(o.animation_data.nla_tracks):
                o.animation_data.nla_tracks.remove(t)
            o.animation_data.action = action
            o.animation_data.action_slot = slot
    scene.frame_set(0); closed = geometry()
    scene.frame_set(100); opened = geometry()
    moved = {n for n in closed if closed[n][0] and (closed[n][0][0] - opened[n][0][0]).length > 1e-3}
    print("covers that open:", ", ".join(sorted(n for n in moved if n.startswith("cover_"))))
    trees = {k: {n: BVHTree.FromPolygons(*g[n]) for n in g if g[n][1]} for k, g in (("closed", closed), ("open", opened))}

    dirs = [Vector((math.cos(a) * math.cos(p), math.sin(a) * math.cos(p), math.sin(p)))
            for p in map(math.radians, (-50, -25, 5, 25, 50, 75)) for a in np.linspace(0, 2 * math.pi, 12, endpoint=False)]
    dirs += [Vector((0.001, 0, 1)), Vector((0.001, 0, -1))]
    rng = np.random.default_rng(1)
    bad = []
    for part in spec["parts"]:
        node = "part_" + part["id"]
        away = {"cover_" + c for c in part.get("hiddenBy", [])}
        riders = {o.name for o in objs if o.parent and o.parent.name in away}
        state = lambda n: "open" if n in (away | riders) & moved else "closed"
        scene_trees = [(n, trees[state(n)][n]) for n in trees["closed"] if not (n in away and n not in moved)]
        vs, fs = (opened if state(node) == "open" else closed)[node]
        tri = np.array([[vs[i] for i in f[:3]] for f in fs])
        cross = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
        area = np.linalg.norm(cross, axis=1) / 2
        pick = rng.choice(len(tri), 90, p=area / area.sum())
        w = rng.dirichlet((1, 1, 1), 90)
        pts = (tri[pick] * w[:, :, None]).sum(1)
        nrm = cross[pick] / np.maximum(2 * area[pick, None], 1e-12)
        best = (0, None)

        def shown(way, reach):
            """Square centimetres in view; `way` gives the direction from a point to the camera."""
            seen = 0
            for p, n in zip(pts, nrm):
                d = way(Vector(p))
                if all(t.ray_cast(Vector(p) + d * 0.0015, d, reach)[0] is None for _, t in scene_trees):
                    seen += abs(float(n @ np.array(d)))
            return seen / 90 * area.sum() * 1e4
        for d in dirs:
            cm2 = shown(lambda p: d, 12)
            if cm2 > best[0]:
                best = (cm2, d)
        yaw = round(math.degrees(math.atan2(best[1].x, -best[1].y))) % 360 if best[1] else None
        pitch = round(math.degrees(math.asin(max(-1, min(1, best[1].z))))) if best[1] else None
        view = next((v for v in spec["views"] if v["id"] == part.get("view", part["id"])), None)
        note, ok = "", best[0] >= MIN_CM2
        if view:
            def eye(yaw, pitch):
                a, b = math.radians(yaw), math.radians(pitch)
                x, y, z = view["target"]
                return Vector((x, -z, y)) + Vector((math.sin(a) * math.cos(b), -math.cos(a) * math.cos(b), math.sin(b))) * view["distance"]

            def from_eye(yaw, pitch):
                e = eye(yaw, pitch)
                return shown(lambda p: (e - p).normalized(), view["distance"])
            now = from_eye(view["yaw"], view["pitch"])
            share = now / (area.sum() * 1e4)
            note = f"; its own view shows {now:.1f} cm2 ({share:.0%})"
            if share < VIEW_SHARE and now < VIEW_CM2:
                ok = False
                tries = sorted(((from_eye(a, b), a, b) for a in range(0, 360, 15) for b in (-55, -40, -25, -8, 5, 20, 35, 50, 65, 80)), reverse=True)
                note += "; better: " + ", ".join(f"yaw {a} pitch {b} {c:.0f} cm2" for c, a, b in tries[:4])
        if not ok:
            bad.append(part["id"])
        print(f"{'ok ' if ok else 'BAD'} {part['id']:28} {best[0]:8.1f} cm2 in view, best from yaw {yaw}, pitch {pitch}{note}")
    print(f"{len(spec['parts']) - len(bad)} of {len(spec['parts'])} parts can be tapped")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1])))
