"""Builds content/people/<model-id>/model.glb and model.json: plain, one-colour mannequins.

Needs Python 3.13 with: bpy==5.3.1 numpy scipy
Usage: python build_people.py <source folder> <output content/people folder> [--draft]

The source folder holds four public domain (CC0) files from MakeHuman:
  base.obj                                     makehuman/data/3dobjs/ in github.com/makehumancommunity/makehuman
  default.mhskel, default_weights.mhw          makehuman/data/rigs/ in the same place
  targets.npz                                  makehuman/data/ inside the "makehuman" 1.3.2 package on pypi.org

What it does: takes the average adult body shape, lowers the arms, closes the surface over eyes and mouth,
smooths away every personal detail, and cuts it along clean lines into the tappable parts described in
docs/MODELS.md (hair, eyes, teeth, checkup). No skin tone, hairstyle or clothing, on purpose.
upkeep.json is written by hand and is not touched.

Up to version 1.0 these models came from Microsoft Rocketbox avatars instead (ROCKETBOX_LICENSE.md).
"""
import json
import math
import sys
from pathlib import Path

import bpy
import numpy as np
from scipy import sparse
from scipy.spatial import cKDTree

from glb import Glb

ARM = (35, -24, 5)             # degrees: upper arm down, forearm forward, forearm out
FACE, TRUNK = 5, 150          # rounds of smoothing
TRIANGLES = 60_000
GREY = (0.60, 0.62, 0.63)      # linear, a light neutral grey
RETRIEVED = "2027-01-01"
# Two shapes. The second id of each is an older one that saved records may point to, so it stays but isn't offered.
MODELS = {
    "adult_woman_1": {"name": "Mannequin, woman's shape", "sex": "female", "height": 1.68,
                      "was": "Woman, dark hair in a bun"},
    "adult_man_1": {"name": "Mannequin, man's shape", "sex": "male", "height": 1.78,
                    "was": "Man, short brown hair"},
    "adult_woman_2": {"same_as": "adult_woman_1", "was": "Woman, brown bob"},
    "adult_man_2": {"same_as": "adult_man_1", "was": "Man, short black hair"},
}
PARTS = [("checkup", "General checkup", "Health visits"), ("teeth", "Teeth", "Health visits"),
         ("eyes", "Eyes", "Health visits"), ("hair", "Hair", "Grooming")]


# ---------------------------------------------------------------- source files -> posed body
def read_obj(path):
    """Vertices, and the faces of each named group."""
    verts, groups, faces = [], {}, None
    for line in path.read_text().splitlines():
        w = line.split()
        if not w:
            continue
        if w[0] == "v":
            verts.append([float(x) for x in w[1:4]])
        elif w[0] == "g":
            faces = groups.setdefault(w[1], [])
        elif w[0] == "f":
            faces.append([int(x.split("/")[0]) - 1 for x in w[1:]])
    return np.array(verts), groups


def shaped(base, targets, sex):
    """The average young adult: an even mix of every ancestry in the source, average build."""
    v = base.copy()
    mix = {f"macrodetails/universal-{sex}-young-averagemuscle-averageweight": 1.0}
    mix |= {f"macrodetails/{a}-{sex}-young": 1 / 3 for a in ("african", "asian", "caucasian")}
    if sex == "female":      # a shop mannequin's flatter chest
        mix["breast/female-young-averagemuscle-averageweight-mincup-averagefirmness"] = .6
    for name, amount in mix.items():
        move = targets[f"targets/{name}.vector"]
        # stored as thousandths
        v[targets[f"targets/{name}.index"]] += amount * move * (1e-3 if move.dtype.kind == "i" else 1)
    return v


def turn(axis, degrees):
    a = np.array(axis, float); a /= np.linalg.norm(a)
    t = math.radians(degrees)
    k = np.array([[0, -a[2], a[1]], [a[2], 0, -a[0]], [-a[1], a[0], 0]])
    return np.eye(3) + math.sin(t) * k + (1 - math.cos(t)) * k @ k


def follows(rig, weights, top, count):
    """How far each vertex moves with a bone and everything below it, 0 to 1."""
    def under(name):
        while name and name != top:
            name = rig["bones"][name]["parent"]
        return bool(name)
    amount = np.zeros(count)
    for bone, pairs in weights.items():
        if under(bone):
            for i, w in pairs:
                amount[i] += w
    return amount


