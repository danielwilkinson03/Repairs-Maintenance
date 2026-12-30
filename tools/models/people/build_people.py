"""Builds content/people/<model-id>/ from Microsoft Rocketbox avatars (MIT license).

Needs Python 3.13 with: bpy==5.3.1 numpy scipy pillow
Usage: python build_people.py <rocketbox checkout or folder of avatars> <output content/people folder> [model-id ...]

What it does to each avatar: gives it a relaxed pose and a smile that shows the teeth, smooths the
mesh, replaces the low-detail eyes and teeth with new ones, and splits it into the tappable parts
described in docs/MODELS.md (teeth, eyes, hair, checkup).
"""
import glob
import json
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector
from PIL import Image, ImageDraw
from scipy import ndimage

from glb import Glb

SMILE = {"AU_12_LipCornerPuller": 1.0, "AU_25_LipsPart": 0.25, "AU_06_CheekRaiser": 0.4, "AU_01_InnerBrowRaiser": 0.3}


def mirror(half):
    """Left half of a hairline (image coordinates, y down) -> closed polygon around the skin below it."""
    return half + [(1 - x, y) for x, y in reversed(half)] + [(1.1, 0.7), (-0.1, 0.7)]


# Regions are in texture coordinates, 0..1, y down.
MODELS = {
    "adult_woman_1": {
        "avatar": "Female_Adult_11", "name": "Woman, dark hair in a bun",
        "iris": ((62, 36, 20), (112, 70, 38)),
        "skin": mirror([(-.1, .435), (.10, .445), (.165, .45), (.175, .40), (.185, .33), (.205, .295), (.245, .285), (.285, .325),
                        (.305, .25), (.325, .21), (.345, .165), (.39, .14), (.44, .115), (.5, .105)]),
        "fringe_only": True,      # the hair cards only add loose curls around a solid bun
        "one_piece_top": True,    # sleeves and neckline are not separate pieces, so cut them off along a line
        "hair_islands": lambda x, y, lum: y > .62 and lum < 70 and not (x < .14) and not (x < .345 and y > .87) and not (x < .215 and y > .8),
        "torso": lambda x, y: (.25 < x < .75 and .29 < y < .77) or ((x < .33 or x > .67) and .29 < y < .39),
    },
    "adult_woman_2": {
        "avatar": "Female_Adult_14", "name": "Woman, brown bob",
        "iris": ((58, 74, 70), (118, 134, 118)),
        "skin": [(-.1, .462), (.185, .468), (.24, .42), (.257, .38), (.31, .28), (.355, .16), (.415, .13), (.465, .113), (.525, .125),
                 (.575, .15), (.62, .152), (.65, .18), (.672, .235), (.695, .28), (.76, .35), (.79, .40), (.815, .462), (1.1, .462), (1.1, .7), (-.1, .7)],
        "hair_islands": lambda x, y, lum: x > .6 and y > .79,
        "hem": 1.545,
        "torso": lambda x, y: .315 < x < .685 or (.29 < x < .71 and y > .5),
    },
    "adult_man_1": {
        "avatar": "Male_Adult_08", "name": "Man, short brown hair",
        "iris": ((60, 78, 84), (128, 146, 146)),
        "skin": mirror([(-.1, .41), (.08, .42), (.165, .42), (.175, .36), (.19, .315), (.22, .295), (.265, .305), (.285, .34), (.29, .38),
                        (.32, .38), (.318, .25), (.335, .165), (.40, .148), (.46, .14), (.5, .13)]),
        "hair_islands": None,
        "torso": lambda x, y: .30 < x < .70 if y < .84 else .375 < x < .625,
    },
    "adult_man_2": {
        "avatar": "Male_Adult_12", "name": "Man, short black hair",
        "iris": ((48, 27, 16), (88, 52, 30)),
        "skin": mirror([(-.1, .465), (.10, .465), (.15, .44), (.19, .39), (.215, .34), (.225, .30), (.27, .285), (.30, .33), (.315, .30),
                        (.325, .22), (.35, .17), (.40, .135), (.46, .105), (.5, .10)]),
        "hair_islands": None,
        "expression": {"AU_01_InnerBrowRaiser": 0, "AK_03_BrowInnerUp": 0.45, "AU_25_LipsPart": 0.05, "AU_06_CheekRaiser": 0.7},
        "torso": lambda x, y: (y < .1 and .30 < x < .68) or (.1 <= y < .6 and .33 < x < .67) or (.6 <= y < .8 and .36 < x < .64)
                 or (.8 <= y < .895 and .44 < x < .56) or (y >= .9 and .26 < x < .73),
    },
}


# ---------------------------------------------------------------- source avatar -> posed, smoothed triangles
def load_avatar(folder):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=glob.glob(f"{folder}/**/*_facial.fbx", recursive=True)[0])
    mesh = next(o for o in bpy.data.objects if o.type == "MESH")
    rig = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    return mesh, rig


