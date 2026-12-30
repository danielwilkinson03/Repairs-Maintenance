"""Stage 1 of the sedan: turn the source car into a lighter, unbranded one.

Removes every maker's badge, splits the left and right sides apart, reduces the
triangle count, and copies the smooth shading of the original onto the result so
the paint still reflects cleanly.
"""
import re

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

# Badges, lettering and the camera that sat inside the front badge.
BRANDING = re.compile(
    r"^(Lettering|Emblem|Rim Emblem|SteeringWheel Emblem|Logo|FrontCamera|Null_null)", re.I)

# Final triangle budget per source object (both sides together).
BUDGET = {
    "Body Frame|Car_Paint": 9800, "Bumper Front|Car_Paint": 8000, "Bumper Rear|Car_Paint": 4400,
    "Door Front|Car_Paint": 4800, "Door Rear|Car_Paint": 4800, "Fender Front|Car_Paint": 3400,
    "Hood|Car_Paint": 3000, "CeilingConsole|Shell": 700, "Floor|Shell": 1400,
    "Gas/Brake Pedal|Plastic": 700, "Rear Carpet|Shell": 400, "RearShelf|Shell": 1200,
    "Driver Carpet|Shell": 400, "PassengerCarpet|Shell": 400, "PlasticTrim|Shell": 700,
    "Frame ReverseLight|Taillight": 500, "Body Frame|rubber": 1900, "Knobs|Dashboard": 900,
    "Shell Headlight|Headlight_Insides": 1000, "Glass Headlight|Black_Glass": 1000, "Underbody|Plastic": 6500, "Glass Headlight|Glass_headlights": 1800,
    "Chrome Frame Taillight|Taillight": 1500, "Frame 2 Taillight|Taillight": 800,
    "Frame Taillight|Taillight": 1000, "Taillight glass|Glass": 1200,
    "Taillight glass|Glass_Taillight": 900, "WindsheildWiper Left|Metal_Black_Rough": 1100,
    "WindsheildWiper Right|Metal_Black_Rough": 1100, "Windsheild|Glass": 800,
    "Windsheild Null|null": 700, "SunRoof|Glass": 500, "Hood|Plastic": 500,
    "Door Front Handle|Chrome": 700, "Door Rear Handle|Chrome": 700,
    "Door Front Handle|Car_Paint": 700, "Door Rear Handle|Car_Paint": 700,
    "FrontDoorGlass|Glass": 700, "RearDoorGlass|Glass": 500, "Windsheild Rear|Glass": 700,
    "Door Front|Chrome": 700, "Door Rear|Chrome": 600, "QuarterPanel Chrome|Chrome": 400,
    "Grille|Chrome": 1200, "Rear Seats|Rear_Seats": 4400, "Trunk|Car_Paint": 3200, "MIrror|Car_Paint": 1800,
    "MIrror|Black_Glossy": 900, "Grille|Black_Glossy": 5500, "LowerGrille|Plastic": 5200,
    "Dashboard|Dashboard": 6500, "Vents|Dashboard": 2400, "Shell|Shell": 6500,
    "Plane.057|DoorPanelFront": 4600, "Plane.027|DoorPanelRear": 4200,
    "Driver Seat|Front_Seat": 4600, "Passenger Seat|Front_Seat": 4600,
    "SeatBelts Rear|Rear_Seats": 1300,
    "SeatBelts Front|Shell": 1500, "CenterConsole|CenterConsole": 3000,
    "SteeringWheel|Steeringwheel": 3000, "Stalks|Steeringwheel": 900,
    "Emitters Headlight|Headlight_Insides": 2600, "Diffusers Taillight|Translucent_Glass.001": 900,
    "MainReflectors Taillight|emission": 700, "Exhaust System|Black_Glossy": 900,
    "Exhaust System|tailpipes": 900,
}
WHEEL_BUDGET = {
    "Rim|Rims.001": 5000, "Tire|Tire.001": 6600,
    "Caliper|caliper": 3000,
    "Caliper|Metal_Rough.001": 500, "Caliper|Plastic.001": 400, "Wheelhub|metal_rough.002": 900,
    "Wheelhub|chrome.001": 220, "Rim Bolt|Rims.001": 260,
}
DEFAULT_RATIO = 0.075   # everything not listed
DEFAULT_MIN = 60
DETAIL = 0.43           # scales everything except the paint, where flaws show most


def base_name(obj):
    name = (obj.parent.name if obj.parent else obj.name).strip()
    return re.sub(r"\s*_+$", "", name).strip()


def load(path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=path, merge_vertices=True)
    bpy.context.view_layer.update()
    groups = {}
    for obj in [o for o in bpy.data.objects if o.type == "MESH"]:
        base = base_name(obj)
        if BRANDING.match(base) or BRANDING.match(obj.name):
            continue
        groups.setdefault((base, obj.data.materials[0].name), []).append(obj)
    return groups


