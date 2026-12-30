"""Stage 2 of the sedan: the serviceable parts the source car does not have.

A generic front-wheel-drive petrol car with a four-cylinder engine mounted sideways.
Shapes and positions follow common practice and copy no particular maker's part.
Axes here are Blender's: +X is the car's left, -Y is the front, +Z is up. Metres.
"""
import math

import textures
from kit import V

EX = -0.06           # engine centre
COILS = [EX + d for d in (-0.195, -0.065, 0.065, 0.195)]
WHEEL_F, WHEEL_R, HUB_Z = -1.613, 1.333, 0.383


def label(k, node, name, c, u, v, w, h):
    obj = k.label(node, "labels", c, u, v, w, h)
    u0, v0, u1, v1 = textures.cell(name)
    for d in obj.data.uv_layers[0].data:
        d.uv = (u0 + d.uv[0] * (u1 - u0), v0 + d.uv[1] * (v1 - v0))


def cap(k, node, c, r, h, mat="plastic", name=None, ribs=18, w=None):
    """Screw cap with grip ribs and a printed top."""
    c = V(c)
    k.lathe(node, mat, c, (0, 0, 1), [(r, 0), (r, h * 0.8), (r * 0.94, h), (r * 0.72, h), (r * 0.70, h * 0.93), (0, h * 0.93)], 28)
    for i in range(ribs):
        a = 2 * math.pi * i / ribs
        p = c + V(math.cos(a) * r, math.sin(a) * r, h * 0.42)
        k.box(node, mat, p, (0.004, 0.004, h * 0.72), 0.001, 1, ("Z", math.degrees(a)))
    if name:
        s = w or r * 0.92
        label(k, node, name, c + V(0, 0, h * 0.94 + 0.0006), (1, 0, 0), (0, 1, 0), s, s)


# ---------------------------------------------------------------- engine bay
def fender_top(y):
    """Height of the inner fender's flange, just below the closed hood."""
    return 0.80 + 0.16 * max(0.0, min(1.0, (y + 2.13) / 1.0)) ** 0.7


def bay(k):
    b = "body_engine_bay"
    for s in (1, -1):
        # Inner fender, following the wheel arch, and the frame rail under it.
        rows = []
        for i in range(24):
            y = -2.13 + i * 0.0455
            arch = max(0.0, 1 - ((y - WHEEL_F) / 0.42) ** 2) ** 0.5
            foot = 0.30 + 0.46 * arch
            inner = 0.655 - 0.03 * arch
            rows.append([(s * 0.775, y, fender_top(y)), (s * 0.735, y, fender_top(y) - 0.008),
                         (s * (inner + 0.02), y, 0.77), (s * inner, y, max(foot, 0.62)), (s * inner, y, foot)])
        k.sheet(b, "bay_paint", rows, 0.003)
        k.box(b, "bay_paint", (s * 0.615, -1.62, 0.42), (0.07, 0.98, 0.11), 0.012)
        k.lathe(b, "bay_paint", (s * 0.585, WHEEL_F + 0.03, 0.62), (0, 0, 1),
                [(0.115, 0), (0.105, 0.19), (0.085, 0.215), (0.045, 0.215)], 28, caps=False)
        for i in range(3):
            a = math.radians(90 + i * 120)
            k.bolt(b, (s * 0.585 + 0.063 * math.cos(a), WHEEL_F + 0.03 + 0.063 * math.sin(a), 0.834))
        for y in (-2.0, -1.3):
            k.bolt(b, (s * 0.752, y, fender_top(y)), r=0.006)
    k.sheet(b, "bay_paint", [[(x, -1.10 + (0.02 if abs(x) > 0.2 else 0), z) for x in (-0.76, -0.5, -0.21, -0.19, 0.19, 0.21, 0.5, 0.76)]
                             for z in (0.24, 0.5, 0.75, 0.93)], 0.004)
    k.box(b, "insulation", (0, -1.125, 0.68), (1.14, 0.022, 0.40), 0.010)
    # Cowl tray below the wipers, and the upper crossmember that carries the hood latch.
    k.box(b, "plastic", (0, -1.10, 0.945), (1.46, 0.13, 0.022), 0.008)
    k.box(b, "plastic", (0, -2.315, 0.808), (0.84, 0.09, 0.016), 0.006)
    for x in (-0.36, -0.22, 0.22, 0.36):
        k.cyl(b, "plastic_gloss", (x, -2.315, 0.814), (x, -2.315, 0.820), 0.011, n=14)
    k.box(b, "steel", (0, -2.315, 0.824), (0.075, 0.06, 0.020), 0.004)
    k.cyl(b, "steel", (-0.025, -2.325, 0.838), (0.025, -2.325, 0.838), 0.005, n=10)
    k.tube(b, "steel", [(-0.40, -2.285, 0.820), (0.1, -2.280, 0.823), (0.40, -2.280, 0.823)], 0.0035, 6, 0.2)   # hood prop
    for i in range(9):       # grille bars across the gap left by the maker's badge
        k.box(b, "plastic_gloss", (-0.068 + i * 0.017, -2.452, 0.655), (0.006, 0.026, 0.225), 0.0015, 1)
    # Fuse box
    k.box(b, "plastic", (-0.545, -1.36, 0.775), (0.15, 0.20, 0.10), 0.008)
    k.box(b, "plastic", (-0.545, -1.36, 0.838), (0.158, 0.208, 0.030), 0.009)
    for s in (-1, 1):
        k.box(b, "plastic", (-0.545, -1.36 + s * 0.108, 0.822), (0.03, 0.012, 0.034), 0.003, 1)
    label(k, b, "fuse", (-0.545, -1.36, 0.8536), (1, 0, 0), (0, 1, 0), 0.10, 0.05)
    # Wiring looms and pipes
    k.tube(b, "loom", [(-0.52, -1.46, 0.80), (-0.46, -1.52, 0.86), (-0.36, -1.58, 0.865), (-0.1, -1.60, 0.858), (0.2, -1.61, 0.85), (0.36, -1.70, 0.80)], 0.011, 8, 0.03)
    k.tube(b, "loom", [(-0.52, -1.27, 0.80), (-0.40, -1.16, 0.88), (0.0, -1.15, 0.89), (0.5, -1.16, 0.88), (0.63, -1.36, 0.86)], 0.009, 8, 0.04)
    k.tube(b, "loom", [(-0.60, -2.24, 0.79), (-0.63, -1.9, 0.83), (-0.64, -1.72, 0.85), (-0.60, -1.47, 0.83)], 0.008, 8, 0.05)
    for dz in (0, 0.016):
        k.tube(b, "steel", [(0.36, -1.32, 0.80 - dz), (0.44, -1.22, 0.76 - dz), (0.10, -1.145, 0.72 - dz), (-0.4, -1.145, 0.70 - dz)], 0.0032, 6, 0.05)