def rotate_bone(rig, name, axis, degrees):
    """Rotate a bone about a world axis through its own head."""
    bpy.context.view_layer.update()
    b = rig.pose.bones[name]
    m = rig.matrix_world @ b.matrix
    p = m.to_translation()
    r = Matrix.Translation(p) @ Matrix.Rotation(math.radians(degrees), 4, axis) @ Matrix.Translation(-p)
    b.matrix = rig.matrix_world.inverted() @ r @ m
    bpy.context.view_layer.update()


def pose(mesh, rig, expression):
    for a in (rig.animation_data, mesh.data.shape_keys.animation_data):
        if a:
            a.action = None
    for k in mesh.data.shape_keys.key_blocks:
        k.slider_min = -1
        k.value = {**SMILE, **expression}.get(k.name, 0)
    for side, s in (("L", 1), ("R", -1)):
        rotate_bone(rig, f"Bip01 {side} UpperArm", "Y", 40 * s)
        rotate_bone(rig, f"Bip01 {side} Forearm", "X", -14)
        rotate_bone(rig, f"Bip01 {side} Forearm", "Y", 8 * s)
        for f in "1234":
            for joint, deg in (("", 10), ("1", 16), ("2", 10)):
                rotate_bone(rig, f"Bip01 {side} Finger{f}{joint}", "Y", deg * s)


def baked(mesh):
    """Plain mesh with pose and expression applied, in world space, plus a texture kind for each material."""
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(mesh.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
    me.transform(mesh.matrix_world)
    kinds = [m.name.rsplit("_", 1)[1] for m in me.materials]
    return me, kinds


def arrays(me):
    me.calc_loop_triangles()
    n = len(me.loop_triangles)
    v = np.empty(n * 3, int); l = np.empty(n * 3, int); m = np.empty(n, int)
    me.loop_triangles.foreach_get("vertices", v); me.loop_triangles.foreach_get("loops", l); me.loop_triangles.foreach_get("material_index", m)
    co = np.empty(len(me.vertices) * 3); me.vertices.foreach_get("co", co)
    uv = np.empty(len(me.loops) * 2); me.uv_layers[0].data.foreach_get("uv", uv)
    uv = uv.reshape(-1, 2); uv[:, 1] = 1 - uv[:, 1]
    return co.reshape(-1, 3)[v].reshape(-1, 3, 3), uv[l].reshape(-1, 3, 2), m


def smooth_normals(P):
    """Area-weighted normals shared by position, so texture seams do not show."""
    key = np.round(P.reshape(-1, 3) * 1e5).astype(np.int64)
    _, inv = np.unique(key, axis=0, return_inverse=True); inv = inv.ravel()
    fn = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])
    acc = np.zeros((inv.max() + 1, 3))
    np.add.at(acc, inv, np.repeat(fn, 3, axis=0))
    n = acc[inv]
    return (n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-20)).reshape(-1, 3, 3)


def submesh(me, keep):
    """Copy of a mesh with only the chosen polygons."""
    import bmesh
    bm = bmesh.new(); bm.from_mesh(me); bm.faces.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[f for f, k in zip(list(bm.faces), keep) if not k], context="FACES")
    out = bpy.data.meshes.new("part"); bm.to_mesh(out); bm.free()
    return out


def subdivided(me, levels):
    o = bpy.data.objects.new("s", me); bpy.context.scene.collection.objects.link(o)
    s = o.modifiers.new("s", "SUBSURF"); s.levels = levels; s.uv_smooth = "PRESERVE_BOUNDARIES"
    dg = bpy.context.evaluated_depsgraph_get()
    return bpy.data.meshes.new_from_object(o.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)


# ---------------------------------------------------------------- cutting along a smooth line
def cut(tri, f):
    """Split triangles along f = 0. tri: dict of (n,3,k) arrays, f: (n,3). Returns (inside, outside)."""
    f = np.where(np.abs(f) < 1e-4, 1e-4, f)
    pos = f > 0; c = pos.sum(1)
    res = {True: [], False: []}
    res[True].append({k: a[c == 3] for k, a in tri.items()}); res[False].append({k: a[c == 0] for k, a in tri.items()})
    for count, lone in ((1, True), (2, False)):
        idx = np.where(c == count)[0]
        if not len(idx):
            continue
        apex = np.argmax(pos[idx] == lone, axis=1)
        order = (apex[:, None] + np.arange(3)) % 3
        ff = np.take_along_axis(f[idx], order, 1)
        t1 = ff[:, 0] / (ff[:, 0] - ff[:, 1]); t2 = ff[:, 0] / (ff[:, 0] - ff[:, 2])
        a1, b1, b2 = {}, {}, {}
        for k, a in tri.items():
            q = np.take_along_axis(a[idx], order[:, :, None], 1)
            x = q[:, 0] + (q[:, 1] - q[:, 0]) * t1[:, None]; y = q[:, 0] + (q[:, 2] - q[:, 0]) * t2[:, None]
            a1[k] = np.stack([q[:, 0], x, y], 1); b1[k] = np.stack([x, q[:, 1], q[:, 2]], 1); b2[k] = np.stack([x, q[:, 2], y], 1)
        res[lone].append(a1); res[not lone] += [b1, b2]
    return tuple({k: np.concatenate([r[k] for r in res[s]]) for k in tri} for s in (True, False))


