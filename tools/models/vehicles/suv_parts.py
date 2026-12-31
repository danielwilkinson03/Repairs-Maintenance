"""Stage 2 of the compact SUV: serviceable parts.

Reuses the sedan's generic parts where they are the same thing, moved to fit, and adds what a
2022 Nissan Rogue has instead: three cylinders, a turbocharger, a second coolant tank for the
intercooler, a rear wiper, a cabin filter inside the car, and a key fob. The timing chain needs
no scheduled care, so it is part of the engine. Shapes are generic and copy no maker's part.
"""
import math

import sedan_parts as sp
from kit import Kit, V
from sedan_parts import cap, label
from suv_body import AXLE_F, AXLE_R, HUB_Z

BAY = V(0, 0.17, 0.04)                         # how far the sedan's engine moves
OLD_F, OLD_R, OLD_HUB = -1.613, 1.333, 0.383   # where the sedan's wheels are


def along(y):
    """Sedan position along the car to SUV position: axles line up, overhangs keep their size."""
    if y < OLD_F:
        return y - OLD_F + AXLE_F
    if y > OLD_R:
        return y - OLD_R + AXLE_R
    return AXLE_F + (y - OLD_F) * (AXLE_R - AXLE_F) / (OLD_R - OLD_F)


def by_shift(d):
    return lambda p: p + d


def under(dz):
    return lambda p: V(p.x, along(p.y), p.z + dz)


def at_wheel(p):
    """Wheel, tire and brake: scaled to a 235/60 R18 tire and set in under the arches."""
    f = p.y < 0
    s = 1 if p.x > 0 else -1
    return V(p.x - s * 0.045, (p.y - (OLD_F if f else OLD_R)) * 1.03 + (AXLE_F if f else AXLE_R), (p.z - OLD_HUB) * 1.03 + HUB_Z)


def cabin(p):
    """The sedan's cabin sits higher in the SUV, under a taller and slightly narrower roof."""
    up = max(0.0, p.z - 1.0)
    t = min(1.0, max(0.0, (p.z - 0.9) / 0.5))
    y = p.y if p.z > 0.93 else max(p.y, -1.0 + 0.02 * (p.y + 1.0))      # nothing reaches past the firewall
    if p.z < 0.85 and abs(p.x) > 0.55:
        y = max(y, -0.88)                                                # behind the front wheel arch
    return V(p.x * (1 - 0.085 * t), y, p.z + 0.10 + up * 0.24)


def move(objs, f):
    for o in objs:
        for v in o.data.vertices:
            v.co = f(v.co.copy())
        o.data.update()


def borrow(k, fn, f, drop=(), rename=None):
    """Run one of the sedan's part functions, move the result, and add it to this car."""
    sub = Kit(k.materials, k.uv_scale)
    fn(sub)
    for name, objs in sub.nodes.items():
        if name in drop:
            for o in objs:
                o.hide_render = True
                o.name = "unused"
            continue
        move(objs, f(name) if f.__name__ == "pick" else f)
        k.nodes.setdefault((rename or {}).get(name, name), []).extend(objs)


def top_of(trees, x, y):
    """Height of the body above a point, seen from below."""
    hits = [h[0].z for t in trees for h in [t.ray_cast(V(x, y, 0.55), V(0, 0, 1))] if h[0]]
    return min(hits) if hits else 0.95


