"""The generic two-storey house: every shape, grouped into tappable parts."""
import math
import random

from kit import box, cbox, cyl, extrude, hexa, import_model, lathe, material, rects, solid, triangles, tube, use

# Main block, garage and levels, in metres
X0, X1, X2 = -6.5, 1.9, 6.5
ZB, ZF, ZG = -3.5, 3.5, 4.6
F1, C1, F2, C2, EAVE = 0.5, 3.1, 3.4, 5.9, 6.0
PITCH, OVER = 0.6, 0.45
RIDGE = EAVE + 3.5 * PITCH
GE, GRZ = 2.9, 0.55
GR = GE + (ZG - GRZ) * PITCH
WT = 0.16
CG = -4.3  # centre of the small front gable
P1, P2 = -0.9, -1.5  # partitions, ground and upper floor
PU, PB = 0.2, 0.6  # rear faces of the utility and bathroom back partitions

# openings: u0, u1, v0, v1
FRONT = [(-5.5, -3.9, 1.3, 2.75), (-2.5, -1.5, F1, 2.65), (0.0, 1.1, 1.45, 2.75), (-5.2, -3.4, 4.2, 5.6), (-0.5, 0.7, 4.4, 5.6)]
BACK = [(-4.9, -2.9, F1 + 0.02, 2.65), (0.0, 0.9, 1.6, 2.7), (-4.8, -3.2, 4.2, 5.6), (-0.2, 0.7, 4.5, 5.6)]
LEFT = [(-2.7, -1.7, 1.4, 2.75), (1.6, 2.6, 4.2, 5.6)]
GFRONT = [(2.65, 5.75, 0.08, 2.35)]
GRIGHT = [(-0.4, 0.8, 1.3, 2.2)]


def materials():
    M = material
    M("siding", (0.47, 0.55, 0.60), 0.55)
    M("trim", (0.86, 0.86, 0.84), 0.45)
    M("vinyl", (0.90, 0.90, 0.89), 0.35)
    M("glass", (0.022, 0.032, 0.04), 0.03, coat=1.0)
    M("shingle", tex="shingle", size=2.0, rough=0.95)
    M("osb", tex="osb", size=1.2, rough=0.9)
    M("lumber", tex="lumber", size=1.0, rough=0.8)
    M("block", tex="block", size=1.6, rough=0.95)
    M("brick", tex="brick", size=1.35, rough=0.9)
    M("drywall", (0.76, 0.735, 0.68), 0.88)
    M("floor", tex="floor", size=2.0, rough=0.38, turn=True)
    M("carpet", tex="carpet", size=0.6, rough=1.0)
    M("tile", tex="tile", size=1.0, rough=0.25)
    M("walltile", tex="walltile", size=1.1, rough=0.15)
    M("insulation", tex="insulation", size=0.7, rough=1.0)
    M("grass", tex="grass", size=2.6, rough=1.0)
    M("dirt", tex="dirt", size=1.5, rough=1.0)
    M("mulch", tex="mulch", size=0.9, rough=1.0)
    M("concrete", tex="concrete", size=2.4, rough=0.9)
    M("slab", tex="slab", size=2.5, rough=0.6)
    M("deck", tex="deck", size=1.0, rough=0.8)
    M("doorwood", tex="doorwood", size=1.0, rough=0.35, coat=0.3)
    M("rug", tex="rug", size=1.6, rough=1.0)
    M("porcelain", (0.92, 0.92, 0.91), 0.08, coat=1.0)
    M("chrome", (0.80, 0.81, 0.83), 0.12, 1.0)
    M("steel", (0.56, 0.57, 0.59), 0.38, 1.0)
    M("galvanized", (0.62, 0.64, 0.66), 0.45, 0.9)
    M("copper", (0.80, 0.42, 0.26), 0.28, 1.0)
    M("brass", (0.75, 0.56, 0.26), 0.3, 1.0)
    M("black_metal", (0.035, 0.035, 0.038), 0.45, 0.4)
    M("black_plastic", (0.03, 0.03, 0.032), 0.5)
    M("grey_paint", (0.40, 0.42, 0.44), 0.42)
    M("dark_grey", (0.13, 0.135, 0.14), 0.5)
    M("condenser", (0.55, 0.54, 0.49), 0.45)
    M("white_plastic", (0.88, 0.88, 0.85), 0.42)
    M("pvc", (0.86, 0.86, 0.83), 0.35)
    M("red_paint", (0.55, 0.02, 0.02), 0.25, coat=0.8)
    M("yellow", (0.80, 0.55, 0.05), 0.5)
    M("screen", (0.02, 0.09, 0.10), 0.1, emit=(0.05, 0.28, 0.30))
    M("lamp", (1, 0.93, 0.8), 0.4, emit=(1.0, 0.80, 0.52))
    M("fabric", (0.80, 0.79, 0.76), 0.95)
    M("blanket", (0.045, 0.075, 0.115), 0.8)
    M("mirror", (0.75, 0.78, 0.80), 0.03, 1.0)
    M("soot", (0.03, 0.028, 0.026), 0.95)


# ---------- shell ----------
def pt(axis, c, s, u, v, d):
    """Point on a wall. axis 'z' walls face front/back, 'x' walls face the sides."""
    return (u, v, c + s * d) if axis == "z" else (c + s * d, v, u)


def wbox(mat, axis, c, s, u0, u1, v0, v1, d0, d1, bevel=0):
    q = lambda d: [pt(axis, c, s, u, v, d) for u, v in ((u0, v0), (u1, v0), (u1, v1), (u0, v1))]
    hexa(mat, q(d0), q(d1), bevel)


def siding(axis, c, s, u0, u1, v0, v1, holes, span=None, step=0.17):
    v = v0
    while v < v1 - 0.01:
        t = min(v + step, v1)
        for a, b, y0, y1 in rects(u0, u1, v, t, holes):
            thick = lambda y: 0.032 - 0.020 * (y - v) / step
            lim = lambda y: (a, b) if not span else (max(a, span(y)[0]), min(b, span(y)[1]))
            (a0, b0), (a1, b1) = lim(y0), lim(y1)
            if b0 - a0 < 0.02:
                continue
            if b1 < a1:
                a1 = b1 = (a1 + b1) / 2
            p = lambda u, y, d: pt(axis, c, s, u, y, d)
            hexa("siding", [p(a0, y0, 0), p(b0, y0, 0), p(b1, y1, 0), p(a1, y1, 0)],
                 [p(a0, y0, thick(y0)), p(b0, y0, thick(y0)), p(b1, y1, thick(y1)), p(a1, y1, thick(y1))], only=(1, 2))  # face and drip edge; the rest is never seen
        v = t


def window(axis, c, s, h, frame, trim, paint, blinds=True):
    u0, u1, v0, v1 = h
    W = lambda m, a, b, y0, y1, d0, d1, bv=0: wbox(m, axis, c, s, a, b, y0, y1, d0, d1, bv)
    use(trim)
    k = 0.10
    W("trim", u0 - k, u0, v0, v1, 0, 0.045, 0.004)
    W("trim", u1, u1 + k, v0, v1, 0, 0.045, 0.004)
    W("trim", u0 - k - 0.03, u1 + k + 0.03, v1, v1 + 0.13, 0, 0.055, 0.004)
    W("trim", u0 - k - 0.03, u1 + k + 0.03, v0 - 0.05, v0, 0, 0.085, 0.006)
    use(frame)
    f, m = 0.05, (v0 + v1) / 2
    n = 2 if u1 - u0 > 1.4 else 1
    w = (u1 - u0) / n
    for i in range(n):
        a, b = u0 + i * w, u0 + (i + 1) * w
        for y0, y1, d in ((v0, m + 0.02, -0.035), (m - 0.02, v1, 0.0)):
            W("vinyl", a, a + f, y0, y1, d - 0.035, d, 0.004)
            W("vinyl", b - f, b, y0, y1, d - 0.035, d, 0.004)
            W("vinyl", a + f, b - f, y0, y0 + f, d - 0.035, d, 0.004)
            W("vinyl", a + f, b - f, y1 - f, y1, d - 0.035, d, 0.004)
            W("glass", a + f, b - f, y0 + f, y1 - f, d - 0.022, d - 0.014)
            W("vinyl", (a + b) / 2 - 0.009, (a + b) / 2 + 0.009, y0 + f, y1 - f, d - 0.016, d - 0.010)
    if blinds:
        y = v0 + 0.03
        W("vinyl", u0 + 0.01, u1 - 0.01, v1 - 0.05, v1, -WT + 0.02, -0.08, 0.004)
        while y < v1 - 0.06:
            p = lambda u, yy, d: pt(axis, c, s, u, yy, d)
            hexa("vinyl", [p(u0 + 0.02, y, -0.105), p(u1 - 0.02, y, -0.105), p(u1 - 0.02, y + 0.052, -0.125), p(u0 + 0.02, y + 0.052, -0.125)],
                 [p(u0 + 0.02, y + 0.002, -0.102), p(u1 - 0.02, y + 0.002, -0.102), p(u1 - 0.02, y + 0.054, -0.122), p(u0 + 0.02, y + 0.054, -0.122)])
            y += 0.05
    if paint:
        use(paint)
        casing(axis, c, s, h)


def casing(axis, c, s, h, sill=True):
    u0, u1, v0, v1 = h
    a, b = -WT - 0.018, -WT
    wbox("trim", axis, c, s, u0 - 0.08, u0, v0, v1, a, b, 0.004)
    wbox("trim", axis, c, s, u1, u1 + 0.08, v0, v1, a, b, 0.004)
    wbox("trim", axis, c, s, u0 - 0.08, u1 + 0.08, v1, v1 + 0.08, a, b, 0.004)
    if sill:
        wbox("trim", axis, c, s, u0 - 0.1, u1 + 0.1, v0 - 0.04, v0, -WT - 0.05, -0.08, 0.004)


def wall(axis, c, s, u0, u1, levels, holes, core, paint, core_from=None):
    """Framed wall: core plus painted inside skin per storey."""
    lo, hi = levels[0][0] if core_from is None else core_from, levels[-1][1]
    use(core)
    # walls that fade get no core: every extra layer makes the see-through view hazier
    for a, b, y0, y1 in [] if core.startswith("cover") else rects(u0, u1, lo, hi, holes):
        wbox("trim", axis, c, s, a, b, y0, y1, -WT + 0.013, 0)
    use(paint)
    for y0, y1 in levels:
        for a, b, p, q in rects(u0, u1, y0, y1, [h for h in holes if h[3] > y0 and h[2] < y1]):
            wbox("drywall", axis, c, s, a, b, p, q, -WT, -WT + 0.013)