def join(*tris):
    tris = [t for t in tris if len(t["P"])]
    return {k: np.concatenate([t[k] for t in tris]) for k in tris[0]}


def pick(tri, mask):
    return {k: a[mask] for k, a in tri.items()}


def sample(img, uv):
    h, w = img.shape[:2]
    return ndimage.map_coordinates(img, [np.clip(uv[..., 1] * h - .5, 0, h - 1), np.clip(uv[..., 0] * w - .5, 0, w - 1)], order=1)


def polygon_field(poly, size=1024, blur=7):
    im = Image.new("L", (size, size), 0)
    ImageDraw.Draw(im).polygon([(x * size, y * size) for x, y in poly], fill=255)
    return ndimage.gaussian_filter(np.asarray(im) / 255.0, blur)


# ---------------------------------------------------------------- hair cards -> solid strands
def solid_strands(tri, alpha):
    """Turn see-through hair cards into solid geometry by cutting along the edge of the painted strands.
    Returns (solid strands, the leftover wispy edges)."""
    a = ndimage.gaussian_filter(alpha, 1.6)
    done = []
    for level in range(5):
        hi = ndimage.maximum_filter(a, 9); lo = ndimage.minimum_filter(a, 9)
        g = np.linspace(0, 1, 9)
        bary = np.array([(1 - i - j, i, j) for i in g for j in g if i + j <= 1.0001])
        uv = np.einsum("sk,nkc->nsc", bary, tri["UV"])
        mx = sample(hi, uv).max(1); mn = sample(lo, uv).min(1)
        done.append(pick(tri, mn > .5))
        tri = pick(tri, (mx > .5) & (mn <= .5))
        if level == 4 or not len(tri["P"]):
            break
        out = []
        q = {k: v for k, v in tri.items()}
        mid = {k: [(v[:, i] + v[:, j]) / 2 for i, j in ((0, 1), (1, 2), (2, 0))] for k, v in q.items()}
        for c in range(4):
            out.append({k: np.stack([(v[:, 0], mid[k][0], mid[k][2]), (mid[k][0], v[:, 1], mid[k][1]),
                                     (mid[k][2], mid[k][1], v[:, 2]), (mid[k][0], mid[k][1], mid[k][2])][c], 1) for k, v in q.items()})
        tri = join(*out)
    inside, rest = cut(tri, sample(a, tri["UV"]) - .5)
    return join(*done, inside), rest


def both_sides(tri):
    """Front and back of thin strands as separate triangles, both lit from outside like the head under them.
    The app's status coat only covers the front of a triangle, so a double-sided material is not enough."""
    return join(tri, {k: a[:, ::-1] for k, a in tri.items()})


def unique_cards(tri):
    """The source holds each card twice, back to back. Keep one copy."""
    key = np.sort(np.round(tri["P"] * 1e4).astype(np.int64) @ np.array([1, 100003, 10007 * 100003]), axis=1)
    _, first = np.unique(key, axis=0, return_index=True)
    return pick(tri, np.sort(first))


