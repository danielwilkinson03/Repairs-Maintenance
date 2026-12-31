"""Stage 1 of the compact SUV: the outer body.

Takes a free compact SUV, drops its badges, wheels and flat textures, sorts its panels so the
hood, doors and tailgate can open, and stretches it to published outside measurements.
"""
import bpy
import numpy as np

from sedan_body import reduce_mesh, make_mesh, world_arrays

# 183.0 in long, 72.4 in wide, 66.5 in high to the roof rails, 106.5 in between the axles.
AXLE_F, AXLE_R, HUB_Z = -1.3525, 1.3525, 0.371
WIDE, HIGH = 2.56e-3, 2.70e-3                 # metres per source unit
Y_FROM, Y_TO = (-868, -511, 504, 848), (-2.2825, AXLE_F, AXLE_R, 2.3655)
DROP = ("Circle.002_Main", "Circle.001_Wheels", "Plane.020_Wheels", "Circle_Plastic", "Bottom_Dark", "Cylinder.003_Plastic",
        "Cylinder.004_Plastic", "Cylinder.001_Wheels", "Cylinder_Protectors", "Tubes_Wheels")
# object prefix: (node, material); {s} is the side
WHOLE = {
    "Plane.012_Plastic": ("body_shell", "Black_Glossy"), "Plane.013_Plastic": ("body_shell", "Plastic"),
    "Plane.004_Plastic": ("body_shell", "Plastic"), "Plane.002_Wheels": ("body_shell", "Chrome"),
    "Circle.003_Lights": ("body_shell", "Translucent_White"), "Plane.024_BackLights": ("body_shell", "Translucent_Glass"),
    "Plane.011_Plastic": ("cover_tailgate", "Black_Glossy"), "Plane.023_BackLights": ("cover_tailgate", "Translucent_Glass"),
    "Plane.010_BackLights": ("taillight_{s}", "lamp"), "Plane.005_Lights": ("headlight_{s}", "lamp"),
    "Plane.021_Main": ("cover_door_front_{s}", "Car_Paint"), "Plane.022_Main": ("handles", "Car_Paint"),
}
BUDGET = {"Car_Paint": 0.80, "Plastic": 0.27, "Glass": 1.0, "lamp": 1.0}   # share of the source triangles kept


def stretch(v):
    """Source units to metres, with the axles where they belong and no crease in between."""
    y = v[:, 1]
    k = np.linspace(-110, 110, 23)
    ys = np.mean([np.interp(y + d, (-2000,) + Y_FROM + (2000,), (Y_TO[0] - 1132 * 2.6e-3,) + Y_TO + (Y_TO[-1] + 1152 * 2.9e-3,)) for d in k], 0)
    return np.stack([v[:, 0] * WIDE, ys, v[:, 2] * HIGH], 1).astype(np.float32)


def islands(v, t):
    """Label triangles by connected piece."""
    _, w = np.unique(np.round(v, 2), axis=0, return_inverse=True)
    w = w.ravel()
    lab = np.arange(w.max() + 1)
    tw = w[t]
    while True:
        m = lab[tw].min(1)
        new = lab.copy()
        for c in range(3):
            np.minimum.at(new, tw[:, c], m)
        new = new[new]
        if (new == lab).all():
            return lab[tw[:, 0]]
        lab = new


def paint_normals(v, t, limit=0.80):
    """Corner normals that stop at real edges; the source blends panels into their folded rims."""
    _, w = np.unique(np.round(v, 5), axis=0, return_inverse=True)
    tw = w.ravel()[t]
    big = np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]]).astype(np.float64)
    unit = big / np.maximum(np.linalg.norm(big, axis=1, keepdims=True), 1e-15)
    around = {}
    for i, tri in enumerate(tw):
        for q in tri:
            around.setdefault(q, []).append(i)
    out = np.repeat(unit[:, None, :], 3, 1)
    for i, tri in enumerate(tw):
        for k, q in enumerate(tri):
            near = np.array(around[q])
            m = big[near[unit[near] @ unit[i] > limit]].sum(0)
            size = np.linalg.norm(m)
            if size > 0:
                out[i, k] = m / size
    return out.astype(np.float32)