def engine(k):
    b = "body_engine"
    k.box(b, "cast", (EX, -1.73, 0.50), (0.52, 0.25, 0.32), 0.014)
    for i in range(7):       # stiffening ribs on the block
        x = EX - 0.225 + i * 0.075
        for y in (-1.858, -1.602):
            k.box(b, "cast", (x, y, 0.48), (0.009, 0.014, 0.26), 0.003, 1)
    k.box(b, "cast", (EX, -1.73, 0.715), (0.53, 0.225, 0.115), 0.010)
    k.box(b, "cast", (EX, -1.73, 0.775), (0.545, 0.235, 0.014), 0.004)
    k.box(b, "plastic", (EX, -1.73, 0.812), (0.535, 0.215, 0.062), 0.016, 3)
    k.box(b, "plastic", (EX, -1.785, 0.846), (0.50, 0.035, 0.014), 0.005)
    k.box(b, "plastic", (EX, -1.675, 0.846), (0.50, 0.035, 0.014), 0.005)
    for i in range(6):
        for y in (-1.838, -1.622):
            k.bolt(b, (EX - 0.25 + i * 0.1, y, 0.783), r=0.0055)
    k.box(b, "steel_dark", (EX, -1.73, 0.300), (0.47, 0.235, 0.085), 0.022, 3, taper=1.08)   # oil pan
    # Intake: plenum and four curved runners at the front
    k.box(b, "plastic", (EX, -1.985, 0.655), (0.47, 0.085, 0.085), 0.030, 4)
    for x in COILS:
        k.tube(b, "plastic", [(x, -2.0, 0.66), (x, -2.02, 0.745), (x, -1.95, 0.795), (x, -1.875, 0.765), (x, -1.835, 0.735)], 0.0245, 12, 0.03)
        k.box(b, "plastic", (x, -1.985, 0.655), (0.012, 0.091, 0.091), 0.004, 1)
    k.box(b, "plastic", (EX, -1.852, 0.735), (0.48, 0.016, 0.062), 0.006)
    k.tube(b, "steel", [(EX - 0.23, -1.875, 0.808), (EX + 0.23, -1.875, 0.808)], 0.0075, 10, smooth=False)       # fuel rail
    for x in COILS:
        k.cyl(b, "plastic", (x, -1.875, 0.80), (x, -1.862, 0.765), 0.0095, n=10)
    # Throttle body and air duct from the filter box
    k.cyl(b, "cast", (EX + 0.235, -1.985, 0.66), (EX + 0.285, -1.985, 0.66), 0.036)
    k.box(b, "plastic", (EX + 0.262, -1.985, 0.712), (0.05, 0.06, 0.032), 0.006)
    k.tube(b, "rubber_hose", [(EX + 0.28, -1.985, 0.66), (0.30, -1.99, 0.665), (0.335, -2.03, 0.70), (0.345, -2.06, 0.715)], 0.037, 16, 0.012)
    # Exhaust manifold heat shield at the back
    k.box(b, "hot_metal", (EX, -1.575, 0.70), (0.42, 0.075, 0.13), 0.028, 4)
    for x, z in ((EX - 0.17, 0.74), (EX + 0.17, 0.74), (EX, 0.665)):
        k.bolt(b, (x, -1.537, z), (0, 1, 0), 0.006)
    k.tube(b, "steel_dark", [(EX, -1.56, 0.64), (EX + 0.02, -1.51, 0.52), (EX + 0.05, -1.45, 0.40), (0.0, -1.36, 0.30)], 0.031, 12, 0.03)
    # Oil filter boss and engine mount
    k.cyl(b, "cast", (EX - 0.02, -1.85, 0.415), (EX - 0.02, -1.895, 0.415), 0.044)
    k.box(b, "cast", (-0.445, -1.70, 0.765), (0.15, 0.085, 0.032), 0.010)
    k.cyl(b, "rubber_hose", (-0.50, -1.70, 0.70), (-0.50, -1.70, 0.75), 0.047)
    k.bolt(b, (-0.50, -1.70, 0.782), r=0.011)
    # Crankshaft pulley and tensioner, driven by the accessory belt
    for y, z, r in ((-1.73, 0.40, 0.072), (-1.86, 0.525, 0.030)):
        k.lathe(b, "steel_dark", (-0.392, y, z), (-1, 0, 0),
                [(0.018, -0.03), (r * 0.6, -0.03), (r * 0.6, 0), (r, 0), (r, 0.022), (r * 0.82, 0.022), (r * 0.78, 0.012), (r * 0.36, 0.012), (r * 0.32, 0.024), (0, 0.024)], 32)
        k.bolt(b, (-0.416, y, z), (-1, 0, 0), 0.010)
    # Transmission bell housing is part of the engine casting
    k.cyl(b, "cast", (0.20, -1.72, 0.42), (0.245, -1.70, 0.42), 0.165, 0.150, 32, 0.006)


