"""Refrigerator, dishwasher and oven. Generic designs, no real brand or logo."""
import math

from kit import Node, cutter_box, rrect, smooth_path


def bar_handle(n, a, b, out, r=.0095, mat='steel_in'):
    """Bar handle between two points, standing `out` metres off the surface."""
    n.tube([a, b], r, mat, sides=20)
    for e, f in ((a, b), (b, a)):
        k = [p + (q - p) * .07 for p, q in zip(e, f)]
        n.cyl((k[0], k[1] + out / 2, k[2]), r * .72, out, mat, 'y', bevel=.001, segs=20)


def refrigerator():
    W = .908
    cab = Node('body_cabinet')
    cab.box((0, .03, .915), (W, .62, 1.71), 'dark_metal', .004, cuts=[
        cutter_box((0, -.05, 1.205), (.852, .70, 1.076)),
        cutter_box((0, -.085, .375), (.852, .53, .555)),
        cutter_box((0, .30, .165), (.84, .30, .25))])
    for x in (-.40, .40):
        cab.box((x, -.275, 1.775), (.075, .12, .022), 'grey_pl', .005)
        for y in (-.22, .28):
            cab.cyl((x, y, .03), .022, .06, 'black_pl', 'x' if y > 0 else 'z', .003)

    lin = Node('body_liner')
    lin.openbox((0, .0, 1.205), (.856, .56, 1.08), .014, 'liner', bevel=.022, seg=5)
    lin.openbox((0, -.055, .375), (.856, .45, .56), .014, 'liner', bevel=.022, seg=5)
    for z in (1.02, 1.25, 1.48):
        for s in (-1, 1):
            lin.box((s * .409, .02, z - .012), (.012, .44, .012), 'liner', .003)
    lin.box((0, .258, 1.30), (.30, .018, .70), 'white_pl', .006)
    for i in range(7):
        lin.box((0, .248, 1.02 + i * .022), (.20, .003, .007), 'grey_pl', .001)

    sh = Node('body_shelves')
    for z in (1.02, 1.25, 1.48):
        sh.box((0, .02, z), (.80, .43, .005), 'glass', .001)
        sh.box((0, -.20, z), (.806, .016, .017), 'white_pl', .004)
        sh.box((0, .235, z), (.806, .010, .017), 'white_pl', .003)
        for s in (-1, 1):
            sh.box((s * .3985, .02, z), (.009, .43, .013), 'white_pl', .003)
    sh.box((0, .02, .885), (.80, .43, .005), 'glass', .001)
    sh.box((0, -.20, .885), (.806, .016, .018), 'white_pl', .004)
    for s in (-1, 1):
        cx = s * .203
        sh.openbox((cx, .015, .782), (.390, .42, .165), .004, 'clear_pl', '+z', .010, 3)
        sh.box((cx, -.200, .855), (.392, .018, .020), 'white_pl', .005)
        sh.box((cx, -.212, .855), (.15, .012, .010), 'white_pl', .003)

    lamp = Node('part_interior_light', label='Interior light', group='Fresh food section')
    lamp.box((0, .246, 1.600), (.170, .024, .130), 'white_pl', .007)
    lamp.box((0, .240, 1.600), (.150, .024, .110), 'lamp', .005)

    # Doors. The hinge is on the outer front edge.
    z0, z1, dy = .668, 1.772, -.330
    covers = {}
    for s, side in ((-1, 'left'), (1, 'right')):
        hx = s * (W / 2 - .006)
        cx, w = s * (W / 4 + .001), W / 2 - .004
        d = Node(f'cover_{side}_door', (hx, -.30, z0), label=f'{side.title()} refrigerator door',
                 open=('rotate', 'z', s * 118))
        covers[side] = d
        cz, h = (z0 + z1) / 2, z1 - z0
        cuts = [cutter_box((cx, dy - .03, 1.26), (.215, .075, .40), .010)] if s < 0 else []
        d.box((cx, dy, cz), (w, .066, h), 'steel', .009, 4, cuts=cuts)
        ix = cx - s * .001
        d.box((ix, dy + .040, cz), (w - .055, .024, h - .065), 'liner', .010, 4)
        for e in (-1, 1):
            d.box((ix + e * (w / 2 - .050), dy + .068, cz), (.022, .048, h - .11), 'liner', .009, 4)
        for i, z in enumerate((.76, 1.02, 1.30, 1.52)):
            if s < 0 and i == 2:
                continue
            d.openbox((ix, dy + .098, z + .045), (w - .125, .092, .09), .0035, 'clear_pl', '+z', .012, 3)
            d.box((ix, dy + .1455, z + .083), (w - .123, .007, .015), 'white_pl', .003)
            d.box((ix, dy + .098, z - .002), (w - .125, .094, .005), 'white_pl', .002)
        hxx = s * .034
        bar_handle(d, (hxx, dy - .078, .80), (hxx, dy - .078, 1.64), .046, .0105)
        g = Node(f'part_{side}_door_gasket', parent=d, behind=[d], group='Seals',
                 label=f'{side.title()} door seal')
        for off, r in ((0, .0068), (.012, .0038)):
            g.tube(rrect(cx, cz, w - .028 - 2 * off, h - .036 - 2 * off, .016, dy + .0385), r,
                   'rubber_lt', 10, cyclic=True)

    L = covers['left']
    cx = -(W / 4 + .001)
    # Dispenser alcove in the left door.
    rec = Node('body_dispenser', parent=L)
    rec.openbox((cx, dy - .0145, 1.26), (.214, .043, .399), .003, 'black_pl', '-y', .009, 3)
    rec.box((cx, dy - .0325, 1.405), (.205, .006, .100), 'black_gl', .002)
    for i, t in enumerate(('WATER', 'CUBED', 'CRUSHED')):
        rec.text(t, (cx - .062 + i * .062, dy - .0362, 1.383), .0095)
    rec.text('37°F', (cx - .045, dy - .0362, 1.420), .024, 'digits')
    rec.text('0°F', (cx + .045, dy - .0362, 1.420), .024, 'digits')
    rec.box((cx, dy - .012, 1.335), (.075, .034, .040), 'grey_pl', .006)
    rec.cyl((cx, dy - .018, 1.312), .008, .02, 'chrome', bevel=.001, segs=24)
    rec.box((cx, dy - .003, 1.235), (.055, .007, .105), 'mid_pl', .003, rot=('x', -5))
    tray = Node('part_dispenser_tray', parent=L, label='Dispenser drip tray', group='Water and ice')
    tray.box((cx, dy - .017, 1.071), (.196, .036, .012), 'grey_pl', .003)
    for i in range(13):
        tray.box((cx - .084 + i * .014, dy - .017, 1.0785), (.004, .029, .003), 'steel_in', .001, 1)

    doors = [covers['left'], covers['right']]
    lamp.behind = doors
    wf = Node('part_water_filter', behind=[covers['right']], label='Water filter', group='Water and ice')
    c = (.325, .0, 1.690)
    wf.cyl((c[0], .02, c[2]), .0310, .27, 'white_pl', 'y', .004, 56)
    wf.cyl((c[0], -.127, c[2]), .0340, .030, 'mid_pl', 'y', .004, 56)
    wf.box((c[0], -.147, c[2]), (.046, .014, .012), 'mid_pl', .004)
    wf.cyl((c[0], -.05, c[2]), .0314, .060, 'blue', 'y', .0005, 56)
    wf.text('WATER FILTER', (c[0], -.1425, c[2] + .019), .0075)
    sock = Node('body_filter_housing')
    sock.box((c[0], .185, c[2]), (.085, .12, .080), 'liner', .008)
    for y in (-.02, .09):
        sock.box((c[0], y, 1.7235), (.05, .02, .018), 'liner', .004)

    af = Node('part_air_filter', behind=doors, label='Air filter', group='Fresh food section')
    af.box((-.27, .260, 1.60), (.105, .022, .105), 'white_pl', .007, 4)
    for i in range(8):
        af.box((-.27, .2482, 1.566 + i * .0098), (.078, .004, .0042), 'grey_pl', .001, 1)

    # Freezer drawer, with the ice maker above it.
    fz = Node('cover_freezer_drawer', (0, -.30, .36), label='Freezer drawer', open=('slide', 'y', -.42))
    fz.box((0, dy, .362), (W - .004, .066, .588), 'steel', .009, 4)
    fz.box((0, dy + .040, .362), (W - .06, .024, .53), 'liner', .010, 4)
    bar_handle(fz, (-.36, dy - .078, .598), (.36, dy - .078, .598), .046, .0105)
    for s in (-1, 1):
        fz.box((s * .402, -.09, .22), (.012, .40, .030), 'galv', .002)
    fz.openbox((0, -.10, .245), (.77, .36, .23), .005, 'white_pl', '+z', .02, 4)
    fz.box((0, -.10, .362), (.785, .375, .012), 'white_pl', .005)
    fg = Node('part_freezer_gasket', parent=fz, behind=[fz], label='Freezer drawer seal', group='Seals')
    for off, r in ((0, .0068), (.012, .0038)):
        fg.tube(rrect(0, .362, W - .034 - 2 * off, .552 - 2 * off, .016, dy + .0385), r,
                'rubber_lt', 10, cyclic=True)
    ice = Node('part_ice_maker', behind=[fz], label='Ice maker', group='Water and ice')
    ice.box((-.22, .06, .592), (.27, .125, .058), 'white_pl', .007, 4)
    ice.openbox((-.22, -.008, .592), (.25, .070, .034), .004, 'galv', '+z', .004, 2)
    for i in range(7):
        ice.box((-.31 + i * .030, -.008, .592), (.003, .060, .028), 'galv', .001, 1)
    ice.box((-.075, .035, .588), (.035, .115, .060), 'mid_pl', .006)
    ice.tube(smooth_path([(-.065, -.03, .585), (-.13, -.055, .562), (-.30, -.055, .562),
                          (-.355, -.03, .585)], 8), .0022, 'wire', 8)

    # Machine compartment at the back.
    rear = Node('cover_rear_panel', (0, .345, .030), label='Lower back panel', open=('rotate', 'x', -95))
    rear.box((0, .3425, .165), (.86, .004, .27), 'galv', .001, 1, cuts=[
        cutter_box((x, .3425, .085 + i * .022), (.17, .02, .008)) for x in (-.27, -.05, .17) for i in range(8)])
    rear.text('UNPLUG BEFORE REMOVING', (.0, .3452, .278), .014, 'red', face='+y')
    coil = Node('part_condenser_coils', behind=[rear], label='Condenser coils', group='Cooling (back)')
    pts = []
    for lay in range(3):
        for row in range(6):
            z = .075 + row * .031
            xs = (.06, .38) if (row + lay * 6) % 2 == 0 else (.38, .06)
            zz = z if lay % 2 == 0 else .075 + (5 - row) * .031
            for x in xs:
                pts.append((x, .215 + lay * .034, zz))
    coil.tube(round_corners(pts, .012), .0036, 'dark_metal', 10)
    for i in range(46):
        coil.box((.075 + i * .0064, .249, .152), (.0008, .092, .185), 'dark_metal', 0, 1)
    fan = Node('part_condenser_fan', behind=[rear], label='Condenser fan', group='Cooling (back)')
    fc = (-.045, .25, .155)
    fan.lathe([(.082, -.018), (.088, -.018), (.088, .018), (.082, .018)], fc, 'black_pl', 'x', 64, True)
    fan.cyl(fc, .024, .034, 'black_pl', 'x', .003)
    for k in range(5):
        fan.box((fc[0], fc[1], fc[2] + .050), (.003, .040, .060), 'mid_pl', .0014, 2, rot=('z', 32))
        fan.spin(k, 2 * math.pi / 5, fc, 'x')
    for a in range(3):
        fan.box((fc[0] - .014, fc[1], fc[2]), (.004, .17, .008), 'black_pl', .001, 1)
        fan.spin(a, math.pi / 3, fc, 'x')
    comp = Node('body_compressor')
    comp.box((0, .245, .0365), (.86, .19, .005), 'galv', .001)
    comp.lathe([(0, .185), (.035, .183), (.068, .166), (.084, .135), (.087, .10), (.089, .098),
                (.089, .090), (.086, .088), (.083, .045), (.066, .018), (0, .012)],
               (-.285, .25, .062), 'black_pl', 'z', 64)
    comp.box((-.285, .25, .068), (.21, .15, .008), 'galv', .002)
    comp.box((-.185, .25, .155), (.045, .06, .07), 'black_pl', .006)
    comp.tube(smooth_path([(-.25, .25, .235), (-.235, .25, .262), (-.17, .29, .262), (-.03, .312, .262),
                           (.05, .30, .25), (.06, .283, .235)], 10), .0034, 'copper', 10)
    comp.tube(smooth_path([(-.35, .25, .18), (-.385, .26, .20), (-.395, .30, .25), (-.395, .32, .272)], 10),
              .0045, 'copper', 10)
    pan = Node('part_drain_pan', behind=[rear], label='Drain pan', group='Cooling (back)')
    pan.openbox((.22, .25, .054), (.36, .16, .026), .003, 'black_pl', '+z', .006, 2)
    wl = Node('part_water_line', label='Water supply line', group='Water and ice')
    wl.cyl((-.30, .362, .335), .014, .034, 'brass', 'y', .002, 6)
    wl.tube(smooth_path([(-.30, .375, .335), (-.30, .400, .33), (-.29, .415, .27), (-.22, .415, .15),
                         (-.10, .413, .06), (.06, .411, .035), (.20, .411, .035)], 14), .0062, 'braid', 14)
    wl.cyl((.21, .411, .035), .010, .024, 'brass', 'x', .002, 6)
    back = Node('body_back')
    back.box((0, .3415, .985), (.88, .003, 1.33), 'galv', .001, 1)
    back.box((-.30, .347, .335), (.055, .014, .055), 'grey_pl', .003)
    back.tube(smooth_path([(-.40, .343, .30), (-.41, .39, .28), (-.41, .41, .16), (-.38, .41, .03),
                           (-.24, .41, .010), (-.16, .41, .010)], 12), .005, 'black_pl', 10)
    kick = Node('part_base_grille', label='Base grille', group='Cooling (back)')
    kick.box((0, -.292, .033), (.86, .014, .050), 'black_pl', .003, cuts=[
        cutter_box((-.36 + i * .040, -.292, .033), (.026, .05, .026)) for i in range(19)])
    kick.box((0, -.280, .033), (.85, .004, .048), 'rubber_bk', 0)
    return 'refrigerator', 'Refrigerator', [
        view('inside', 'Fresh food section', (0, 1.22, 0), 1.7, 0, 8),
        view('freezer', 'Freezer', (0, .42, .45), 1.4, 20, 38),
        view('back', 'Back and coils', (0, .22, -.33), 1.1, 180, 12)]