def shell():
    B = "cover_back_structure"
    IP, BP = "part_interior_paint", "part_interior_paint/cover_back_paint"
    lev = [(F1, C1), (F2, C2)]
    wall("z", ZF, 1, X0, X1, lev, FRONT, "body_structure", IP)
    wall("z", ZB, -1, X0, X1, lev, BACK, B, BP)
    wall("x", X0, -1, ZB + WT, ZF - WT, lev, LEFT, "body_structure", IP)
    wall("x", X1, 1, ZB + WT, ZF - WT, lev, [], "body_structure", IP)
    # garage shell
    wall("z", ZG, 1, X1 + 0.16, X2, [(0.08, GE - 0.1)], GFRONT, "body_structure", IP, core_from=0.24)
    wall("x", X2, 1, ZB + WT, ZG - WT, [(0.08, GE - 0.1)], GRIGHT, "body_structure", IP, core_from=0.24)
    wall("z", ZB, -1, X1, X2, [(0.08, GE - 0.1)], [], B, BP)
    use(IP)
    box("drywall", X1, X1 + 0.013, 0.08, GE - 0.1, ZB + WT, ZG - WT)
    box("drywall", X1, X2 - WT, GE - 0.115, GE - 0.1, ZB + 0.05, ZG - WT)
    use("body_structure")
    box("trim", X1 + 0.0, X1 + 0.16, 0.08, GE, ZF, ZG)

    # siding
    use("part_siding")
    siding("z", ZF, 1, X0, X1, F1 - 0.02, EAVE, FRONT)
    siding("z", ZF, 1, CG - 1.7, CG + 1.7, EAVE, 7.3, [], span=lambda y: (CG - (7.3 - y) / 0.765, CG + (7.3 - y) / 0.765))
    gab = lambda y: (-(RIDGE - y) / PITCH, (RIDGE - y) / PITCH)
    siding("x", X0, -1, ZB, ZF, F1 - 0.02, EAVE, LEFT)
    siding("x", X0, -1, ZB, ZF, EAVE, RIDGE - 0.05, [], span=gab)
    siding("x", X1, 1, ZB, ZF, GE - 0.1, EAVE, [])
    siding("x", X1, 1, ZB, ZF, EAVE, RIDGE - 0.05, [], span=gab)
    siding("z", ZG, 1, X1, X2, 0.24, GE, GFRONT)
    siding("x", X2, 1, ZB, ZG, 0.24, GE, GRIGHT)
    siding("x", X2, 1, ZB, ZG, GE, GR - 0.05, [], span=lambda y: (GRZ - (GR - y) / PITCH, GRZ + (GR - y) / PITCH))
    siding("x", X1, -1, ZF, ZG, 0.24, GR, [], span=lambda y: (ZF, ZG - max(0.0, (y - GE) / PITCH)))
    use("part_siding/cover_back_wall")
    siding("z", ZB, -1, X0, X1, F1 - 0.02, EAVE, BACK)
    siding("z", ZB, -1, X1, X2, 0.24, GE, [])
    # gable sheathing seen from the attic
    use("body_structure")
    top = GE + (ZG - ZF) * PITCH - 0.01
    solid("trim", [(X1 + e, y, z) for e in (0, 0.03) for y, z in ((GE - 0.02, ZF), (GE - 0.02, ZG), (top, ZF))], [(0, 1, 2), (3, 4, 5), (0, 1, 4, 3), (1, 2, 5, 4), (2, 0, 3, 5)])
    for x in (X0, X1 - 0.02):
        solid("osb", [(x + e, y, z) for e in (0, 0.02) for y, z in ((C2, ZB), (C2, ZF), (EAVE, ZF), (RIDGE, 0), (EAVE, ZB))],
              [(0, 1, 2, 3, 4), (5, 6, 7, 8, 9)] + [(i, (i + 1) % 5, 5 + (i + 1) % 5, 5 + i) for i in range(5)])
    solid("osb", [(X2 - 0.03 + e, y, z) for e in (0, 0.02) for y, z in ((GE, ZB), (GE, ZG), (GR, GRZ))],
          [(0, 1, 2), (3, 4, 5), (0, 1, 4, 3), (1, 2, 5, 4), (2, 0, 3, 5)])
    # corner boards
    cb = 0.11
    for x, s, y0, y1 in ((X0, 1, F1 - 0.02, EAVE), (X1, -1, GE + 0.6, EAVE), (X2, -1, 0.24, GE)):
        z = ZG if x == X2 else ZF
        box("trim", *sorted((x - s * 0.042, x + s * cb)), y0, y1, z, z + 0.042, 0.004)
        box("trim", *sorted((x - s * 0.042, x)), y0, y1, z - cb, z, 0.004)
    box("trim", X1 + 0.0, X1 + cb, 0.24, GE, ZG, ZG + 0.042, 0.004)
    use(B)
    for x, s, y0, y1 in ((X0, 1, F1 - 0.02, EAVE), (X1, -1, GE, EAVE), (X2, -1, 0.24, GE)):
        box("trim", *sorted((x - s * 0.042, x + s * cb)), y0, y1, ZB - 0.042, ZB, 0.004)
        box("trim", *sorted((x - s * 0.042, x)), y0, y1, ZB, ZB + cb, 0.004)

    # windows
    for h in (FRONT[0], FRONT[2], FRONT[3], FRONT[4]):
        window("z", ZF, 1, h, "part_windows", "body_structure", "body_structure")
    window("x", X0, -1, LEFT[0], "part_windows", "body_structure", "body_structure")
    window("x", X0, -1, LEFT[1], "part_windows", "body_structure", "body_structure")
    window("x", X2, 1, GRIGHT[0], "part_windows", "body_structure", "body_structure")
    for h in BACK[1:]:
        window("z", ZB, -1, h, "part_windows/cover_back_windows", B, None, blinds=False)
    # shutters on the front windows
    use("body_structure")
    for u0, u1, v0, v1 in (FRONT[0], FRONT[3]):
        for a in (u0 - 0.13 - 0.36, u1 + 0.13):
            for p, q in ((a, a + 0.05), (a + 0.31, a + 0.36)):
                box("blanket", p, q, v0 - 0.04, v1 + 0.04, ZF + 0.03, ZF + 0.065, 0.004)
            for y0, y1 in ((v0 - 0.04, v0 + 0.04), ((v0 + v1) / 2 - 0.04, (v0 + v1) / 2 + 0.04), (v1 - 0.04, v1 + 0.04)):
                box("blanket", a + 0.05, a + 0.31, y0, y1, ZF + 0.03, ZF + 0.062)
            y = v0 + 0.04
            while y < v1 - 0.05:
                hexa("blanket", [(a + 0.05, y, ZF + 0.055), (a + 0.31, y, ZF + 0.055), (a + 0.31, y + 0.035, ZF + 0.035), (a + 0.05, y + 0.035, ZF + 0.035)],
                     [(a + 0.05, y, ZF + 0.045), (a + 0.31, y, ZF + 0.045), (a + 0.31, y + 0.035, ZF + 0.028), (a + 0.05, y + 0.035, ZF + 0.028)])
                y += 0.038


def roof_plane(a, b, c, d, t=0.05, deck=True):
    """Shingled slab. a-b is the eave, c-d the ridge side (above b, above a)."""
    up = lambda p, k: (p[0], p[1] + k, p[2])
    hexa("shingle", [up(p, 0.022) for p in (a, b, c, d)], [up(p, t) for p in (a, b, c, d)])
    if deck:
        hexa("osb", [a, b, c, d], [up(p, 0.0215) for p in (a, b, c, d)])


def cap(p, q, drop):
    """Row of bent ridge shingles from p to q."""
    n = max(1, int(math.dist(p, q) / 0.16))
    along_x = abs(p[0] - q[0]) > abs(p[2] - q[2])
    for i in range(n):
        t0, t1 = i / n, (i + 1.25) / n
        A = [p[k] + (q[k] - p[k]) * t0 for k in range(3)]
        E = [p[k] + (q[k] - p[k]) * min(t1, 1) for k in range(3)]
        for s in (1, -1):
            o = (0, -drop * 0.15, s * 0.15) if along_x else (s * 0.15, -drop * 0.15, 0)
            f = lambda P, k, y: (P[0] + o[0] * k, P[1] + o[1] * k + y, P[2] + o[2] * k)
            hexa("shingle", [f(A, 0, 0.055), f(E, 0, 0.055), f(E, 1, 0.055), f(A, 1, 0.055)], [f(A, 0, 0.082), f(E, 0, 0.066), f(E, 1, 0.066), f(A, 1, 0.082)])


def roof():
    e, g = OVER, 0.3
    yl = EAVE - e * PITCH
    use("part_roof")
    # front slope of the main roof, with a notch where the front gable joins
    L, R = X0 - g, X1 + g
    gw, gt, gp = 1.7 + 0.25, 7.3, 0.765
    ge = gt - gw * gp  # height of the front gable eave
    zy = lambda y: ZF - (y - EAVE) / PITCH  # where the main roof reaches height y
    yz = lambda z: EAVE + (ZF - z) * PITCH
    zt, zev = zy(gt), zy(ge)
    m = lambda x, z: (x, yz(z), z)
    roof_plane(m(L, ZF + e), m(CG - gw, ZF + e), m(CG - gw, 0), m(L, 0))
    roof_plane(m(CG + gw, ZF + e), m(R, ZF + e), m(R, 0), m(CG + gw, 0))
    roof_plane(m(CG - gw, zev), m(CG, zt), m(CG, 0), m(CG - gw, 0))
    roof_plane(m(CG, zt), m(CG + gw, zev), m(CG + gw, 0), m(CG, 0))
    for s in (-1, 1):
        a, b = (CG + s * gw, ge, ZF + 0.35), (CG + s * gw, ge, min(zev, ZF + 0.35))
        c, d = (CG, gt, zt), (CG, gt, ZF + 0.35)
        roof_plane(a, b, c, d)
    roof_plane(m(CG - gw, ZF + e), m(CG + gw, ZF + e), m(CG + gw, ZF - 0.0), m(CG - gw, ZF - 0.0))
    cap((CG, gt, ZF + 0.35), (CG, gt, zt), gp)
    cap((L, RIDGE, 0), (R, RIDGE, 0), PITCH)
    # garage front slope
    gy = lambda z: GE + (ZG - z) * PITCH
    roof_plane((X1 + 0.03, gy(ZG + e), ZG + e), (X2 + g, gy(ZG + e), ZG + e), (X2 + g, GR, GRZ), (X1 + 0.03, GR, GRZ))
    roof_plane((X1 - 0.12, gy(ZG + e), ZG + e), (X1 + 0.03, gy(ZG + e), ZG + e), (X1 + 0.03, gy(ZF + 0.04), ZF + 0.04), (X1 - 0.12, gy(ZF + 0.04), ZF + 0.04))
    cap((X2 + g, GR, GRZ), (X1 + 0.03, GR, GRZ), PITCH)
    # porch roof
    py = lambda z: 2.93 + (5.15 - z) * 0.17
    roof_plane((-3.55, py(5.15), 5.15), (X1 - 0.02, py(5.15), 5.15), (X1 - 0.02, py(ZF), ZF), (-3.55, py(ZF), ZF))
    use("part_roof/cover_back_roof")
    roof_plane((R, yl, ZB - e), (L, yl, ZB - e), (L, RIDGE, 0), (R, RIDGE, 0), deck=False)
    by = lambda z: GR - (GRZ - z) * PITCH
    roof_plane((X2 + g, by(ZB - e), ZB - e), (X1 + 0.03, by(ZB - e), ZB - e), (X1 + 0.03, GR, GRZ), (X2 + g, GR, GRZ), deck=False)

    # fascia, soffit, rakes
    use("body_structure")
    box("trim", L, R, yl - 0.17, yl + 0.02, ZF + e - 0.025, ZF + e)
    box("trim", L, R, yl - 0.17, yl - 0.155, ZF, ZF + e - 0.025)
    for x in (L, R - 0.025):
        rake(x, (yl, ZF + e), (RIDGE, 0))
    rake(X2 + g - 0.025, (gy(ZG + e), ZG + e), (GR, GRZ))
    rake(X1 - 0.12, (gy(ZG + e), ZG + e), (gy(ZF + 0.04), ZF + 0.04))
    ygl = gy(ZG + e)
    box("trim", X1 - 0.12, X2 + g, ygl - 0.17, ygl + 0.02, ZG + e - 0.025, ZG + e)
    box("trim", X1 + 0.03, X2 + g, ygl - 0.17, ygl - 0.155, ZG, ZG + e - 0.025)
    for s in (-1, 1):
        z = ZF + 0.35
        a, b = (CG + s * gw, ge), (CG, gt)
        hexa("trim", [(a[0], a[1] - 0.16, z - 0.025), (b[0], b[1] - 0.16, z - 0.025), (b[0], b[1] + 0.02, z - 0.025), (a[0], a[1] + 0.02, z - 0.025)],
             [(a[0], a[1] - 0.16, z), (b[0], b[1] - 0.16, z), (b[0], b[1] + 0.02, z), (a[0], a[1] + 0.02, z)])
    solid("osb", [(CG + u, y, ZF - 0.02 + d) for d in (0, 0.015) for u, y in ((-1.7, EAVE), (1.7, EAVE), (0, 7.3))],
          [(0, 1, 2), (3, 4, 5), (0, 1, 4, 3), (1, 2, 5, 4), (2, 0, 3, 5)])
    use("cover_back_structure")
    box("trim", L, R, yl - 0.17, yl + 0.02, ZB - e, ZB - e + 0.025)
    box("trim", L, R, yl - 0.17, yl - 0.155, ZB - e + 0.025, ZB)
    for x in (L, R - 0.025):
        rake(x, (yl, ZB - e), (RIDGE, 0))
    rake(X2 + g - 0.025, (by(ZB - e), ZB - e), (GR, GRZ))
    ygb = by(ZB - e)
    box("trim", X1 + 0.03, X2 + g, ygb - 0.17, ygb + 0.02, ZB - e, ZB - e + 0.025)

    # trusses
    use("body_framing")
    x = X0 + 0.3
    while x < X1:
        beam((x, C2 + 0.06, ZB), (x, C2 + 0.06, ZF))
        for s in (-1, 1):
            zone = [(yz(ZF - 0.05) - 0.06, s * (ZF - 0.05)), (RIDGE - 0.07, 0)]
            if s == 1 and abs(x - CG) < 1.7:
                hh = gt - abs(x - CG) * gp
                zone[0] = (min(RIDGE - 0.1, yz(max(0.05, zy(hh))) - 0.06), max(0.05, zy(hh)))
            beam((x, zone[0][0], zone[0][1]), (x, zone[1][0], zone[1][1]))
            beam((x, C2 + 0.1, s * 1.15), (x, RIDGE - 0.08, 0.0))
        x += 0.61

    # flashing, vents
    use("part_roof_vents")
    for vx in (-1.2, 0.9):
        z = 1.3
        y = yz(z) + 0.05
        lathe("black_plastic", [(0.13, -0.04), (0.12, 0.03), (0.055, 0.11), (0.05, 0.11)], (vx, y, z), seg=20)
        cyl("pvc", (vx, y - 0.2, z), 0.042, 0.52, seg=16)
    for vx in (-2.2, 0.0):  # low box vents near the ridge
        z = 0.55
        y = yz(z)
        hexa("black_metal", [(vx - 0.2, yz(z + .2) + 0.05, z + 0.2), (vx + 0.2, yz(z + .2) + 0.05, z + 0.2), (vx + 0.2, yz(z - .2) + 0.05, z - 0.2), (vx - 0.2, yz(z - .2) + 0.05, z - 0.2)],
             [(vx - 0.15, yz(z + .2) + 0.17, z + 0.16), (vx + 0.15, yz(z + .2) + 0.17, z + 0.16), (vx + 0.15, yz(z - .2) + 0.13, z - 0.16), (vx - 0.15, yz(z - .2) + 0.13, z - 0.16)], 0.012)
    # gable vent, garage side; the chimney covers the other gable
    louver("x", X1 + 0.02, 1, -0.3, 0.3, 6.9, 7.45)