def engine_parts(k):
    n = "part_engine_oil"
    cap(k, n, (EX - 0.13, -1.73, 0.853), 0.030, 0.026, "plastic", "oil", w=0.036)
    k.cyl(n, "plastic", (EX - 0.13, -1.73, 0.840), (EX - 0.13, -1.73, 0.856), 0.035)
    k.tube(n, "steel", [(EX + 0.07, -1.90, 0.45), (EX + 0.07, -1.905, 0.70), (EX + 0.065, -1.905, 0.858)], 0.0052, 8, 0.05)
    pts = [(EX + 0.065 + 0.017 * math.cos(a), -1.905, 0.885 + 0.020 * math.sin(a)) for a in [i * math.pi / 8 for i in range(17)]]
    k.tube(n, "yellow", pts, 0.0052, 8, smooth=False)
    k.box(n, "yellow", (EX + 0.065, -1.905, 0.861), (0.014, 0.012, 0.018), 0.003, 1)
    k.box(n, "steel_dark", (EX, -1.73, 0.2520), (0.10, 0.10, 0.010), 0.003)
    k.bolt(n, (EX, -1.73, 0.247), (0, 0, -1), 0.012)

    n = "part_oil_filter"
    a = V(EX - 0.02, -1.893, 0.415); d = V(0, -1, -0.18).normalized()
    k.lathe(n, "filter_paint", a, d, [(0.036, 0), (0.0385, 0.004), (0.0385, 0.075), (0.036, 0.083), (0.031, 0.086), (0.029, 0.094), (0.0, 0.096)], 32)
    for i in range(14):
        t = 2 * math.pi * i / 14
        k.box(n, "filter_paint", a + d * 0.083 + V(math.cos(t) * 0.0335, 0, math.sin(t) * 0.0335), (0.005, 0.016, 0.005), 0.001, 1)

    n = "part_spark_plugs"
    for x in COILS:
        k.box(n, "plastic_gloss", (x, -1.73, 0.858), (0.034, 0.070, 0.024), 0.006)
        k.cyl(n, "plastic", (x, -1.73, 0.835), (x, -1.73, 0.850), 0.017, n=16)
        k.box(n, "steel_dark", (x, -1.778, 0.858), (0.022, 0.028, 0.017), 0.003, 1)
        k.bolt(n, (x, -1.692, 0.862), r=0.005)
        k.tube(n, "loom", [(x, -1.79, 0.858), (x + 0.012, -1.805, 0.862), (x + 0.03, -1.808, 0.860)], 0.0042, 6)

    # Belts, pumps and pulleys on the right side of the engine
    n = "part_timing_belt"
    out = [(-0.135, 0.33), (0.105, 0.33), (0.105, 0.60), (0.115, 0.70), (0.115, 0.81), (0.08, 0.845), (-0.08, 0.845), (-0.115, 0.81), (-0.115, 0.70), (-0.135, 0.60)]
    k.prism(n, "plastic", [(y - 1.73, z) for y, z in out], (-0.322, 0, 0), (-1, 0, 0), 0.050, 0.010, 3)
    k.prism(n, "plastic", [(y * 0.72 - 1.73, 0.60 + (z - 0.60) * 0.80) for y, z in out], (-0.372, 0, 0), (-1, 0, 0), 0.006, 0.003)
    for y, z in ((-1.82, 0.80), (-1.64, 0.80), (-1.64, 0.60), (-1.845, 0.56)):
        k.bolt(n, (-0.372, y, z), (-1, 0, 0), 0.006)

    n = "part_drive_belt"
    k.belt(n, "belt", -0.410, -0.388, [(-1.73, 0.40, 0.073), (-1.925, 0.605, 0.031), (-1.925, 0.40, 0.056), (-1.625, 0.565, 0.054)])

    n = "part_water_pump"
    c = V(-0.392, -1.625, 0.565)
    k.lathe(n, "steel", c, (-1, 0, 0), [(0.030, -0.02), (0.03, 0), (0.052, 0), (0.052, 0.020), (0.044, 0.020), (0.040, 0.008), (0.020, 0.008), (0.018, 0.018), (0, 0.018)], 32)
    for i in range(3):
        t = math.radians(i * 120 + 30)
        k.bolt(n, c + V(-0.008, math.cos(t) * 0.029, math.sin(t) * 0.029), (-1, 0, 0), 0.005)
    k.cyl(n, "cast", c + V(0.10, 0, 0), c + V(0.015, 0, 0), 0.050, 0.040)
    k.cyl(n, "cast", c + V(0.07, 0.03, 0.02), c + V(0.07, 0.085, 0.035), 0.019)

    n = "part_alternator"
    c = V(-0.372, -1.925, 0.605)
    k.lathe(n, "cast", c, (1, 0, 0), [(0.030, 0), (0.058, 0.006), (0.064, 0.016), (0.064, 0.048), (0.060, 0.052), (0.060, 0.062), (0.064, 0.066), (0.064, 0.096), (0.052, 0.112), (0.0, 0.114)], 32)
    for i in range(14):
        t = 2 * math.pi * i / 14
        for h in (0.030, 0.084):
            k.box(n, "steel_dark", c + V(h, math.cos(t) * 0.0635, math.sin(t) * 0.0635), (0.026, 0.008, 0.008), 0.001, 1, ("X", math.degrees(t)))
    k.lathe(n, "steel", c, (-1, 0, 0), [(0.012, 0), (0.030, 0.014), (0.030, 0.038), (0.024, 0.038), (0.012, 0.030), (0, 0.030)], 28)
    k.cyl(n, "cast", c + V(0.04, 0.045, 0.045), c + V(0.07, 0.045, 0.045), 0.018)
    k.box(n, "steel_dark", c + V(0.118, 0, 0.03), (0.022, 0.030, 0.022), 0.003, 1)

    n = "part_ac_compressor"
    c = V(-0.372, -1.925, 0.40)
    k.lathe(n, "steel", c, (-1, 0, 0), [(0.02, 0), (0.055, 0.0), (0.055, 0.040), (0.046, 0.040), (0.042, 0.030), (0.020, 0.030), (0.018, 0.042), (0, 0.042)], 32)
    k.lathe(n, "cast", c, (1, 0, 0), [(0.045, 0), (0.062, 0.008), (0.062, 0.07), (0.058, 0.074), (0.058, 0.082), (0.062, 0.086), (0.062, 0.150), (0.050, 0.165), (0, 0.166)], 32)
    k.box(n, "cast", c + V(0.10, 0, 0.066), (0.06, 0.042, 0.022), 0.006)
    k.tube(n, "cast", [c + V(0.09, 0, 0.075), c + V(0.09, -0.04, 0.11), c + V(0.20, -0.19, 0.14), c + V(0.45, -0.27, 0.13)], 0.009, 8, 0.03)
    k.tube(n, "cast", [c + V(0.115, 0, 0.075), c + V(0.12, -0.05, 0.13), c + V(-0.05, -0.12, 0.24), c + V(-0.19, -0.05, 0.42), c + V(-0.24, 0.30, 0.46)], 0.011, 8, 0.04)


