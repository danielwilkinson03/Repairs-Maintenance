"""Check that each part can be seen when the app moves in on it, with the covers that hide it faded.

Parts without a camera view are checked from the angle the app works out for them, starting at its opening angle.

Usage: python check_visible.py <model folder>
Prints how wide and tall the visible area is on a 1280 x 1342 viewer. Fails if any part is under 12 pixels.
"""
import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "preview"))
from preview import best_yaw, framing  # the same sums as the app

W, H, FOV, STEP = 1280, 1342, math.radians(28), 4
folder = sys.argv[1]
spec = json.load(open(f"{folder}/model.json"))
views = {v["id"]: v for v in spec["views"]}
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=f"{folder}/model.glb")
bpy.context.view_layer.update()


def owner(o):
    while o and not o.name.startswith("part_"):
        o = o.parent
    return o.name[5:] if o else None


solids = [(o, owner(o)) for o in bpy.data.objects if o.type == "MESH"]


def bounds(objects):
    """Box in the model's own axes: lowest corner, then highest."""
    c = [o.matrix_world @ Vector(c) for o in objects for c in o.bound_box]
    c = [(p.x, p.z, -p.y) for p in c]
    return [min(a) for a in zip(*c)] + [max(a) for a in zip(*c)]


def guess(part):
    """Same as ModelViewState.showPart for a part without a view."""
    box, b = bounds(o for o, _ in solids), bounds(o for o, p in solids if p == part)
    yaw, pitch = best_yaw(b, box, 35), 18
    far = framing(box[:3], box[3:], W, H, yaw, pitch)[1]
    target, near = framing(b[:3], b[3:], W, H, yaw, pitch)
    return dict(id="(worked out)", target=target, distance=min(far, max(near * 2.2, far * 0.15)), yaw=yaw, pitch=pitch)


bad = []
for p in spec["parts"]:
    if "view" in p and p["view"] not in views:
        sys.exit(f"{p['id']} points to a view that does not exist: {p['view']}")
    v = views.get(p.get("view", p["id"])) or guess(p["id"])
    hidden = {f"cover_{c}" for c in p.get("hiddenBy", [])}
    verts, faces, who = [], [], []
    for o, part in solids:
        if o.name in hidden:
            continue
        n = len(verts)
        verts += [o.matrix_world @ x.co for x in o.data.vertices]
        faces += [[n + i for i in f.vertices] for f in o.data.polygons]
        who += [part] * len(o.data.polygons)
    tree = BVHTree.FromPolygons(verts, faces)
    yaw, pitch = math.radians(v["yaw"]), math.radians(v["pitch"])
    out = Vector((math.sin(yaw) * math.cos(pitch), -math.cos(yaw) * math.cos(pitch), math.sin(pitch)))
    x, y, z = v["target"]
    eye = Vector((x, -z, y)) + out * v["distance"]
    right = (-out).cross(Vector((0, 0, 1))).normalized()
    up = right.cross(-out)
    k = math.tan(FOV / 2) / (H / 2)
    # only cast where the part's outline can be
    pts = [o.matrix_world @ Vector(c) - eye for o, part in solids if part == p["id"] and o.name not in hidden for c in o.bound_box]
    proj = [(q.dot(right) / -q.dot(out) / k, q.dot(up) / -q.dot(out) / k) for q in pts if -q.dot(out) > 0.1]
    x0, x1 = max(-W / 2, min(a for a, _ in proj) - 2), min(W / 2, max(a for a, _ in proj) + 2)
    y0, y1 = max(-H / 2, min(b for _, b in proj) - 2), min(H / 2, max(b for _, b in proj) + 2)
    step = max(1.0, min(STEP, (x1 - x0) / 20, (y1 - y0) / 20))
    hits = []
    b = y0
    while b <= y1:
        a = x0
        while a <= x1:
            i = tree.ray_cast(eye, (-out + right * a * k + up * b * k).normalized())[2]
            if i is not None and who[i] == p["id"]:
                hits.append((a, b))
            a += step
        b += step
    w = max(a for a, _ in hits) - min(a for a, _ in hits) if hits else 0
    h = max(b for _, b in hits) - min(b for _, b in hits) if hits else 0
    print(f"SEEN {p['id']:32}{v['id']:18}{w:5.0f} x {h:.0f}")
    if min(w, h) < 12:
        bad.append(p["id"])
print("TOO SMALL OR HIDDEN:", bad or "none")
sys.exit(bool(bad))