def louver(axis, c, s, u0, u1, v0, v1):
    wbox("black_plastic", axis, c, s, u0, u1, v0, v1, 0.02, 0.03)
    for a, b, y0, y1 in ((u0 - 0.05, u0, v0, v1), (u1, u1 + 0.05, v0, v1), (u0 - 0.05, u1 + 0.05, v1, v1 + 0.05), (u0 - 0.05, u1 + 0.05, v0 - 0.05, v0)):
        wbox("trim", axis, c, s, a, b, y0, y1, 0, 0.06, 0.004)
    y = v0
    while y < v1 - 0.03:
        p = lambda u, yy, d: pt(axis, c, s, u, yy, d)
        hexa("trim", [p(u0, y, 0.055), p(u1, y, 0.055), p(u1, y + 0.05, 0.032), p(u0, y + 0.05, 0.032)],
             [p(u0, y + 0.006, 0.055), p(u1, y + 0.006, 0.055), p(u1, y + 0.056, 0.032), p(u0, y + 0.056, 0.032)])
        y += 0.055


def beam(a, b, w=0.04, h=0.09):
    d = (b[1] - a[1], b[2] - a[2])
    n = math.hypot(*d)
    o = (d[1] / n * h / 2, -d[0] / n * h / 2)
    q = lambda x: [(x, a[1] - o[0], a[2] - o[1]), (x, b[1] - o[0], b[2] - o[1]), (x, b[1] + o[0], b[2] + o[1]), (x, a[1] + o[0], a[2] + o[1])]
    hexa("lumber", q(a[0] - w / 2), q(a[0] + w / 2))


def rake(x, lo, hi):
    q = lambda xx: [(xx, lo[0] - 0.17, lo[1]), (xx, hi[0] - 0.17, hi[1]), (xx, hi[0] + 0.02, hi[1]), (xx, lo[0] + 0.02, lo[1])]
    hexa("trim", q(x), q(x + 0.025))


def gutter(x0, x1, y, z, s, spouts):
    """K-style gutter along x, front lip facing s, with downspouts (x, wall z, bottom y)."""
    prof = [(0, 0), (0, -0.11), (0.075, -0.11), (0.095, -0.075), (0.095, -0.05), (0.125, -0.02), (0.125, 0),
            (0.112, 0), (0.112, -0.018), (0.088, -0.045), (0.088, -0.072), (0.070, -0.103), (0.007, -0.103), (0.007, 0)]
    n = len(prof)
    P = [(x, y + v, z + s * d) for x in (x0, x1) for d, v in prof]
    # end faces as strips so the open channel stays open
    half = n // 2
    ends = [(i, i + 1, n - 2 - i, n - 1 - i) for i in range(half - 1)]
    solid("vinyl", P, ends + [tuple(k + n for k in f) for f in ends] + [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)])
    for x in (x0, x1 - 0.004):
        extrude("vinyl", [(0, y + v, z + s * d) for d, v in prof[:7]], (x, 0, 0), (x + 0.004, 0, 0))
    x = x0 + 0.3
    while x < x1:
        box("galvanized", x, x + 0.02, y - 0.012, y - 0.006, *sorted((z, z + s * 0.115)))
        x += 0.6
    for sx, wz, yb in spouts:
        o = s * 0.045
        tube("vinyl", [(sx, y - 0.10, z + s * 0.05), (sx, y - 0.20, z + s * 0.05), (sx, y - 0.50, wz + o + s * 0.03), (sx, yb + 0.12, wz + o + s * 0.03), (sx, yb, wz + o + s * 0.30)],
             0, shape=(0.075, 0.055), bend=0.05, n=2)
        for yy in (y - 0.8, (y + yb) / 2, yb + 0.5):
            box("vinyl", sx - 0.05, sx + 0.05, yy, yy + 0.03, *sorted((wz + s * 0.03, wz + o + s * 0.062)))


def gutters():
    yl, e = EAVE - OVER * PITCH, OVER
    yg = GE - OVER * PITCH
    use("part_gutters")
    gutter(X0 - 0.28, X1 + 0.28, yl + 0.02, ZF + e, 1, [(X0 + 0.22, ZF, 0.12)])
    gutter(X1 - 0.10, X2 + 0.28, yg + 0.02, ZG + e, 1, [(X2 - 0.16, ZG, 0.12)])
    gutter(-3.55, X1 - 0.16, 2.96, 5.17, 1, [(-3.4, 5.06, 0.12)])
    use("part_gutters/cover_back_gutters")
    gutter(X0 - 0.28, X1 + 0.28, yl + 0.02, ZB - e, -1, [(X0 + 0.22, ZB, 0.12)])
    gutter(X1 + 0.05, X2 + 0.28, GR - (GRZ - ZB + e) * PITCH + 0.02, ZB - e, -1, [(X2 - 0.16, ZB, 0.12)])


def interior():
    use("part_interior_paint")
    # ceilings
    box("drywall", X0 + WT, X1 - WT, C1, C1 + 0.013, ZB + 0.02, ZF - WT)
    box("drywall", X0 + WT, X1 - WT, C2, C2 + 0.013, ZB + 0.02, ZF - WT)
    # partitions
    zb = ZB + WT
    box("drywall", P1 - 0.055, P1 + 0.055, F1, C1, zb, ZF - WT)
    box("drywall", P1 + 0.055, X1 - WT, F1, C1, PU, PU + 0.11)
    box("drywall", P2 - 0.055, P2 + 0.055, F2, C2, zb, ZF - WT)
    box("drywall", P2 + 0.055, X1 - WT, F2, C2, PB, PB + 0.11)
    use("body_structure")
    # baseboards
    h, t = 0.12, 0.014
    for y, l, r, back in ((F1, X0 + WT, P1 - 0.055, ZF - WT), (F1, P1 + 0.055, X1 - WT, PU), (F2, X0 + WT, P2 - 0.055, ZF - WT)):
        box("trim", l, l + t, y, y + h, zb, -0.95 if (y == F1 and l < -6) else back, 0.003)
        box("trim", r - t, r, y, y + h, zb, back, 0.003)
        for a, b in (((l, -2.6), (-1.4, r)) if (y == F1 and l < -6) else ((l, r),)):
            box("trim", a, b, y, y + h, back - t, back, 0.003)
    box("trim", X0 + WT, X0 + WT + t, F1, F1 + h, 1.05, ZF - WT, 0.003)
    casing("z", ZF, 1, FRONT[1], sill=False)
    # floor build-up, open at the back so the ducts and joists show
    box("osb", X0 + 0.02, X1 - 0.02, F2 - 0.035, F2 - 0.018, ZB + 0.02, ZF - 0.02)
    box("osb", X0 + 0.02, X1 - 0.02, F1 - 0.035, F1 - 0.018, ZB + 0.02, ZF - 0.02)
    box("trim", X0, X1, C1 - 0.0, F2, ZF - 0.15, ZF - 0.001)
    box("trim", X0, X1, C2, EAVE + 0.05, ZF - 0.15, ZF - 0.001)
    for x in (X0, X1 - 0.147):
        box("trim", x, x + 0.147, C1, F2, ZB + 0.001, ZF - 0.15)
        box("trim", x, x + 0.147, C2, EAVE, ZB + 0.001, ZF - 0.15)
    use("cover_back_structure")
    box("trim", X0, X1, C1, F2, ZB, ZB + 0.02)
    box("trim", X0, X1, C2, EAVE + 0.02, ZB, ZB + 0.02)
    use("body_framing")
    x = X0 + 0.35
    while x < X1 - 0.2:
        box("lumber", x, x + 0.04, C1 + 0.014, F2 - 0.036, -2.85, ZF - 0.16)
        x += 0.41
    # floors
    use("part_hardwood_floor")
    box("floor", X0 + WT, P1 - 0.055, F1 - 0.018, F1, ZB + 0.02, ZF - WT)
    box("floor", P1 + 0.055, X1 - WT, F1 - 0.018, F1, PU + 0.11, ZF - WT)
    use("part_carpet")
    box("carpet", X0 + WT, P2 - 0.055, F2 - 0.018, F2 + 0.004, ZB + 0.02, ZF - WT, 0.003)
    use("part_tile_floor")
    box("tile", P2 + 0.055, X1 - WT, F2 - 0.018, F2, ZB + 0.02, PB)
    box("tile", P1 + 0.055, X1 - WT, F1 - 0.018, F1, ZB + 0.02, PU)
    use("part_attic_insulation")
    x = X0 + 0.33
    while x < X1 - 0.3:
        w = min(0.56, X1 - 0.16 - x)
        box("insulation", x, x + w, C2 + 0.015, C2 + 0.24, ZB + 0.42, ZF - 0.42, 0.06, 3)
        x += 0.61