def fluids_and_filters(k):
    n = "part_battery_12v"
    c = V(0.485, -1.88, 0.735)
    k.box(n, "plastic", c + V(0, 0, -0.012), (0.235, 0.170, 0.150), 0.006)
    k.box(n, "plastic", c + V(0, 0, 0.078), (0.242, 0.177, 0.034), 0.007)
    label(k, n, "battery", c + V(0, -0.0856, -0.016), (1, 0, 0), (0, 0, 1), 0.19, 0.095)
    label(k, n, "battery", c + V(0.0, 0.0, 0.0957), (1, 0, 0), (0, 1, 0), 0.135, 0.0675)
    for x, m in ((-0.088, "plastic"), (0.088, "red")):
        k.cyl(n, "lead", c + V(x, 0.052, 0.09), c + V(x, 0.052, 0.112), 0.009, 0.008)
        k.box(n, "steel", c + V(x, 0.052, 0.104), (0.034, 0.030, 0.012), 0.004)
        k.box(n, m, c + V(x, 0.066, 0.112), (0.044, 0.050, 0.020), 0.006)
    k.tube(n, "red", [c + V(0.088, 0.085, 0.112), c + V(0.095, 0.14, 0.11), c + V(0.05, 0.18, 0.06), c + V(-0.12, 0.14, -0.02)], 0.0075, 8)
    k.tube(n, "loom", [c + V(-0.088, 0.085, 0.112), c + V(-0.10, 0.13, 0.10), c + V(-0.14, 0.12, 0.0), c + V(-0.18, 0.10, -0.12)], 0.0085, 8)
    k.box("body_engine_bay", "steel_dark", c + V(0, 0, -0.095), (0.26, 0.195, 0.016), 0.004)
    k.box("body_engine_bay", "steel_dark", c + V(0, -0.105, -0.06), (0.10, 0.010, 0.08), 0.003)

    n = "part_engine_air_filter"
    c = V(0.465, -2.135, 0.665)
    k.box(n, "plastic", c, (0.265, 0.215, 0.115), 0.016, 3)
    k.box(n, "filter_orange", c + V(0, 0, 0.0625), (0.268, 0.218, 0.010), 0.002)
    k.box(n, "plastic", c + V(0, 0, 0.094), (0.272, 0.222, 0.054), 0.016, 3)
    for i in range(6):
        k.box(n, "plastic", c + V(-0.105 + 0.042 * i, 0.045, 0.121), (0.012, 0.10, 0.008), 0.003, 1)
    for x, y in ((-0.09, -0.113), (0.09, -0.113), (-0.09, 0.113), (0.09, 0.113)):
        k.box(n, "steel", c + V(x, y, 0.062), (0.022, 0.006, 0.046), 0.0015, 1)
    label(k, n, "airbox", c + V(0, -0.055, 0.1218), (1, 0, 0), (0, 1, 0), 0.13, 0.065)
    k.tube(n, "plastic", [c + V(-0.10, 0.06, 0.05), c + V(-0.135, 0.075, 0.05)], 0.040, 18, smooth=False)
    k.box("body_engine_bay", "plastic", (0.44, -2.29, 0.70), (0.17, 0.12, 0.045), 0.012)

    n = "part_coolant"
    c = V(-0.555, -1.93, 0.715)
    k.box(n, "coolant_tank", c, (0.150, 0.185, 0.130), 0.030, 4)
    k.box(n, "coolant_tank", c + V(0, 0, 0.0), (0.158, 0.193, 0.006), 0.002, 1)
    k.box(n, "coolant_pink", c + V(0, 0, -0.030), (0.1506, 0.1856, 0.067), 0.028, 4)
    k.cyl(n, "coolant_tank", c + V(0, 0.03, 0.06), c + V(0, 0.03, 0.082), 0.030)
    cap(k, n, c + V(0, 0.03, 0.080), 0.034, 0.028, "plastic", "coolant", w=0.042)
    for i, z in enumerate((-0.002, 0.030)):
        k.box(n, "plastic", c + V(0.0755, -0.03, z), (0.002, 0.040, 0.0025), 0)
    k.hose("part_radiator_hoses", [c + V(0.07, -0.05, -0.045), c + V(0.11, -0.07, -0.06), c + V(0.15, -0.20, -0.02), c + V(0.17, -0.345, 0.02)], 0.009, mat="rubber_hose", n=8)

    n = "part_washer_fluid"
    c = V(-0.565, -2.185, 0.70)
    k.box(n, "tank_white", c + V(0, 0, -0.09), (0.15, 0.17, 0.20), 0.028, 4)
    k.tube(n, "tank_white", [c + V(0, 0, 0.0), c + V(0.0, 0.01, 0.06), c + V(0.0, 0.015, 0.105)], 0.026, 16)
    cap(k, n, c + V(0, 0.015, 0.103), 0.034, 0.020, "blue", "washer", w=0.046)
    k.cyl(n, "plastic", c + V(0.078, -0.02, -0.15), c + V(0.098, -0.02, -0.15), 0.018, n=14)

    n = "part_brake_fluid"
    c = V(0.40, -1.33, 0.80)
    k.lathe("body_engine_bay", "steel_dark", (0.40, -1.135, 0.785), (0, -1, 0), [(0.10, 0), (0.125, 0.02), (0.125, 0.05), (0.115, 0.065), (0.06, 0.085), (0.045, 0.10), (0, 0.10)], 36)
    k.cyl(n, "cast", (0.40, -1.235, 0.785), (0.40, -1.42, 0.785), 0.022, n=20)
    k.box(n, "tank_white", c + V(0, 0.0, 0.050), (0.075, 0.135, 0.062), 0.014, 3)
    k.box(n, "tank_white", c + V(0, 0.0, 0.050), (0.081, 0.141, 0.005), 0.002, 1)
    cap(k, n, c + V(0, -0.015, 0.080), 0.030, 0.026, "plastic", "brake", w=0.038)
    k.box(n, "tank_white", c + V(0, 0.0, 0.012), (0.03, 0.10, 0.026), 0.006, 1)

    n = "part_cabin_air_filter"
    c = V(-0.24, -1.205, 0.885)
    k.box(n, "plastic", c, (0.29, 0.125, 0.060), 0.010, 3)
    k.box(n, "filter_white", c + V(0.0, -0.066, 0.0), (0.25, 0.012, 0.040), 0.001, 1)
    for i in range(22):
        k.box(n, "filter_white", c + V(-0.1155 + i * 0.011, -0.0755, 0), (0.0045, 0.012, 0.038), 0.001, 1)
    label(k, n, "cabin", c + V(0, -0.01, 0.0306), (1, 0, 0), (0, 1, 0), 0.12, 0.06)
    for x in (-0.12, 0.12):
        k.box(n, "plastic", c + V(x, -0.066, 0.02), (0.022, 0.014, 0.034), 0.003, 1)