def view(i, name, target, dist, yaw, pitch):
    return {'id': i, 'name': name, 'target': list(target), 'distance': dist, 'yaw': yaw, 'pitch': pitch}


def round_corners(pts, r, n=5):
    """Replace each corner of a polyline by a small arc-like curve."""
    from mathutils import Vector
    P = [Vector(p) for p in pts]
    out = [P[0]]
    for a, b, c in zip(P, P[1:], P[2:]):
        q = min(r, (a - b).length * .49, (c - b).length * .49)
        s, e = b + (a - b).normalized() * q, b + (c - b).normalized() * q
        for i in range(n + 1):
            t = i / n
            out.append(s * (1 - t) ** 2 + b * 2 * t * (1 - t) + e * t * t)
    out.append(P[-1])
    return out


def wire_basket(n, x, y, z, w, d, h, mat, nx, ny, r=.0019):
    """Open wire rack: rims, base grid and uprights."""
    for k, rr in ((h, r * 1.5), (h * .55, r), (0, r * 1.2)):
        path = [(px, y + (pz - z), z + k) for px, _, pz in rrect(x, z, w, d, .03, 0, 4)]
        n.tube(path, rr, mat, 7, cyclic=True)
    for i in range(nx):
        px = x - w / 2 + w * (i + .5) / nx
        n.tube(round_corners([(px, y - d / 2, z + h), (px, y - d / 2, z), (px, y + d / 2, z),
                              (px, y + d / 2, z + h)], .012, 3), r, mat, 6)
    for i in range(ny):
        py = y - d / 2 + d * (i + .5) / ny
        n.tube(round_corners([(x - w / 2, py, z + h), (x - w / 2, py, z), (x + w / 2, py, z),
                              (x + w / 2, py, z + h)], .012, 3), r, mat, 6)