def world_arrays(objs):
    """Merge objects into plain arrays: vertices, triangles, corner UVs, corner normals."""
    vs, ts, uvs, ns, off = [], [], [], [], 0
    for obj in objs:
        me = obj.data
        me.calc_loop_triangles()
        mw = np.array(obj.matrix_world)
        co = np.empty(len(me.vertices) * 3, np.float32)
        me.vertices.foreach_get("co", co)
        co = co.reshape(-1, 3) @ mw[:3, :3].T + mw[:3, 3]
        tri = np.empty(len(me.loop_triangles) * 3, np.int32)
        me.loop_triangles.foreach_get("vertices", tri)
        lps = np.empty(len(me.loop_triangles) * 3, np.int32)
        me.loop_triangles.foreach_get("loops", lps)
        nrm = np.empty(len(me.loops) * 3, np.float32)
        me.corner_normals.foreach_get("vector", nrm)
        nmat = np.linalg.inv(mw[:3, :3]).T
        nrm = nrm.reshape(-1, 3) @ nmat.T
        nrm /= np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-9)
        uv = np.zeros(len(me.loops) * 2, np.float32)
        if me.uv_layers:
            me.uv_layers[0].data.foreach_get("uv", uv)
        flip = np.linalg.det(mw[:3, :3]) < 0
        tri, lps = tri.reshape(-1, 3), lps.reshape(-1, 3)
        if flip:
            tri, lps = tri[:, ::-1], lps[:, ::-1]
        vs.append(co); ts.append(tri + off); off += len(co)
        uvs.append(uv.reshape(-1, 2)[lps]); ns.append(nrm[lps])
    return np.concatenate(vs), np.concatenate(ts), np.concatenate(uvs), np.concatenate(ns)


def make_mesh(name, v, t, uv=None, n=None, mat=None):
    used, inv = np.unique(t.ravel(), return_inverse=True)
    v, t = v[used], inv.reshape(-1, 3)
    me = bpy.data.meshes.new(name)
    me.from_pydata(v.tolist(), [], t.tolist())
    if uv is not None:
        me.uv_layers.new(name="UVMap").data.foreach_set("uv", uv.astype(np.float32).ravel())
    if mat:
        me.materials.append(mat)
    me.polygons.foreach_set("use_smooth", np.ones(len(me.polygons), bool))
    if n is not None:
        me.normals_split_custom_set(n.reshape(-1, 3).tolist())
    obj = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def reduce_mesh(name, v, t, uv, n, mat, target):
    """Collapse to `target` triangles, then re-sample normals from the original."""
    obj = make_mesh(name, v, t, uv, None, mat)
    bpy.context.view_layer.objects.active = obj
    weld = obj.modifiers.new("w", "WELD"); weld.merge_threshold = 2e-5
    dec = obj.modifiers.new("d", "DECIMATE")
    dec.ratio = min(1.0, target / len(t)); dec.use_collapse_triangulate = True
    dg = bpy.context.evaluated_depsgraph_get()
    low = bpy.data.meshes.new_from_object(obj.evaluated_get(dg))
    bpy.data.objects.remove(obj)
    low.calc_loop_triangles()
    nt = len(low.loop_triangles)
    lv = np.empty(len(low.vertices) * 3, np.float32); low.vertices.foreach_get("co", lv); lv = lv.reshape(-1, 3)
    lt = np.empty(nt * 3, np.int32); low.loop_triangles.foreach_get("vertices", lt); lt = lt.reshape(-1, 3)
    ll = np.empty(nt * 3, np.int32); low.loop_triangles.foreach_get("loops", ll)
    luv = np.empty(len(low.loops) * 2, np.float32); low.uv_layers[0].data.foreach_get("uv", luv)
    luv = luv.reshape(-1, 2)[ll].reshape(-1, 3, 2)
    bpy.data.meshes.remove(low)

    bvh = BVHTree.FromPolygons(v.tolist(), t.tolist())
    p = lv[lt]
    fn = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
    area = np.linalg.norm(fn, axis=1)
    keep = area > 1e-12
    p, lt, luv, fn = p[keep], lt[keep], luv[keep], fn[keep] / area[keep, None]
    # Look a little inside each corner, so an edge picks the normal of its own side, and
    # further in if what it finds still belongs to a neighbouring surface.
    inward = p.mean(1, keepdims=True) - p
    dist = np.maximum(np.linalg.norm(inward, axis=2, keepdims=True), 1e-9)
    out = np.repeat(fn[:, None, :], 3, 1)
    va, vb, vc = v[t[:, 0]], v[t[:, 1]], v[t[:, 2]]

    def sample(point):
        loc, _, idx, _ = bvh.find_nearest(Vector(point))
        if idx is None:
            return None
        e0, e1, e2 = vb[idx] - va[idx], vc[idx] - va[idx], np.array(loc) - va[idx]
        d00, d01, d11, d20, d21 = e0 @ e0, e0 @ e1, e1 @ e1, e2 @ e0, e2 @ e1
        den = d00 * d11 - d01 * d01
        if abs(den) < 1e-20:
            return None
        w1 = min(max((d11 * d20 - d01 * d21) / den, 0), 1)
        w2 = min(max((d00 * d21 - d01 * d20) / den, 0), 1)
        m = n[idx, 0] * (1 - w1 - w2) + n[idx, 1] * w1 + n[idx, 2] * w2
        return m / max(np.linalg.norm(m), 1e-9)
    for i in range(len(p)):
        for k in range(3):
            best, score = fn[i], 0.80
            for step in (0.012, 0.030, 0.080):
                d = dist[i, k, 0]
                m = sample(p[i, k] + inward[i, k] / d * min(d * 0.6, step))
                if m is not None and m @ fn[i] > score:
                    best, score = m, m @ fn[i]
                if score > 0.95:
                    break
            out[i, k] = best
    # Corners that nearly agree share one averaged normal: smoother paint and a smaller file.
    order = np.argsort(lt.ravel(), kind="stable")
    flat, ids = out.reshape(-1, 3), lt.ravel()[order]
    for grp in np.split(order, np.flatnonzero(np.diff(ids)) + 1):
        left = list(grp)
        while left:
            near = [c for c in left if flat[c] @ flat[left[0]] > 0.90]
            mean = flat[near].sum(0)
            flat[near] = mean / np.linalg.norm(mean)
            left = [c for c in left if c not in near]
    out = flat.reshape(-1, 3, 3)
    return lv, lt, luv, out