def doors():
    # front door
    use("part_front_door")
    u0, u1, y0, y1 = FRONT[1]
    z = ZF
    box("trim", u0 - 0.11, u0, y0, y1, z, z + 0.05, 0.004)
    box("trim", u1, u1 + 0.11, y0, y1, z, z + 0.05, 0.004)
    box("trim", u0 - 0.14, u1 + 0.14, y1, y1 + 0.16, z, z + 0.06, 0.004)
    a, b, zd = u0 + 0.03, u1 - 0.03, z - 0.05
    for p in ((u0, a, y0, y1), (b, u1, y0, y1), (a, b, y1 - 0.03, y1)):
        box("trim", *p, z - WT, z)
    box("steel", a, b, y0, y0 + 0.02, z - WT, z + 0.02, 0.004)
    y0 += 0.025
    y1 -= 0.028
    box("doorwood", a, b, y0, y1, zd - 0.04, zd - 0.012)
    m = (a + b) / 2
    st = 0.12
    rows = [(y0 + 0.24, y0 + 0.92), (y0 + 1.06, y1 - 0.48), (y1 - 0.36, y1 - 0.12)]
    for p, q in ((a, a + st), (m - st / 2, m + st / 2), (b - st, b)):
        box("doorwood", p, q, y0, y1, zd - 0.045, zd, 0.005)
    for p, q in ((y0, rows[0][0]), (rows[0][1], rows[1][0]), (rows[1][1], rows[2][0]), (rows[2][1], y1)):
        for c, d in ((a + st, m - st / 2), (m + st / 2, b - st)):
            box("doorwood", c, d, p, q, zd - 0.045, zd - 0.001, 0.005)
    for i, (p, q) in enumerate(rows):
        for c, d in ((a + st, m - st / 2), (m + st / 2, b - st)):
            if i == 2:
                box("glass", c, d, p, q, zd - 0.03, zd - 0.008)
            else:
                box("doorwood", c + 0.03, d - 0.03, p + 0.03, q - 0.03, zd - 0.045, zd - 0.004, 0.012)
    hx = b - 0.065
    cyl("black_metal", (hx, y0 + 1.12, zd), 0.032, 0.014, "z", 24, 0.004)
    box("black_metal", hx - 0.022, hx + 0.022, y0 + 0.74, y0 + 1.02, zd, zd + 0.01, 0.004)
    tube("black_metal", [(hx, y0 + 0.78, zd), (hx, y0 + 0.78, zd + 0.06), (hx, y0 + 0.98, zd + 0.06), (hx, y0 + 0.98, zd)], 0.009, 10, 0.03)
    for yy in (y0 + 0.2, y0 + 1.0, y1 - 0.2):
        cyl("black_metal", (a + 0.002, yy, zd + 0.004), 0.008, 0.09, seg=10)
    # inside lever
    cyl("black_metal", (hx, y0 + 0.95, zd - 0.045), 0.03, 0.012, "-z", 20, 0.004)
    tube("black_metal", [(hx, y0 + 0.95, zd - 0.05), (hx, y0 + 0.95, zd - 0.1), (hx - 0.11, y0 + 0.95, zd - 0.1)], 0.009, 10, 0.02)

    # patio sliding door, back wall
    use("part_patio_door/cover_patio_door")
    u0, u1, y0, y1 = BACK[0]
    s = lambda mt, a, b, c, d, e, f, bv=0.004: wbox(mt, "z", ZB, -1, a, b, c, d, e, f, bv)
    s("trim", u0 - 0.1, u0, y0, y1, 0, 0.045)
    s("trim", u1, u1 + 0.1, y0, y1, 0, 0.045)
    s("trim", u0 - 0.13, u1 + 0.13, y1, y1 + 0.13, 0, 0.055)
    s("steel", u0, u1, y0, y0 + 0.03, -WT, 0.03)
    m = (u0 + u1) / 2
    for a, b, d in ((u0, m + 0.04, -0.03), (m - 0.04, u1, -0.08)):
        for p in ((a, a + 0.08, y0 + 0.03, y1), (b - 0.08, b, y0 + 0.03, y1), (a + 0.08, b - 0.08, y0 + 0.03, y0 + 0.14), (a + 0.08, b - 0.08, y1 - 0.08, y1)):
            s("vinyl", *p, d - 0.04, d)
        s("glass", a + 0.08, b - 0.08, y0 + 0.14, y1 - 0.08, d - 0.025, d - 0.015, 0)
    s("black_metal", m - 0.012, m + 0.012, y0 + 0.9, y0 + 1.2, -0.03, 0.01)
    use("part_patio_door")
    box("steel", u0, u1, F1 - 0.0, F1 + 0.02, ZB + 0.0, ZB + 0.03, 0.003)

    # garage door: four raised-panel sections with a window row
    use("part_garage_door")
    u0, u1, y0, y1 = GFRONT[0]
    z = ZG
    for p in ((u0 - 0.12, u0), (u1, u1 + 0.12)):
        box("trim", *p, y0, y1, z, z + 0.05, 0.004)
    box("trim", u0 - 0.15, u1 + 0.15, y1, y1 + 0.17, z, z + 0.06, 0.004)
    n, cols = 4, 4
    hgt = (y1 - y0 - 0.02) / n
    zd = z - 0.06
    for i in range(n):
        a = y0 + 0.02 + i * hgt
        box("vinyl", u0, u1, a + 0.004, a + hgt - 0.004, zd - 0.045, zd, 0.006)
        w = (u1 - u0) / cols
        for k in range(cols):
            c = u0 + k * w
            if i == n - 1:
                for q in ((c + 0.09, c + 0.12, a + 0.11, a + hgt - 0.11), (c + w - 0.12, c + w - 0.09, a + 0.11, a + hgt - 0.11), (c + 0.09, c + w - 0.09, a + hgt - 0.11, a + hgt - 0.08), (c + 0.09, c + w - 0.09, a + 0.08, a + 0.11), (c + w / 2 - 0.01, c + w / 2 + 0.01, a + 0.11, a + hgt - 0.11)):
                    box("vinyl", *q, zd, zd + 0.016, 0.003)
                box("glass", c + 0.12, c + w - 0.12, a + 0.11, a + hgt - 0.11, zd, zd + 0.006)
            else:
                for j in range(2):
                    e = c + 0.07 + j * (w - 0.05) / 2
                    f = e + (w - 0.05) / 2 - 0.09
                    box("vinyl", e, f, a + 0.09, a + hgt - 0.09, zd - 0.01, zd + 0.014, 0.012, 1)
    box("black_plastic", u0, u1, y1 - 0.012, y1 + 0.001, zd - 0.04, zd - 0.004)
    box("black_plastic", u0, u1, y0 - 0.0, y0 + 0.022, zd - 0.04, zd - 0.004)
    box("black_metal", (u0 + u1) / 2 - 0.09, (u0 + u1) / 2 + 0.09, y0 + 0.16, y0 + 0.185, zd + 0.012, zd + 0.035, 0.006)
    for i in range(1, n):  # hinges inside
        for k in range(cols + 1):
            x = min(max(u0 + k * (u1 - u0) / cols, u0 + 0.05), u1 - 0.05)
            box("galvanized", x - 0.03, x + 0.03, y0 + 0.02 + i * hgt - 0.05, y0 + 0.02 + i * hgt + 0.05, zd - 0.06, zd - 0.043, 0.003)
    # tracks
    use("part_garage_door_springs")
    for x in (u0 - 0.05, u1 + 0.05):
        tube("galvanized", [(x, y0, z - 0.2), (x, y1 - 0.02, z - 0.2), (x, y1 + 0.20, z - 0.45), (x, y1 + 0.20, 1.6)], 0, shape=(0.03, 0.055), bend=0.2, n=5)
        box("galvanized", x - 0.015, x + 0.015, y1 + 0.20, GE - 0.1, 1.62, 1.66)
        lathe("galvanized", [(0.012, 0), (0.07, 0.005), (0.055, 0.02), (0.055, 0.045), (0.07, 0.06), (0.012, 0.065)], (x - 0.03, y1 + 0.24, z - 0.27), "x", 20)
    cyl("steel", (u0 - 0.1, y1 + 0.24, z - 0.27), 0.012, u1 - u0 + 0.2, "x", 10)
    for x0 in (u0 + 0.25, (u0 + u1) / 2 + 0.12):
        L, N = 1.05, 34
        prof = []
        for i in range(N * 2 + 1):
            prof.append((0.034 if i % 2 else 0.026, i * L / (N * 2)))
        lathe("black_metal", prof, (x0, y1 + 0.24, z - 0.27), "x", 14)
    box("galvanized", (u0 + u1) / 2 - 0.03, (u0 + u1) / 2 + 0.03, y1 + 0.14, y1 + 0.36, z - 0.28, z - 0.16, 0.004)
    for x in (u0 - 0.03, u1 + 0.03):
        tube("steel", [(x, y0 + 0.1, z - 0.27), (x, y1 + 0.24, z - 0.27)], 0.004, 6)

    use("part_garage_door_opener")
    cx, y = (u0 + u1) / 2, GE - 0.42
    box("dark_grey", cx - 0.16, cx + 0.16, y, y + 0.17, 0.35, 0.80, 0.03, 3)
    box("lamp", cx - 0.13, cx + 0.13, y - 0.03, y + 0.03, 0.27, 0.36, 0.02)
    box("lamp", cx - 0.13, cx + 0.13, y - 0.03, y + 0.03, 0.79, 0.88, 0.02)
    box("steel", cx - 0.02, cx + 0.02, y + 0.10, y + 0.14, 0.8, z - 0.18, 0.003)
    box("black_metal", cx - 0.05, cx + 0.05, y + 0.07, y + 0.10, 3.2, 3.4, 0.005)
    tube("steel", [(cx, y + 0.08, 3.3), (cx, y1 - 0.35, zd - 0.05)], 0.012, 8)
    tube("red_paint", [(cx + 0.03, y + 0.07, 3.28), (cx + 0.03, y - 0.22, 3.28)], 0.004, 6)
    cyl("red_paint", (cx - 0.0, y - 0.24, 3.28), 0.012, 0.07, "x", 10, 0.003)
    for dx in (-0.14, 0.14):
        for zz in (0.42, 0.73):
            box("galvanized", cx + dx - 0.012, cx + dx + 0.012, y + 0.15, GE - 0.11, zz - 0.003, zz + 0.003)