def bay(k, hood):
    b = "body_engine_bay"
    lid = lambda x, y: min(1.02, top_of([hood], max(-0.66, min(0.66, x)), max(-2.10, min(-1.12, y))))
    for s in (1, -1):
        rows = []
        for i in range(21):
            y = -1.842 + i * 0.046          # starts behind the headlight
            arch = max(0.0, 1 - ((y - AXLE_F) / 0.43) ** 2) ** 0.5
            foot, inner, top = 0.32 + 0.48 * arch, 0.645 - 0.03 * arch, lid(s * 0.66, y) - 0.045
            rows.append([(s * 0.735, y, top), (s * 0.70, y, top - 0.008), (s * (inner + 0.02), y, 0.83), (s * inner, y, max(foot, 0.66)), (s * inner, y, foot)])
        k.sheet(b, "bay_paint", rows, 0.003)
        k.box(b, "bay_paint", (s * 0.605, -1.42, 0.45), (0.07, 1.0, 0.11), 0.012)
        k.lathe(b, "bay_paint", (s * 0.575, AXLE_F + 0.03, 0.66), (0, 0, 1), [(0.111, 0.10), (0.105, 0.19), (0.085, 0.215), (0.045, 0.215)], 28, caps=False)
        for i in range(3):
            a = math.radians(90 + i * 120)
            k.bolt(b, (s * 0.575 + 0.063 * math.cos(a), AXLE_F + 0.03 + 0.063 * math.sin(a), 0.874))
    k.sheet(b, "bay_paint", [[(x, -1.03, z) for x in (-0.76, -0.4, 0, 0.4, 0.76)] for z in (0.24, 0.6, 1.02)], 0.004)
    k.box(b, "insulation", (0, -1.048, 0.74), (1.20, 0.022, 0.52), 0.010)
    k.box(b, "plastic", (0, -1.075, 1.035), (1.40, 0.09, 0.022), 0.008)            # cowl tray
    z = lid(0.3, -2.12) - 0.06
    k.box(b, "plastic", (0, -2.115, z), (0.70, 0.08, 0.018), 0.006)                 # crossmember with the latch
    for x in (-0.30, -0.18, 0.18, 0.30):
        k.cyl(b, "plastic_gloss", (x, -2.125, z + 0.007), (x, -2.125, z + 0.013), 0.011, n=14)
    k.box(b, "steel", (0, -2.125, z + 0.016), (0.075, 0.06, 0.020), 0.004)
    # Fuse box
    c = V(-0.525, -1.165, 0.88)
    k.box(b, "plastic", c, (0.15, 0.19, 0.10), 0.008)
    k.box(b, "plastic", c + V(0, 0, 0.063), (0.158, 0.198, 0.030), 0.009)
    label(k, b, "fuse", c + V(0, 0, 0.0786), (1, 0, 0), (0, 1, 0), 0.10, 0.05)
    k.tube(b, "loom", [c + V(0.03, -0.10, 0.02), c + V(0.10, -0.15, 0.05), (-0.30, -1.38, 0.915), (0.1, -1.42, 0.905), (0.36, -1.50, 0.84)], 0.011, 8, 0.03)
    k.tube(b, "loom", [c + V(0.03, 0.09, 0.02), (-0.36, -1.08, 0.95), (0.0, -1.075, 0.96), (0.5, -1.09, 0.94), (0.62, -1.20, 0.92)], 0.009, 8, 0.04)
    k.tube(b, "loom", [(-0.60, -2.02, 0.79), (-0.625, -1.75, 0.85), (-0.625, -1.55, 0.89), c + V(-0.05, -0.10, 0.02)], 0.008, 8, 0.05)
    # Filler behind the grille, so the ground does not show through
    k.box(b, "plastic", (0, -2.188, 0.50), (0.72, 0.012, 0.52), 0.004)


def turbo(k):
    """Turbocharger at the back of the engine, its cooler at the front, and the pipes between them."""
    b = "body_engine"
    c = V(0.05, -1.335, 0.735)
    k.lathe(b, "cast", c, (1, 0, 0), [(0.028, 0.075), (0.062, 0.07), (0.075, 0.055), (0.075, 0.025), (0.05, 0.012), (0.034, 0), (0.034, -0.03)], 28)
    k.lathe(b, "hot_metal", c, (-1, 0, 0), [(0.034, 0.02), (0.05, 0.035), (0.070, 0.05), (0.070, 0.082), (0.05, 0.095), (0.034, 0.10), (0.034, 0.13)], 28)
    k.cyl(b, "steel_dark", c + V(0.06, 0.06, -0.08), c + V(0.06, 0.06, -0.02), 0.022, n=18)
    k.hose(b, [c + V(0.075, 0, 0), c + V(0.17, 0.0, 0.0), c + V(0.33, -0.06, -0.05), (0.52, -1.62, 0.60), (0.50, -1.90, 0.50)], 0.028, n=14)


def second_tank(k):
    n = "part_intercooler_coolant"
    c = V(-0.36, -1.97, 0.80)
    k.box(n, "coolant_tank", c, (0.105, 0.095, 0.095), 0.022, 4)
    k.box(n, "coolant_tank", c, (0.112, 0.102, 0.005), 0.002, 1)
    k.box(n, "blue", c + V(0, 0, -0.022), (0.1056, 0.0956, 0.048), 0.020, 4)
    cap(k, n, c + V(0, 0, 0.044), 0.027, 0.022, "plastic", "coolant", w=0.034)
    k.hose(n, [c + V(0.05, 0, -0.03), c + V(0.10, 0.01, -0.06), c + V(0.16, 0.0, -0.13)], 0.009, n=8)