def dishwasher():
    W = .598
    cab = Node('body_tub')
    cab.openbox((0, .018, .480), (.560, .560, .725), .004, 'steel_in', '-y', .028, 5)
    for s in (-1, 1):
        cab.box((s * .291, .018, .452), (.014, .572, .80), 'galv', .002)
        cab.box((s * .2805, -.258, .480), (.010, .010, .725), 'steel_in', .002)
        for z in (.418, .665):
            cab.box((s * .2705, .02, z), (.008, .50, .016), 'steel_in', .002)
        for y in (-.20, .24):
            cab.cyl((s * .27, y, .018), .016, .036, 'black_pl', bevel=.003)
    cab.box((0, .018, .8485), (W, .572, .009), 'galv', .002)
    cab.box((0, .305, .447), (.58, .004, .806), 'galv', .001)
    cab.box((0, .045, .050), (.585, .50, .012), 'galv', .002)
    cab.box((0, -.220, .055), (.590, .012, .095), 'black_pl', .003)

    door = Node('cover_door', (0, -.275, .112), label='Door', open=('rotate', 'x', 90))
    door.box((0, -.298, .485), (W, .036, .745), 'steel', .006, 4)
    door.box((0, -.271, .485), (.575, .018, .725), 'steel_in', .005, 3)
    door.box((0, -.2615, .47), (.46, .003, .60), 'steel_in', .0014)
    bar_handle(door, (-.245, -.362, .785), (.245, -.362, .785), .046, .010)
    door.box((0, -.285, .8585), (.56, .040, .003), 'black_gl', .001)
    for i, t in enumerate(('NORMAL', 'HEAVY', 'QUICK', 'RINSE', 'HEAT DRY', 'START')):
        door.text(t, (-.215 + i * .086, -.285, .8604), .009, face='+z')
    door.tube([(-.10, -.264, .8455), (.10, -.264, .8455)], .003, 'grey_pl', 8)
    dd = [door]
    det = Node('part_detergent_dispenser', parent=door, behind=dd, label='Detergent dispenser', group='Door')
    det.box((-.035, -.2565, .505), (.150, .014, .125), 'mid_pl', .006, 4)
    det.box((-.035, -.2485, .498), (.116, .006, .085), 'white_pl', .004)
    det.box((-.035, -.2445, .531), (.034, .006, .010), 'grey_pl', .002)
    rin = Node('part_rinse_aid_dispenser', parent=door, behind=dd, label='Rinse aid dispenser', group='Door')
    rin.box((.085, -.2565, .505), (.078, .014, .125), 'mid_pl', .006, 4)
    rin.cyl((.085, -.2475, .512), .026, .010, 'grey_pl', 'y', .002)
    rin.box((.085, -.241, .512), (.040, .007, .008), 'grey_pl', .002)
    rin.text('RINSE AID', (.085, -.2492, .463), .009, 'print_g', face='+y')

    g = Node('part_door_gasket', behind=dd, label='Door seal', group='Tub')
    g.tube(round_corners([(-.2795, -.264, .125), (-.2795, -.264, .838), (.2795, -.264, .838),
                          (.2795, -.264, .125)], .03, 8), .0062, 'rubber', 12)

    zf = .1235
    lo = Node('part_lower_spray_arm', behind=dd, label='Lower spray arm', group='Tub')
    spray_arm(lo, (0, .02, .172), .46, 14)
    up = Node('part_upper_spray_arm', behind=dd, label='Upper spray arm', group='Tub')
    spray_arm(up, (0, .02, .462), .42, -52)
    pipe = Node('body_feed_pipe')
    pipe.cyl((0, .02, .145), .017, .042, 'grey_pl')
    pipe.tube(round_corners([(0, .286, .13), (0, .286, .486), (0, .02, .486)], .03), .011, 'grey_pl', 16)
    pipe.cyl((0, .02, .478), .013, .022, 'grey_pl')

    f = Node('part_filter', behind=dd, label='Filter', group='Tub')
    fc = (.0, -.135)
    f.cyl((*fc, zf + .004), .088, .004, 'screen', bevel=.001, segs=72)
    f.lathe([(.084, 0), (.091, 0), (.091, .009), (.084, .009)], (*fc, zf), 'steel_in', 'z', 72, True)
    f.cyl((*fc, zf + .022), .036, .034, 'screen', bevel=.001, segs=56)
    f.lathe([(0, .050), (.030, .050), (.041, .046), (.041, .034), (.036, .034)], (*fc, zf), 'grey_pl', 'z', 56)
    f.box((*fc, zf + .056), (.054, .010, .016), 'grey_pl', .004)

    lr = Node('cover_lower_rack', (0, 0, .172), label='Lower rack', open=('slide', 'y', -.46))
    wire_basket(lr, 0, .01, .205, .505, .485, .135, 'coat_wire', 13, 12)
    for x in (-.17, -.105, .03, .095):
        for i in range(13):
            y = -.20 + i * .034
            lr.tube([(x, y, .207), (x, y + .012, .292)], .0019, 'coat_wire', 6)
    for sx in (-1, 1):
        for y in (-.18, .19):
            lr.cyl((sx * .2585, y, .172), .019, .010, 'grey_pl', 'x', .002, 28)
            lr.tube([(sx * .254, y, .172), (sx * .2525, y, .206)], .003, 'grey_pl', 8)
    lr.openbox((.195, .01, .275), (.085, .235, .12), .003, 'grey_pl', '+z', .008, 3)
    ur = Node('cover_upper_rack', (0, 0, .52), label='Upper rack', open=('slide', 'y', -.40))
    wire_basket(ur, 0, .01, .520, .505, .485, .105, 'coat_wire', 13, 12)
    for x in (-.15, .0, .15):
        for i in range(12):
            y = -.19 + i * .034
            ur.tube([(x, y, .522), (x + .012, y, .582)], .0019, 'coat_wire', 6)
    ur.box((0, -.238, .627), (.16, .012, .016), 'grey_pl', .004)

    lo.behind, f.behind, up.behind = [door, lr], [door, lr], [door, ur]
    toe = Node('cover_toe_panel', (0, -.235, .055), label='Toe panel', open=('slide', 'y', -.22))
    toe.box((0, -.235, .055), (.594, .012, .100), 'black_pl', .003)
    for s in (-1, 1):
        toe.cyl((s * .24, -.2425, .055), .005, .003, 'steel_in', 'y', .0008, 20)
    pump = Node('part_drain_pump', label='Drain pump', group='Plumbing (back)')
    pump.cyl((.13, .325, .085), .036, .034, 'grey_pl', 'y', .004)
    pump.cyl((.13, .352, .085), .024, .024, 'black_pl', 'y', .003)
    pump.cyl((.13, .335, .132), .012, .03, 'grey_pl', 'z', .002)
    dh = Node('part_drain_hose', label='Drain hose', group='Plumbing (back)')
    dh.bellows([(.13, .335, .145), (.13, .336, .24), (.13, .337, .50), (.17, .338, .70), (.225, .338, .60),
                (.23, .338, .30), (.23, .338, .03)], .0115, 'mid_pl', .16, .006, 14)
    wl = Node('part_water_line', label='Water supply line', group='Plumbing (back)')
    wl.cyl((-.19, .325, .085), .012, .034, 'brass', 'y', .002, 6)
    wl.tube(smooth_path([(-.19, .335, .085), (-.19, .35, .10), (-.195, .352, .25), (-.23, .35, .34),
                         (-.265, .35, .25), (-.265, .35, .03)], 12), .0068, 'braid', 14)
    return 'dishwasher', 'Dishwasher', [
        view('inside', 'Inside', (0, .42, .1), 1.25, 0, 22),
        view('filter', 'Filter and lower arm', (0, .16, .1), .75, 0, 42),
        view('back', 'Plumbing', (0, .35, -.33), 1.2, 180, 8)]