def arms_down(v, rig, weights):
    """Lowers the arms from the source's spread pose to hang beside the body."""
    bones = rig["bones"]

    for side, s in (("L", 1), ("R", -1)):
        for top, axis, degrees in ((f"upperarm01.{side}", (0, 0, 1), -s * ARM[0]), (f"lowerarm01.{side}", (1, 0, 0), -ARM[1]),
                                   (f"lowerarm01.{side}", (0, 0, 1), s * ARM[2])):
            amount = follows(rig, weights, top, len(v))
            at = v[rig["joints"][bones[top]["head"]]].mean(0)
            # turn by a share of the angle, not a share of the distance, so the shoulder keeps its volume
            for share in np.unique(np.round(amount, 3)):
                if share > 0:
                    here = np.abs(amount - share) < 6e-4
                    v[here] = (v[here] - at) @ turn(axis, degrees * min(share, 1)).T + at
    return v




# ---------------------------------------------------------------- one smooth closed skin
def to_mesh(v, faces):
    me = bpy.data.meshes.new("m"); me.from_pydata(v.tolist(), [], faces); me.update()
    return me


def modified(me, **settings):
    o = bpy.data.objects.new("o", me); bpy.context.scene.collection.objects.link(o)
    kind = settings.pop("kind")
    m = o.modifiers.new("m", kind)
    for k, x in settings.items():
        setattr(m, k, x)
    dg = bpy.context.evaluated_depsgraph_get()
    return bpy.data.meshes.new_from_object(o.evaluated_get(dg), depsgraph=dg)


def triangles(me):
    me.calc_loop_triangles()
    v = np.empty(len(me.vertices) * 3); me.vertices.foreach_get("co", v)
    t = np.empty(len(me.loop_triangles) * 3, int); me.loop_triangles.foreach_get("vertices", t)
    return v.reshape(-1, 3), t.reshape(-1, 3)


def largest_piece(v, t):
    """Only the outer skin: drops sealed pockets left inside the head."""
    n = len(v)
    g = sparse.coo_matrix((np.ones(len(t) * 2), (np.r_[t[:, 0], t[:, 1]], np.r_[t[:, 1], t[:, 2]])), (n, n))
    _, label = sparse.csgraph.connected_components(g, directed=False)
    keep = label[t[:, 0]] == np.bincount(label).argmax()
    used, t = np.unique(t[keep], return_inverse=True)
    return v[used], t.reshape(-1, 3)


def relaxed(v, t, amount, rounds):
    """Taubin smoothing, which removes detail without shrinking. amount: 0 to 1 for each vertex."""
    e = np.unique(np.sort(np.r_[t[:, :2], t[:, 1:], t[:, ::2]], axis=1), axis=0)
    n = len(v)
    a = sparse.coo_matrix((np.ones(len(e) * 2), (np.r_[e[:, 0], e[:, 1]], np.r_[e[:, 1], e[:, 0]])), (n, n)).tocsr()
    a = sparse.diags(1 / np.asarray(a.sum(1)).ravel()) @ a
    for _ in range(rounds):
        for step in (.6, -.61):
            v = v + step * amount[:, None] * (a @ v - v)
    return v


def melted(v, t, amount):
    """One round of plain averaging, which does flatten detail. amount: 0 to 1 for each vertex."""
    if melted.mesh is not t:
        e = np.unique(np.sort(np.r_[t[:, :2], t[:, 1:], t[:, ::2]], axis=1), axis=0)
        a = sparse.coo_matrix((np.ones(len(e) * 2), (np.r_[e[:, 0], e[:, 1]], np.r_[e[:, 1], e[:, 0]])), (len(v), len(v))).tocsr()
        melted.mesh, melted.average = t, sparse.diags(1 / np.asarray(a.sum(1)).ravel()) @ a
    return v + amount[:, None] * (melted.average @ v - v)


melted.mesh = None


def normals(v, t):
    f = np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]])
    n = np.zeros_like(v)
    for k in range(3):
        np.add.at(n, t[:, k], f)
    return n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-20)


def nearby(points, values, at):
    """Values known at some points, blended to others close by."""
    far, near = cKDTree(points).query(at, k=4)
    weight = 1 / (far + 1e-4)
    return (values[near] * weight).sum(1) / weight.sum(1)


# ---------------------------------------------------------------- cutting along a smooth line
def cut(tri, f):
    """Split triangles along f = 0. tri: dict of (n,3,k) arrays, f: (n,3). Returns (inside, outside)."""
    f = np.where(np.abs(f) < 1e-5, 1e-5, f)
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