def panel(kind, lo, hi):
    """Which node a loose piece of the painted body, glass or black trim belongs to."""
    c = (lo + hi) / 2
    s = "left" if c[0] > 0 else "right"
    side = abs(c[0]) > 150
    if kind == "Body":
        if side and hi[2] < 445 and lo[1] > -325 and hi[1] < 470 and hi[1] - lo[1] > 300:
            return f"cover_door_{'front' if c[1] < 50 else 'rear'}_{s}"
        if lo[2] > 290 and hi[1] < -400:
            return "cover_hood"
        if lo[1] > 700 and hi[0] < 270:
            return "cover_tailgate"
        if lo[1] > 550 and lo[2] > 500:
            return "cover_tailgate"                                # spoiler
        return "body_shell"
    if kind == "Glass":
        if not side:
            return "cover_tailgate" if c[1] > 0 else "body_glass"
        if lo[1] >= 375 and hi[1] > 500:
            return "body_glass"
        return f"cover_door_{'front' if hi[1] < 110 else 'rear'}_{s}"
    if side and lo[2] > 390 and hi[1] < 460 and lo[1] > -300:
        return f"cover_door_{'front' if hi[1] < 130 else 'rear'}_{s}"
    return "body_shell"


def build(path):
    """Return {(node, material): [objects]} plus the untouched lamp and door surfaces."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=path, merge_vertices=True)
    bpy.context.view_layer.update()
    out = {}
    src = [o for o in bpy.data.objects if o.type == "MESH"]
    for o in src:
        if o.name.startswith(DROP):
            continue
        v, t, uv, n = world_arrays([o])
        lab = islands(v, t)
        for i in np.unique(lab):
            tri = t[lab == i]
            p = v[tri].reshape(-1, 3)
            lo, hi = p.min(0), p.max(0)
            s = "left" if lo[0] + hi[0] > 0 else "right"
            rule = next((r for k, r in WHOLE.items() if o.name.startswith(k)), None)
            if rule:
                node, mat = rule[0].format(s=s), rule[1]
                if node == "handles":
                    node = f"cover_door_{'front' if hi[1] < 200 else 'rear'}_{s}"
            elif o.name.startswith("Body"):
                node, mat = panel("Body", lo, hi), "Car_Paint"
            elif o.name.startswith("Glass"):
                node, mat = panel("Glass", lo, hi), "Glass"
                if hi[2] < 455:
                    mat = "mirror"
            else:
                node, mat = panel("Trim", lo, hi), "Plastic"
            out.setdefault((node, mat), []).append((v, tri, uv[lab == i], n[lab == i]))
    objs = {}
    grow = np.array([1 / WIDE, 1 / 2.7e-3, 1 / HIGH])
    for (node, mat), pieces in out.items():
        for j, (v, tri, uv, n) in enumerate(pieces):
            n2 = n * grow; n2 /= np.maximum(np.linalg.norm(n2, axis=2, keepdims=True), 1e-9)
            if mat == "Car_Paint":
                n2 = paint_normals(stretch(v), tri)
            keep = min(3450 if "door" in node else 5200, max(60, len(tri) * BUDGET.get(mat, 0.4))) if len(tri) > 60 else len(tri)
            lv, lt, luv, ln = reduce_mesh(node, stretch(v), tri, uv, n2, None, keep)
            objs.setdefault((node, mat), []).append(make_mesh(f"{node}|{mat}|{j}", lv, lt, luv, ln))
    for o in src + [o for o in bpy.data.objects if o.type == "EMPTY"]:
        bpy.data.objects.remove(o)
    return objs


if __name__ == "__main__":
    import sys
    objs = build(sys.argv[1])
    for k, v in sorted(objs.items()):
        a = np.concatenate([np.array([q.co for q in o.data.vertices]) for o in v])
        print("P", k, len(v), sum(len(o.data.polygons) for o in v), a.min(0).round(2), a.max(0).round(2))
    print("P total", sum(len(o.data.polygons) for v in objs.values() for o in v))
