"""Small modelling kit on top of Blender's Python module (bpy).

Units are metres. In here Z is up and an appliance faces -Y; the exporter turns
that into glTF's Y up, facing +Z.
"""
import math
import os

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

TEX = {}
MATS = {}
NODES = []
CACHE = None


def reset(cache):
    global CACHE
    CACHE = cache
    os.makedirs(cache, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    TEX.clear(); MATS.clear(); NODES.clear()
    make_textures()


# ---------------------------------------------------------------- textures
def _save(name, rgb, data):
    h, w = rgb.shape[:2]
    img = bpy.data.images.new(name, w, h, alpha=rgb.shape[2] == 4)
    img.colorspace_settings.name = 'Non-Color' if data else 'sRGB'
    px = np.ones((h, w, 4), np.float32)
    px[..., :rgb.shape[2]] = rgb
    img.pixels.foreach_set(px.ravel())
    img.filepath_raw = os.path.join(CACHE, name + '.png')
    img.file_format = 'PNG'
    img.save()
    img.pack()
    TEX[name] = img


def _blur(a, n, axis):
    """Wrap-around box blur, so every texture tiles."""
    f = np.fft.fft(a, axis=axis)
    k = np.zeros(a.shape[axis]); k[:n] = 1 / n
    k = np.fft.fft(np.roll(k, -(n // 2)))
    shape = [1, 1]; shape[axis] = -1
    return np.real(np.fft.ifft(f * k.reshape(shape), axis=axis))


def _norm(a):
    a = a - a.mean()
    return a / (a.std() + 1e-9)


def _normal_map(h, strength):
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * strength
    dy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * strength
    n = np.dstack([-dx, -dy, np.ones_like(h)])
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    return n * .5 + .5


def _orm(rough, metal):
    return np.dstack([np.ones_like(rough), np.clip(rough, .04, 1), metal])


def make_textures():
    rng = np.random.default_rng(7)
    n = 512
    # Brushed steel: long vertical streaks at two scales. Not fully metallic, so that it
    # still reads as steel where the lighting gives it little to reflect.
    a = rng.normal(size=(n, n))
    s = _norm(_blur(a, 200, 0)) * .7 + _norm(_blur(rng.normal(size=(n, n)), 60, 0)) * .3
    _save('brushed_orm', _orm(.33 + s * .018, np.full((n, n), .78)), True)
    _save('brushed_n', _normal_map(s, .0045), True)
    # Sprayed enamel "orange peel" and moulded plastic grain.
    p = _norm(_blur(_blur(rng.normal(size=(n, n)), 13, 0), 13, 1))
    _save('peel_n', _normal_map(p, .02), True)
    g = _norm(_blur(_blur(rng.normal(size=(n, n)), 3, 0), 3, 1))
    _save('grain_n', _normal_map(g, .028), True)
    # Oven enamel: near black with fine pale flecks.
    f = _blur(_blur(rng.normal(size=(n, n)), 3, 0), 3, 1)
    m = np.clip((_norm(f) - 2.35) * 2.5, 0, 1)[..., None]
    _save('speckle_c', np.array([.055, .060, .075]) * (1 - m) + np.array([.52, .55, .6]) * m, False)
    # Perforated drum steel: staggered holes in a tile of 2 x 2.
    y, x = np.mgrid[0:n, 0:n] / n
    d = np.minimum.reduce([np.hypot((x - cx + .5) % 1 - .5, (y - cy + .5) % 1 - .5)
                           for cx, cy in [(.25, .25), (.75, .75)]])
    hole = np.clip((.085 - d) * 60, 0, 1)
    rim = np.clip(1 - d / .17, 0, 1) ** 2
    _save('drum_c', np.dstack([.80 - .77 * hole] * 3), False)
    _save('drum_orm', _orm(.26 + .5 * hole, 1 - hole), True)
    _save('drum_n', _normal_map(-_blur(_blur(rim, 5, 0), 5, 1), 9), True)
    # Fine woven screen. Opaque, because the app cannot tint see-through parts.
    y, x = np.mgrid[0:256, 0:256] / 256 * 16
    wire = (np.abs(x % 1 - .5) < .2) | (np.abs(y % 1 - .5) < .2)
    _save('screen_c', np.dstack([.10 + .52 * wire] * 3), False)
    # Knitted oven door seal and braided hose.
    y, x = np.mgrid[0:256, 0:256] / 256 * 2 * np.pi
    b = np.sin(8 * x + 8 * y) * np.sin(8 * x - 8 * y)
    _save('braid_n', _normal_map(b, .9), True)
    # Crinkled foil duct.
    c = np.abs(_norm(_blur(_blur(rng.normal(size=(n, n)), 21, 0), 21, 1)))
    _save('foil_n', _normal_map(c, .22), True)


# --------------------------------------------------------------- materials
# name: base colour (linear), roughness, metallic, extras
SPEC = {
    'steel':     dict(c=(.62, .62, .61), r=.33, m=.78, orm='brushed_orm', n='brushed_n', s=.45),
    'steel_in':  dict(c=(.66, .66, .65), r=.27, m=.85, n='brushed_n', s=.3),
    'chrome':    dict(c=(.78, .78, .78), r=.09, m=1),
    'wire':      dict(c=(.72, .72, .71), r=.22, m=1),
    'drum':      dict(c=(1, 1, 1), r=.26, m=1, tex='drum_c', orm='drum_orm', n='drum_n', s=.045),
    'enamel':    dict(c=(.74, .75, .75), r=.20, m=0, n='peel_n', s=.10),
    'liner':     dict(c=(.72, .74, .75), r=.36, m=0, n='grain_n', s=.12),
    'white_pl':  dict(c=(.68, .69, .69), r=.42, m=0, n='grain_n', s=.10),
    'coat_wire': dict(c=(.42, .45, .48), r=.45, m=0),
    'grey_pl':   dict(c=(.22, .23, .24), r=.50, m=0, n='grain_n', s=.10),
    'mid_pl':    dict(c=(.42, .43, .44), r=.48, m=0, n='grain_n', s=.10),
    'black_pl':  dict(c=(.022, .022, .024), r=.42, m=0, n='grain_n', s=.10),
    'black_gl':  dict(c=(.006, .006, .008), r=.045, m=0),
    'speckle':   dict(c=(1, 1, 1), r=.24, m=0, tex='speckle_c', s=.16),
    'galv':      dict(c=(.50, .51, .52), r=.48, m=1, n='grain_n', s=.2),
    'foil':      dict(c=(.74, .74, .75), r=.30, m=1, n='foil_n', s=.12),
    'copper':    dict(c=(.72, .33, .18), r=.30, m=1),
    'brass':     dict(c=(.70, .50, .22), r=.28, m=1),
    'dark_metal': dict(c=(.045, .045, .05), r=.42, m=.6, n='grain_n', s=.2),
    'element':   dict(c=(.075, .070, .070), r=.55, m=.5, n='grain_n', s=.06),
    'rubber':    dict(c=(.16, .165, .17), r=.68, m=0, n='grain_n', s=.12),
    'rubber_lt': dict(c=(.52, .53, .54), r=.62, m=0, n='grain_n', s=.12),
    'rubber_bk': dict(c=(.02, .02, .022), r=.70, m=0, n='grain_n', s=.12),
    'braid':     dict(c=(.60, .60, .61), r=.36, m=.9, n='braid_n', s=.02),
    'knit':      dict(c=(.19, .18, .17), r=.88, m=0, n='braid_n', s=.02),
    'red':       dict(c=(.55, .02, .02), r=.45, m=0),
    'blue':      dict(c=(.02, .09, .48), r=.45, m=0),
    'filter_wh': dict(c=(.82, .83, .82), r=.85, m=0),
    'screen':    dict(c=(1, 1, 1), r=.45, m=.6, tex='screen_c', s=.02),
    'glass':     dict(c=(.75, .86, .84), r=.04, m=0, a=.16),
    'clear_pl':  dict(c=(.80, .87, .90), r=.10, m=0, a=.24),
    'frost':     dict(c=(.62, .76, .86), r=.22, m=0, a=.30),
    'water':     dict(c=(.45, .68, .80), r=.03, m=0, a=.22),
    'dark_glass': dict(c=(.012, .012, .014), r=.04, m=0, a=.62),
    'print_w':   dict(c=(.78, .78, .78), r=.5, m=0),
    'print_g':   dict(c=(.20, .20, .21), r=.5, m=0),
    'lamp':      dict(c=(1, .97, .90), r=.4, m=0, e=2.0),
    'digits':    dict(c=(.75, .90, 1), r=.4, m=0, e=2.5),
}


def material(key):
    full = key
    if full in MATS:
        return MATS[full]
    sp = SPEC[key]
    m = bpy.data.materials.new(full)
    m.use_nodes = True
    nt = m.node_tree
    b = next(x for x in nt.nodes if x.type == 'BSDF_PRINCIPLED')
    b.inputs['Base Color'].default_value = (*sp['c'], 1)
    b.inputs['Roughness'].default_value = sp['r']
    b.inputs['Metallic'].default_value = sp['m']
    m['uv_scale'] = sp.get('s', .25)

    def tex(name):
        t = nt.nodes.new('ShaderNodeTexImage')
        t.image = TEX[name]
        u = nt.nodes.new('ShaderNodeUVMap'); u.uv_map = 'UVMap'
        nt.links.new(u.outputs[0], t.inputs[0])
        return t
    if 'tex' in sp:
        t = tex(sp['tex'])
        nt.links.new(t.outputs[0], b.inputs['Base Color'])
    if 'orm' in sp:
        t = tex(sp['orm'])
        sep = nt.nodes.new('ShaderNodeSeparateColor')
        nt.links.new(t.outputs[0], sep.inputs[0])
        nt.links.new(sep.outputs['Green'], b.inputs['Roughness'])
        nt.links.new(sep.outputs['Blue'], b.inputs['Metallic'])
    if 'n' in sp:
        t = tex(sp['n'])
        nm = nt.nodes.new('ShaderNodeNormalMap'); nm.uv_map = 'UVMap'
        nt.links.new(t.outputs[0], nm.inputs['Color'])
        nt.links.new(nm.outputs[0], b.inputs['Normal'])
    if 'a' in sp:
        b.inputs['Alpha'].default_value = sp['a']
    if 'a' in sp:
        m.surface_render_method = 'BLENDED'
    if 'e' in sp:
        b.inputs['Emission Color'].default_value = (*sp['c'], 1)
        b.inputs['Emission Strength'].default_value = sp['e']
    MATS[full] = m
    return m


# ---------------------------------------------------------------- geometry
AXES = {'z': Matrix.Identity(4), 'y': Matrix.Rotation(math.pi / 2, 4, 'X'),
        'x': Matrix.Rotation(math.pi / 2, 4, 'Y')}


def smooth_path(pts, n=8, cyclic=False):
    """Catmull-Rom curve through the points."""
    P = [Vector(p) for p in pts]
    out = []
    count = len(P) if cyclic else len(P) - 1
    for i in range(count):
        g = (lambda k: P[k % len(P)]) if cyclic else (lambda k: P[max(0, min(k, len(P) - 1))])
        a, b, c, d = g(i - 1), g(i), g(i + 1), g(i + 2)
        for j in range(n):
            t = j / n
            out.append(.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t
                             + (3 * b - a - 3 * c + d) * t ** 3))
    if not cyclic:
        out.append(P[-1])
    return out


def rrect(cx, cz, w, h, r, y, n=8):
    """Rounded rectangle path in the XZ plane at depth y."""
    out = []
    for sx, sz, a0 in [(1, 1, 0), (-1, 1, 90), (-1, -1, 180), (1, -1, 270)]:
        for i in range(n + 1):
            a = math.radians(a0 + 90 * i / n)
            out.append((cx + sx * (w / 2 - r) + r * math.cos(a), y,
                        cz + sz * (h / 2 - r) + r * math.sin(a)))
    return out


class Node:
    """One named glTF node: part_ (tappable), cover_ (opens) or body_."""

    def __init__(self, name, origin=(0, 0, 0), parent=None, label=None, open=None,
                 behind=None, group=None):
        assert name.startswith(('part_', 'cover_', 'body_')), name
        assert name.startswith('body_') or label, name
        self.name, self.origin, self.parent = name, Vector(origin), parent
        self.label, self.open, self.behind, self.group = label, open, behind or [], group
        self.objs = []
        NODES.append(self)

    # -- low level
    def _add(self, bm, mat, uv='box', bevel=0, seg=3, angle=35, cuts=(), toward=None):
        me = bpy.data.meshes.new(self.name)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        if toward:      # an open surface has no inside, so say which side is seen
            wrong = [f for f in bm.faces
                     if f.normal.dot(Vector(toward) - f.calc_center_median()) < 0]
            bmesh.ops.reverse_faces(bm, faces=wrong)
        bm.to_mesh(me); bm.free()
        o = bpy.data.objects.new(self.name, me)
        bpy.context.collection.objects.link(o)
        o.data.materials.append(material(mat))
        for c in cuts:
            md = o.modifiers.new('cut', 'BOOLEAN')
            md.object, md.operation, md.solver = c, 'DIFFERENCE', 'EXACT'
        if bevel:
            md = o.modifiers.new('bevel', 'BEVEL')
            md.width, md.segments, md.limit_method = bevel, seg, 'ANGLE'
            md.angle_limit = math.radians(angle)
            md.use_clamp_overlap = True
        self._bake_mods(o)
        for c in cuts:
            bpy.data.objects.remove(c)
        me = o.data
        me.shade_smooth()
        me.set_sharp_from_angle(angle=math.radians(38))
        if bevel:
            o.modifiers.new('wn', 'WEIGHTED_NORMAL').keep_sharp = True
            self._bake_mods(o)
        if uv == 'box':
            self._box_uv(o.data, o.data.materials[0]['uv_scale'])
        self.objs.append(o)
        return o

    @staticmethod
    def _bake_mods(o):
        if not o.modifiers:
            return
        dg = bpy.context.evaluated_depsgraph_get(); dg.update()
        me = bpy.data.meshes.new_from_object(o.evaluated_get(dg), depsgraph=dg,
                                             preserve_all_data_layers=True)
        o.modifiers.clear()
        o.data = me

    @staticmethod
    def _box_uv(me, scale):
        lay = me.uv_layers.get('UVMap') or me.uv_layers.new(name='UVMap')
        co = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get('co', co)
        co = co.reshape(-1, 3)
        uv = np.zeros((len(me.loops), 2), np.float32)
        for p in me.polygons:
            nx, ny, nz = map(abs, p.normal)
            ax = (0, 2) if ny >= max(nx, nz) else (1, 2) if nx >= nz else (0, 1)
            for li in p.loop_indices:
                uv[li] = co[me.loops[li].vertex_index][list(ax)] / scale
        lay.data.foreach_set('uv', uv.ravel())

    # -- shapes
    def box(self, c, s, mat, bevel=.003, seg=3, cuts=(), rot=None):
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1)
        bmesh.ops.scale(bm, vec=s, verts=bm.verts)
        if rot:
            bmesh.ops.rotate(bm, cent=(0, 0, 0), verts=bm.verts,
                             matrix=Matrix.Rotation(math.radians(rot[1]), 3, rot[0].upper()))
        bmesh.ops.translate(bm, vec=c, verts=bm.verts)
        return self._add(bm, mat, bevel=min(bevel, min(s) * .49), seg=seg, cuts=cuts)

    def openbox(self, c, s, t, mat, face='-y', bevel=.012, seg=4):
        """A hollow box with one side missing: liners, bins and drawers."""
        ax, sign = 'xyz'.index(face[1]), -1 if face[0] == '-' else 1
        ic, si = list(c), [v - 2 * t for v in s]
        si[ax] = s[ax]; ic[ax] += sign * t
        return self.box(c, s, mat, bevel=0, cuts=[cutter_box(ic, si, bevel, seg)])

    def cyl(self, c, r, h, mat, axis='z', bevel=.002, segs=48, r2=None, seg=2, cuts=()):
        bm = bmesh.new()
        bmesh.ops.create_cone(bm, cap_ends=True, segments=segs, radius1=r,
                              radius2=r if r2 is None else r2, depth=h)
        bmesh.ops.transform(bm, matrix=Matrix.Translation(c) @ AXES[axis], verts=bm.verts)
        return self._add(bm, mat, bevel=min(bevel, h * .45, r * .45), seg=seg, cuts=cuts)

    def lathe(self, prof, c, mat, axis='y', segs=96, closed=False, toward=None):
        """Spin (radius, along-axis) points. With axis 'y', + is towards the front."""
        bm = bmesh.new()
        lay = bm.loops.layers.uv.new('UVMap')
        M = Matrix.Translation(c) @ AXES[axis]
        rings = [[bm.verts.new(M @ Vector((r * math.cos(2 * math.pi * i / segs),
                                           r * math.sin(2 * math.pi * i / segs), z)))
                  for i in range(segs)] for r, z in prof]
        idx = list(range(len(prof))) + ([0] if closed else [])
        rmax = max(r for r, _ in prof)
        scale = SPEC[mat].get('s', .25)
        turns = max(1, round(2 * math.pi * rmax / scale))
        v = 0
        for a, b in zip(idx, idx[1:]):
            step = math.dist(prof[a], prof[b]) / scale
            for i in range(segs):
                j = (i + 1) % segs
                vs = [rings[a][i], rings[a][j], rings[b][j], rings[b][i]]
                f = bm.faces.new(vs)
                u0, u1 = i / segs * turns, (i + 1) / segs * turns
                for lp, uv in zip(f.loops, [(u0, v), (u1, v), (u1, v + step), (u0, v + step)]):
                    lp[lay].uv = uv
            v += step
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
        return self._add(bm, mat, uv='own', toward=toward)

    def tube(self, pts, r, mat, sides=12, cyclic=False, radii=None, caps=True):
        """Sweep a circle along a path without twisting it."""
        P = [Vector(p) for p in pts]
        n = len(P)
        bm = bmesh.new()
        lay = bm.loops.layers.uv.new('UVMap')
        T = []
        for i in range(n):
            a = P[(i - 1) % n] if cyclic or i else P[0]
            b = P[(i + 1) % n] if cyclic or i < n - 1 else P[-1]
            T.append((b - a).normalized())
        N = T[0].orthogonal().normalized()
        frames = []
        for i in range(n):
            if i:
                N = (T[i - 1].rotation_difference(T[i]) @ N).normalized()
            frames.append((N.copy(), T[i].cross(N)))
        if cyclic:      # spread the leftover twist along the loop
            end = T[-1].rotation_difference(T[0]) @ frames[-1][0]
            tw = math.atan2(end.dot(frames[0][1]), end.dot(frames[0][0]))
        else:
            tw = 0
        rings, S, s = [], [], 0
        for i in range(n):
            if i:
                s += (P[i] - P[i - 1]).length
            S.append(s)
            u, w = frames[i]
            q = radii[i] if radii else r
            rings.append([bm.verts.new(P[i] + q * (math.cos(a) * u + math.sin(a) * w))
                          for a in (2 * math.pi * k / sides - tw * i / n for k in range(sides))])
        scale = SPEC[mat].get('s', .25)
        around = max(1, round(2 * math.pi * r / scale))
        S.append(s + (P[0] - P[-1]).length)
        for i in range(n if cyclic else n - 1):
            A, B = rings[i], rings[(i + 1) % n]
            for k in range(sides):
                l = (k + 1) % sides
                f = bm.faces.new([A[k], A[l], B[l], B[k]])
                v0, v1 = S[i] / scale, S[i + 1] / scale
                for lp, uv in zip(f.loops, [(k / sides * around, v0), ((k + 1) / sides * around, v0),
                                            ((k + 1) / sides * around, v1), (k / sides * around, v1)]):
                    lp[lay].uv = uv
        if caps and not cyclic:
            bm.faces.new(rings[0]); bm.faces.new(rings[-1])
        return self._add(bm, mat, uv='own')

    def loft(self, rings, mat, caps=(False, False), closed=False):
        """Skin a stack of rings (equal-length point lists), such as an oval jug wall."""
        bm = bmesh.new()
        V = [[bm.verts.new(p) for p in r] for r in rings]
        n = len(rings[0])
        for a, b in list(zip(V, V[1:])) + ([(V[-1], V[0])] if closed else []):
            for i in range(n):
                j = (i + 1) % n
                bm.faces.new([a[i], a[j], b[j], b[i]])
        for want, r in zip(caps, (V[0], V[-1])):
            if want:
                bm.faces.new(r)
        return self._add(bm, mat)

    def bellows(self, pts, r, mat, depth=.12, pitch=.008, sides=24):
        """Corrugated hose or duct: a tube whose radius ripples."""
        P = smooth_path(pts, 60)
        L = [0]
        for a, b in zip(P, P[1:]):
            L.append(L[-1] + (b - a).length)
        m = max(8, int(L[-1] / pitch) * 4)
        out, radii, j = [], [], 0
        for i in range(m + 1):
            d = L[-1] * i / m
            while j < len(L) - 2 and L[j + 1] < d:
                j += 1
            out.append(P[j].lerp(P[j + 1], (d - L[j]) / max(L[j + 1] - L[j], 1e-9)))
            radii.append(r * (1 - depth * (.5 - .5 * math.cos(i * math.pi / 2))))
        return self.tube(out, r, mat, sides=sides, radii=radii)

    def text(self, body, c, size, mat='print_w', align='CENTER', face='-y'):
        cu = bpy.data.curves.new('t', 'FONT')
        cu.body, cu.size, cu.align_x, cu.align_y, cu.resolution_u = body, size, align, 'CENTER', 3
        t = bpy.data.objects.new('t', cu)
        bpy.context.collection.objects.link(t)
        dg = bpy.context.evaluated_depsgraph_get(); dg.update()
        me = bpy.data.meshes.new_from_object(t.evaluated_get(dg))
        bpy.data.objects.remove(t)
        rot = {'-y': Matrix.Rotation(math.pi / 2, 4, 'X'), '+z': Matrix.Identity(4),
               '+y': Matrix.Rotation(math.pi, 4, 'Z') @ Matrix.Rotation(math.pi / 2, 4, 'X')}[face]
        me.transform(Matrix.Translation(c) @ rot)
        bm = bmesh.new(); bm.from_mesh(me)
        me2 = bpy.data.meshes.new(self.name); bm.to_mesh(me2); bm.free()
        o = bpy.data.objects.new(self.name, me2)
        bpy.context.collection.objects.link(o)
        me2.materials.clear()
        me2.materials.append(material(mat))
        self._box_uv(me2, .25)
        self.objs.append(o)
        return o

    def spin(self, k, step, center, axis='y'):
        """Rotate the most recent shape (used for lifters and fan blades)."""
        o = self.objs[-1]
        c = Vector(center)
        o.data.transform(Matrix.Translation(c) @ Matrix.Rotation(k * step, 4, axis.upper())
                         @ Matrix.Translation(-c))
        self._box_uv(o.data, o.data.materials[0]['uv_scale'])


def cutter_box(c, s, bevel=0, seg=4):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1)
    bmesh.ops.scale(bm, vec=s, verts=bm.verts)
    bmesh.ops.translate(bm, vec=c, verts=bm.verts)
    if bevel:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel, segments=seg,
                        profile=.5, affect='EDGES')
    return _cutter(bm)