def build(model_id, spec, source, out, draft):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    base, groups = read_obj(source / "base.obj")
    rig = json.loads((source / "default.mhskel").read_text())
    weights = json.loads((source / "default_weights.mhw").read_text())["weights"]
    targets = np.load(source / "targets.npz")      # never allow_pickle: the file is a download
    v = arms_down(shaped(base, targets, spec["sex"]), rig, weights)

    body = np.unique(np.concatenate([np.ravel(f) for f in groups["body"]]))
    scale = spec["height"] / np.ptp(v[body, 1])
    v = (v - [0, v[body, 1].min(), 0]) * scale
    joint = {k: v[i].mean(0) for k, i in rig["joints"].items()}
    eyes = {s: v[np.unique(np.ravel(groups[f"helper-{s}-eye"]))] for s in "lr"}
    mouth = (v[np.unique(np.ravel(groups["helper-upper-teeth"]))].mean(0) + v[np.unique(np.ravel(groups["helper-lower-teeth"]))].mean(0)) / 2

    # eyeballs and a plug behind the lips, so that closing the surface leaves shallow forms instead of holes
    body_mesh = modified(to_mesh(v, groups["body"]), kind="SUBSURF", levels=2)      # rounder than the source's flat faces
    bm_v = [np.array([p.co[:] for p in body_mesh.vertices])]
    bm_f = [list(p.vertices) for p in body_mesh.polygons]
    count = len(bm_v[0])
    for centre, radius in [(eyes[s].mean(0) - [0, 0, .0005], np.ptp(eyes[s], 0).mean() / 2 * 1.02) for s in "lr"] + [(mouth - [0, 0, .010], .021)]:
        bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=radius, location=centre)
        ball = bpy.context.object.data
        bm_v.append(np.array([p.co[:] for p in ball.vertices]) + centre)
        bm_f += [[i + count for i in p.vertices] for p in ball.polygons]
        count += len(ball.vertices)
    voxel = .004 if draft else .0025
    skin = modified(to_mesh(np.concatenate(bm_v), bm_f), kind="REMESH", mode="VOXEL", voxel_size=voxel)
    p, t = largest_piece(*triangles(skin))

    # how much to smooth: everything a little, the face more, the trunk most; fingers and toes least
    chin, neck = joint["jaw____tail"], joint["neck01____head"]
    ramp = lambda x, a, b: np.clip((x - a) / (b - a), 0, 1)
    trunk = ramp(p[:, 1], .05 * spec["height"], .10 * spec["height"]) * (1 - ramp(p[:, 1], neck[1] - .03, neck[1] + .03))
    for side in "LR":
        wrist = joint[f"wrist.{side}____head"]
        trunk *= ramp(np.linalg.norm(p - wrist, axis=1), .14, .20)
    face = ramp(p[:, 1], neck[1], neck[1] + .06) * ramp(p[:, 2], eyes["l"][:, 2].mean() - .075, eyes["l"][:, 2].mean() - .045)
    fine = .0025 / voxel
    p = relaxed(p, t, np.ones(len(p)), 6)
    for _ in range(int(FACE * fine ** 2)):
        p = melted(p, t, .5 * face)
    for _ in range(int(TRUNK * fine ** 2)):
        p = melted(p, t, .5 * trunk)
    lowest = p[:, 1].min()
    p[:, 1] -= lowest

    # which skin is arm, taken from the source's nearest points: the arms hang close to the trunk, so position can't tell
    arm = sum(follows(rig, weights, f"upperarm01.{s}", len(v)) for s in "LR")
    arm = nearby(v[body] - [0, lowest, 0], arm[body], p)
    for _ in range(int(200 * fine ** 2)):      # a clean edge
        arm = melted(arm[:, None], t, np.full(len(p), .5))[:, 0]
    dense = p

    light = modified(to_mesh(p, t.tolist()), kind="DECIMATE", ratio=min(1, TRIANGLES / len(t)))
    p, t = triangles(light)
    n = normals(p, t)
    arm = nearby(dense, arm, p)
    rest = {"P": p[t], "N": n[t], "arm": arm[t][..., None]}

    # regions: positive inside. Each is a smooth field, so its edge is a clean line.
    P = lambda tri: tri["P"]
    eye = eyes["l"].mean(0)
    top = p[:, 1].max()
    back = p[p[:, 1] > eye[1]][:, 2].min()
    # hairline: a tilted plane from the forehead, over the ears, down to the nape
    front_y, nape_y = eye[1] + .055, eye[1] - .055
    def hairline(q):
        along = np.clip((q[..., 2] - back) / (eye[2] + .01 - back), 0, 1)
        bend = along ** 1.6
        return q[..., 1] - (nape_y + (front_y - nape_y) * bend)

    def oval(q, centre, w, h, depth):
        d = (q - centre) / [w, h, depth]
        return 1 - np.linalg.norm(d, axis=-1)
    beside = np.abs(p[:, 1] - eye[1] + .01) < .035
    ear = p[beside][np.argmax(p[beside][:, 0])] * [1, 0, 1] + [0, eye[1] - .012, 0]      # the hair stops around the ears
    fold = lambda q: np.stack([np.abs(q[..., 0]), q[..., 1], q[..., 2]], -1)
    hair, rest = cut(rest, np.minimum(hairline(P(rest)), -.04 * oval(fold(P(rest)), ear, .034, .044, .034)))
    both = lambda q: np.maximum(oval(q, eye, .025, .0165, .04), oval(q, eye * [-1, 1, 1], .025, .0165, .04))
    eyes_part, rest = cut(rest, both(P(rest)))
    teeth, rest = cut(rest, oval(P(rest), mouth + [0, 0, .01], .034, .019, .045))

    # the trunk: below the neckline, above the hips, inside the shoulder lines
    shoulder = joint["upperarm01.L____head"]; hip = joint["upperleg01.L____head"]
    def trunk_field(tri):
        q = tri["P"]
        side = np.minimum(shoulder[0] + .012 - np.abs(q[..., 0]), .08 * (.5 - tri["arm"][..., 0]))
        high = neck[1] + .012 - q[..., 1]
        low = q[..., 1] - (hip[1] + .035)
        return np.minimum(np.minimum(side, high), low)
    top_part, rest = cut(rest, trunk_field(rest))

    glb = Glb()
    paint = glb.plain("mannequin", GREY, .62)
    for name, piece in (("part_checkup", top_part), ("part_teeth", teeth), ("part_eyes", eyes_part), ("part_hair", hair), ("body_rest", rest)):
        glb.node(name, [(piece["P"], piece["N"], None, paint)])
    middle = lambda piece: (piece["P"].min((0, 1)) + piece["P"].max((0, 1))) / 2
    r = lambda a: [round(float(x), 3) + 0.0 for x in a]
    views = [("head", "Head", r([0, (top + chin[1]) / 2 - .01, .03]), .85, 15, 3),
             ("hair", "Hair", r(middle(hair)), .85, 145, 12),
             ("eyes", "Eyes", r([0, eye[1], middle(eyes_part)[2]]), .42, 0, 0),
             ("teeth", "Teeth", r([0, *middle(teeth)[1:]]), .40, 0, 0),
             ("checkup", "Upper body", r([0, *middle(top_part)[1:]]), 1.7, 15, 3)]
    sizes = {k: len(x["P"]) for k, x in (("hair", hair), ("eyes", eyes_part), ("teeth", teeth), ("checkup", top_part), ("rest", rest))}
    print(model_id, sizes, "ground to top", round(float(top), 3))
    return glb, views