def lines(k):
    """Brake and fuel pipes run along the floor, outside the shields."""
    b, f = "part_brake_lines", "part_fuel_lines"
    for i, x in enumerate((0.655, 0.668)):
        k.tube(b, "steel", [(x - 0.05, -1.02, 0.30), (x, -0.90, 0.232), (x, -0.2, 0.226), (x, 0.55, 0.226), (x - 0.02, 0.95, 0.30)], 0.0036, 6, 0.08)
    for s in (1, -1):
        k.tube(b, "steel", [(s * 0.60, 0.98, 0.33), (s * 0.63, 1.12, 0.40), (s * 0.64, 1.20, 0.42)], 0.0036, 6)
        for y, d in ((AXLE_F, 0.16), (AXLE_R, -0.16)):
            k.tube(b, "rubber_hose", [(s * 0.62, y + d, 0.47), (s * 0.66, y + d * 0.9, 0.42), (s * 0.70, y + d * 0.7, 0.44)], 0.0065, 8, 0.03)
    for x in (-0.655, -0.672):
        k.tube(f, "filter_paint", [(x + 0.05, -1.02, 0.30), (x, -0.90, 0.234), (x, -0.2, 0.228), (x, 0.40, 0.228), (x + 0.14, 0.62, 0.232)], 0.0055, 8, 0.08)
    for y in (-0.7, -0.1, 0.35):
        k.box(b, "plastic", (0.662, y, 0.236), (0.045, 0.022, 0.014), 0.003, 1)
        k.box(f, "plastic", (-0.663, y, 0.238), (0.050, 0.022, 0.014), 0.003, 1)


def all_wheel_drive(k):
    """What the all-wheel-drive version adds. It runs beside the exhaust, on the right."""
    n = "part_transfer_case"
    c = V(-0.12, -1.30, 0.345)
    k.box(n, "cast", c, (0.15, 0.12, 0.115), 0.022, 3)
    k.lathe(n, "cast", c + V(0.03, 0.05, -0.035), (0, 1, 0), [(0.050, 0), (0.046, 0.015), (0.034, 0.035), (0.030, 0.05)], 20)
    k.lathe(n, "cast", c + V(-0.07, 0, 0.02), (-1, 0, 0), [(0.052, 0), (0.048, 0.03), (0.036, 0.04)], 20)
    for y in (-0.035, 0.035):
        k.bolt(n, c + V(-0.02, y, -0.0575), (0, 0, -1), 0.009)

    n = "part_propeller_shaft"
    a, m, e = V(-0.09, -1.20, 0.308), V(-0.082, 0.16, 0.266), V(-0.08, 0.985, 0.300)
    for p, q in ((a, m), (m, e)):
        d = (q - p).normalized()
        k.cyl(n, "steel_dark", p + d * 0.05, q - d * 0.05, 0.0205, n=16)
        for r, w in ((p, d), (q, -d)):
            k.cyl(n, "steel", r, r + w * 0.012, 0.030, n=16)
            k.cyl(n, "steel", r + w * 0.012, r + w * 0.05, 0.016, n=12)
    k.box(n, "rubber_hose", m + V(0, 0, 0.004), (0.062, 0.030, 0.060), 0.012, 2)

    n = "part_awd_coupling"
    d = V(-0.08, 1.165, 0.318) - e
    k.lathe(n, "cast", e, d, [(0.030, 0), (0.050, 0.012), (0.052, 0.02), (0.052, 0.12), (0.046, 0.135), (0.036, 0.18)], 24)
    for i in range(6):
        t = math.pi * i / 3
        k.box(n, "cast", e + d.normalized() * 0.07 + V(math.cos(t) * 0.051, 0, math.sin(t) * 0.051), (0.008, 0.09, 0.008), 0.002, 1)
    k.bolt(n, e + d.normalized() * 0.07 + V(0, 0, -0.052), (0, 0, -1), 0.008)

    n = "part_rear_differential"
    c = V(-0.08, 1.365, 0.350)
    k.lathe(n, "cast", V(-0.08, 1.165, 0.318), c - V(-0.08, 1.165, 0.318), [(0.036, 0), (0.040, 0.04), (0.058, 0.10), (0.070, 0.13)], 24)
    k.lathe(n, "cast", c + V(-0.062, 0, 0), (1, 0, 0), [(0.034, -0.02), (0.050, 0), (0.074, 0.03), (0.076, 0.062), (0.074, 0.094), (0.050, 0.124), (0.034, 0.144)], 28)
    k.bolt(n, c + V(0, 0.030, -0.069), (0, 0.3, -1), 0.009)
    for s in (1, -1):
        i, o = c + V(s * 0.082, 0, 0), V(s * 0.70, AXLE_R + 0.004, HUB_Z)
        w = (o - i).normalized()
        k.cyl(n, "steel_dark", i, o, 0.0125, n=12)
        for p, q in ((i, w), (o, -w)):
            k.lathe(n, "rubber_hose", p, q, [(0.036, 0), (0.036, 0.02), (0.031, 0.035), (0.033, 0.045), (0.024, 0.06), (0.026, 0.07), (0.013, 0.09)], 16)