def grounds():
    use("body_lawn")
    x0, x1, z0, z1 = -8.2, 7.2, -6.6, 7.6
    box("dirt", x0, x1, -0.32, -0.02, z0, z1, 0.02)
    dw = (2.3, 6.1, ZG, z1)
    for a, b, p, q in rects(x0, x1, z0, z1, [dw, (X0 + 0.1, X2 - 0.1, ZB + 0.1, ZF), (-2.7, -1.3, 5.6, z1), (-1.3, 2.3, 6.5, 7.5)]):
        box("grass", a, b, -0.02, 0.0, p, q)
    use("body_grass_blades")
    rnd = random.Random(4)
    tris = []
    blocked = [(2.25, 6.15, ZG - 1.2, z1), (X0 - 0.75, X2 + 0.1, ZB - 2.7, ZF + 1.0), (-3.8, 2.3, 3, 5.75), (-2.75, -1.25, 5, z1), (-1.35, 2.3, 6.45, 7.55), (-7.9, X0, -3.2, -1.2)]
    while len(tris) < 10000:
        x, z = rnd.uniform(x0 + 0.02, x1 - 0.02), rnd.uniform(z0 + 0.02, z1 - 0.02)
        if any(a < x < b and c < z < d for a, b, c, d in blocked):
            continue
        t, h, w = rnd.uniform(0, 6.283), rnd.uniform(0.035, 0.075), 0.011
        lx, lz = rnd.uniform(-0.035, 0.035), rnd.uniform(-0.035, 0.035)
        c, s = math.cos(t) * w, math.sin(t) * w
        tris.append([(x - c, -0.004, z - s), (x + c, -0.004, z + s), (x + lx, h, z + lz)])
    triangles("grass", tris)

    use("part_driveway")
    n = 3
    d = (z1 - ZG) / n
    for i in range(n):
        for a, b in ((2.3, 4.19), (4.21, 6.1)):
            box("concrete", a, b, -0.05, 0.05 - i * 0.012, ZG + i * d + 0.006, ZG + (i + 1) * d - 0.006, 0.008)
    use("part_walkway")
    for i in range(3):
        box("concrete", -1.3 + i * 1.2 + 0.006, -1.3 + (i + 1) * 1.2 - 0.006, -0.05, 0.03, 6.5, 7.5, 0.008)
    for i in range(2):
        box("concrete", -2.7, -1.3, -0.05, 0.03, 5.6 + i * 1.0 + 0.006, 5.6 + (i + 1) * 1.0 - 0.006, 0.008)

    use("body_beds")
    box("mulch", -6.45, -3.75, -0.02, 0.055, 3.6, 4.4, 0.03)
    box("mulch", -3.4, -2.75, -0.02, 0.055, 5.2, 5.75, 0.03)
    box("mulch", -1.25, 1.75, -0.02, 0.055, 5.2, 6.0, 0.03)

    use("part_foundation")
    t = 0.18
    box("block", X0 + 0.01, X1, -0.05, F1 - 0.02, ZF - t, ZF - 0.01)
    box("block", X0 + 0.01, X0 + t, -0.05, F1 - 0.02, ZB + 0.01, ZF - t)
    box("block", X1 - t, X1 - 0.01, -0.05, F1 - 0.02, ZB + 0.01, ZF - t)
    box("block", X0 + t, X1 - t, -0.05, F1 - 0.036, ZB + 0.01, ZB + t)
    for a, b, p, q in ((X2 - t, X2 - 0.01, ZB + 0.01, ZG - 0.01), (X1, X2 - t, ZB + 0.01, ZB + t), (X1, 2.65, ZG - t, ZG - 0.01), (5.75, X2 - t, ZG - t, ZG - 0.01)):
        box("block", a, b, -0.05, 0.25 if b != X2 - t or p == ZG - t else 0.07, p, q)
    for x in (-5.6, -4.3):  # crawl-space vents
        louver("z", ZF - 0.01, 1, x - 0.2, x + 0.2, 0.17, 0.34)
    use("part_foundation/cover_back_foundation")
    box("block", X1, X2 - 0.01, 0.085, 0.25, ZB + 0.01, ZB + 0.05)
    use("part_garage_floor")
    box("slab", X1, X2 - t, 0.0, 0.08, ZB + 0.02, ZG - 0.02)

    # porch and steps
    use("part_porch")
    box("concrete", -3.5, 1.8, -0.05, F1 - 0.1, ZF, 5.0, 0.012)
    box("concrete", -3.55, 1.85, F1 - 0.1, F1 - 0.03, ZF + 0.03, 5.05, 0.012)
    box("concrete", -2.75, -1.25, -0.05, 0.31, 5.0, 5.32, 0.01)
    box("concrete", -2.75, -1.25, -0.05, 0.16, 5.3, 5.62, 0.01)
    for x in (-3.35, 1.65):
        box("trim", x - 0.13, x + 0.13, F1 - 0.03, F1 + 0.16, 4.72, 4.98, 0.008)
        box("trim", x - 0.09, x + 0.09, F1 + 0.16, 2.66, 4.76, 4.94, 0.008)
        box("trim", x - 0.12, x + 0.12, 2.60, 2.68, 4.73, 4.97, 0.008)
    box("trim", -3.5, X1 - 0.05, 2.68, 2.92, 4.76, 4.94, 0.006)
    for x in (-3.5, 1.73):
        box("trim", x, x + 0.12, 2.68, 2.92, ZF + 0.03, 4.76, 0.006)
    box("trim", -3.5, X1 - 0.05, 2.90, 2.915, ZF + 0.03, 5.13)
    box("trim", -3.55, X1 - 0.02, 2.80, 2.95, 5.13, 5.155)
    for x in (-3.55, X1 - 0.045):
        solid("trim", [(x + e, y, z) for e in (0, 0.025) for y, z in ((2.90, ZF), (2.90, 5.15), (2.95, 5.15), (3.22, ZF))], [(0, 1, 2, 3), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)])
    # railing between the columns, open at the steps
    for a, b in ((-3.25, -2.75), (-1.25, 1.56)):
        box("trim", a, b, F1 + 0.86, F1 + 0.92, 4.81, 4.89, 0.008)
        box("trim", a, b, F1 + 0.06, F1 + 0.11, 4.82, 4.88, 0.005)
        k = max(2, int((b - a) / 0.115))
        for i in range(1, k):
            x = a + (b - a) * i / k
            box("trim", x - 0.016, x + 0.016, F1 + 0.11, F1 + 0.86, 4.834, 4.866)
    for x in (-2.72, -1.28):
        box("trim", x - 0.05, x + 0.05, F1 - 0.03, F1 + 1.0, 4.80, 4.90, 0.006)

    # back deck
    use("part_deck")
    z = ZB - 0.02
    while z > -6.2:
        box("deck", -5.6, -2.0, 0.40, 0.44, z - 0.135, z, 0.004)
        z -= 0.142
    box("deck", -5.62, -1.98, 0.20, 0.40, -6.24, -6.20)
    for x in (-5.62, -2.02):
        box("deck", x, x + 0.04, 0.20, 0.40, -6.2, ZB - 0.02)
    for x in (-5.5, -3.8, -2.1):
        for zz in (-6.05, -4.4):
            box("deck", x - 0.06, x + 0.06, -0.02, 0.40, zz - 0.06, zz + 0.06)
    box("deck", -4.7, -3.0, 0.20, 0.235, -6.5, -6.25, 0.004)
    for x in (-4.7, -3.04):
        box("deck", x, x + 0.04, -0.02, 0.20, -6.48, -6.25)

    # chimney
    use("part_chimney")
    a, b = -7.1, X0 - 0.035
    box("brick", a, b, -0.05, 2.9, -0.95, 1.05)
    hexa("brick", [(a, 2.9, -0.95), (b, 2.9, -0.95), (b, 2.9, 1.05), (a, 2.9, 1.05)], [(a, 3.5, -0.45), (b, 3.5, -0.45), (b, 3.5, 0.55), (a, 3.5, 0.55)])
    box("brick", a, b, 3.5, 8.75, -0.45, 0.55)
    box("brick", a - 0.04, b + 0.04, 8.45, 8.6, -0.49, 0.59)
    box("brick", a - 0.07, b + 0.07, 8.6, 8.75, -0.52, 0.62)
    box("concrete", a - 0.1, b + 0.1, 8.75, 8.83, -0.55, 0.65, 0.015)
    lathe("brick", [(0.15, 0), (0.13, 0.28), (0.10, 0.28), (0.10, 0.05)], ((a + b) / 2, 8.83, 0.05), seg=24)
    for i in range(8):
        t = i * math.pi / 4
        cyl("black_metal", ((a + b) / 2 + 0.115 * math.cos(t), 9.1, 0.05 + 0.115 * math.sin(t)), 0.006, 0.16, seg=6)
    lathe("black_metal", [(0.20, 0), (0.19, 0.02), (0.0, 0.08)], ((a + b) / 2, 9.25, 0.05), seg=24)
    box("galvanized", a - 0.01, b + 0.0, 5.55, 5.57, -0.47, 0.57)


def outdoors():
    # air conditioner condenser, left side at the back
    use("part_ac_condenser")
    cx, cz, w, h = -7.35, -2.2, 0.74, 0.78
    box("concrete", cx - 0.47, cx + 0.47, -0.02, 0.07, cz - 0.47, cz + 0.47, 0.012)
    y = 0.09
    k = w / 2
    box("condenser", cx - k, cx + k, y, y + 0.06, cz - k, cz + k, 0.012)
    box("dark_grey", cx - k + 0.035, cx + k - 0.035, y + 0.05, y + h, cz - k + 0.035, cz + k - 0.035)
    for sx in (-1, 1):
        for sz in (-1, 1):
            cbox("condenser", (cx + sx * (k - 0.025), y + h / 2, cz + sz * (k - 0.025)), (0.046, h - 0.03, 0.046), 0.010)
    n = 20
    for i in range(n):
        yy = y + 0.085 + i * (h - 0.13) / n
        for s in (-1, 1):
            for ax in "xz":
                q = lambda u, v, d: (cx + u, v, cz + s * (k - d)) if ax == "z" else (cx + s * (k - d), v, cz + u)
                e = k - 0.045
                hexa("condenser", [q(-e, yy, 0.002), q(e, yy, 0.002), q(e, yy + 0.022, 0.022), q(-e, yy + 0.022, 0.022)], [q(-e, yy + 0.003, 0.002), q(e, yy + 0.003, 0.002), q(e, yy + 0.025, 0.022), q(-e, yy + 0.025, 0.022)])
    top = y + h
    for a, b, c, d in rects(cx - k, cx + k, cz - k, cz + k, [(cx - k + 0.06, cx + k - 0.06, cz - k + 0.06, cz + k - 0.06)]):
        box("condenser", a, b, top - 0.05, top + 0.03, c, d)
    lathe("condenser", [(0.315, 0), (0.315, 0.06), (0.295, 0.06), (0.295, 0)], (cx, top - 0.02, cz), seg=40)
    for i in range(3):  # fan blades
        t = i * 2 * math.pi / 3
        P = lambda r, o, yy: (cx + r * math.cos(t + o), yy, cz + r * math.sin(t + o))
        hexa("black_plastic", [P(0.05, -0.4, top - 0.06), P(0.27, -0.35, top - 0.065), P(0.27, 0.45, top - 0.02), P(0.05, 0.5, top - 0.02)], [P(0.05, -0.4, top - 0.055), P(0.27, -0.35, top - 0.06), P(0.27, 0.45, top - 0.015), P(0.05, 0.5, top - 0.015)])
    cyl("black_metal", (cx, top - 0.08, cz), 0.06, 0.09, seg=20, edge=0.01)
    for r in (0.07, 0.11, 0.15, 0.19, 0.23, 0.27, 0.305):
        tor(cx, top + 0.042, cz, r, 0.0035)
    for i in range(8):
        t = i * math.pi / 4
        tube("black_metal", [(cx + 0.05 * math.cos(t), top + 0.048, cz + 0.05 * math.sin(t)), (cx + 0.312 * math.cos(t), top + 0.041, cz + 0.312 * math.sin(t))], 0.004, 6)
    box("white_plastic", cx + 0.05, cx + 0.19, y + 0.60, y + 0.68, cz - k - 0.001, cz - k + 0.01)
    # line set and disconnect box
    tube("black_plastic", [(cx + k - 0.02, 0.22, cz + 0.15), (X0 - 0.14, 0.22, cz + 0.15), (X0 - 0.14, 0.75, cz + 0.15), (X0 + 0.02, 0.75, cz + 0.15)], 0.021, 12, 0.08)
    tube("copper", [(cx + k - 0.02, 0.17, cz + 0.20), (X0 - 0.10, 0.17, cz + 0.20), (X0 - 0.10, 0.80, cz + 0.20), (X0 + 0.02, 0.80, cz + 0.20)], 0.007, 8, 0.06)
    box("grey_paint", X0 - 0.13, X0 - 0.02, 1.2, 1.45, cz - 0.42, cz - 0.24, 0.008)
    tube("dark_grey", [(X0 - 0.08, 1.2, cz - 0.33), (X0 - 0.08, 0.35, cz - 0.33), (cx + k - 0.03, 0.35, cz - 0.28)], 0.011, 10, 0.12)

    # electric meter, right wall
    use("body_meter")
    x = X2 + 0.03
    box("grey_paint", x, x + 0.11, 1.25, 1.75, -2.2, -1.88, 0.01)
    lathe("grey_paint", [(0.105, 0), (0.105, 0.03), (0.09, 0.035)], (x + 0.11, 1.58, -2.04), "x", 28)
    lathe("glass", [(0.088, 0), (0.085, 0.07), (0.06, 0.095), (0, 0.10)], (x + 0.13, 1.58, -2.04), "x", 28)
    tube("grey_paint", [(x + 0.055, 1.25, -2.04), (x + 0.055, 0.0, -2.04)], 0.03, 14)

    # hose tap on the front of the house
    use("part_outdoor_faucet")
    hose_x, hy, hz = -6.05, 0.72, ZF + 0.03
    cyl("brass", (hose_x, hy, hz), 0.032, 0.008, "z", 20, 0.002)
    tube("brass", [(hose_x, hy, hz), (hose_x, hy, hz + 0.09), (hose_x, hy - 0.07, hz + 0.12)], 0.014, 12, 0.04)
    cyl("brass", (hose_x, hy - 0.085, hz + 0.125), 0.018, 0.025, "y", 16, 0.003)
    cyl("brass", (hose_x, hy + 0.005, hz + 0.055), 0.009, 0.045, "y", 10)
    wheel("red_paint", (hose_x, hy + 0.055, hz + 0.055), 0.032)

    # exterior lights
    use("part_exterior_lights")
    for x, y, z in ((-1.2, F1 + 1.75, ZF), (2.33, 2.0, ZG), (6.08, 2.0, ZG)):
        lantern(x, y, z + 0.03)
    use("part_doorbell")
    box("black_plastic", -1.34, -1.29, F1 + 1.05, F1 + 1.2, ZF + 0.045, ZF + 0.07, 0.01)
    cyl("lamp", (-1.315, F1 + 1.09, ZF + 0.07), 0.013, 0.003, "z", 20)
    cyl("glass", (-1.315, F1 + 1.165, ZF + 0.068), 0.013, 0.006, "z", 20)