# ---------------------------------------------------------------- eyes
def eye_texture(dark, light, seed, size=1024):
    """Front view of an eyeball. The image spans 1.3 eyeball radii; the iris radius is 0.36 of that half-width."""
    rng = np.random.default_rng(seed)
    y, x = (np.mgrid[0:size, 0:size] + .5) / size * 2 - 1
    r = np.hypot(x, y); th = np.arctan2(y, x)
    R = 0.36

    def fibres(n, soft):
        k = ndimage.gaussian_filter1d(rng.normal(size=n), soft, mode="wrap"); k /= k.std()
        return np.interp((th + np.pi) / (2 * np.pi) * n, np.arange(n), k, period=n)
    t = np.clip((r / R - .36) / .64, 0, 1)
    fib = .5 * fibres(900, 1.2) + .5 * fibres(400, 1.5) * (1 - t) + .5 * fibres(170, 1.3) * t
    collar = np.exp(-((t - .28 - .03 * fibres(60, 1)) / .10) ** 2)
    mix = np.clip(.42 + .20 * fib + .35 * collar - .25 * t ** 3, 0, 1)[..., None]
    iris = np.array(dark) * (1 - mix) + np.array(light) * mix
    limb = 1 / (1 + np.exp(-(r / R - .93) / .035))
    iris = iris * (1 - .72 * limb[..., None])
    pupil = 1 / (1 + np.exp((r / R - .36 - .006 * fibres(120, 2)) / .012))
    iris = iris * (1 - pupil[..., None]) + np.array([7, 5, 5]) * pupil[..., None]
    white = np.ones((size, size, 3)) * np.array([206, 197, 190.])
    out = np.clip((r - .42) / .5, 0, 1)[..., None]
    white = white * (1 - out * np.array([.10, .24, .25]))
    n = ndimage.gaussian_filter(rng.normal(size=(size, size)), 14); n /= n.std()
    wob = th + .10 * n
    veins = np.zeros_like(r)
    for a in rng.uniform(-np.pi, np.pi, 26):
        d = np.abs((wob - a + np.pi) % (2 * np.pi) - np.pi) * r
        veins = np.maximum(veins, np.exp(-(d / .0035) ** 2) * rng.uniform(.25, .8))
    veins *= np.clip((r - .5) / .4, 0, 1)
    white -= ndimage.gaussian_filter(veins, .8)[..., None] * np.array([28, 88, 84])
    edge = (1 / (1 + np.exp((r / R - 1.0) / .022)))[..., None]
    lid = 1 - .45 * np.clip((-y - .12) / .3, 0, 1)[..., None]      # soft shadow under the upper lid
    return Image.fromarray(np.clip((white * (1 - edge) + iris * edge) * lid, 0, 255).astype(np.uint8))


def eyeball(points):
    """New smooth eyeball fitted to the old one. points: vertices of the old eye."""
    A = np.c_[2 * points, np.ones(len(points))]
    s = np.linalg.lstsq(A, (points ** 2).sum(1), rcond=None)[0]
    c = s[:3]; R = math.sqrt(s[3] + c @ c)
    rows, cols, reach = 28, 56, math.radians(88)
    phi = np.linspace(0, 1, rows) ** .9 * reach; th = np.linspace(0, 2 * np.pi, cols, endpoint=False)
    ph, t = np.meshgrid(phi, th, indexing="ij")
    iris = math.asin(.36 * 1.0)
    bulge = R * .045 * np.clip(1 - (ph / (iris * 1.15)) ** 2, 0, 1) ** 1.5
    d = np.stack([np.sin(ph) * np.cos(t), -np.cos(ph), np.sin(ph) * np.sin(t)], -1)
    V = c + d * (R + bulge)[..., None]
    U = np.stack([.5 + .5 * d[..., 0], .5 - .5 * d[..., 2]], -1)
    P, uv = [], []
    for i in range(rows - 1):
        for j in range(cols):
            k = (j + 1) % cols
            for q in (((i, j), (i + 1, j), (i + 1, k)), ((i, j), (i + 1, k), (i, k))):
                if i == 0 and q[2] == (0, k):
                    continue
                P.append([V[a] for a in q]); uv.append([U[a] for a in q])
    P = np.array(P); uv = np.array(uv)
    out = np.einsum("ij,ij->i", np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]), P.mean(1) - c) < 0
    P[out] = P[out][:, ::-1]; uv[out] = uv[out][:, ::-1]
    return {"P": P, "N": smooth_normals(P), "UV": uv}


# ---------------------------------------------------------------- teeth
UPPER = [(8.6, 10.2, 7.0), (6.7, 9.0, 6.2), (7.6, 9.9, 7.6), (7.0, 8.3, 8.8), (6.8, 8.0, 9.0), (10.0, 7.4, 10.5), (9.6, 7.0, 10.3)]
LOWER = [(5.4, 8.8, 5.8), (5.9, 9.2, 6.1), (6.9, 10.2, 7.5), (7.0, 8.6, 7.8), (7.1, 8.0, 8.4), (11.0, 7.4, 10.2), (10.5, 7.0, 10.0)]