def cooling(k):
    n = "part_radiator"
    k.box(n, "fins", (0, -2.325, 0.565), (0.68, 0.030, 0.40), 0.002, 1)
    k.box(n, "fins", (0, -2.362, 0.565), (0.66, 0.014, 0.37), 0.002, 1)
    for s in (-1, 1):
        k.box(n, "plastic", (s * 0.362, -2.322, 0.565), (0.050, 0.055, 0.42), 0.012, 3)
        for i in range(9):
            k.box(n, "plastic", (s * 0.362, -2.322, 0.39 + i * 0.043), (0.053, 0.058, 0.006), 0.002, 1)
    f = "body_radiator_fans"
    for x in (-0.17, 0.17):
        k.lathe(f, "plastic", (x, -2.268, 0.565), (0, 1, 0), [(0.160, -0.02), (0.160, 0.026), (0.153, 0.026), (0.153, -0.02)], 36, caps=False)
        k.cyl(f, "plastic", (x, -2.262, 0.565), (x, -2.222, 0.565), 0.048)
        for i in range(7):
            t = 2 * math.pi * i / 7
            r = [[(x + math.cos(t + a) * q, -2.262 + dy, 0.565 + math.sin(t + a) * q) for q in (0.045, 0.10, 0.150)] for a, dy in ((-0.20, 0.012), (0.0, 0.0), (0.22, -0.012))]
            k.sheet(f, "plastic", r, 0.0025)
        for i in range(4):
            t = math.pi / 4 + i * math.pi / 2
            k.tube(f, "plastic", [(x + math.cos(t) * 0.04, -2.236, 0.565 + math.sin(t) * 0.04), (x + math.cos(t) * 0.158, -2.246, 0.565 + math.sin(t) * 0.158)], 0.007, 6, smooth=False)
    for s in (-1, 1):
        k.box(f, "plastic", (0, -2.275, 0.565 + s * 0.182), (0.67, 0.030, 0.038), 0.006)
    h = "part_radiator_hoses"
    k.hose(h, [(-0.362, -2.30, 0.735), (-0.35, -2.22, 0.765), (-0.33, -2.12, 0.80), (-0.355, -2.00, 0.835), (-0.33, -1.90, 0.80), (EX - 0.225, -1.85, 0.735)], 0.0215, n=16)
    k.hose(h, [(0.362, -2.30, 0.41), (0.36, -2.22, 0.39), (0.25, -2.12, 0.36), (0.12, -2.0, 0.375), (0.10, -1.87, 0.41)], 0.0215, n=16)
    k.hose(h, [(-0.29, -1.54, 0.60), (-0.27, -1.42, 0.66), (-0.20, -1.25, 0.70), (-0.17, -1.14, 0.70)], 0.012, n=10)