def tor(cx, y, cz, r, t, mat="black_metal", n=28):
    ring = [(cx + r * math.cos(2 * math.pi * i / n), y, cz + r * math.sin(2 * math.pi * i / n)) for i in range(n + 1)]
    for a, b in zip(ring, ring[1:]):
        tube(mat, [a, b], t, 4)


def wheel(mat, at, r):
    """Round valve handle lying flat."""
    n = 20
    lathe(mat, [(r - 0.004, 0), (r, 0.003), (r, 0.008), (r - 0.004, 0.011), (r - 0.011, 0.008), (r - 0.013, 0.004), (0, 0.004)], at, seg=n)


def lantern(x, y, z):
    box("black_metal", x - 0.055, x + 0.055, y - 0.02, y + 0.2, z, z + 0.02, 0.005)
    tube("black_metal", [(x, y + 0.12, z + 0.01), (x, y + 0.22, z + 0.06), (x, y + 0.22, z + 0.12), (x, y + 0.17, z + 0.12)], 0.008, 8, 0.03)
    c = z + 0.12
    solid("black_metal", [(x - 0.075, y + 0.12, c - 0.075), (x + 0.075, y + 0.12, c - 0.075), (x + 0.075, y + 0.12, c + 0.075), (x - 0.075, y + 0.12, c + 0.075), (x, y + 0.19, c)], [(0, 1, 2, 3), (0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4)])
    for sx in (-1, 1):
        for sz in (-1, 1):
            cbox("black_metal", (x + sx * 0.055, y + 0.01, c + sz * 0.055), (0.012, 0.22, 0.012))
    box("black_metal", x - 0.065, x + 0.065, y - 0.115, y - 0.10, c - 0.065, c + 0.065, 0.004)
    lathe("lamp", [(0.012, 0), (0.03, 0.05), (0.034, 0.08), (0.02, 0.12), (0, 0.13)], (x, y - 0.06, c), seg=16)


# ---------- systems ----------
def utility():
    # furnace with plenum
    fx0, fx1, fz0, fz1 = -0.72, -0.16, -1.15, -0.45
    use("part_furnace")
    y = F1 + 0.42
    box("grey_paint", fx0, fx1, y, y + 1.05, fz0, fz1, 0.012)
    z = fz0
    box("dark_grey", fx0 + 0.03, fx1 - 0.03, y + 0.52, y + 0.535, z - 0.004, z + 0.01)
    box("grey_paint", fx0 + 0.025, fx1 - 0.025, y + 0.55, y + 1.02, z - 0.014, z, 0.006)
    box("grey_paint", fx0 + 0.025, fx1 - 0.025, y + 0.03, y + 0.51, z - 0.014, z, 0.006)
    for i in range(7):
        box("black_plastic", fx0 + 0.12, fx1 - 0.12, y + 0.86 + i * 0.018, y + 0.866 + i * 0.018, z - 0.017, z - 0.01)
    box("white_plastic", fx0 + 0.06, fx0 + 0.24, y + 0.62, y + 0.76, z - 0.016, z - 0.01)
    box("yellow", fx0 + 0.06, fx0 + 0.24, y + 0.76, y + 0.785, z - 0.016, z - 0.01)
    box("black_plastic", fx1 - 0.18, fx1 - 0.1, y + 0.66, y + 0.74, z - 0.02, z - 0.01, 0.003)
    for s in (0.2, 0.36):
        box("black_metal", fx0 + s, fx0 + s + 0.06, y + 0.44, y + 0.46, z - 0.03, z - 0.012, 0.004)
    tube("pvc", [(fx1 - 0.08, y + 1.0, fz1 - 0.15), (fx1 - 0.08, C1 + 0.02, fz1 - 0.15)], 0.03, 14)
    tube("black_metal", [(fx1 + 0.0, y + 0.72, fz0 + 0.2), (fx1 + 0.12, y + 0.72, fz0 + 0.2), (fx1 + 0.12, F1, fz0 + 0.2)], 0.013, 10, 0.02)
    box("yellow", fx1 + 0.105, fx1 + 0.135, y + 0.30, y + 0.315, fz0 + 0.12, fz0 + 0.21, 0.003)
    use("part_air_filter")
    box("galvanized", fx0, fx1, F1 + 0.0, F1 + 0.24, fz0, fz1, 0.006)
    box("fabric", fx0 - 0.0 + 0.02, fx1 - 0.02, F1 + 0.27, F1 + 0.39, fz0 - 0.03, fz1 - 0.02)
    for i in range(24):
        x = fx0 + 0.035 + i * (fx1 - fx0 - 0.07) / 23
        box("white_plastic", x - 0.004, x + 0.004, F1 + 0.285, F1 + 0.375, fz0 - 0.036, fz0 - 0.029)
    for a, b, c, d in ((fx0, fx1, F1 + 0.24, F1 + 0.272), (fx0, fx1, F1 + 0.388, F1 + 0.42), (fx0, fx0 + 0.022, F1 + 0.27, F1 + 0.39), (fx1 - 0.022, fx1, F1 + 0.27, F1 + 0.39)):
        box("blanket", a, b, c, d, fz0 - 0.038, fz1, 0.004)
    use("part_air_ducts")
    box("galvanized", fx0 + 0.02, fx1 - 0.12, y + 1.05, C1 + 0.02, fz0 + 0.04, fz1 - 0.04, 0.004)
    for yy in (y + 1.07, C1 - 0.12):
        box("galvanized", fx0 + 0.005, fx1 - 0.105, yy, yy + 0.03, fz0 + 0.025, fz1 - 0.025, 0.004)
    d0, d1 = C1 + 0.03, C1 + 0.25
    box("galvanized", fx0 + 0.02, fx1 - 0.12, d0, d1, -3.1, fz1 - 0.04, 0.004)
    box("galvanized", -5.6, 1.1, d0, d1, -3.32, -2.95, 0.004)
    x = -5.6
    while x < 1.1:
        box("galvanized", x, x + 0.03, d0 - 0.01, d1 + 0.008, -3.335, -2.94, 0.004)
        x += 1.1
    for x in (-5.0, -2.0):  # registers: ceiling below, floor above
        register(x, C1, -3.05, -1)
    register(-5.3, F2 + 0.004, -2.6, 1)
    register(-0.4, F2, -2.6, 1)

    # water heater
    use("part_water_heater")
    c = (1.25, F1, -0.75)
    R = 0.27
    cyl("dark_grey", (c[0], F1, c[2]), 0.33, 0.05, seg=36, edge=0.01)
    lathe("grey_paint", [(R - 0.02, 0.06), (R, 0.08), (R, 1.38), (R - 0.015, 1.41), (0, 1.425)], c, seg=40)
    for yy in (0.32, 1.12):
        lathe("dark_grey", [(R + 0.001, yy), (R + 0.003, yy + 0.003), (R + 0.003, yy + 0.012), (R + 0.001, yy + 0.015)], c, seg=40)
    box("white_plastic", c[0] - 0.09, c[0] + 0.09, F1 + 0.72, F1 + 1.0, c[2] - R - 0.004, c[2] - R + 0.03)
    box("yellow", c[0] - 0.09, c[0] + 0.09, F1 + 1.0, F1 + 1.03, c[2] - R - 0.004, c[2] - R + 0.03)
    box("black_plastic", c[0] - 0.07, c[0] + 0.07, F1 + 0.30, F1 + 0.46, c[2] - R - 0.075, c[2] - R + 0.03, 0.01)
    cyl("red_paint", (c[0], F1 + 0.38, c[2] - R - 0.075), 0.032, 0.025, "-z", 20, 0.004)
    tube("brass", [(c[0] + 0.16, F1 + 0.17, c[2] - R + 0.05), (c[0] + 0.16, F1 + 0.17, c[2] - R - 0.05), (c[0] + 0.16, F1 + 0.11, c[2] - R - 0.05)], 0.012, 10, 0.02)
    for s, m in ((-0.13, "copper"), (0.13, "copper")):
        tube(m, [(c[0] + s, F1 + 1.40, c[2]), (c[0] + s, F1 + 2.35, c[2]), (c[0] + s, F1 + 2.35, c[2] + 0.4), (c[0] + s, C1, c[2] + 0.4)], 0.012, 10, 0.03)
        cyl("brass", (c[0] + s, F1 + 1.47, c[2]), 0.02, 0.05, seg=12, edge=0.004)
    wheel("blanket", (c[0] + 0.13, F1 + 1.72, c[2] - 0.045), 0.03)
    cyl("brass", (c[0] + 0.13, F1 + 1.70, c[2]), 0.02, 0.05, "-z", 12)
    lathe("galvanized", [(0.10, 0), (0.05, 0.10), (0.05, C1 - F1 - 1.47)], (c[0], F1 + 1.46, c[2]), seg=20)
    # expansion tank
    lathe("grey_paint", [(0.0, 0), (0.07, 0.015), (0.10, 0.06), (0.10, 0.20), (0.07, 0.245), (0.012, 0.26), (0.012, 0.33)], (c[0] + 0.31, F1 + 1.72, c[2] + 0.02), seg=24)
    tube("copper", [(c[0] + 0.13, F1 + 2.05, c[2]), (c[0] + 0.31, F1 + 2.05, c[2] + 0.02)], 0.011, 10)
    use("part_water_heater_relief_valve")
    q = (c[0] - R, F1 + 1.27, c[2] - 0.04)
    cyl("brass", (q[0] + 0.02, q[1], q[2]), 0.017, 0.07, "-x", 14, 0.003)
    cyl("brass", (q[0] - 0.05, q[1] - 0.03, q[2]), 0.022, 0.075, "y", 14, 0.004)
    tube("steel", [(q[0] - 0.05, q[1] + 0.045, q[2]), (q[0] - 0.05, q[1] + 0.07, q[2]), (q[0] - 0.13, q[1] + 0.085, q[2])], 0.005, 8, 0.01)
    tube("copper", [(q[0] - 0.05, q[1] - 0.03, q[2]), (q[0] - 0.05, F1 + 0.14, q[2])], 0.011, 12)

    # breaker panel on the partition facing the back
    use("part_electrical_panel")
    a, b, y0, y1, z = 0.22, 0.60, F1 + 1.05, F1 + 1.85, PU
    box("grey_paint", a, b, y0, y1, z - 0.045, z, 0.008)
    box("dark_grey", a + 0.09, b - 0.09, y0 + 0.13, y1 - 0.13, z - 0.05, z - 0.04)
    for side in (0, 1):
        for i in range(12):
            yy = y0 + 0.17 + i * 0.038
            x = (a + b) / 2 + (-0.052 if side == 0 else 0.052)
            box("black_plastic", x - 0.045, x + 0.045, yy, yy + 0.033, z - 0.062, z - 0.045, 0.003, 1)
            t = 0.012 if side == 0 else -0.012
            box("white_plastic", x + t - 0.012, x + t + 0.012, yy + 0.011, yy + 0.022, z - 0.074, z - 0.06, 0.002, 1)
    box("black_plastic", (a + b) / 2 - 0.05, (a + b) / 2 + 0.05, y1 - 0.125, y1 - 0.065, z - 0.066, z - 0.045, 0.005)
    # open door
    box("grey_paint", b, b + 0.012, y0 + 0.02, y1 - 0.02, z - 0.045 - 0.36, z - 0.045, 0.004)
    box("white_plastic", b - 0.002, b + 0.002, y0 + 0.2, y1 - 0.2, z - 0.36, z - 0.12)
    for x in (a + 0.08, a + 0.19, a + 0.30):
        tube("galvanized", [(x, y1, z - 0.025), (x, C1, z - 0.025)], 0.011, 10)

    # main water shutoff, on the garage-side wall
    use("part_main_water_shutoff")
    x, zz = X1 - WT - 0.06, -1.9
    tube("copper", [(x, F1, zz), (x, F1 + 1.15, zz), (x, F1 + 1.15, zz + 0.6), (x, C1, zz + 0.6)], 0.014, 12, 0.03)
    yv = F1 + 0.75
    lathe("brass", [(0.018, -0.06), (0.024, -0.055), (0.024, -0.03), (0.03, 0), (0.024, 0.03), (0.024, 0.055), (0.018, 0.06)], (x, yv, zz), seg=16)
    cyl("brass", (x - 0.02, yv, zz), 0.012, 0.035, "-x", 12)
    tube("red_paint", [(x - 0.055, yv - 0.02, zz), (x - 0.06, yv + 0.03, zz), (x - 0.07, yv + 0.15, zz)], 0, shape=(0.028, 0.008), bend=0.02)
    for yy in (F1 + 0.35, F1 + 1.0):
        box("copper", x - 0.02, x + 0.06, yy, yy + 0.015, zz - 0.02, zz + 0.02, 0.003)

    # sump pump: pedestal style, basin sunk in the floor
    use("part_sump_pump")
    c = (1.32, F1, -2.75)
    lathe("black_plastic", [(0.20, 0.0), (0.24, 0.0), (0.24, 0.022), (0.17, 0.024), (0.17, 0.004), (0.0, 0.004)], c, seg=32)
    cyl("steel", (c[0], F1, c[2]), 0.018, 0.52, seg=14)
    lathe("red_paint", [(0.03, 0.50), (0.075, 0.51), (0.08, 0.53), (0.08, 0.68), (0.06, 0.72), (0, 0.73)], c, seg=24)
    lathe("black_metal", [(0.05, 0.47), (0.05, 0.51), (0, 0.51)], c, seg=20)
    tube("pvc", [(c[0] + 0.11, F1, c[2]), (c[0] + 0.11, F1 + 0.95, c[2]), (X1 - WT, F1 + 0.95, c[2])], 0.022, 14, 0.04)
    cyl("black_plastic", (c[0] + 0.11, F1 + 0.55, c[2]), 0.032, 0.10, seg=16, edge=0.006)
    tube("steel", [(c[0] - 0.1, F1 + 0.01, c[2]), (c[0] - 0.1, F1 + 0.5, c[2]), (c[0] - 0.04, F1 + 0.5, c[2])], 0.004, 6, 0.02)

    # drain stack
    use("part_drain_pipes")
    x, zz = X1 - WT - 0.08, -0.12
    tube("pvc", [(x, F1, zz), (x, C1, zz)], 0.05, 18)
    lathe("pvc", [(0.058, 0), (0.062, 0.005), (0.062, 0.12), (0.058, 0.125)], (x, F1 + 0.35, zz), seg=20)
    tube("pvc", [(x, F1 + 0.35, zz), (x - 0.04, F1 + 0.42, zz - 0.09), (x - 0.06, F1 + 0.46, zz - 0.13)], 0.045, 16)
    cyl("black_plastic", (x - 0.06, F1 + 0.46, zz - 0.12), 0.05, 0.03, "-z", 20, 0.005)
    cyl("black_plastic", (x - 0.06, F1 + 0.46, zz - 0.15), 0.016, 0.018, "-z", 4)
    for yy in (F1 + 1.4, C1 - 0.12):
        lathe("pvc", [(0.055, 0), (0.06, 0.004), (0.06, 0.07), (0.055, 0.075)], (x, yy, zz), seg=20)