def key_fob(k, c):
    n = "part_key_fob"
    k.box(n, "plastic_gloss", c, (0.040, 0.074, 0.014), 0.0065, 3)
    k.box(n, "steel", c + V(0, 0.039, 0), (0.022, 0.010, 0.006), 0.002, 1)
    for i in range(4):
        k.box(n, "steel_dark", c + V(0, 0.022 - i * 0.0145, 0.0072), (0.022, 0.009, 0.0022), 0.0009, 1)


def rear_wiper(k, glass):
    """Arm and blade lying on the tailgate glass."""
    n = "part_wiper_rear"
    pts = []
    for i in range(13):
        x = 0.05 - i / 12 * 0.42
        z = 1.225 + i / 12 * 0.030
        h = glass.ray_cast(V(x, 4, z), V(0, -1, 0))
        pts.append((h[0] + h[1] * (0.012 if h[1].y > 0 else -0.012)) if h[0] else V(x, 2.25, z))
    k.tube(n, "belt", [p + V(0, -0.004, -0.004) for p in pts], 0.0055, 6, smooth=False)
    k.tube(n, "plastic", [p + V(0, 0.006, 0) for p in pts[1:-1]], 0.0060, 8, smooth=False)
    base = pts[0] + V(0.02, 0.004, -0.045)
    k.tube(n, "plastic", [base, (base + pts[5]) / 2 + V(0, 0.018, 0.006), pts[6] + V(0, 0.010, 0)], 0.0085, 8, 0.03)
    k.cyl(n, "plastic", base + V(0, -0.02, 0), base + V(0, 0.016, 0.004), 0.021, 0.017, n=20)


def wheel_wells(k):
    """Black liners above the wheels, so the cabin and the ground don't show through the arches."""
    for s in (1, -1):
        for y0, x0 in ((AXLE_F, 0.62), (AXLE_R, 0.47)):
            rows = []
            for i in range(19):
                a = math.radians(-8 + i * 196 / 18)
                y, z = y0 + math.cos(a) * 0.440, max(0.27, HUB_Z + 0.02 + math.sin(a) * 0.440)
                rows.append([(s * x0, y, z), (s * 0.75, y, z), (s * 0.875, y, z)])
            k.sheet("body_shell", "plastic", rows)
            if y0 > 0:
                inner = [[(s * x0, y0 + math.cos(math.radians(q)) * 0.415 * f, HUB_Z + 0.02 + math.sin(math.radians(q)) * 0.415 * f) for q in range(0, 181, 15)] for f in (0.02, 1)]
                k.sheet("body_shell", "plastic", inner)


def underside(k):
    """Close the gap between the floor and the door sills, and end the exhaust at the bumper."""
    for s in (1, -1):
        k.sheet("body_shell", "plastic", [[(s * x, y, 0.245) for x in (0.58, 0.72, 0.85)] for y in (-0.92, 0, 0.92)])
        k.tube("part_exhaust", "exhaust_steel", [(s * 0.52, 2.06, 0.335), (s * 0.54, 2.14, 0.360), (s * 0.545, 2.21, 0.365)], 0.024, 14, 0.04)
        k.lathe("part_exhaust", "steel", (s * 0.545, 2.19, 0.365), (0, 1, 0), [(0.030, 0), (0.036, 0.01), (0.036, 0.10), (0.032, 0.10), (0.032, 0.0)], 28, caps=False)


def roof_rails(k, trees):
    for s in (1, -1):
        pts = []
        for i in range(15):
            y = -0.10 + i * 0.115
            h = [t.ray_cast(V(s * (0.575 - 0.03 * (i / 14) ** 2), y, 3), V(0, 0, -1)) for t in trees]
            z = max((q[0].z for q in h if q[0]), default=1.6)
            lift = 0.034 * min(1, min(i, 14 - i) / 1.6) - 0.004
            pts.append((s * (0.575 - 0.03 * (i / 14) ** 2), y, z + lift))
        k.tube("body_shell", "steel", pts, 0.0125, 10, 0.05)
        k.tube("body_shell", "plastic", [(x, y, z - 0.012) for x, y, z in pts[1:-1]], 0.010, 8, 0.05)