def drivetrain(k):
    n = "part_transmission_fluid"
    k.lathe(n, "cast", (0.24, -1.70, 0.415), (1, 0, 0), [(0.152, 0), (0.152, 0.012), (0.135, 0.02), (0.128, 0.12), (0.118, 0.20), (0.100, 0.245), (0.0, 0.25)], 36)
    k.box(n, "cast", (0.35, -1.66, 0.36), (0.20, 0.20, 0.15), 0.020, 3)
    for i in range(12):
        t = 2 * math.pi * i / 12
        p = V(0.252, -1.70 + math.cos(t) * 0.143, 0.415 + math.sin(t) * 0.143)
        k.bolt(n, p, (1, 0, 0), 0.006)
    for i in range(8):
        t = 2 * math.pi * i / 8 + 0.2
        k.box(n, "cast", (0.34, -1.70 + math.cos(t) * 0.127, 0.415 + math.sin(t) * 0.127), (0.17, 0.012, 0.010), 0.003, 1, ("X", math.degrees(t)))
    k.box(n, "steel_dark", (0.345, -1.68, 0.275), (0.21, 0.20, 0.030), 0.008)
    k.bolt(n, (0.36, -1.70, 0.260), (0, 0, -1), 0.011)

    for s, side in ((1, "left"), (-1, "right")):
        n = f"part_cv_axle_{side}"
        a = V(s * (0.42 if s > 0 else 0.30), -1.63, 0.372); e = V(s * 0.715, WHEEL_F, HUB_Z)
        d = (e - a).normalized()
        k.cyl(n, "steel", a, e, 0.0135, n=14)
        for p, q in ((a, 1), (e, -1)):
            prof = [(0.043, 0), (0.043, 0.012)]
            for i in range(5):
                r = 0.041 - i * 0.0055
                prof += [(r, 0.017 + i * 0.014), (r - 0.006, 0.024 + i * 0.014)]
            prof.append((0.0145, 0.096))
            k.lathe(n, "rubber_hose", p, d * q, prof, 20)
            k.cyl(n, "steel_dark", p - d * q * 0.045, p, 0.044, n=20)
            k.cyl(n, "steel", p + d * q * 0.003, p + d * q * 0.010, 0.0445, n=20, bevel=0.0005)


def spring(k, node, a, b, r, wire, turns):
    k.coil(node, "spring_paint", a, b, r, wire, turns, 6, 12)


def chassis(k):
    b = "body_chassis"
    # Front subframe
    k.tube(b, "chassis", [(-0.42, -1.42, 0.275), (0, -1.40, 0.262), (0.42, -1.42, 0.275)], 0.032, 10, 0.1)
    for s in (1, -1):
        k.tube(b, "chassis", [(s * 0.42, -1.42, 0.275), (s * 0.45, -1.70, 0.262), (s * 0.45, -2.02, 0.30), (s * 0.42, -2.20, 0.36)], 0.028, 10, 0.08)
    for s, side in ((1, "left"), (-1, "right")):
        f = lambda x, y, z: V(s * x, y, z)
        n = f"part_front_suspension_{side}"          # lower arm, ball joint, link
        k.prism(n, "chassis", [(s * 0.42, -1.47), (s * 0.71, WHEEL_F - 0.025), (s * 0.71, WHEEL_F + 0.025), (s * 0.46, -1.60), (s * 0.44, -1.82), (s * 0.40, -1.82)][::s],
                (0, 0, 0.268), (0, 0, 1), 0.026, 0.006)
        for y in (-1.47, -1.81):
            k.cyl(n, "rubber_hose", f(0.42, y - 0.025, 0.281), f(0.42, y + 0.025, 0.281), 0.026, n=16)
        k.lathe(n, "steel", f(0.70, WHEEL_F, 0.29), (0, 0, 1), [(0.024, 0), (0.024, 0.014), (0.010, 0.034), (0.010, 0.055), (0, 0.055)], 16)
        k.box(n, "cast", f(0.725, WHEEL_F, 0.385), (0.045, 0.11, 0.17), 0.018, 3)

        n = f"part_front_strut_{side}"
        lo, hi = f(0.675, WHEEL_F + 0.005, 0.47), f(0.587, WHEEL_F + 0.028, 0.832)
        d = (hi - lo).normalized()
        k.cyl(n, "steel_dark", lo, lo + d * 0.20, 0.026, n=20)
        k.cyl(n, "steel", lo + d * 0.20, hi, 0.011, n=12)
        k.box(n, "steel_dark", lo + V(s * 0.022, 0, -0.03), (0.050, 0.060, 0.11), 0.008)
        k.cyl(n, "steel_dark", lo + d * 0.135, lo + d * 0.142, 0.072, n=28)
        spring(k, n, lo + d * 0.145, hi - d * 0.030, 0.062, 0.0065, 4.5)
        k.cyl(n, "rubber_hose", hi - d * 0.028, hi, 0.050, 0.040, 24)
        k.cyl(n, "steel_dark", hi, hi + d * 0.008, 0.040, n=24)
        k.bolt(n, hi + d * 0.008, d, 0.011)

        n = f"part_rear_shock_{side}"
        lo, hi = f(0.60, 1.46, 0.33), f(0.545, 1.50, 0.70)
        d = (hi - lo).normalized()
        k.cyl(n, "steel_dark", lo, lo + d * 0.20, 0.025, n=20)
        k.cyl(n, "plastic", lo + d * 0.17, hi, 0.030, n=20)
        k.cyl(n, "rubber_hose", lo + V(-0.022, 0, 0), lo + V(0.022, 0, 0), 0.022, n=16)
        k.cyl(n, "steel_dark", hi, hi + d * 0.012, 0.036, n=20)
        spring(k, b, f(0.50, 1.30, 0.325), f(0.50, 1.30, 0.52), 0.056, 0.0068, 4)

        n = f"part_rear_suspension_{side}"
        k.tube(n, "chassis", [f(0.36, 1.36, 0.30), f(0.52, 1.35, 0.305), f(0.71, WHEEL_R, 0.315)], 0.024, 10, 0.08)
        k.cyl(n, "chassis", f(0.50, 1.30, 0.310), f(0.50, 1.30, 0.324), 0.068, n=24)
        k.tube(n, "chassis", [f(0.60, 0.98, 0.33), f(0.66, 1.15, 0.33), f(0.71, 1.30, 0.36)], 0.020, 10, 0.08)
        k.cyl(n, "rubber_hose", f(0.575, 0.98, 0.33), f(0.625, 0.98, 0.33), 0.030, n=16)
        k.tube(n, "chassis", [f(0.36, 1.25, 0.43), f(0.71, 1.29, 0.46)], 0.014, 8, smooth=False)
        k.box(n, "cast", f(0.725, WHEEL_R, 0.385), (0.045, 0.11, 0.18), 0.018, 3)
    k.tube(b, "chassis", [(-0.36, 1.22, 0.36), (0, 1.20, 0.38), (0.36, 1.22, 0.36)], 0.034, 10, 0.1)
    k.tube(b, "chassis", [(-0.36, 1.46, 0.35), (0, 1.48, 0.37), (0.36, 1.46, 0.35)], 0.030, 10, 0.1)
    for s in (1, -1):
        k.tube(b, "chassis", [(s * 0.36, 1.16, 0.40), (s * 0.35, 1.34, 0.33), (s * 0.36, 1.52, 0.38)], 0.030, 10, 0.08)

    n = "part_steering"
    k.cyl(n, "cast", (-0.32, -1.345, 0.345), (0.32, -1.345, 0.345), 0.026, n=20)
    k.box(n, "cast", (0.20, -1.345, 0.365), (0.09, 0.075, 0.075), 0.014, 3)
    for s in (1, -1):
        prof = [(0.030, 0)]
        for i in range(6):
            prof += [(0.031 - i * 0.002, 0.008 + i * 0.016), (0.024 - i * 0.002, 0.016 + i * 0.016)]
        prof.append((0.010, 0.106))
        k.lathe(n, "rubber_hose", (s * 0.32, -1.345, 0.345), (s, 0, 0), prof, 20)
        k.tube(n, "steel", [(s * 0.41, -1.345, 0.345), (s * 0.70, -1.475, 0.365)], 0.0085, 10, smooth=False)
        k.lathe(n, "steel_dark", (s * 0.70, -1.475, 0.352), (0, 0, 1), [(0.017, 0), (0.017, 0.022), (0.008, 0.036), (0, 0.04)], 14)