WHEEL = re.compile(r"^(.*?)s? (FL|FR|RL|RR)$")


def build(path):
    """Return {(base name, material, side): object}; side is L, R, FL.. or ''."""
    groups = load(path)
    split = re.compile(r"Door|Plane\.0[25]7|MIrror|Mirror|Headlight|Taillight|Runninglight|Turnsignal|Highbeam|ReverseLight|Foglight|Fender Front|SeatBelts Front", re.I)
    result, sources = {}, [o for o in bpy.data.objects if o.type == "MESH"]
    # The source has a charging socket on the left front fender. This is a petrol
    # car, so the plain right fender is mirrored over it.
    for (base, mat), objs in groups.items():
        if base.startswith("Brake Disc"):        # redrawn in sedan_parts.py
            continue
        v, t, uv, n = world_arrays(objs)
        key = f"{base}|{mat}"
        wheel = WHEEL.match(base)
        if wheel:
            wkey = f"{wheel.group(1)}|{mat}"
            sides = [(wheel.group(2), np.ones(len(t), bool), WHEEL_BUDGET.get(wkey, 300))]
            base = wheel.group(1)
        else:
            target = BUDGET.get(key, max(DEFAULT_MIN, len(t) * DEFAULT_RATIO))
            cx = v[t][:, :, 0].mean(1)
            if split.search(base) and "Trunk" not in base and (cx > 0).any() and (cx < 0).any():
                sides = [("R", cx <= 0, target / 2), ("L", cx > 0, target / 2)]
            else:
                sides = [("", np.ones(len(t), bool), target)]
        for side, mask, target in sides:
            label = f"{base}|{mat}|{side}"
            if mat != "Car_Paint":
                target = max(DEFAULT_MIN, target * DETAIL)
            lv, lt, luv, ln = reduce_mesh(label, v, t[mask], uv[mask], n[mask], None, target)
            if base == "Fender Front" and side == "L":
                m = np.array([-1, 1, 1], np.float32)
                lv, lt, luv, ln = right[0] * m, right[1][:, ::-1], right[2][:, ::-1], right[3][:, ::-1] * m
            right = (lv, lt, luv, ln)
            result[(base, mat, side)] = make_mesh(label, lv, lt, luv, ln, bpy.data.materials[mat])
    for o in sources:
        bpy.data.objects.remove(o)
    for o in [o for o in bpy.data.objects if o.type == "EMPTY"]:
        bpy.data.objects.remove(o)
    return result


if __name__ == "__main__":
    import sys
    parts = build(sys.argv[-2])
    print("TOTAL", sum(len(o.data.polygons) for o in parts.values()))
    for k, o in parts.items():
        c = np.array([v.co for v in o.data.vertices])
        if np.abs(c).max() > 2.6:
            print("T outlier", k, c.min(0), c.max(0))
    for k, o in sorted(parts.items(), key=lambda x: -len(x[1].data.polygons))[:60]:
        print("T", len(o.data.polygons), k)
    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=sys.argv[-1])