def cutter_cyl(c, r, h, axis='y', segs=96):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=segs, radius1=r, radius2=r, depth=h)
    bmesh.ops.transform(bm, matrix=Matrix.Translation(c) @ AXES[axis], verts=bm.verts)
    return _cutter(bm)


def _cutter(bm):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new('cut'); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new('cut', me)
    bpy.context.collection.objects.link(o)
    o.hide_render = True
    return o


# ------------------------------------------------------------------ finish
def finish():
    """Join each node's shapes, set pivots and parents. Returns {name: object}."""
    done = {}
    for nd in NODES:
        assert nd.objs, nd.name
        bpy.ops.object.select_all(action='DESELECT')
        for o in nd.objs:
            o.select_set(True)
        bpy.context.view_layer.objects.active = nd.objs[0]
        if len(nd.objs) > 1:
            bpy.ops.object.join()
        o = bpy.context.view_layer.objects.active
        o.name = nd.name; o.data.name = nd.name
        o.data.transform(Matrix.Translation(-nd.origin))
        o.location = nd.origin
        done[nd.name] = o
    bpy.context.view_layer.update()
    for nd in NODES:
        if nd.parent:
            o, p = done[nd.name], done[nd.parent.name]
            o.parent = p
            o.matrix_parent_inverse = Matrix.Identity(4)
            o.location = nd.origin - nd.parent.origin
    bpy.context.view_layer.update()
    return done