def exhaust(k):
    n = "part_catalytic_converter"
    k.lathe(n, "hot_metal", (0.0, -1.37, 0.303), (0.0, 1, -0.10), [(0.032, 0), (0.036, 0.01), (0.062, 0.045), (0.064, 0.05), (0.064, 0.20), (0.062, 0.205), (0.034, 0.25), (0.032, 0.265)], 28)
    k.cyl(n, "steel", (0.0, -1.17, 0.345), (0.0, -1.17, 0.372), 0.009, n=6)
    n = "part_exhaust"
    k.tube(n, "exhaust_steel", [(0, -1.115, 0.277), (0, -0.9, 0.258), (0, -0.4, 0.252), (0, 0.4, 0.252), (0.0, 0.95, 0.262), (0.06, 1.2, 0.275), (0.05, 1.5, 0.29), (0, 1.72, 0.325)], 0.0275, 14, 0.08)
    k.lathe(n, "exhaust_steel", (0, 0.10, 0.252), (0, 1, 0), [(0.029, 0), (0.05, 0.02), (0.05, 0.28), (0.029, 0.30)], 24)
    k.box(n, "exhaust_steel", (0, 1.86, 0.345), (0.62, 0.24, 0.125), 0.055, 5)
    for x in (-0.18, 0, 0.18):
        k.box(n, "exhaust_steel", (x, 1.86, 0.345), (0.010, 0.246, 0.131), 0.004, 1)
    for s in (1, -1):
        k.tube(n, "exhaust_steel", [(s * 0.30, 1.90, 0.345), (s * 0.40, 1.92, 0.345), (s * 0.52, 2.0, 0.335), (s * 0.60, 2.10, 0.330)], 0.026, 12, 0.04)
        k.tube("body_chassis", "rubber_hose", [(s * 0.25, 1.76, 0.41), (s * 0.27, 1.74, 0.43), (s * 0.29, 1.76, 0.41)], 0.008, 6)

    n = "part_fuel_filter"
    k.cyl(n, "filter_paint", (0.42, 1.04, 0.285), (0.42, 1.18, 0.285), 0.030, n=24, bevel=0.006)
    k.tube(n, "steel", [(0.42, 1.17, 0.285), (0.42, 1.21, 0.285), (0.40, 1.25, 0.32)], 0.0055, 8)
    k.tube(n, "steel", [(0.42, 1.05, 0.285), (0.42, 1.0, 0.285), (0.40, 0.95, 0.30)], 0.0055, 8)
    for y in (1.075, 1.145):
        k.cyl(n, "steel", (0.42, y - 0.006, 0.285), (0.42, y + 0.006, 0.285), 0.0325, n=24, bevel=0.0006)
    t = "body_fuel_tank"
    for s in (1, -1):
        k.box(t, "plastic", (s * 0.34, 0.72, 0.285), (0.46, 0.50, 0.115), 0.030, 4)
        k.box(t, "steel_dark", (s * 0.34, 0.72, 0.226), (0.030, 0.52, 0.004), 0.001, 1)
    # Flat panels under the car: the floor between the wheels, and the shield below the engine
    # Painted floor above them, with a tunnel for the exhaust
    prof = [(-0.63, 0.2185), (-0.135, 0.2185), (-0.105, 0.30), (0.105, 0.30), (0.135, 0.2185), (0.63, 0.2185)]
    k.sheet("body_floor", "bay_paint", [[(x, y, z) for x, z in prof] for y in (-1.10, -0.3, 0.46)])
    k.sheet("body_floor", "bay_paint", [[(x, y, z) for x in (-0.64, 0, 0.64)] for y, z in ((0.46, 0.352), (0.98, 0.352), (1.19, 0.465), (2.22, 0.465))])
    c = "cover_underbody"
    for x in (-0.36, 0.36):
        k.box(c, "shield", (x, -0.10, 0.214), (0.55, 1.95, 0.006), 0.002, 1)
        for i in range(6):
            k.box(c, "shield", (x, -0.90 + i * 0.32, 0.2095), (0.46, 0.018, 0.005), 0.002, 1)
    k.box(c, "shield", (0, -1.72, 0.226), (1.14, 1.16, 0.006), 0.002, 1)
    for i in range(5):
        k.box(c, "shield", (-0.40 + i * 0.2, -1.72, 0.2215), (0.018, 1.02, 0.005), 0.002, 1)
    for x in (-0.52, 0.52):
        for y in (-2.2, -1.72, -1.22):
            k.bolt(c, (x, y, 0.223), (0, 0, -1), 0.007)


