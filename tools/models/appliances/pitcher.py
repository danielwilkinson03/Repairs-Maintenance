"""Water filter pitcher. Generic design, no real brand. The spout is on the left, the handle on the right."""
import math

from kit import Node, smooth_path
from kitchen import view

TOP = .232


def ring(z, inset=0, spout=0, n=96, cx=0, rx=None, ry=None):
    """Oval outline at height z. `spout` pulls the left end out into a pouring lip."""
    t = min(max(z / TOP, 0), 1)
    rx = (.098 + .016 * t if rx is None else rx) - inset
    ry = (.054 + .010 * t if ry is None else ry) - inset
    out = []
    for i in range(n):
        a = 2 * math.pi * i / n
        c, s = math.cos(a), math.sin(a)
        x, y = rx * math.copysign(abs(c) ** .80, c), ry * math.copysign(abs(s) ** .80, s)
        d = abs(math.atan2(s, -c))      # angle away from the spout
        lip = spout * math.exp(-(d / .34) ** 2)
        out.append((cx + x - lip, y * (1 - lip * 4), z))
    return out


def water_filter_pitcher():
    jug = Node('body_jug')
    lip = lambda z: .020 * max(0, (z - .165) / (TOP - .165)) ** 1.6
    zs = [.004, .008, .016, .04, .08, .12, .165, .180, .195, .210, .222, TOP]
    foot = {.004: .008, .008: .0035, .016: .001}
    outer = [ring(z, foot.get(z, 0), lip(z)) for z in zs]
    inner = [ring(max(z, .0075), foot.get(z, 0) + .0028, lip(z)) for z in reversed(zs)]
    jug.loft([ring(.002, .012)] + outer + inner, 'clear_pl', caps=(True, True))
    foot_ring = Node('body_base')
    foot_ring.loft([ring(0, .012), ring(0, .009), ring(.004, .0065), ring(.0045, .009), ring(.004, .012)],
                   'white_pl', closed=True)
    water = Node('body_water')
    water.loft([ring(.0085, .0045)] + [ring(z, .0034) for z in (.018, .05, .09, .108)], 'water', caps=(True, True))

    handle = Node('body_handle')
    path = smooth_path([(.108, 0, .222), (.140, 0, .226), (.166, 0, .212), (.174, 0, .175), (.170, 0, .125),
                        (.154, 0, .078), (.130, 0, .052), (.099, 0, .045)], 10)
    handle.tube(path, .0085, 'white_pl', 24, radii=[.0085 + .0015 * math.sin(math.pi * i / (len(path) - 1))
                                                   for i in range(len(path))])
    for v in handle.objs[-1].data.vertices:
        v.co.y *= 1.5
    grip = [(x + .0062, y, z) for x, y, z in path[24:52]]
    handle.tube(grip, .0062, 'mid_pl', 16)
    for v in handle.objs[-1].data.vertices:
        v.co.y *= 1.55
    handle.loft([ring(z, i, lip(z)) for z, i in ((.219, -.0004), (.219, -.0026), (.2305, -.0030), (.2325, -.0022),
                                                 (.2325, .0005), (.2305, -.0004))], 'white_pl', closed=True)

    # The tray that holds unfiltered water. The filter hangs through its floor.
    fx = .022
    tray = Node('body_reservoir')
    R = lambda z, i=0: ring(z, i, 0, cx=.012, rx=.094 + .05 * (z - .13), ry=.055 + .03 * (z - .13))
    F = lambda z, r: [(fx + r * math.cos(2 * math.pi * i / 96), r * math.sin(2 * math.pi * i / 96), z) for i in range(96)]
    tray.loft([F(.128, .0275), R(.134, .012), R(.138, .003), R(.150), R(.229), R(.229, .002), R(.150, .002),
               R(.140, .005), R(.136, .013), F(.130, .0275)], 'frost', closed=True)
    tray.loft([R(.226, -.0035), R(.226, .001), R(.230, .001), R(.230, -.0035)], 'white_pl', closed=True)

    fil = Node('part_filter', label='Water filter')
    c = (fx, 0, 0)
    fil.lathe([(0, .036), (.017, .036), (.0195, .038), (.0205, .042), (.0245, .118), (.0250, .121), (.0250, .126),
               (.0300, .127), (.0312, .1285), (.0312, .1335), (.0300, .135), (.0262, .1355), (.0258, .152),
               (.0240, .157), (.0190, .1605), (.0100, .1625), (0, .163)], c, 'white_pl', 'z', 96)
    fil.lathe([(.0252, .1215), (.0275, .122), (.0275, .1262), (.0252, .1265)], c, 'rubber_lt', 'z', 72, True)
    for k in range(20):         # ribs down the side
        a = 2 * math.pi * k / 20
        fil.tube([(fx + r * math.cos(a), r * math.sin(a), z) for r, z in ((.0207, .046), (.0243, .112))],
                 .0011, 'white_pl', 8)
    for k in range(14):         # water inlets around the shoulder
        a = 2 * math.pi * (k + .5) / 14
        fil.tube([(fx + .0258 * math.cos(a), .0258 * math.sin(a), z) for z in (.140, .150)], .0013, 'grey_pl', 8)
    fil.cyl((fx, 0, .0357), .0150, .0012, 'screen', bevel=.0003)
    fil.tube(smooth_path([(fx - .012, 0, .160), (fx - .011, 0, .171), (fx, 0, .176), (fx + .011, 0, .171),
                          (fx + .012, 0, .160)], 8), .0024, 'white_pl', 14)

    lid = Node('cover_lid', (.108, 0, .234), label='Lid', open=('rotate', 'y', 72))
    L = lambda z, i: ring(z, i, .021)
    lid.loft([L(.2335, .004), L(.2335, -.0022), L(.2350, -.0034), L(.2400, -.0034), L(.2435, -.0022),
              L(.2465, .0030), L(.2480, .012), L(.2485, .030)], 'white_pl', caps=(True, True))
    lid.loft([[(x + .018, y, z) for x, y, z in ring(.2486, 0, 0, rx=q, ry=w)] for q, w in ((.052, .033), (.050, .031))]
             + [[(x + .018, y, z) for x, y, z in ring(.2510, 0, 0, rx=q, ry=w)] for q, w in ((.049, .030), (.044, .026))],
             'mid_pl', caps=(True, True))
    lid.box((-.022, 0, .2522), (.007, .024, .003), 'white_pl', .0014)
    for i in range(4):          # filter reminder lights
        lid.cyl((-.068, -.012 + i * .008, .2487), .0018, .0012, 'digits' if i < 3 else 'grey_pl', bevel=.0003, segs=20)
    return 'water_filter_pitcher', 'Water filter pitcher', [
        view('filter', 'Filter', (.022, .11, 0), .34, 0, 10)]