def lamp(k, side, tree, node):
    """Two projectors and a light bar set behind the clear cover of a headlight."""
    s = 1 if side == "left" else -1

    def on(x, z):
        h = tree.ray_cast(V(s * x, -4, z), V(0, 1, 0))
        return h[0]
    for x, z, r in ((0.60, 0.823, 0.030), (0.685, 0.848, 0.027)):
        p = on(x, z)
        if not p:
            continue
        c = p + V(0, 0.050, 0)
        k.lathe(node, "steel", c, (0, -1, 0), [(r * 1.25, -0.03), (r * 1.25, 0.006), (r * 1.05, 0.010), (r, 0.002)], 28, caps=False)
        k.lathe(node, "lens", c, (0, -1, 0), [(r, 0.0), (r * 0.9, 0.010), (r * 0.6, 0.017), (r * 0.3, 0.020), (0, 0.021)], 24)
    bar = [q + V(-s * 0.004, 0.022, 0) for q in (on(0.52 + i * 0.024, 0.795 + i * 0.0025 if i < 2 else 0.80 + i * 0.0085) for i in range(11)) if q]
    if len(bar) > 3:
        k.tube(node, "lamp_white", bar, 0.0055, 8, smooth=False)


def tail(k, side, tree, node):
    s = 1 if side == "left" else -1
    for z0, m in ((1.12, "lamp_red"), (1.055, "lamp_red")):
        pts = []
        for i in range(14):
            h = tree.ray_cast(V(s * 3, 1.72 + i * 0.030, z0 + (i - 7) * -0.002), V(-s, 0, 0))
            if h[0]:
                pts.append(h[0] + V(-s * 0.010, 0, 0))
        if len(pts) > 3:
            k.tube(node, m, pts, 0.006, 8, smooth=False)


def everything(k, hood):
    sp.COILS = [sp.EX + d for d in (-0.14, 0.0, 0.14)]
    shift = by_shift(BAY)
    bay(k, hood)
    borrow(k, sp.engine, shift)
    borrow(k, sp.engine_parts, shift, rename={"part_timing_belt": "body_engine"})
    turbo(k)

    def pick(node):
        if node == "part_cabin_air_filter":     # behind the glove box, pleats toward the seat
            return lambda p: V(-(p.x + 0.24) * 0.85 - 0.42, -(p.y + 1.205) - 0.76, p.z - 0.885 + 0.655)
        if node == "part_washer_fluid":
            return lambda p: V(p.x + 0.035, p.y + 0.245, p.z + 0.02)
        if node == "part_brake_fluid" :
            return lambda p: p + V(0, 0.085, 0.055)
        if node == "body_engine_bay":           # brake booster against the firewall, battery tray with the battery
            return lambda p: p + (V(0, 0.085, 0.055) if p.y > -1.3 else BAY + V(-0.10, 0.21, 0) if p.y < -2.2 and p.x > 0.3 else BAY)
        if node == "part_engine_air_filter":    # a shorter box, clear of the headlight
            return lambda p: V(p.x - 0.01, -1.845 + (p.y + BAY.y + 1.85) * 0.78, p.z + BAY.z)
        return shift
    borrow(k, sp.fluids_and_filters, pick)
    borrow(k, sp.cooling, shift)
    second_tank(k)
    sp.WHEEL_F, sp.HUB_Z = AXLE_F - BAY.y, HUB_Z - BAY.z
    borrow(k, sp.drivetrain, lambda p: V(p.x * 0.955, p.y + BAY.y, p.z + BAY.z))
    sp.WHEEL_F, sp.HUB_Z = OLD_F, OLD_HUB

    def low(p):
        return V(p.x * (0.955 if abs(p.x) > 0.5 else 1), along(p.y), p.z + (0.035 if p.y < -1.3 and p.z > 0.6 else -0.012))
    borrow(k, sp.chassis, low)
    borrow(k, sp.exhaust, under(0.0), drop=("part_fuel_filter",))
    def cargo(node):
        squeeze = 1 if node == "part_spare_tire" else 0.86       # the tire keeps its shape
        return lambda p: V(p.x, (p.y - 1.68) * squeeze + 1.70, p.z + 0.165)
    cargo.__name__ = "pick"
    borrow(k, sp.trunk, cargo)
    borrow(k, sp.rotors, at_wheel)
    lines(k)
    all_wheel_drive(k)
    wheel_wells(k)
    underside(k)