def register(x, y, z, up):
    d = 0.008 * up
    box("white_plastic", x - 0.19, x + 0.19, *sorted((y, y + d)), z - 0.09, z + 0.09, 0.002, 1)
    for i in range(9):
        zz = z - 0.064 + i * 0.016
        box("black_plastic", x - 0.16, x + 0.16, *sorted((y + d, y + d * 1.15)), zz - 0.003, zz + 0.003)


def detector(node, x, y, z, light="red_paint"):
    use(node)
    lathe("white_plastic", [(0.062, 0), (0.066, 0.004), (0.066, 0.012), (0.060, 0.015), (0.060, 0.020), (0.064, 0.022), (0.064, 0.030), (0.052, 0.044), (0.030, 0.048), (0, 0.048)], (x, y, z), "-y", 36)
    lathe("dark_grey", [(0.0605, 0.015), (0.0615, 0.0165), (0.0605, 0.020)], (x, y, z), "-y", 36)
    cyl("white_plastic", (x, y - 0.047, z), 0.014, 0.004, "-y", 20, 0.001)
    cyl(light, (x + 0.035, y - 0.0455, z), 0.003, 0.002, "-y", 10)
    for i in range(5):
        box("dark_grey", x - 0.042, x - 0.022, y - 0.0485, y - 0.047, z - 0.012 + i * 0.006 - 0.001, z - 0.012 + i * 0.006 + 0.001)


def rooms(models):
    # living room
    detector("part_smoke_alarm_downstairs", -1.7, C1, -2.0)
    detector("part_smoke_alarm_upstairs", -2.3, C2, -1.9)
    use("part_carbon_monoxide_alarm")
    x = P1 - 0.055
    box("white_plastic", x - 0.038, x, F1 + 1.45, F1 + 1.57, -2.55, -2.41, 0.01, 3)
    box("screen", x - 0.041, x - 0.036, F1 + 1.515, F1 + 1.55, -2.52, -2.46)
    cyl("white_plastic", (x - 0.037, F1 + 1.49, -2.455), 0.012, 0.004, "-x", 18)
    for i in range(4):
        box("dark_grey", x - 0.0395, x - 0.037, F1 + 1.470 + i * 0.008, F1 + 1.473 + i * 0.008, -2.525, -2.49)
    use("part_thermostat")
    cyl("white_plastic", (x, F1 + 1.5, -1.5), 0.055, 0.008, "-x", 36, 0.002)
    cyl("steel", (x - 0.008, F1 + 1.5, -1.5), 0.042, 0.022, "-x", 40, 0.004)
    cyl("screen", (x - 0.029, F1 + 1.5, -1.5), 0.036, 0.003, "-x", 36)
    use("part_light_switches")
    for yy, zz, xx in ((F1 + 1.2, -2.0, x), (F2 + 1.2, -2.4, P2 - 0.055)):
        box("white_plastic", xx - 0.006, xx, yy - 0.057, yy + 0.057, zz - 0.035, zz + 0.035, 0.003)
        box("white_plastic", xx - 0.011, xx - 0.004, yy - 0.033, yy + 0.033, zz - 0.016, zz + 0.016, 0.003)
    fireplace()

    use("body_living")
    box("fabric", -5.5, -3.1, F1, F1 + 0.010, -1.5, 1.7, 0.003)
    box("rug", -5.4, -3.2, F1, F1 + 0.012, -1.4, 1.6)
    use("body_bedroom")
    bed()

    bathroom()

    # garage
    use("part_fire_extinguisher")
    x, zz = X1 + 0.013, -1.6
    c = (x + 0.10, 1.05, zz)
    lathe("red_paint", [(0.0, 0), (0.06, 0.0), (0.07, 0.012), (0.07, 0.33), (0.055, 0.375), (0.022, 0.40), (0.022, 0.42)], c, seg=28)
    box("white_plastic", c[0] + 0.05, c[0] + 0.071, 1.15, 1.30, zz - 0.035, zz + 0.035)
    cyl("black_metal", (c[0], 1.46, zz), 0.02, 0.05, seg=14)
    box("black_metal", c[0] - 0.012, c[0] + 0.012, 1.505, 1.52, zz - 0.13, zz + 0.03, 0.004)
    box("black_metal", c[0] - 0.012, c[0] + 0.012, 1.55, 1.565, zz - 0.15, zz + 0.03, 0.004)
    cyl("brass", (c[0] + 0.02, 1.485, zz), 0.016, 0.014, "x", 16)
    tube("black_plastic", [(c[0], 1.48, zz + 0.02), (c[0], 1.48, zz + 0.10), (c[0], 1.15, zz + 0.09)], 0.011, 10, 0.05)
    box("steel", x, x + 0.03, 1.0, 1.42, zz - 0.02, zz + 0.02, 0.003)
    use("body_garage")
    gx = X2 - WT
    for i, yy in enumerate((0.45, 1.0, 1.55, 2.1)):
        box("lumber", gx - 0.45, gx - 0.01, yy, yy + 0.03, -3.0, -0.8, 0.004)
    for zz in (-3.0, -0.84):
        for xx in (gx - 0.45, gx - 0.05):
            box("black_metal", xx, xx + 0.04, 0.08, 2.2, zz, zz + 0.04)

    I = lambda *a, **k: import_model(models, *a, **k)
    I("ceiling_fan", "part_ceiling_fan", (-4.0, C1, -0.9), 20, ratio=0.45, anchor="ceiling")
    I("sofa_02", "body_sofa", (-3.1, F1 + 0.012, 0.1), -90, 1.08)
    I("modern_coffee_table_01", "body_coffee_table", (-4.45, F1 + 0.012, 0.1), 0, 0.9, ratio=0.5)
    I("modern_arm_chair_01", "body_arm_chair", (-5.35, F1, 2.2), 150, 0.95, ratio=0.4)
    I("cardboard_box_01", "body_box_1", (gx - 0.24, 0.48, -2.5), 90, 1.0, ratio=0.06, tex=256)
    I("cardboard_box_01", "body_box_2", (gx - 0.24, 1.58, -1.4), 84, 0.95, ratio=0.06, tex=256)
    I("metal_tool_chest", "body_tool_chest", (gx - 0.24, 1.03, -1.75), 90, 0.8, ratio=0.35)
    I("garden_hose_wall_mounted_01", "body_garden_hose", (-6.12, 0.46, ZF + 0.18), 0, 0.85, ratio=0.35, anchor="center")
    I("potted_plant_04", "body_plant_small", (-5.98, F2 + 0.6, 2.15), 0, 1.0, ratio=0.3, tex=256)
    spots = [(-5.75, 4.02, 1.75), (-5.05, 4.0, 1.6), (-4.35, 4.03, 1.75), (-0.75, 5.55, 1.55), (0.2, 5.6, 1.7), (1.15, 5.55, 1.6)]
    for i, (x, z, s) in enumerate(spots):
        I("shrub_04", f"body_shrub_{i + 1}", (x, 0.03, z), 47 * i, s * 1.35, ratio=0.13, tex=512, keep=None)