def bake_ao(objs, path, size, samples):
    """Bake soft contact shadows into one shared image on a second UV set.

    Moving nodes (doors, drawers) are baked apart from the cabinet, or the
    inside of a closed appliance would come out black.
    """
    for o in objs.values():
        uv = o.data.uv_layers.new(name='AO')
        o.data.uv_layers.active = uv
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs.values():
        o.select_set(True)
    bpy.context.view_layer.objects.active = next(iter(objs.values()))
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=.0015)
    bpy.ops.object.mode_set(mode='OBJECT')
    img = bpy.data.images.new('ao', size, size)
    img.colorspace_settings.name = 'Non-Color'
    img.generated_color = (1, 1, 1, 1)
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    sc.cycles.samples = samples
    sc.world = sc.world or bpy.data.worlds.new('w')
    sc.world.light_settings.distance = .35
    sc.render.bake.margin = 4
    added = []
    for m in MATS.values():
        t = m.node_tree.nodes.new('ShaderNodeTexImage'); t.image = img
        m.node_tree.nodes.active = t
        added.append((m, t))

    def mover(nd):
        while nd:
            if nd.open:
                return nd.name
            nd = nd.parent
        return None
    groups = {}
    for nd in NODES:
        groups.setdefault(mover(nd), []).append(objs[nd.name])
    clear = {m for m in MATS.values() if m.surface_render_method == 'BLENDED'}
    first = True
    for g in groups.values():
        for o in objs.values():
            o.hide_render = o not in g or all(m in clear for m in o.data.materials)
        bpy.ops.object.select_all(action='DESELECT')
        live = [o for o in g if not o.hide_render]
        for o in live:
            o.select_set(True)
        if not live:
            continue
        bpy.context.view_layer.objects.active = live[0]
        bpy.ops.object.bake(type='AO', use_clear=first, margin=4)
        first = False
    for o in objs.values():
        o.hide_render = False
        o.data.uv_layers.active = o.data.uv_layers['UVMap']
        o.data.uv_layers['UVMap'].active_render = True
    for m, t in added:
        m.node_tree.nodes.remove(t)
    img.filepath_raw = path; img.file_format = 'PNG'; img.save()


def model_json(slug, title, views):
    """model.json as docs/MODELS.md describes it. Holds no service intervals."""
    parts, covers = [], []
    for nd in NODES:
        kind, _, ident = nd.name.partition('_')
        if kind == 'cover':
            covers.append({'id': ident, 'name': nd.label})
        elif kind == 'part':
            p = {'id': ident, 'name': nd.label}
            if nd.group:
                p['group'] = nd.group
            if nd.behind:
                p['hiddenBy'] = [b.name.partition('_')[2] for b in nd.behind]
            parts.append(p)
    return {'id': slug, 'name': title, 'tracksMileage': False, 'parts': parts, 'covers': covers,
            'views': views,
            'credits': [{'title': title + ' model and textures', 'author': 'Made for this project',
                         'license': 'Original work', 'url': '', 'retrieved': '2026-12-30'}]}


def openings():
    """{cover node: (kind, glTF axis, amount)} for the opening animations."""
    out = {}
    for nd in NODES:
        if nd.open:
            kind, axis, amount = nd.open
            # Blender (x, y, z) becomes glTF (x, z, -y).
            out[nd.name] = (kind, {'x': [1, 0, 0], 'y': [0, 0, -1], 'z': [0, 1, 0]}[axis], amount)
    return out