def crown(w, h, d, kind, up):
    """One tooth, in mm. x: along the arch, y: outward, z: 0 at the gum to h at the biting edge."""
    rows, cols = 14, 22
    V = np.empty((rows + 1, cols, 3))
    for i in range(rows + 1):
        s = i / rows
        belly = .80 + .20 * math.sin(min(s / .62, 1) * math.pi / 2) - (.05 * max(0, s - .7) / .3 if kind != "canine" else .42 * max(0, s - .6) / .4)
        if kind == "back":
            thick = (.90 + .10 * math.sin(min(s / .45, 1) * math.pi / 2)) * (1 - .16 * max(0, s - .5) / .5)
        else:
            thick = 1 - .74 * s ** 1.15
        power = 2.25 if kind != "back" else 2.7
        round_end = 1.0 if s < .90 else math.sqrt(max(0, 1 - ((s - .90) / .105) ** 2)) * .35 + .65
        for j in range(cols):
            t = 2 * math.pi * j / cols
            cx, cy = math.cos(t), math.sin(t)
            x = math.copysign(abs(cx) ** (2 / power), cx) * w / 2 * belly
            y = math.copysign(abs(cy) ** (2 / power), cy) * d / 2 * thick
            if kind != "back":            # incisors and canines: front face stays forward, back slopes to the edge
                y = y + d / 2 * (1 - thick) * .72 - .5 * s ** 2
            x *= round_end if abs(cx) > .5 else 1
            z = h * s
            if s > .9:
                z -= .035 * h * (abs(x) / (w / 2)) ** 4
            if kind == "back" and s > .8:
                z -= (.9 * (1 - min(1, abs(abs(y) / (d / 2) - .62) / .62))) * -(s - .8) / .2 - .2
            V[i, j] = x, y, z
    P = []
    for i in range(rows):
        for j in range(cols):
            k = (j + 1) % cols
            P += [[V[i, j], V[i, k], V[i + 1, k]], [V[i, j], V[i + 1, k], V[i + 1, j]]]
    top = V[-1].mean(0) - np.array([0, 0, .8 if kind == "back" else 0])
    P += [[V[-1, j], V[-1, (j + 1) % cols], top] for j in range(cols)]
    return np.array(P)


def teeth(upper, lower):
    """New rows of teeth along the arches of the old ones. upper/lower: (gum points, biting-edge points) in metres."""
    out = []
    for (gum, edge), sizes, up in ((upper, UPPER, True), (lower, LOWER, False)):
        e = edge[edge[:, 1] < edge[:, 1].min() + .035]
        cx = (e[:, 0].min() + e[:, 0].max()) / 2
        wide = 1.14      # a little wider than the old rows, so the smile is filled to its corners
        q = np.polyfit(((e[:, 0] - cx) * wide) ** 2, e[:, 1], 1)
        z_line = np.polyfit((e[:, 0] - cx) ** 2, e[:, 2], 1)
        X = np.linspace(0, .035, 2000); Y = q[1] + q[0] * X ** 2
        S = np.r_[0, np.cumsum(np.hypot(np.diff(X), np.diff(Y)))]
        half = (e[:, 0].max() - e[:, 0].min()) / 2 * wide
        total = sum(w for w, _, _ in sizes[:6]) / 1000
        k = np.clip(np.interp(half, X, S) / total, .80, 1.05)
        rim = abs(np.median(gum[:, 2]) - np.median(e[:, 2]))
        s = 0
        for i, (w, h, d) in enumerate(sizes):
            kind = "canine" if i == 2 else "front" if i < 2 else "back"
            s += w / 2 * k / 1000
            x = np.interp(s, S, X); y = np.interp(s, S, Y); slope = 2 * q[0] * x
            s += w / 2 * k / 1000
            tooth = crown(w * .975, h, d * .9, kind, up) * k / 1000
            hh = h * k / 1000
            step = (-.0005 if i == 1 else 0)
            for side in (1, -1):
                tx = np.array([side, slope, 0]) / math.hypot(1, slope)
                ny = np.array([side * slope, -1, 0]) / math.hypot(1, slope)
                base = np.array([cx + side * x, y, np.polyval(z_line, min(x, .02) ** 2)]) - ny * (d * .9 * k / 2000 - .0006)
                z = np.array([0, 0, -1.0 if up else 1.0])
                base = base - z * (hh + step)
                P = base + tooth[..., :1] * tx + tooth[..., 1:2] * ny + tooth[..., 2:] * z
                if np.linalg.det(np.array([tx, ny, z])) < 0:
                    P = P[:, ::-1]
                # colour runs from the gum (v=0) to the biting edge (v=1)
                v = tooth[..., 2] / hh
                if np.linalg.det(np.array([tx, ny, z])) < 0:
                    v = v[:, ::-1]
                across = np.abs(tooth[..., 0]) / (w * k / 2000)      # 0 mid-tooth, 1 where it meets its neighbour
                if np.linalg.det(np.array([tx, ny, z])) < 0:
                    across = across[:, ::-1]
                uv = np.stack([(i + .04 + .92 * np.clip(across, 0, 1)) / 7, np.clip(v, .01, .99)], -1)
                out.append({"P": P, "N": smooth_normals(P), "UV": uv})
    return join(*out)


def tooth_texture():
    v = np.linspace(0, 1, 256)[:, None, None]; u = np.repeat(np.arange(7), 32)[None, :, None] / 6
    side = np.tile(np.linspace(0, 1, 32), 7)[None, :, None]
    c = np.array([214, 196, 166.]) * (1 - v) + np.array([238, 230, 214.]) * v
    c = c - np.clip((v - .85) / .15, 0, 1) * np.array([14, 10, 2.]) - u * np.array([10, 13, 20.])
    c = c * (1 - np.clip((side - .72) / .28, 0, 1) ** 2 * np.array([.42, .50, .56]))
    return Image.fromarray(np.clip(c, 0, 255).astype(np.uint8))