def fireplace():
    use("part_fireplace")
    x = X0 + WT
    a, b = -0.85, 0.95
    m = (a + b) / 2
    for z0, z1, y0, y1 in ((a, m - 0.45, F1, F1 + 1.15), (m + 0.45, b, F1, F1 + 1.15), (m - 0.45, m + 0.45, F1 + 0.75, F1 + 1.15)):
        box("brick", x, x + 0.22, y0, y1, z0, z1)
    box("brick", x - 0.0, x + 0.5, F1, F1 + 0.05, a - 0.05, b + 0.05, 0.006)
    box("soot", x, x + 0.02, F1 + 0.05, F1 + 0.75, m - 0.45, m + 0.45)
    box("trim", x, x + 0.30, F1 + 1.15, F1 + 1.22, a - 0.08, b + 0.08, 0.01)
    box("trim", x, x + 0.25, F1 + 1.09, F1 + 1.15, a - 0.03, b + 0.03, 0.008)
    # grate and logs
    for i in range(5):
        z = m - 0.24 + i * 0.12
        tube("black_metal", [(x + 0.05, F1 + 0.13, z), (x + 0.24, F1 + 0.13, z), (x + 0.26, F1 + 0.2, z)], 0.008, 8, 0.02)
    for dx, y, r, dz in ((0.09, 0.19, 0.05, 0), (0.19, 0.19, 0.055, 0.02), (0.14, 0.275, 0.048, -0.02)):
        cyl("doorwood", (x + dx, F1 + y, m - 0.28 + dz), r, 0.56, "z", 12, 0.008)
    # screen frame
    for z0, z1, y0, y1 in ((m - 0.47, m - 0.44, F1 + 0.05, F1 + 0.77), (m + 0.44, m + 0.47, F1 + 0.05, F1 + 0.77), (m - 0.47, m + 0.47, F1 + 0.74, F1 + 0.77)):
        box("black_metal", x + 0.215, x + 0.24, y0, y1, z0, z1, 0.004)


def bed():
    x0, x1, z0, z1, y = -5.0, -3.4, 1.15, 3.2, F2
    box("doorwood", x0 - 0.05, x1 + 0.05, y + 0.15, y + 0.36, z0 - 0.04, z1, 0.015)
    box("doorwood", x0 - 0.05, x1 + 0.05, y + 0.1, y + 1.15, z1, z1 + 0.07, 0.02)
    for x in (x0, x1 - 0.07):
        box("doorwood", x, x + 0.07, y, y + 0.16, z0, z0 + 0.07, 0.006)
    box("fabric", x0, x1, y + 0.34, y + 0.58, z0, z1 - 0.01, 0.06, 4)
    box("blanket", x0 - 0.035, x1 + 0.035, y + 0.30, y + 0.625, z0 - 0.03, z1 - 0.62, 0.06, 4)
    box("fabric", x0 - 0.03, x1 + 0.03, y + 0.5, y + 0.64, z1 - 0.80, z1 - 0.56, 0.05, 4)
    box("doorwood", -6.2, -5.75, y + 0.2, y + 0.56, 1.95, 2.35, 0.008)
    box("doorwood", -6.22, -5.73, y + 0.56, y + 0.6, 1.93, 2.37, 0.008)
    for a in (-6.18, -5.81):
        for b in (1.97, 2.29):
            box("doorwood", a, a + 0.04, y, y + 0.2, b, b + 0.04)
    box("brass", -6.02, -5.93, y + 0.42, y + 0.435, 1.935, 1.95, 0.004)
    for x in (x0 + 0.06, x0 + 0.84):
        box("fabric", x, x + 0.70, y + 0.57, y + 0.76, z1 - 0.52, z1 - 0.08, 0.09, 5)


def bathroom():
    y, z = F2, PB
    # toilet facing the back
    use("part_toilet")
    cx = 1.2
    zz = z - 0.46
    lathe("porcelain", [(0.105, 0), (0.115, 0.01), (0.10, 0.06), (0.095, 0.16), (0.13, 0.26), (0.175, 0.34), (0.185, 0.375), (0.18, 0.385), (0.13, 0.385), (0.10, 0.30), (0.05, 0.22), (0, 0.21)], (cx, y, zz), seg=36, sz=1.28)
    box("porcelain", cx - 0.10, cx + 0.10, y, y + 0.36, zz + 0.05, z - 0.08, 0.03, 3)
    lathe("porcelain", [(0.12, 0.386), (0.188, 0.388), (0.194, 0.396), (0.190, 0.415), (0.176, 0.425), (0, 0.427)], (cx, y, zz), seg=36, sz=1.27)
    box("porcelain", cx - 0.21, cx + 0.21, y + 0.36, y + 0.72, z - 0.21, z - 0.015, 0.025, 3)
    box("porcelain", cx - 0.22, cx + 0.22, y + 0.72, y + 0.755, z - 0.22, z - 0.01, 0.012, 3)
    tube("chrome", [(cx + 0.14, y + 0.66, z - 0.20), (cx + 0.14, y + 0.66, z - 0.235), (cx + 0.07, y + 0.65, z - 0.235)], 0.007, 8, 0.01)
    cyl("chrome", (cx + 0.24, y + 0.18, z), 0.022, 0.006, "-z", 16)
    tube("chrome", [(cx + 0.24, y + 0.18, z), (cx + 0.24, y + 0.18, z - 0.06), (cx + 0.24, y + 0.30, z - 0.08), (cx + 0.17, y + 0.38, z - 0.1)], 0.005, 8, 0.04)

    # wall-hung sink with visible trap
    use("part_bathroom_sink")
    sx = 0.25
    lathe("porcelain", [(0.03, 0.70), (0.12, 0.70), (0.235, 0.79), (0.25, 0.85), (0.245, 0.862), (0.215, 0.862), (0.19, 0.82), (0.11, 0.765), (0.0, 0.755)], (sx, y, z - 0.25), seg=40, sx=1.15, sz=0.88)
    box("porcelain", sx - 0.27, sx + 0.27, y + 0.76, y + 0.862, z - 0.125, z - 0.002, 0.02, 3)
    lathe("chrome", [(0.0, 0.762), (0.022, 0.762), (0.022, 0.757)], (sx, y, z - 0.25), seg=18)
    use("part_bathroom_faucet")
    yf, zf = y + 0.862, z - 0.075
    cyl("chrome", (sx, yf, zf), 0.026, 0.012, seg=24, edge=0.004)
    cyl("chrome", (sx, yf, zf), 0.017, 0.11, seg=20, edge=0.004)
    tube("chrome", [(sx, yf + 0.085, zf), (sx, yf + 0.115, zf - 0.07), (sx, yf + 0.105, zf - 0.135), (sx, yf + 0.075, zf - 0.14)], 0.011, 14, 0.03)
    tube("chrome", [(sx, yf + 0.105, zf), (sx, yf + 0.135, zf + 0.0), (sx, yf + 0.155, zf - 0.05)], 0.006, 10, 0.01)
    use("part_sink_drain")
    zc = z - 0.25
    tube("chrome", [(sx, y + 0.71, zc), (sx, y + 0.48, zc), (sx, y + 0.48, zc + 0.10), (sx, y + 0.58, zc + 0.10), (sx, y + 0.58, z)], 0.017, 16, 0.05, 6)
    for yy in (0.60, 0.67):
        cyl("chrome", (sx, y + yy, zc), 0.024, 0.02, seg=16, edge=0.003)
    cyl("chrome", (sx, y + 0.58, z), 0.035, 0.008, "-z", 20, 0.002)

    use("body_bathroom")
    box("black_metal", sx - 0.28, sx + 0.28, y + 1.1, y + 1.9, z - 0.02, z, 0.004)
    box("mirror", sx - 0.265, sx + 0.265, y + 1.115, y + 1.885, z - 0.023, z - 0.018)
    use("part_bathroom_lights")
    box("chrome", sx - 0.25, sx + 0.25, y + 2.0, y + 2.06, z - 0.03, z, 0.006)
    for dx in (-0.17, 0, 0.17):
        lathe("lamp", [(0.02, 0), (0.045, 0.015), (0.05, 0.05), (0.04, 0.09), (0.0, 0.10)], (sx + dx, y + 2.06, z - 0.07), "y", 18)
        tube("chrome", [(sx + dx, y + 2.03, z - 0.02), (sx + dx, y + 2.03, z - 0.07), (sx + dx, y + 2.065, z - 0.07)], 0.007, 8, 0.02)

    # tub and shower against the partition
    a, b, z0 = P2 + 0.055, P2 + 0.055 + 0.76, z - 1.6
    use("part_bathtub")
    h = 0.5
    box("porcelain", b - 0.06, b, y, y + h, z0, z, 0.02, 3)
    box("porcelain", a, a + 0.05, y, y + h, z0, z, 0.015, 3)
    box("porcelain", a + 0.02, b - 0.02, y, y + h, z0, z0 + 0.09, 0.02, 3)
    box("porcelain", a + 0.02, b - 0.02, y, y + h, z - 0.06, z, 0.015, 3)
    box("porcelain", a + 0.02, b - 0.02, y, y + 0.12, z0 + 0.03, z - 0.03)
    cyl("chrome", (a + 0.38, y + 0.118, z - 0.22), 0.03, 0.005, seg=18)
    use("part_shower_tile")
    box("walltile", a, a + 0.012, y + h, y + 2.2, z0, z)
    box("walltile", a + 0.012, b, y + h, y + 2.2, z - 0.012, z)
    use("part_shower_head")
    cx, zz = a + 0.38, z - 0.012
    cyl("chrome", (cx, y + 2.0, zz), 0.03, 0.008, "-z", 20, 0.003)
    tube("chrome", [(cx, y + 2.0, zz), (cx, y + 2.03, zz - 0.10), (cx, y + 1.95, zz - 0.19)], 0.010, 12, 0.05)
    solid_head(cx, y + 1.93, zz - 0.21)
    cyl("chrome", (cx, y + 1.1, zz), 0.075, 0.008, "-z", 32, 0.003)
    cyl("chrome", (cx, y + 1.1, zz - 0.008), 0.024, 0.045, "-z", 20, 0.004)
    tube("chrome", [(cx, y + 1.1, zz - 0.045), (cx, y + 1.02, zz - 0.055)], 0.008, 10)
    tube("chrome", [(cx, y + 0.66, zz), (cx, y + 0.66, zz - 0.10), (cx, y + 0.63, zz - 0.14)], 0.021, 16, 0.04)

    use("part_bathroom_exhaust_fan")
    fx, fz = 0.1, -1.5
    box("white_plastic", fx - 0.15, fx + 0.15, C2 - 0.018, C2, fz - 0.15, fz + 0.15, 0.007)
    for i in range(11):
        zz = fz - 0.11 + i * 0.022
        box("dark_grey", fx - 0.12, fx + 0.12, C2 - 0.0185, C2 - 0.017, zz - 0.004, zz + 0.004)
    use("part_gfci_outlet")
    x, yy = 0.72, y + 1.12
    box("white_plastic", x - 0.036, x + 0.036, yy - 0.058, yy + 0.058, z - 0.006, z, 0.003)
    box("white_plastic", x - 0.018, x + 0.018, yy - 0.034, yy + 0.034, z - 0.010, z - 0.005, 0.002)
    box("black_plastic", x - 0.007, x + 0.007, yy + 0.001, yy + 0.007, z - 0.012, z - 0.009)
    box("red_paint", x - 0.007, x + 0.007, yy - 0.008, yy - 0.002, z - 0.012, z - 0.009)
    for s in (-1, 1):
        for dx in (-0.006, 0.006):
            box("black_plastic", x + dx - 0.0012, x + dx + 0.0012, yy + s * 0.021 - 0.004, yy + s * 0.021 + 0.004, z - 0.0105, z - 0.0095)


def solid_head(x, y, z):
    """Shower head tilted toward the tub."""
    from mathutils import Matrix, Vector
    d = Vector((0, -0.8, -0.6)).normalized()
    side, up = Vector((1, 0, 0)), None
    up = d.cross(side)
    n, pts, faces = 24, [], []
    prof = [(0.012, -0.03), (0.02, 0.0), (0.05, 0.035), (0.055, 0.045), (0.050, 0.05)]
    for r, h in prof:
        for i in range(n):
            t = 2 * math.pi * i / n
            p = Vector((x, y, z)) + d * h + side * r * math.cos(t) + up * r * math.sin(t)
            pts.append(tuple(p))
    for k in range(len(prof) - 1):
        for i in range(n):
            j = (i + 1) % n
            faces.append((k * n + i, k * n + j, (k + 1) * n + j, (k + 1) * n + i))
    faces += [tuple(range(n)), tuple(range((len(prof) - 1) * n, len(prof) * n))]
    solid("chrome", pts, faces)


def make(models):
    materials()
    shell()
    roof()
    gutters()
    interior()
    doors()
    grounds()
    outdoors()
    utility()
    rooms(models)