def trunk(k):
    b = "body_trunk"
    k.box(b, "carpet", (0, 1.68, 0.475), (1.24, 1.02, 0.012), 0.003)
    for s in (1, -1):
        rows = []
        for i in range(11):
            y = 1.19 + i * 0.098
            bulge = max(0, 1 - ((y - 1.36) / 0.34) ** 2) ** 0.5 * 0.05
            x = 0.60 - bulge - max(0, y - 2.0) * 0.16
            rows.append([(s * (x - 0.02), y, 0.478), (s * x, y, 0.62), (s * (x + 0.012), y, 0.80), (s * (x + 0.02), y, 0.97)])
        k.sheet(b, "carpet", rows, 0.004)
    k.box(b, "carpet", (0, 1.19, 0.70), (1.14, 0.012, 0.44), 0.004)
    k.box(b, "plastic", (0, 2.205, 0.590), (1.16, 0.055, 0.24), 0.012)
    n = "part_spare_tire"
    c = V(0, 1.68, 0.4825)
    k.lathe(n, "tire_rubber", c, (0, 0, 1), [(0.205, 0.006), (0.235, 0), (0.285, 0.004), (0.303, 0.016), (0.307, 0.030), (0.307, 0.082), (0.303, 0.096), (0.285, 0.108), (0.235, 0.112), (0.205, 0.106)], 48)
    for i in range(48):
        t = 2 * math.pi * i / 48
        k.box(n, "tire_rubber", c + V(math.cos(t) * 0.3065, math.sin(t) * 0.3065, 0.056), (0.006, 0.024, 0.066), 0, 1, ("Z", math.degrees(t) + 12))
    k.lathe(n, "steel_dark", c, (0, 0, 1), [(0.206, 0.102), (0.206, 0.108), (0.198, 0.108), (0.190, 0.07), (0.150, 0.055), (0.120, 0.075), (0.070, 0.085), (0.034, 0.085), (0.034, 0.070), (0, 0.070)], 40, caps=False)
    for i in range(5):
        t = 2 * math.pi * i / 5
        k.cyl(n, "plastic", c + V(math.cos(t) * 0.055, math.sin(t) * 0.055, 0.083), c + V(math.cos(t) * 0.055, math.sin(t) * 0.055, 0.0865), 0.008, n=12)
    k.lathe(n, "plastic", c, (0, 0, 1), [(0.030, 0.084), (0.034, 0.094), (0.030, 0.108), (0.010, 0.112), (0, 0.112)], 20)


def plate(k):
    # The plate sits in the recess of the rear bumper; sedan.py moves it onto the surface.
    n = "part_license_plate"
    k.box(n, "steel", (0, 0, 0), (0.305, 0.004, 0.153), 0.0015, 1)
    label(k, n, "plate", (0, 0.0026, 0), (-1, 0, 0), (0, 0, 1), 0.300, 0.148)
    for x in (-0.09, 0.09):
        k.bolt(n, (x, 0.0026, 0.062), (0, 1, 0), 0.0045)


def wheel_pad(k):
    """Plain round pad over the maker's emblem; sedan.py lays it on the steering wheel hub."""
    n = "part_airbags"
    k.lathe(n, "pad", (0, 0, 0), (0, 0, 1), [(0.031, -0.008), (0.031, 0.001), (0.028, 0.0035), (0.0, 0.0045)], 32)
    label(k, n, "airbag", (0, 0, 0.0052), (1, 0, 0), (0, 1, 0), 0.036, 0.018)


def rotors(k):
    """Vented brake discs with drilled faces."""
    for s, side in ((1, "left"), (-1, "right")):
        for y, end in ((WHEEL_F, "front"), (WHEEL_R, "rear")):
            n = f"part_brake_rotor_{end}_{side}"
            c, d = V(s * 0.778, y, HUB_Z), (s, 0, 0)
            for x0 in (0.0, 0.017):
                k.lathe(n, "rotor", c, d, [(0.168, x0), (0.268, x0), (0.270, x0 + 0.002), (0.270, x0 + 0.006), (0.268, x0 + 0.008), (0.168, x0 + 0.008)], 56, caps=False)
            for i in range(28):
                t = 2 * math.pi * i / 28
                k.box(n, "steel_dark", c + V(s * 0.0125, math.cos(t) * 0.22, math.sin(t) * 0.22), (0.010, 0.09, 0.006), 0, 1, ("X", math.degrees(t) + 14))
            k.lathe(n, "steel_dark", c, d, [(0.170, 0.020), (0.170, 0.026), (0.158, 0.040), (0.150, 0.042), (0.06, 0.042)], 40, caps=False)
            for i in range(30):
                t = 2 * math.pi * i / 30
                r = (0.198, 0.220, 0.242)[i % 3]
                k.lathe(n, "belt", c + V(s * 0.0250, math.cos(t) * r, math.sin(t) * r), d, [(0.0042, 0.0004), (0, 0.0004)], 8, caps=False)


ALL = (bay, engine, engine_parts, fluids_and_filters, cooling, drivetrain, chassis, exhaust, trunk, plate, wheel_pad, rotors)