# ---------------------------------------------------------------- one person
def build(model_id, spec, source, out_root):
    folder = next(iter(glob.glob(f"{source}/**/{spec['avatar']}", recursive=True)))
    tex = lambda kind, what: Image.open(glob.glob(f"{folder}/**/*_{kind}_{what}.tga", recursive=True)[0])
    mesh, rig = load_avatar(folder)
    pose(mesh, rig, spec.get("expression", {}))
    me, kinds = baked(mesh)
    head = kinds.index("head"); body = kinds.index("body"); cards = kinds.index("opacity") if "opacity" in kinds else -1

    uv = np.array([d.uv[:] for d in me.uv_layers[0].data]); uv[:, 1] = 1 - uv[:, 1]
    polys = list(me.polygons)
    mat = np.array([p.material_index for p in polys])
    lo = np.array([uv[p.loop_indices].min(0) for p in polys]); hi = np.array([uv[p.loop_indices].max(0) for p in polys]); mid = (lo + hi) / 2
    on_head = mat == head
    eyes = on_head & (lo[:, 0] > .205) & (hi[:, 0] < .33) & (lo[:, 1] > .86)
    strip = lambda a, b: on_head & (lo[:, 0] > a) & (hi[:, 0] < b) & (lo[:, 1] > .725) & (hi[:, 1] < .895)
    left, right = strip(0, .064), strip(.0755, .1385)      # lower and upper rows of teeth

    verts = lambda mask: np.array(sorted({v for p, m in zip(polys, mask) if m for v in p.vertices}))
    co = np.array([v.co[:] for v in me.vertices])
    arches = {}
    for name, mask, up in (("a", right, True), ("b", left, False)):
        ids = verts(mask)
        u = {}
        for p, m in zip(polys, mask):
            if m:
                for l, v in zip(p.loop_indices, p.vertices):
                    u.setdefault(v, []).append(uv[l][0])
        z = co[ids, 2]
        # the biting edge is the far end of the strip from the gum, found column by column
        xs = np.round(co[ids, 0] * 1000 / 4)
        edge = np.array([ids[xs == x][np.argmin(z[xs == x]) if up else np.argmax(z[xs == x])] for x in np.unique(xs)])
        level = np.median(co[edge, 2])
        gumline = np.max(z) if up else np.min(z)
        arches[name] = (co[ids][np.abs(z - gumline) < .004], co[edge])
        # pull the old teeth back into the gum; the new ones stand in front of them
        for i in ids:
            depth = np.clip((gumline - co[i, 2]) / (gumline - level), 0, 1.2)
            me.vertices[i].co.z = gumline - (gumline - level) * depth * .22
            me.vertices[i].co.y += .0035 * depth
    if np.median(arches["a"][1][:, 2]) < np.median(arches["b"][1][:, 2]):
        print("  note: tooth rows overlap when closed")

    # smooth the body and head, not the hair cards
    solid = subdivided(submesh(me, (mat != cards) & ~eyes), 1)
    P, UV, M = arrays(solid)
    ground = P[..., 2].min()
    shift = np.array([0, 0, ground])
    tri = {"P": P, "N": smooth_normals(P), "UV": UV}
    c = UV.mean(1)

    glb = Glb()
    quality = 88
    head_img = tex("head", "color").convert("RGB")
    gum = np.asarray(head_img).copy()
    s = gum.shape[0]
    yy, xx = np.mgrid[0:s, 0:s] / s
    row = ((xx < .064) | ((xx > .075) & (xx < .14))) & (yy > .725) & (yy < .895)
    soft = ndimage.gaussian_filter(row.astype(float), 6)[..., None]
    grain = ndimage.gaussian_filter(np.random.default_rng(1).normal(size=(s, s)), 3)[..., None] * 30
    gum = gum * (1 - soft) + (np.array([150, 78, 74.]) + grain) * soft
    head_img = Image.fromarray(np.clip(gum, 0, 255).astype(np.uint8))
    skin = polygon_field(spec["skin"])
    mats = {}
    for kind, img, base, gain, top in (("head", head_img, .74, .8, .50), ("body", tex("body", "color").convert("RGB"), .92, 1.6, .45)):
        spec_map = np.asarray(tex(kind, "specular").convert("L").resize((1024, 1024), Image.LANCZOS)) / 255.0
        rough = np.clip(base - gain * spec_map, top, 1)
        if kind == "head":      # hair is less shiny than skin
            hairy = (1 - skin) * (np.mgrid[0:1024, 0:1024][0] < .6 * 1024)
            rough = rough * (1 - hairy) + np.maximum(rough, .74) * hairy
        orm = np.zeros((1024, 1024, 3), np.uint8); orm[..., 0] = 255; orm[..., 1] = (rough * 255).astype(np.uint8)
        mats[kind] = glb.material(kind, color=glb.image(img, quality), normal=glb.image(tex(kind, "normal").convert("RGB"), 90),
                                  orm=glb.image(Image.fromarray(orm), 85))

    lum = np.asarray(head_img.convert("L").resize((512, 512), Image.LANCZOS)).astype(float)
    is_head = M == head
    upper_head = is_head & (UV[..., 1].max(1) < .60) & ~((UV[..., 0].max(1) < .14) & (UV[..., 1].min(1) > .6))
    scalp, face = cut(pick(tri, upper_head), .5 - sample(skin, tri["UV"][upper_head]))
    rest = pick(tri, is_head & ~upper_head)
    if spec["hair_islands"]:
        rc = rest["UV"].mean(1); rl = sample(lum, rc)
        extra = np.array([spec["hair_islands"](x, y, l) for (x, y), l in zip(rc, rl)], bool)
        hair, rest = [scalp, pick(rest, extra)], pick(rest, ~extra)
    else:
        hair = [scalp]
    torso = (M == body) & np.array([m == body and spec["torso"](x, y) for (x, y), m in zip(c, M)], bool)
    torso &= P[..., 2].min(1) - ground > .85      # scraps of the same texture region are used lower down

    top, limbs = pick(tri, torso), pick(tri, (M == body) & ~torso)
    if spec.get("one_piece_top"):
        belt = np.abs(top["UV"].mean(1)[:, 0] - .5) > .17
        belt &= (top["UV"].mean(1)[:, 1] < .39)
        knit = pick(top, ~belt)
        knit, sleeves = cut(knit, (.17 - np.abs(knit["UV"][..., 0] - .5)) * 20)
        cloth = np.asarray(tex("body", "color").convert("L").resize((512, 512), Image.LANCZOS)).astype(float)
        knit, skin_piece = cut(knit, (105 - sample(ndimage.gaussian_filter(cloth, 1), knit["UV"])) / 60)
        top, limbs = join(pick(top, belt), knit), join(limbs, sleeves, skin_piece)
    parts = {"part_checkup": [(top, mats["body"])],
             "body_limbs": [(limbs, mats["body"])],
             "body_face": [(join(face, rest), mats["head"])],
             "part_hair": [(join(*hair), mats["head"])]}

    if cards >= 0:
        P2, UV2, _ = arrays(submesh(me, mat == cards))
        card = unique_cards({"P": P2, "UV": UV2})
        card["N"] = smooth_normals(card["P"])      # only now: back-to-back copies would cancel each other out
        # strands should catch light like the head under them, so bend their normals outward
        centre = np.array([0, card["P"][..., 1].mean() * .5, card["P"][..., 2].mean() - .02])
        rgba = tex("opacity", "color").convert("RGBA")
        alpha = np.asarray(rgba.getchannel("A")).astype(float) / 255
        lash = np.zeros(len(card["P"]), bool)
        ev = co[verts(eyes)]
        for e in (ev[ev[:, 0] < 0], ev[ev[:, 0] > 0]):
            lash |= ((card["P"] > e.min(0) - .009) & (card["P"] < e.max(0) + .009)).all((1, 2))
        strands = pick(card, ~lash); lashes = pick(card, lash)
        if spec.get("hem"):
            # smoothing pulls the hem of the hair up a little, away from the cards that continue it; make them overlap again
            q = strands["P"].reshape(-1, 3); on_mesh = co[verts(on_head)]
            joined = (q[:, 2] < spec["hem"]) & (np.linalg.norm(q[:, None] - on_mesh[on_mesh[:, 2] < spec["hem"]][None], axis=2).min(1) < .0015)
            q[joined] += np.c_[q[joined][:, :2] * .02, np.full(joined.sum(), .009)]
            strands["P"] = q.reshape(-1, 3, 3)
        if len(strands["P"]):
            out = strands["P"] - centre; out /= np.linalg.norm(out, axis=2, keepdims=True)
            n = strands["N"] * np.sign((strands["N"] * out).sum(2, keepdims=True) + 1e-9) * .5 + out
            strands["N"] = n / np.linalg.norm(n, axis=2, keepdims=True)
            # spread strand colour past its painted edge so no dark fringe shows
            rgb = np.asarray(rgba.convert("RGB")); idx = ndimage.distance_transform_edt(alpha < .6, return_distances=False, return_indices=True)
            rgb = Image.fromarray(rgb[idx[0], idx[1]])
            see_through = rgb.copy(); see_through.putalpha(rgba.getchannel("A"))
            wisps = strands
            if not spec.get("fringe_only"):
                solid_hair, wisps = solid_strands(strands, alpha)
                m = glb.material("hair_strands", color=glb.image(rgb, 86, 1024), roughness=.88)
                parts["part_hair"].append((both_sides(solid_hair), m))
            m = glb.material("hair_wisps", color=glb.image(see_through, size=1024, png=True), roughness=.88,
                             alpha="MASK" if spec.get("fringe_only") else "BLEND")
            wisps = both_sides(wisps)
            parts["body_hair_wisps"] = [(wisps, m)]
        if len(lashes["P"]):
            u0 = lashes["UV"].min((0, 1)) - .006; u1 = lashes["UV"].max((0, 1)) + .006
            u0 = np.clip(u0, 0, 1); u1 = np.clip(u1, 0, 1)
            w, h = rgba.size
            box = (int(u0[0] * w), int(u0[1] * h), int(u1[0] * w), int(u1[1] * h))
            crop = np.asarray(rgba.crop(box)).copy(); crop[..., :3] = (22, 16, 13)
            lashes["UV"] = (lashes["UV"] * [w, h] - box[:2]) / [box[2] - box[0], box[3] - box[1]]
            m = glb.material("lashes", color=glb.image(Image.fromarray(crop), png=True), roughness=.8, double_sided=True, alpha="MASK")
            parts["body_lashes"] = [(lashes, m)]

    iris = glb.material("eyes", color=glb.image(eye_texture(*spec["iris"], seed=sum(map(ord, model_id))), 92), roughness=.12)
    ev = co[verts(eyes)]
    parts["part_eyes"] = [(eyeball(ev[ev[:, 0] < 0]), iris), (eyeball(ev[ev[:, 0] > 0]), iris)]
    parts["part_teeth"] = [(teeth(arches["a"], arches["b"]), glb.material("teeth", color=glb.image(tooth_texture(), png=True), roughness=.22))]

    total = 0
    where = {}
    for name, pieces in parts.items():
        prims = []
        for t, m in pieces:
            p = t["P"] - shift
            to = lambda a: np.stack([a[..., 0], a[..., 2], -a[..., 1]], -1)      # Blender Z up -> glTF Y up, facing +Z
            prims.append((to(p), to(t["N"]), t["UV"], m)); total += len(p)
        glb.node(name, prims)
        allp = np.concatenate([q[0].reshape(-1, 3) for q in prims]); where[name] = (allp.min(0) + allp.max(0)) / 2, allp.max(0) - allp.min(0)
    folder = f"{out_root}/{model_id}"; os.makedirs(folder, exist_ok=True)
    glb.save(f"{folder}/model.glb")

    at = lambda n, dx=0, dy=0, dz=0: [round(float(v) + d, 3) for v, d in zip(where[n][0], (dx, dy, dz))]
    info = {
        "id": model_id, "name": spec["name"], "tracksMileage": False,
        "parts": [{"id": "checkup", "name": "General checkup", "group": "Health visits"}, {"id": "teeth", "name": "Teeth", "group": "Health visits"},
                  {"id": "eyes", "name": "Eyes", "group": "Health visits"}, {"id": "hair", "name": "Hair", "group": "Grooming"}],
        "views": [{"id": "head", "name": "Head", "target": at("body_face", dy=.06), "distance": .75, "yaw": 15, "pitch": 3},
                  {"id": "hair", "name": "Hair", "target": at("part_hair"), "distance": .85, "yaw": 145, "pitch": 12},
                  {"id": "eyes", "name": "Eyes", "target": at("part_eyes"), "distance": .30, "yaw": 0, "pitch": 0},
                  {"id": "teeth", "name": "Teeth", "target": at("part_teeth"), "distance": .26, "yaw": 0, "pitch": 0},
                  {"id": "checkup", "name": "Upper body", "target": at("part_checkup"), "distance": 1.5, "yaw": 15, "pitch": 3}],
        "credits": [{"title": f"Microsoft Rocketbox avatar library, {spec['avatar']} (changed: posed, smoothed, new eyes and teeth, split into parts)",
                     "author": "Microsoft (originally Rocketbox Studios)", "license": license_text(),
                     "url": "https://github.com/microsoft/Microsoft-Rocketbox", "retrieved": "2026-12-30"},
                    {"title": "Eyes and teeth", "author": "Made for this project", "license": "Original work", "url": "", "retrieved": "2026-12-30"}]}
    with open(f"{folder}/model.json", "w") as f:
        json.dump(info, f, indent=2); f.write("\n")
    print(f"{model_id}: {total} triangles, {os.path.getsize(folder + '/model.glb') / 1e6:.1f} MB", {k: [len(t['P']) for t, _ in v] for k, v in parts.items()})


def license_text():
    """The whole MIT notice, one line per paragraph. It has to travel with the models, and the app shows this text."""
    text = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "ROCKETBOX_LICENSE.md")).read()
    return "\n\n".join(" ".join(p.split()) for p in text.strip().split("\n\n"))


if __name__ == "__main__":
    source, out_root, *only = sys.argv[1:]
    for mid, spec in MODELS.items():
        if not only or mid in only:
            build(mid, spec, source, out_root)
