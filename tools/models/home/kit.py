"""Small modelling kit on top of Blender (bpy). House space: x right, y up, z toward the street."""
import contextlib
import math
import os

import bpy
import bmesh
from mathutils import Matrix, Vector

NODES = {}  # node path -> dict(verts, faces, mats, uvs)
MATS = {}  # name -> (bpy material, texture size in metres, rotate uv)
IMPORTED = {}  # model name -> first object made from it
_cur = None
_mirror = None  # (x of the mirror line, node, material swaps) while drawing the reflected home
TEX = None
ORIGIN_X = 0.0  # house x that becomes 0 in the file


def use(path):
    """Following shapes go into this node, for example 'part_roof/cover_back_roof'."""
    global _cur
    if _mirror:
        path = _mirror[1]
    _cur = NODES.setdefault(path, dict(verts=[], faces=[], mats=[], uvs=[], names=[]))


@contextlib.contextmanager
def mirrored(x, node, swap):
    """Shapes drawn inside are reflected about a vertical line and all go into one node."""
    global _mirror
    _mirror = (x, node, swap)
    try:
        yield
    finally:
        _mirror = None


def to_b(p):
    return Vector((p[0] - ORIGIN_X, -p[2], p[1]))


def _image(name, data=False, optional=False):
    path = f"{TEX}/{name}.jpg"
    if not os.path.exists(path):
        if optional:
            return None
        raise FileNotFoundError(path)
    im = bpy.data.images.load(path, check_existing=True)
    if data:
        im.colorspace_settings.name = "Non-Color"
    return im


