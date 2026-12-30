"""Front-loading washer and matching dryer. Generic designs, no real brand."""
import math

from kit import Node, cutter_box, cutter_cyl, smooth_path
from kitchen import view

W, H, YF, YB = .686, .985, -.375, .375
PORT = (0, .530)


def cabinet(port_r, access=False):
    cab = Node('body_cabinet')
    d = YB - YF
    for s in (-1, 1):
        cab.box((s * (W / 2 - .004), 0, .505), (.008, d, .935), 'enamel', .003)
    cab.box((0, 0, H - .009), (W, d + .004, .020), 'enamel', .007, 4)
    cab.box((0, YB - .004, .505), (W - .018, .006, .925), 'galv', .001)
    cuts = [cutter_cyl((PORT[0], YF, PORT[1]), port_r, .2)]
    if access:
        cuts.append(cutter_box((.225, YF, .125), (.150, .2, .105), .004, 2))
    cab.box((0, YF + .008, .4425), (W, .016, .810), 'enamel', .006, 4, cuts=cuts)
    cab.box((0, YF + .02, .505), (W - .05, .004, .90), 'galv', 0, cuts=[
        cutter_cyl((PORT[0], YF, PORT[1]), port_r, .2)] + ([cutter_box((.225, YF, .125), (.15, .2, .105))] if access else []))
    cab.box((0, 0, .045), (W - .02, d - .02, .008), 'galv', .001)
    return cab


def feet():
    f = Node('part_leveling_feet', label='Leveling feet', group='Cabinet')
    for x in (-.285, .285):
        for y in (-.31, .31):
            f.cyl((x, y, .008), .025, .016, 'rubber_bk', bevel=.004, seg=3)
            f.cyl((x, y, .030), .008, .040, 'galv', bevel=.001, segs=20)
            f.cyl((x, y, .020), .014, .008, 'galv', bevel=.001, segs=6)