def main():
    source, out = Path(sys.argv[1]), Path(sys.argv[2])
    draft = "--draft" in sys.argv
    made = {}
    for model_id, spec in MODELS.items():
        like = spec.get("same_as")
        if not like:
            made[model_id] = build(model_id, spec, source, out, draft)
        glb, views = made[like or model_id]
        folder = out / model_id
        folder.mkdir(parents=True, exist_ok=True)
        glb.save(folder / "model.glb")
        model = {"id": model_id, "name": MODELS[like or model_id]["name"], "tracksMileage": False}
        if like:
            model["replacedBy"] = like
        model["formerNames"] = [spec["was"]]
        model |= {
            "parts": [{"id": i, "name": n, "group": g} for i, n, g in PARTS],
            "views": [dict(zip(("id", "name", "target", "distance", "yaw", "pitch"), x)) for x in views],
            "credits": [{"title": "MakeHuman base body shape (changed: averaged, posed, smoothed into a plain mannequin, split into parts)",
                         "author": "Data Collection AB, Joel Palmius and Jonas Hauquier", "license": "CC0 1.0 (public domain)",
                         "url": "https://github.com/makehumancommunity/makehuman", "retrieved": RETRIEVED}],
        }
        (folder / "model.json").write_text(json.dumps(model, indent=2) + "\n")


if __name__ == "__main__":
    main()
