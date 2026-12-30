"""Small modelling kit: solid shapes with bevelled edges, collected per node and material."""
import math

import bpy  # must come before bmesh
import bmesh
import numpy as np
from mathutils import Matrix, Vector


def V(*a):
    return Vector(a[0] if len(a) == 1 else a)


def frame(axis):
    """Matrix whose Z column is `axis`."""
    return V(axis).normalized().to_track_quat("Z", "Y").to_matrix()


def smooth_path(pts, step=0.02):
    """Catmull-Rom curve through the points."""
    p = [V(q) for q in pts]
    if len(p) == 2:
        return p
    p = [p[0] * 2 - p[1]] + p + [p[-1] * 2 - p[-2]]
    out = []
    for i in range(1, len(p) - 2):
        a, b, c, d = p[i - 1:i + 3]
        n = max(2, int((c - b).length / step))
        for k in range(n):
            t = k / n
            out.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t
                              + (3 * b - a - 3 * c + d) * t ** 3))
    out.append(p[-2])
    return out


class Kit:
    def __init__(self, materials, uv_scale):
        self.materials, self.uv_scale = materials, uv_scale
        self.nodes = {}

    # -- collecting -------------------------------------------------------
    def put(self, node, mat, bm, uv=None, sharp=38):
        """Store a bmesh. uv: None for box projection, or (center, u axis, v axis) for a label."""
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        layer = bm.loops.layers.uv.new("UVMap")   # same name as the source car, so joined meshes share it
        s = self.uv_scale.get(mat, 4.0)
        for f in bm.faces:
            f.smooth = True
            n = f.normal
            ax = max(range(3), key=lambda i: abs(n[i]))
            for l in f.loops:
                c = l.vert.co
                if uv:
                    d = c - uv[0]
                    l[layer].uv = (d.dot(uv[1]) + 0.5, d.dot(uv[2]) + 0.5)
                else:
                    a, b = [i for i in range(3) if i != ax]
                    l[layer].uv = (c[a] * s, c[b] * s)
        for e in bm.edges:
            e.smooth = len(e.link_faces) == 2 and e.calc_face_angle(0) < math.radians(sharp)
        me = bpy.data.meshes.new(node)
        bm.to_mesh(me)
        bm.free()
        me.materials.append(self.materials[mat])
        obj = bpy.data.objects.new(node, me)
        bpy.context.scene.collection.objects.link(obj)
        self.nodes.setdefault(node, []).append(obj)
        return obj

    # -- shapes -----------------------------------------------------------
    def box(self, node, mat, c, size, bevel=0.006, seg=2, rot=None, taper=1.0, uv=None):
        if seg == 2 and (sorted(size)[1] < 0.05 or min(size) < 0.03):
            seg = 1                              # too small for a second bevel step to show
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1.0)
        for v in bm.verts:
            k = taper if v.co.z > 0 else 1.0
            v.co = V(v.co.x * size[0] * k, v.co.y * size[1] * k, v.co.z * size[2])
        if bevel:
            bmesh.ops.bevel(bm, geom=list(bm.edges), offset=min(bevel, min(size) * 0.45),
                            segments=seg, profile=0.5, affect="EDGES")
        m = Matrix.Translation(V(c))
        if rot:
            m = m @ Matrix.Rotation(math.radians(rot[1]), 4, rot[0])
        bm.transform(m)
        return self.put(node, mat, bm, uv)

    def lathe(self, node, mat, origin, axis, profile, n=24, caps=True, sharp=30):
        """profile: list of (radius, height along axis)."""
        bm = bmesh.new()
        r3 = frame(axis)
        o = V(origin)
        rings = []
        for r, h in profile:
            rings.append([bm.verts.new(o + r3 @ V(r * math.cos(2 * math.pi * k / n),
                                                 r * math.sin(2 * math.pi * k / n), h)) for k in range(n)])
        for a, b in zip(rings, rings[1:]):
            for k in range(n):
                bm.faces.new((a[k], a[(k + 1) % n], b[(k + 1) % n], b[k]))
        if caps:
            if profile[0][0] > 1e-5:
                bm.faces.new(rings[0][::-1])
            if profile[-1][0] > 1e-5:
                bm.faces.new(rings[-1])
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
        return self.put(node, mat, bm, sharp=sharp)

    def cyl(self, node, mat, a, b, r, r2=None, n=20, bevel=0.002):
        a, b = V(a), V(b)
        r2 = r if r2 is None else r2
        h = (b - a).length
        e = min(bevel, r * 0.4, r2 * 0.4, h * 0.4)
        return self.lathe(node, mat, a, b - a, [(r - e, 0), (r, e), (r2, h - e), (r2 - e, h)], n)

    def tube(self, node, mat, pts, r, n=10, step=0.02, smooth=True, closed=False):
        path = smooth_path(pts, step) if smooth else [V(p) for p in pts]
        bm = bmesh.new()
        rings, up = [], None
        for i, p in enumerate(path):
            t = (path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)]).normalized()
            if up is None:
                up = V(0, 0, 1) if abs(t.z) < 0.9 else V(1, 0, 0)
            side = t.cross(up).normalized()
            up = side.cross(t).normalized()
            rr = r[i * (len(r) - 1) // max(1, len(path) - 1)] if isinstance(r, (list, tuple)) else r
            rings.append([bm.verts.new(p + (side * math.cos(2 * math.pi * k / n)
                                            + up * math.sin(2 * math.pi * k / n)) * rr) for k in range(n)])
        for a, b in zip(rings, rings[1:]):
            for k in range(n):
                bm.faces.new((a[k], a[(k + 1) % n], b[(k + 1) % n], b[k]))
        bm.faces.new(rings[0][::-1])
        bm.faces.new(rings[-1])
        return self.put(node, mat, bm, sharp=50)

    def hose(self, node, pts, r, clamp=True, mat="rubber_hose", n=12):
        """Rubber hose with a metal clamp near each end."""
        self.tube(node, mat, pts, r, n, 0.032)
        if clamp:
            path = smooth_path(pts)
            for i, j in ((1, 2), (-2, -3)):
                p, d = path[i], (path[j] - path[i]).normalized()
                self.cyl(node, "steel", p - d * 0.005, p + d * 0.005, r + 0.0022, n=n + 4, bevel=0.0006)
                side = d.cross(V(0.3, 0.2, 1)).normalized()
                self.box(node, "steel", p + side * (r + 0.004), (0.011, 0.011, 0.008), 0.001, 1)

    def coil(self, node, mat, a, b, r, wire, turns, n=6, per_turn=14):
        a, b = V(a), V(b)
        m = frame(b - a)
        h = (b - a).length
        k = int(turns * per_turn)
        pts = [a + m @ V(r * math.cos(2 * math.pi * i / per_turn), r * math.sin(2 * math.pi * i / per_turn), h * i / k)
               for i in range(k + 1)]
        return self.tube(node, mat, pts, wire, n, smooth=False)

    def bolt(self, node, p, axis=(0, 0, 1), r=0.007, mat="steel"):
        ax = V(axis).normalized()
        p = V(p)
        self.lathe(node, mat, p, ax, [(r * 1.45, 0), (r * 1.45, 0.002)], 10)
        self.lathe(node, mat, p, ax, [(r, 0.002), (r, 0.001 + r), (r * 0.8, 0.002 + r)], 6)

    def prism(self, node, mat, poly, origin, axis, depth, bevel=0.004, seg=2):
        """Extrude a 2D outline (u, v) along `axis`. u and v follow the axis frame below."""
        ax = V(axis).normalized()
        if abs(ax.x) > 0.5:
            u, v = V(0, 1, 0), V(0, 0, 1)
        elif abs(ax.y) > 0.5:
            u, v = V(1, 0, 0), V(0, 0, 1)
        else:
            u, v = V(1, 0, 0), V(0, 1, 0)
        bm = bmesh.new()
        o = V(origin)
        lo = [bm.verts.new(o + u * p[0] + v * p[1]) for p in poly]
        hi = [bm.verts.new(o + u * p[0] + v * p[1] + ax * depth) for p in poly]
        k = len(poly)
        for i in range(k):
            bm.faces.new((lo[i], lo[(i + 1) % k], hi[(i + 1) % k], hi[i]))
        bm.faces.new(lo[::-1])
        top = bm.faces.new(hi)
        if bevel:
            bmesh.ops.bevel(bm, geom=list(top.edges), offset=bevel, segments=seg, profile=0.5, affect="EDGES")
        return self.put(node, mat, bm)

    def sheet(self, node, mat, grid, thickness=0.0):
        """Surface from a grid (rows of points)."""
        bm = bmesh.new()
        rows = [[bm.verts.new(V(p)) for p in r] for r in grid]
        for a, b in zip(rows, rows[1:]):
            for i in range(len(a) - 1):
                bm.faces.new((a[i], a[i + 1], b[i + 1], b[i]))
        if thickness:
            bmesh.ops.solidify(bm, geom=list(bm.faces), thickness=thickness)
        return self.put(node, mat, bm)

    def label(self, node, mat, c, u, v, w, h):
        """Flat printed label of size w x h centred at c, with text running along u."""
        u, v, c = V(u).normalized(), V(v).normalized(), V(c)
        bm = bmesh.new()
        vs = [bm.verts.new(c + u * a * w / 2 + v * b * h / 2) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        bm.faces.new(vs)
        want = u.cross(v)
        obj = self.put(node, mat, bm, (c, u / w, v / h))
        if obj.data.polygons[0].normal.dot(want) < 0:
            obj.data.flip_normals()
        return obj

    def belt(self, node, mat, x0, x1, pulleys, thick=0.005):
        """Belt round circles given as (y, z, r); lies in the YZ plane between x0 and x1."""
        pts = [(y + (r) * math.cos(t), z + (r) * math.sin(t))
               for y, z, r in pulleys for t in np.linspace(0, 2 * math.pi, 40, endpoint=False)]
        pts = sorted(set(pts))

        def half(ps):
            h = []
            for p in ps:
                while len(h) >= 2 and ((h[-1][0] - h[-2][0]) * (p[1] - h[-2][1])
                                       - (h[-1][1] - h[-2][1]) * (p[0] - h[-2][0])) <= 0:
                    h.pop()
                h.append(p)
            return h[:-1]
        hull = half(pts) + half(pts[::-1])
        c = np.mean(hull, 0)
        bm = bmesh.new()
        rows = []
        for y, z in hull:
            d = V(0, y - c[0], z - c[1]).normalized() * thick
            rows.append([bm.verts.new((x0, y, z)), bm.verts.new((x1, y, z)),
                         bm.verts.new((x1, y + d.y, z + d.z)), bm.verts.new((x0, y + d.y, z + d.z))])
        for i in range(len(rows)):
            a, b = rows[i], rows[(i + 1) % len(rows)]
            for k in range(4):
                bm.faces.new((a[k], a[(k + 1) % 4], b[(k + 1) % 4], b[k]))
        return self.put(node, mat, bm)