def controls(x0, labels, big):
    """Black glass control strip with a dial and a display."""
    p = Node('body_control_panel')
    z = .912
    p.box((0, YF + .004, z), (W, .032, .118), 'enamel', .007, 4)
    c, w = (x0 + W / 2 - .012) / 2, W / 2 - .012 - x0
    p.box((c, YF - .0130, z), (w, .003, .088), 'black_gl', .001)
    kx = x0 + .085
    p.lathe([(0, .030), (.026, .030), (.0305, .027), (.0320, .006), (.0350, .003), (.0350, 0)],
            (kx, YF - .0145, z), 'chrome', 'y', 72)
    p.lathe([(0, .0308), (.0225, .0308)], (kx, YF - .0145, z), 'grey_pl', 'y', 48, toward=(kx, -9, z))
    p.box((kx, YF - .0458, z + .017), (.002, .001, .009), 'print_w', 0)
    for i, t in enumerate(labels):
        right = i >= len(labels) / 2
        p.text(t, (kx + (.044 if right else -.044), YF - .0150,
                   z + .030 - (i % (len(labels) // 2)) * .020 * (1 if right else 1)), .0078,
               align='LEFT' if right else 'RIGHT')
    dx = kx + .165
    p.text(big, (dx, YF - .0150, z + .013), .036, 'digits')
    for i, t in enumerate(('TEMP', 'TIME', 'START')):
        p.text(t, (dx - .045 + i * .048, YF - .0150, z - .026), .0085)


def door(window_tint, r=.232):
    c = (PORT[0], YF, PORT[1])
    d = Node('cover_door', (-r - .012, YF - .010, PORT[1]), label='Door', open=('rotate', 'z', -125))
    d.lathe([(.168, .036), (.176, .043), (.196, .046), (.218, .041), (.229, .028), (.232, .010), (.230, .001),
             (.200, -.004), (.168, .004)], c, 'chrome', 'y', 128, True)
    d.lathe([(.150, .040), (.169, .040), (.176, .0435), (.169, .036), (.150, .030)], c, 'black_gl', 'y', 128, True)
    d.lathe([(0, .047), (.06, .046), (.12, .0425), (.158, .036)], c, window_tint, 'y', 96)
    return d, c


def drum(n, mat_back='steel_in', r=.262, depth=.44, y0=-.265):
    c = (0, 0, PORT[1])
    f, b = -y0, -(y0 + depth)
    mid = (0, y0 + depth / 2, PORT[1])
    n.lathe([(.225, f + .006), (.232, f + .010), (.246, f + .004), (r, f - .014), (r, b + .02)], c, 'drum', 'y', 128, toward=mid)
    n.lathe([(r, b + .02), (r - .012, b), (.215, b), (.209, b + .005), (.201, b + .005), (.195, b), (.150, b),
             (.138, b + .010), (.095, b + .014), (.089, b + .019), (.081, b + .019), (.075, b + .014),
             (.050, b + .016), (.042, b + .024), (0, b + .026)],
            c, mat_back, 'y', 128, toward=mid)
    for k in range(3):
        n.box((0, (y0 + y0 + depth) / 2 + .005, PORT[1] - r + .018), (.050, depth - .09, .048), 'mid_pl', .018, 5)
        n.spin(k, 2 * math.pi / 3, (0, 0, PORT[1]))


def washer():
    cabinet(.212, access=True)
    feet()
    controls(-.105, ['NORMAL', 'HEAVY', 'DELICATE', 'QUICK', 'RINSE', 'TUB CLEAN'], '0:48')
    d, c = door('dark_glass')
    d.lathe([(.150, .030), (.148, .000), (.140, -.045), (.120, -.082), (.080, -.100), (0, -.106)], c, 'glass', 'y', 96)
    d.lathe([(.168, .004), (.150, .030), (.146, .030), (.160, .0)], c, 'grey_pl', 'y', 96, True)
    d.box((.205, YF - .030, PORT[1]), (.016, .030, .085), 'grey_pl', .005)
    D = [d]
    dr = Node('part_drum', behind=D, label='Drum (tub)', group='Wash')
    drum(dr)
    tub = Node('body_outer_tub')
    tub.lathe([(.226, .292), (.29, .285), (.300, .26), (.300, -.21), (.28, -.235), (0, -.235)], (0, 0, PORT[1]),
              'grey_pl', 'y', 72)
    g = Node('part_door_gasket', behind=D, label='Door seal (gasket)', group='Wash')
    g.lathe([(.214, .372), (.219, .382), (.213, .388), (.203, .383), (.197, .368), (.186, .360), (.176, .362),
             (.172, .354), (.178, .344), (.194, .340), (.203, .330), (.196, .318), (.188, .306), (.194, .294),
             (.210, .284), (.226, .280), (.232, .290), (.216, .298), (.210, .310), (.216, .330), (.214, .350)],
            (0, 0, PORT[1]), 'rubber', 'y', 128, True)

    dd = Node('part_detergent_drawer', label='Detergent drawer', group='Wash')
    dd.box((-.224, YF - .0135, .912), (.222, .010, .094), 'enamel', .005, 4)
    dd.box((-.224, YF - .0205, .884), (.150, .006, .014), 'mid_pl', .003)
    dd.openbox((-.224, YF + .11, .915), (.200, .22, .060), .003, 'mid_pl', '+z', .006, 3)
    dd.box((-.224, YF + .11, .912), (.003, .21, .05), 'mid_pl', .001)

    ap = Node('cover_filter_door', (.225, YF - .002, .075), label='Pump filter door', open=('rotate', 'x', 100))
    ap.box((.225, YF + .003, .125), (.147, .009, .102), 'enamel', .003, 3)
    ap.box((.225, YF - .0025, .166), (.040, .004, .008), 'mid_pl', .0015)
    well = Node('body_filter_well')
    well.openbox((.225, YF + .052, .125), (.156, .085, .111), .003, 'grey_pl', '-y', .004, 2)
    pf = Node('part_drain_pump_filter', behind=[ap], label='Drain pump filter', group='Drain')
    fc = (.243, YF + .060, .122)
    pf.cyl(fc, .034, .035, 'white_pl', 'y', .003, 56)
    pf.lathe([(0, .028), (.026, .028), (.031, .025), (.031, .014), (.034, .014)], fc, 'white_pl', 'y', 56)
    for k in range(20):
        pf.box((fc[0], fc[1] - .021, fc[2] + .0315), (.003, .012, .003), 'white_pl', .0008, 1)
        pf.spin(k, 2 * math.pi / 20, fc)
    pf.box((fc[0], fc[1] - .034, fc[2]), (.046, .016, .010), 'white_pl', .003)
    et = Node('body_emergency_drain_tube')
    et.tube(smooth_path([(.170, YF + .085, .105), (.170, YF + .035, .100), (.172, YF + .026, .12), (.172, YF + .026, .150)], 8),
            .006, 'black_pl', 12)
    et.cyl((.172, YF + .026, .154), .0075, .016, 'mid_pl', bevel=.002, segs=20)

    inl = Node('part_inlet_hoses', label='Hot and cold water hoses', group='Back')
    for x, col, q in ((-.20, 'red', .02), (-.12, 'blue', -.02)):
        inl.cyl((x, YB + .012, .885), .0155, .030, col, 'y', .002, 28)
        inl.cyl((x, YB + .032, .885), .0165, .018, 'steel_in', 'y', .002, 8)
        inl.tube(smooth_path([(x, YB + .038, .885), (x, YB + .066, .876), (x - q * .5, YB + .074, .82),
                              (x - q, YB + .060, .60), (x - q * 1.2, YB + .058, .36), (x - q, YB + .058, .12)], 14),
                 .0098, 'braid', 16)
        inl.cyl((x - q, YB + .058, .108), .0165, .026, 'steel_in', 'z', .002, 8)
    dh = Node('part_drain_hose', label='Drain hose', group='Back')
    dh.bellows([(.20, YB - .002, .16), (.20, YB + .040, .17), (.205, YB + .045, .32), (.21, YB + .045, .60),
                (.215, YB + .045, .82), (.25, YB + .045, .885), (.285, YB + .045, .82), (.29, YB + .045, .52),
                (.29, YB + .045, .30)], .0145, 'mid_pl', .16, .0068, 16)
    back = Node('body_back_details')
    back.box((0, YB + .001, .47), (.40, .006, .50), 'galv', .002)
    for x in (-.17, .17):
        for z in (.25, .69):
            back.cyl((x, YB + .005, z), .006, .003, 'steel_in', 'y', .001, 6)
    back.tube(smooth_path([(.05, YB, .80), (.05, YB + .03, .78), (.055, YB + .04, .50), (.06, YB + .04, .10)], 10),
              .0045, 'black_pl', 10)
    return 'washer', 'Washing machine', [
        view('door', 'Door and drum', (0, .53, .35), 1.0, 12, 8),
        view('filter', 'Drain pump filter', (.225, .125, .37), .55, 0, 14),
        view('back', 'Hoses', (0, .55, -.38), 1.4, 180, 10)]


def dryer():
    cabinet(.212)
    feet()
    controls(-.315, ['NORMAL', 'HEAVY', 'DELICATE', 'TOWELS', 'BEDDING', 'AIR ONLY'], '0:52')
    d, c = door('dark_glass')
    d.lathe([(.168, .004), (.160, -.006), (.150, -.030), (.142, -.034), (.138, .028), (.150, .030)], c, 'grey_pl', 'y', 96, True)
    d.lathe([(0, -.030), (.10, -.030), (.142, -.032)], c, 'glass', 'y', 96)
    d.box((.205, YF - .030, PORT[1]), (.016, .030, .085), 'grey_pl', .005)
    D = [d]
    dr = Node('part_drum', behind=D, label='Drum', group='Drying')
    drum(dr, r=.285, depth=.56)
    fr = Node('body_bulkhead')
    fr.lathe([(.212, .372), (.200, .366), (.196, .350), (.196, .285), (.232, .272), (.300, .270), (.312, .28), (.312, .34)],
             (0, 0, PORT[1]), 'white_pl', 'y', 128, toward=(0, -.33, PORT[1]))
    g = Node('part_door_gasket', behind=D, label='Door seal', group='Drying')
    g.lathe([(.199, .371), (.207, .380), (.217, .380), (.222, .3755), (.212, .371)], (0, 0, PORT[1]), 'rubber', 'y', 128, True)
    # The lint screen slides into the lip at the bottom of the door opening.
    z = PORT[1] - .176
    ls = Node('part_lint_screen', behind=D, label='Lint screen', group='Airflow')
    ls.box((0, -.330, z), (.185, .050, .014), 'mid_pl', .005, 4)
    ls.box((0, -.330, z + .010), (.070, .012, .014), 'mid_pl', .005, 3)
    for s in (-1, 1):
        ls.box((s * .046, -.330, z + .0075), (.070, .030, .003), 'screen', .001, 1)
    ls.box((0, -.330, z - .085), (.160, .010, .155), 'screen', .002)
    ho = Node('body_lint_housing')
    ho.box((0, -.330, z - .004), (.235, .075, .012), 'white_pl', .004, 3,
           cuts=[cutter_box((0, -.330, z), (.189, .054, .05), .004, 2)])
    ms = Node('part_moisture_sensor', behind=D, label='Moisture sensor bars', group='Drying')
    for y in (-.334, -.314):
        ms.tube([(.1945 * math.sin(a), y, PORT[1] - .1945 * math.cos(a))
                 for a in [math.radians(36 + i * 2) for i in range(17)]], .0042, 'chrome', 10)
    ex = Node('part_exhaust_duct', label='Exhaust duct', group='Airflow')
    ex.bellows([(0, YB + .035, .115), (0, YB + .075, .125), (.0, YB + .098, .20), (.0, YB + .100, .34),
                (.0, YB + .115, .44), (.0, YB + .165, .485)], .0535, 'foil', .10, .012, 40)
    ex.lathe([(.0535, -.008), (.0565, -.008), (.0565, .008), (.0535, .008)], (0, YB + .036, .115), 'steel_in', 'y', 56, True)
    ex.cyl((.0, YB + .178, .496), .0515, .040, 'galv', 'y', .002, 56)
    ex.box((.0, YB + .036, .176), (.018, .014, .012), 'steel_in', .002)
    back = Node('body_back_details')
    back.lathe([(.049, 0), (.051, 0), (.051, .045), (.049, .045)], (0, YB + .045, .115), 'galv', 'y', 56, True)
    back.box((0, YB + .001, .60), (.44, .006, .42), 'galv', .002)
    for x in (-.19, .19):
        for zz in (.42, .78):
            back.cyl((x, YB + .005, zz), .006, .003, 'steel_in', 'y', .001, 6)
    cord = Node('part_power_cord', label='Power cord', group='Back')
    cord.box((-.24, YB + .010, .30), (.085, .024, .075), 'galv', .003)
    cord.tube(smooth_path([(-.24, YB + .022, .27), (-.24, YB + .050, .22), (-.24, YB + .060, .10), (-.21, YB + .060, .022),
                           (-.16, YB + .060, .018)], 12), .0088, 'black_pl', 14)
    cord.box((-.130, YB + .060, .030), (.070, .044, .052), 'black_pl', .008)
    for y in (-.011, .011):
        cord.box((-.086, YB + .060 + y, .036), (.022, .003, .012), 'brass', .0008, 1)
    return 'dryer', 'Dryer', [
        view('door', 'Door and lint screen', (0, .5, .35), 1.0, 0, 22),
        view('back', 'Exhaust duct', (0, .4, -.42), 1.4, 200, 12)]