def spray_arm(n, c, L, angle):
    x, y, z = c
    k = len(n.objs)
    for s in (-1, 1):
        n.tube([(x + s * L * t, y, z) for t in (0, .02, .1, .25, .4, .48, .5)], .02, 'mid_pl', 20,
               radii=[.018, .024, .025, .022, .018, .012, .004])
    n.cyl((x, y, z), .034, .030, 'mid_pl', bevel=.006, seg=4)
    n.cyl((x, y, z + .017), .018, .010, 'grey_pl', bevel=.003)
    for s in (-1, 1):
        for i in range(5):
            r = L * (.13 + i * .078)
            n.cyl((x + s * r, y + (.006 if i % 2 else -.006), z + .0095), .0042, .005, 'black_pl',
                  bevel=.0012, segs=16)
    from mathutils import Matrix, Vector
    R = Matrix.Translation(Vector(c)) @ Matrix.Rotation(math.radians(angle), 4, 'Z')
    F = R @ Matrix.Diagonal((1, 1, .52, 1)) @ Matrix.Translation(-Vector(c))
    for i, o in enumerate(n.objs[k:]):
        o.data.transform(F if i < 2 else R @ Matrix.Translation(-Vector(c)))
        o.data.update()


def oven():
    W = .758
    cab = Node('body_cabinet')
    cav = lambda: cutter_box((0, -.08, .505), (.612, .66, .422))
    for s in (-1, 1):
        cab.box((s * (W / 2 - .004), .015, .467), (.008, .62, .875), 'dark_metal', .002)
        for y in (-.24, .28):
            cab.cyl((s * .33, y, .016), .018, .032, 'black_pl', bevel=.003)
    cab.box((0, -.288, .505), (W - .016, .014, .585), 'dark_metal', .002, cuts=[cav()])
    cab.box((0, .322, .467), (W - .016, .006, .866), 'galv', .001)
    cab.box((0, .015, .035), (W - .016, .61, .008), 'galv', .001)
    cavity = Node('body_oven_cavity')
    cavity.openbox((0, -.02, .505), (.632, .55, .442), .010, 'speckle', '-y', .030, 6)
    for s in (-1, 1):
        for k in range(5):
            cavity.tube(round_corners([(s * .302, -.24, .385 + k * .062), (s * .302, .20, .385 + k * .062)], .01),
                        .0045, 'speckle', 8)

    top = Node('part_cooktop', label='Glass cooktop', group='Cooktop')
    top.box((0, .008, .912), (W, .645, .010), 'black_gl', .003, 4)
    for x, y, rr in ((-.19, -.145, (.115, .075)), (.19, -.145, (.105,)), (-.19, .165, (.080,)),
                     (.19, .165, (.092,)), (0, .175, (.055,))):
        for r in rr:
            for q, w in ((r, .0016), (r - .006, .0007)):
                top.lathe([(q, 0), (q + w, 0)], (x, y, .9173), 'print_g', 'z', 96, toward=(x, y, 9))
    trim = Node('body_cooktop_trim')
    trim.box((0, .008, .9015), (W + .002, .650, .013), 'steel', .003)
    trim.box((0, .306, .926), (W, .040, .026), 'steel', .005, cuts=[
        cutter_box((-.26 + i * .040, .296, .930), (.026, .05, .006)) for i in range(14)])

    pan = Node('body_control_panel')
    pan.box((0, -.318, .848), (W, .064, .096), 'steel', .007, 4)
    pan.box((0, -.3508, .848), (.245, .003, .062), 'black_gl', .001)
    pan.text('10:24', (0, -.3527, .858), .024, 'digits')
    for i, t in enumerate(('BAKE', 'BROIL', 'CLEAN', 'TIMER', 'OFF')):
        pan.text(t, (-.088 + i * .044, -.3527, .831), .0078)
    kn = Node('part_control_knobs', label='Control knobs', group='Cooktop')
    for x in (-.31, -.235, -.16, .16, .235, .31):
        kn.lathe([(0, .036), (.0165, .036), (.0190, .034), (.0200, .012), (.0225, .008), (.0230, 0)],
                 (x, -.350, .848), 'steel_in', 'y', 56)
        kn.box((x, -.3868, .857), (.0022, .002, .015), 'black_pl', .0005, 1)
        for a in range(-4, 5):
            t = math.radians(a * 33)
            pan.cyl((x + .031 * math.sin(t), -.3502, .848 + .031 * math.cos(t)), .0010, .001, 'print_g', 'y', 0, 8)

    dc = .505
    door = Node('cover_door', (0, -.300, .218), label='Oven door', open=('rotate', 'x', 86))
    hole = lambda: cutter_box((0, -.32, .485), (.50, .2, .285), .012)
    door.box((0, -.332, dc), (W - .004, .038, .572), 'steel', .007, 4, cuts=[hole()])
    door.box((0, -.306, dc), (W - .05, .016, .54), 'speckle', .006, 3, cuts=[hole()])
    door.box((0, -.3505, .485), (.535, .003, .320), 'dark_glass', .001)
    door.box((0, -.3035, .485), (.505, .003, .290), 'dark_glass', .001)
    for px, pz, sx, sz in ((0, .336, .535, .016), (0, .634, .535, .016), (-.259, .485, .016, .32), (.259, .485, .016, .32)):
        door.box((px, -.3525, pz), (sx, .002, sz), 'black_gl', .0008)
    bar_handle(door, (-.335, -.408, .745), (.335, -.408, .745), .058, .0125)
    D = [door]
    g = Node('part_door_gasket', behind=D, label='Oven door seal', group='Oven')
    g.tube(rrect(0, .505, .648, .458, .036, -.2985), .0068, 'knit', 12, cyclic=True)
    bk = Node('part_bake_element', behind=D, label='Bake element (bottom)', group='Oven')
    heater(bk, .318, .225, .185, 4)
    br = Node('part_broil_element', behind=D, label='Broil element (top)', group='Oven')
    heater(br, .694, .225, .185, 5)
    racks = Node('part_oven_racks', behind=D, label='Oven racks', group='Oven')
    for z in (.456, .580):
        racks.tube([(p[0], p[2] - .02, z) for p in rrect(0, 0, .586, .43, .02, 0, 4)], .0032, 'wire', 9, cyclic=True)
        for i in range(21):
            x = -.27 + i * .027
            racks.tube([(x, -.232, z), (x, .192, z)], .0019, 'wire', 6)
        for y in (-.12, .08):
            racks.tube([(-.292, y, z - .004), (.292, y, z - .004)], .0028, 'wire', 8)
    fan = Node('part_convection_fan', behind=D, label='Convection fan', group='Oven')
    fc = (0, .232, .515)
    fan.lathe([(.098, .010), (.101, .010), (.104, 0), (.098, 0)], fc, 'steel_in', 'y', 72, True)
    for r in (.030, .047, .064, .081):
        fan.lathe([(r, .010), (r + .0045, .012), (r + .009, .010), (r + .0045, .008)], fc, 'steel_in', 'y', 64, True)
    fan.cyl((0, .222, .515), .021, .005, 'steel_in', 'y', .001)
    for k in range(4):
        fan.box((0, .2235, .515), (.196, .003, .006), 'steel_in', .001, 1)
        fan.spin(k, math.pi / 4, fc)
    for k in range(8):
        fan.box((0, .237, .562), (.003, .012, .062), 'dark_metal', .001, 1)
        fan.spin(k, math.pi / 4, fc)
    lamp = Node('part_oven_light', behind=D, label='Oven light', group='Oven')
    lamp.lathe([(0, .020), (.018, .018), (.029, .010), (.033, .002)], (-.215, .238, .645), 'lamp', 'y', 48)
    lamp.lathe([(.031, .000), (.031, .008), (.039, .006), (.040, .0)], (-.215, .238, .645), 'chrome', 'y', 48, True)
    sen = Node('part_temperature_sensor', behind=D, label='Temperature sensor', group='Oven')
    sen.box((.215, .2425, .655), (.050, .003, .022), 'steel_in', .001)
    sen.tube([(.215, .243, .655), (.215, .115, .655), (.215, .105, .655)], .0032, 'steel_in', 14, radii=[.0032, .0032, .0015])
    for s in (-1, 1):
        sen.cyl((.215 + s * .018, .240, .655), .0035, .003, 'chrome', 'y', .0008, 16)

    dr = Node('cover_storage_drawer', (0, -.30, .12), label='Storage drawer', open=('slide', 'y', -.36))
    dr.box((0, -.330, .124), (W - .004, .040, .168), 'steel', .007, 4)
    dr.openbox((0, -.03, .125), (.66, .56, .11), .003, 'dark_metal', '+z', .01, 3)
    cord = Node('part_power_cord', label='Power cord', group='Back')
    cord.box((.18, .333, .20), (.10, .022, .07), 'galv', .003)
    cord.tube(smooth_path([(.18, .345, .175), (.18, .372, .13), (.16, .385, .06), (.06, .385, .018),
                           (-.08, .385, .018), (-.17, .385, .035)], 12), .0092, 'black_pl', 14)
    cord.box((-.205, .385, .038), (.075, .045, .055), 'black_pl', .008)
    for z, w in ((.050, .003), (.026, .003)):
        for y in (.374, .396):
            cord.box((-.252, y, z), (.024, w, .012), 'brass', .0008, 1)
    return 'oven', 'Oven and range', [
        view('cooktop', 'Cooktop', (0, .9, 0), 1.1, 0, 55),
        view('inside', 'Inside the oven', (0, .5, .1), 1.2, 0, 14),
        view('back', 'Back', (0, .4, -.33), 1.4, 180, 10)]


def heater(n, z, hw, hd, loops):
    pts = [(-.045, .235, z)]
    xs = [-hw + 2 * hw * i / (2 * loops - 1) for i in range(2 * loops)]
    pts += [(-.045, .205, z), (xs[0], .205, z)]
    for i, x in enumerate(xs):
        near, far = -.21, .165
        if i == 0:
            pts.append((x, near, z))
        else:
            pts += [(x, near, z), (x, far, z)] if i % 2 else [(x, far, z), (x, near, z)]
    pts += [(xs[-1], .205, z), (.045, .205, z), (.045, .235, z)]
    # Enter and leave at the back wall without crossing the loops.
    clean = [pts[0]]
    for p in pts[1:]:
        if math.dist(p, clean[-1]) > .004:
            clean.append(p)
    n.tube(round_corners(clean, .017, 6), .0042, 'element', 12)
    for s in (-1, 1):
        n.cyl((s * .045, .240, z), .009, .012, 'chrome', 'y', .001, 24)
    for y in (-.14, .10):
        n.box((0, y, z - .006), (2 * hw + .01, .008, .002), 'wire', .0005, 1)