def material(name, color=(1, 1, 1), rough=0.6, metal=0.0, tex=None, size=1.0, nor=1.0, emit=None, turn=False, coat=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.use_backface_culling = False
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if coat:
        b.inputs["Coat Weight"].default_value = coat
        b.inputs["Coat Roughness"].default_value = 0.08
    if emit:
        b.inputs["Emission Color"].default_value = (*emit, 1)
        b.inputs["Emission Strength"].default_value = 1.0
    if tex:
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = _image(tex + "_col")
        nt.links.new(t.outputs[0], b.inputs["Base Color"])
        im = _image(tex + "_nor", True, optional=True)
        if im and nor:
            t = nt.nodes.new("ShaderNodeTexImage")
            t.image = im
            n = nt.nodes.new("ShaderNodeNormalMap")
            n.inputs[0].default_value = nor
            nt.links.new(t.outputs[0], n.inputs[1])
            nt.links.new(n.outputs[0], b.inputs["Normal"])
    MATS[name] = (m, size, turn)


def _uv(p, n, size, turn):
    """World-scale projection along the face: u is horizontal, v is uphill."""
    if abs(n.y) > 0.98:
        u, v = p.x, -p.z
    else:
        ud = Vector((n.z, 0, -n.x)).normalized()
        vd = n.cross(ud)
        u, v = p.dot(ud), p.dot(vd)
    if turn:
        u, v = v, u
    return (u / size, v / size)


def _emit(bm, mat, smooth=True, xf=None):
    if xf is not None:
        bmesh.ops.transform(bm, matrix=xf, verts=bm.verts)
    bm.normal_update()
    base = len(_cur["verts"])
    bm.verts.index_update()
    if _mirror:
        mat = _mirror[2].get(mat, mat)
    _, size, turn = MATS[mat]
    for v in bm.verts:
        _cur["verts"].append(to_b((2 * _mirror[0] - v.co.x, v.co.y, v.co.z) if _mirror else v.co))
    for f in bm.faces:
        # to_b keeps the winding; a reflection reverses it
        vs = list(reversed(f.verts)) if _mirror else list(f.verts)
        _cur["faces"].append([base + v.index for v in vs])
        _cur["mats"].append(mat)
        _cur["uvs"].append([_uv(v.co, f.normal, size, turn) for v in vs])
    bm.free()


def _bevel(bm, r, seg):
    if r:
        bmesh.ops.bevel(bm, geom=bm.edges[:], offset=r, segments=seg, profile=0.5, affect="EDGES", clamp_overlap=True)


def solid(mat, pts, faces, bevel=0, seg=2, xf=None, only=None):
    bm = bmesh.new()
    vs = [bm.verts.new(p) for p in pts]
    made = [bm.faces.new([vs[i] for i in f]) for f in faces]
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if only:  # drop hidden faces after the full solid has told us which way is out
        bmesh.ops.delete(bm, geom=[f for i, f in enumerate(made) if i not in only], context="FACES")
    _bevel(bm, bevel, seg)
    _emit(bm, mat, xf=xf)


HEX = [(0, 1, 2, 3), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]


def hexa(mat, a, b, bevel=0, seg=2, xf=None, only=None):
    """Two matching quads joined into a solid."""
    solid(mat, list(a) + list(b), HEX, bevel, seg, xf, only)


def box(mat, x0, x1, y0, y1, z0, z1, bevel=0, seg=2, xf=None):
    q = lambda z: [(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)]
    hexa(mat, q(z0), q(z1), bevel, seg, xf)


def cbox(mat, c, s, bevel=0, seg=2, xf=None):
    box(mat, c[0] - s[0] / 2, c[0] + s[0] / 2, c[1] - s[1] / 2, c[1] + s[1] / 2, c[2] - s[2] / 2, c[2] + s[2] / 2, bevel, seg, xf)


def lathe(mat, profile, at=(0, 0, 0), axis="y", seg=24, sx=1.0, sz=1.0):
    """Spin (radius, height) points about an axis through `at`. r=0 closes an end."""
    bm = bmesh.new()
    rings = []
    for r, h in profile:
        if r <= 1e-6:
            rings.append([bm.verts.new((0, h, 0))])
        else:
            rings.append([bm.verts.new((r * sx * math.cos(2 * math.pi * i / seg), h, r * sz * math.sin(2 * math.pi * i / seg))) for i in range(seg)])
    for a, b in zip(rings, rings[1:]):
        for i in range(seg):
            j = (i + 1) % seg
            f = [a[i % len(a)], a[j % len(a)], b[j % len(b)], b[i % len(b)]]
            f = list(dict.fromkeys(f))
            if len(f) > 2:
                bm.faces.new(f)
    for r in (rings[0], rings[-1]):
        if len(r) > 1:
            bm.faces.new(r)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    rot = {"y": Matrix(), "z": Matrix.Rotation(math.pi / 2, 4, "X"), "x": Matrix.Rotation(-math.pi / 2, 4, "Z"),
           "-z": Matrix.Rotation(-math.pi / 2, 4, "X"), "-x": Matrix.Rotation(math.pi / 2, 4, "Z"), "-y": Matrix.Rotation(math.pi, 4, "X")}[axis]
    _emit(bm, mat, xf=Matrix.Translation(at) @ rot)


def cyl(mat, at, r, h, axis="y", seg=24, edge=0.0):
    e = min(edge, r * 0.9, h * 0.45)
    p = [(r, 0), (r, h)] if not e else [(r - e, 0), (r - e * 0.3, e * 0.3), (r, e), (r, h - e), (r - e * 0.3, h - e * 0.3), (r - e, h)]
    lathe(mat, p, at, axis, seg)


def _fillet(pts, rad, n):
    pts = [Vector(p) for p in pts]
    out = [pts[0]]
    for a, b, c in zip(pts, pts[1:], pts[2:]):
        r = min(rad, (a - b).length * 0.45, (c - b).length * 0.45)
        p, q = b + (a - b).normalized() * r, b + (c - b).normalized() * r
        for i in range(n + 1):
            t = i / n
            out.append(p * (1 - t) ** 2 + b * 2 * t * (1 - t) + q * t**2)
    out.append(pts[-1])
    return out


def tube(mat, pts, r, seg=12, bend=0.05, n=5, shape=None):
    """Sweep a circle (or a rectangle shape=(w, h)) along a path with rounded corners."""
    path = _fillet(pts, bend, n) if len(pts) > 2 else [Vector(p) for p in pts]
    d0 = (path[1] - path[0]).normalized()
    up = Vector((0, 1, 0)) if abs(d0.y) < 0.9 else Vector((1, 0, 0))
    side = d0.cross(up).normalized()
    bm = bmesh.new()
    rings, prev = [], d0
    for i, p in enumerate(path):
        a = (path[i] - path[i - 1]).normalized() if i else d0
        b = (path[i + 1] - path[i]).normalized() if i < len(path) - 1 else a
        d = (a + b).normalized()
        side = prev.rotation_difference(d) @ side
        prev = d
        o = side.cross(d).normalized()
        if shape:
            w, h = shape[0] / 2, shape[1] / 2
            ring = [side * w + o * h, side * -w + o * h, side * -w - o * h, side * w - o * h]
        else:
            ring = [side * r * math.cos(2 * math.pi * k / seg) + o * r * math.sin(2 * math.pi * k / seg) for k in range(seg)]
        rings.append([bm.verts.new(p + q) for q in ring])
    for a, b in zip(rings, rings[1:]):
        for k in range(len(a)):
            j = (k + 1) % len(a)
            bm.faces.new((a[k], a[j], b[j], b[k]))
    bm.faces.new(rings[0])
    bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    _emit(bm, mat)


def extrude(mat, poly, a, b, bevel=0):
    """Closed polygon of 3D points swept from offset a to offset b."""
    n = len(poly)
    p = [Vector(q) + Vector(a) for q in poly] + [Vector(q) + Vector(b) for q in poly]
    f = [tuple(range(n)), tuple(range(n, 2 * n))] + [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    solid(mat, p, f, bevel)


def triangles(mat, tris):
    """Loose triangles (grass blades)."""
    base = len(_cur["verts"])
    for i, t in enumerate(tris):
        _cur["verts"] += [to_b(p) for p in t]
        _cur["faces"].append([base + 3 * i, base + 3 * i + 1, base + 3 * i + 2])
        _cur["mats"].append(mat)
        q = t[0]
        s = MATS[mat][1]
        _cur["uvs"].append([(q[0] / s, -q[2] / s)] * 3)


def rects(u0, u1, v0, v1, holes):
    """Rectangle minus rectangular holes, as a list of rectangles."""
    us = sorted({u0, u1} | {min(max(h[i], u0), u1) for h in holes for i in (0, 1)})
    out = []
    for a, b in zip(us, us[1:]):
        m = (a + b) / 2
        cuts = sorted((h[2], h[3]) for h in holes if h[0] < m < h[1])
        y = v0
        for c, d in cuts:
            if c > y:
                out.append((a, b, y, min(c, v1)))
            y = max(y, d)
        if y < v1:
            out.append((a, b, y, v1))
    return [r for r in out if r[1] - r[0] > 1e-4 and r[3] - r[2] > 1e-4]


def build(collection):
    """Turn collected shapes into Blender objects with the node names and parents."""
    objs = {}
    for path in sorted(NODES):
        d = NODES[path]
        name = path.split("/")[-1]
        me = bpy.data.meshes.new(name)
        me.from_pydata(d["verts"], [], d["faces"])
        slots = sorted(set(d["mats"]))
        for s in slots:
            me.materials.append(MATS[s][0])
        idx = {s: i for i, s in enumerate(slots)}
        me.polygons.foreach_set("material_index", [idx[m] for m in d["mats"]])
        uv = me.uv_layers.new(name="UVMap")
        uv.data.foreach_set("uv", [c for f in d["uvs"] for p in f for c in p])
        me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
        me.set_sharp_from_angle(angle=math.radians(38))
        me.update()
        o = bpy.data.objects.new(name, me)
        collection.objects.link(o)
        m = o.modifiers.new("wn", "WEIGHTED_NORMAL")
        m.keep_sharp = True
        objs[path] = o
    for path, o in objs.items():
        if "/" in path:
            o.parent = objs[path.rsplit("/", 1)[0]]
    return objs


def import_model(src, slug, node, at, turn=0.0, scale=1.0, keep=None, ratio=1.0, tex=512, anchor="floor"):
    """Bring in a CC0 glTF model as one node. anchor: floor, ceiling or center."""
    place = Matrix.Translation(to_b(at)) @ Matrix.Rotation(math.radians(turn), 4, "Z") @ Matrix.Scale(scale, 4)
    if slug in IMPORTED:  # reuse the mesh, so copies cost no space
        o = bpy.data.objects.new(node, IMPORTED[slug].data)
        bpy.context.scene.collection.objects.link(o)
        o.matrix_world = place
        return o
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=f"{src}/{slug}/{slug}.gltf")
    new = [o for o in bpy.data.objects if o not in before]
    meshes = [o for o in new if o.type == "MESH" and (keep is None or keep(o.name))]
    bpy.context.view_layer.update()
    for o in meshes:
        w = o.matrix_world.copy()
        o.parent = None
        o.data = o.data.copy()
        o.data.transform(w)
        o.matrix_world = Matrix()
    bpy.ops.object.select_all(action="DESELECT")
    for o in meshes:
        o.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    if len(meshes) > 1:
        bpy.ops.object.join()
    o = meshes[0]
    for x in new:
        try:
            if x is not o:
                bpy.data.objects.remove(x)
        except ReferenceError:
            pass
    if ratio < 1:
        m = o.modifiers.new("d", "DECIMATE")
        m.ratio = ratio
        bpy.ops.object.modifier_apply(modifier="d")
    c = [Vector(v) for v in o.bound_box]
    lo, hi = Vector(map(min, *c)), Vector(map(max, *c))
    mid = (lo + hi) / 2
    pivot = Vector((mid.x, mid.y, {"floor": lo.z, "ceiling": hi.z, "center": mid.z}[anchor]))
    o.data.transform(Matrix.Translation(-pivot))
    o.matrix_world = place
    IMPORTED[slug] = o
    o.name = o.data.name = node
    for uv in list(o.data.uv_layers)[1:]:
        o.data.uv_layers.remove(uv)
    if o.data.uv_layers:
        o.data.uv_layers[0].name = "UVMap"
    for s in o.material_slots:
        for n in s.material.node_tree.nodes:
            if n.type == "TEX_IMAGE" and n.image and n.image.size[0] > tex:
                n.image.scale(tex, tex)
                n.image.pack()
    return o
