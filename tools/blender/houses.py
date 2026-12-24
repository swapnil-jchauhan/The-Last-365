"""Pinehollow's homes: the thirteen designs from the House Design Atlas, rebuilt in detail. Front faces -Y."""
from arch import Arch, door, garage, roles, win
from core import collection

F = 0.55          # floor height above the ground
H1 = 2.75         # storey height


def _start(M, seed):
    return Arch(M, seed)


def cedar_lodge(M):
    b = _start(M, 1); x, y = 5.5, 5.0; z = F + H1
    b.body(-x, -y, x, y, F, z, {"S": [win(-3.3, F + .75, 1.7, 1.45, 2, shut=True), door(0, F), win(3.3, F + .75, 1.7, 1.45, 2, shut=True, lit=True)],
                               "N": [win(-3.2, F + .9, 1.1, 1.2), door(1.2, F, 1.6), win(3.6, F + .9, 1.1, 1.2, lit=True)], "E": [win(-2.2, F + .8, 1.1, 1.4), win(1.6, F + .8, 1.1, 1.4)], "W": [win(-1.8, F + .8, 1.1, 1.4), win(2.2, F + .8, 1.1, 1.4)]}, base=.8)
    top = b.gable(-x, -y, x, y, z, .78, .65, "y")
    b.porch(-1.9, 1.9, 2.2, F, 2.45, -y, 2, "gable", True, 0, rise=.85)
    b.chimney(3.2, 1.8, z, top + .5); b.fittings(-x, -y, x, y, F, z)
    return b, (5.5, 5.0, 2.2)


def canal_house(M):
    b = _start(M, 2); x, y = 4.5, 5.5; z = F + H1; z2 = z + H1
    b.body(-x, -y, x, y, F, z, {"S": [win(-2.7, F + .6, 1.5, 1.7, 2), door(0, F), win(2.7, F + .6, 1.5, 1.7, 2, lit=True)], "N": [win(-2.4, F + .9, 1.2, 1.2), door(.6, F), win(2.8, F + .9, 1.0, 1.2)], "E": [win(-2, F + .8, 1.1, 1.4)], "W": [win(2, F + .8, 1.1, 1.4), win(-2, F + .8, 1.1, 1.4)]}, base=.8, mat=M["brick"])
    b.body(-x, -y, x, y, z, z2, {"S": [win(-2.7, z + .7, 1.3, 1.6, 2, lit=True), door(0, z + .02, 1.5), win(2.7, z + .7, 1.3, 1.6, 2)], "N": [win(-2.4, z + .9, 1.1, 1.3), win(2.4, z + .9, 1.1, 1.3)], "E": [win(-2, z + .8, 1.0, 1.4), win(2.4, z + .8, 1.0, 1.4)], "W": [win(2, z + .8, 1.0, 1.4)]})
    b.gable(-x, -y, x, y, z2, .62, .5, "x"); b.chimney(-2.6, 1.5, z2, z2 + 3.3)
    b.porch(-3.6, 3.6, 1.9, F, 2.55, -y, 4, None, True, 0)
    b.box(-3.7, -y - 2.0, z - .25, 3.7, -y, z, M["trim"]); b.box(-3.65, -y - 1.95, z, 3.65, -y, z + .03, M["wood"])
    b.rail((-3.6, -y - 1.86), (3.6, -y - 1.86), z + .03); b.rail((-3.6, -y - 1.86), (-3.6, -y), z + .03); b.rail((3.6, -y - 1.86), (3.6, -y), z + .03)
    b.fittings(-x, -y, x, y, F, z2)
    return b, (4.5, 5.5, 1.9)


def glasshouse(M):
    b = _start(M, 3); x, y = 7.5, 4.0; z = F + 2.9
    b.body(-x, -y, x, y, F, z, {"S": [win(-4.6, F + .3, 3.8, 2.1, 3, (0, 0), False), door(-1.2, F, 1.1), win(3.4, F + .3, 5.0, 2.1, 4, (0, 0), False, lit=True)], "N": [win(-4, F + 1, 2.2, 1.2, 2, (0, 0), False), door(0, F, 1.7), win(4, F + .4, 3.0, 2.0, 2, (0, 0), False)], "E": [win(0, F + .5, 2.4, 1.9, 2, (0, 0), False)], "W": [win(0, F + 1.3, 2.6, .8, 2, (0, 0), False)]}, base=.8, corners=False)
    b.box(-x - .7, -y - .7, z, x + .7, y + .7, z + .28, M["trim"]); b.box(-x - .5, -y - .5, z + .28, x + .5, y + .5, z + .34, M["metal"])
    b.body(-1.0, -y + 1.2, 6.0, y - .4, z + .3, z + 2.7, {"S": [win(2.5, z + .9, 4.6, 1.3, 3, (0, 0), False)], "N": [win(-2.5, z + .9, 2.4, 1.2, 2, (0, 0), False)], "E": [win(.4, z + .9, 1.6, 1.3, 1, (0, 0), False, lit=True)]}, mat=M["wall2"], corners=False, skirt=False)
    b.box(-1.5, -y + .7, z + 2.7, 6.5, y + .1, z + 2.92, M["trim"])
    b.deck(-x, -y - 2.4, 2.0, -y, F); b.steps(-1.2, -y - 2.4, F, 2.2)
    b.box(-x, -y - 2.5, z - .32, 2.2, -y, z - .16, M["trim"])
    for px in (-x + .2, -3.0, 1.9):
        b.post(px, -y - 2.25, F, z - .32, .12, False)
    b.fittings(-x, -y, x, y, F, z)
    return b, (7.5, 4.0, 2.5)


def _gambrel(b, x, y, z, k=.42, low=2.0, up=.95, over=.4):
    """Barn-shaped roof, ridge along x, closed at both ends."""
    M = b.M
    prof = [(-y - over, z - .35), (-y * (1 - k), z + low), (0, z + low + up), (y * (1 - k), z + low), (y + over, z - .35)]
    for (y0, z0), (y1, z1) in zip(prof, prof[1:]):
        t = .13
        import math
        n = math.hypot(y1 - y0, z1 - z0); ny, nz = -(z1 - z0) / n * t, (y1 - y0) / n * t
        a, c = -x - over, x + over
        b.poly([(a, y0 + ny, z0 + nz), (c, y0 + ny, z0 + nz), (c, y1 + ny, z1 + nz), (a, y1 + ny, z1 + nz)], M["roof"], [(a, 0), (c, 0), (c, n), (a, n)])
        b.poly([(a, y0, z0), (a, y1, z1), (c, y1, z1), (c, y0, z0)], M["trim"])
        for e in (a, c):
            b.beam((e, y0 + ny * .5, z0 + nz * .5), (e, y1 + ny * .5, z1 + nz * .5), .06, M["trim"], .26)
    b.eaves(-x - over, x + over, -y - over, z - .33, -1, spouts=False); b.eaves(-x - over, x + over, y + over, z - .33, 1, spouts=False)
    pts = [(-y, z), (y, z), (y * (1 - k), z + low - .02), (0, z + low + up - .02), (-y * (1 - k), z + low - .02)]
    b.poly([(x, p, q) for p, q in pts], M["wall"]); b.poly([(-x, p, q) for p, q in pts][::-1], M["wall"])
    for s in ("E", "W"):
        W = b.wall(s, x)
        b._win(b.wall(s, x + .17), win(0, z + .55, 1.1, 1.25, lit=s == "W"), .16)
    return z + low + up


def hayloft(M):
    b = _start(M, 4); x, y = 5.0, 5.5; z = F + H1
    b.body(-x, -y, x, y, F, z, {"S": [win(-3.1, F + .75, 1.4, 1.45, 2, shut=True, lit=True), door(0, F), win(3.1, F + .75, 1.4, 1.45, 2, shut=True)], "N": [win(-3, F + .9, 1.1, 1.2), door(0, F), win(3, F + .9, 1.1, 1.2)], "E": [win(-2.4, F + .8, 1.1, 1.4), win(2.4, F + .8, 1.1, 1.4)], "W": [win(0, F + .8, 1.8, 1.4, 2)]}, base=.8)
    top = _gambrel(b, x, y, z)
    for s in (-1, 1):
        b.dormer(s * 2.5, -y + .25, z + .25, 1.8, 1.45, 2.6, .8, lit=s > 0)
    b.porch(-1.7, 1.7, 1.9, F, 2.4, -y, 2, "gable", True, 0, rise=.7); b.chimney(3.4, 1.2, z + 1.6, top + .7); b.fittings(-x, -y, x, y, F, z)
    return b, (5.0, 5.5, 1.9)


def veranda(M):
    b = _start(M, 5); x, y = 7.0, 4.5; z = F + H1
    b.body(-x, -y, x, y, F, z, {"S": [win(-4.9, F + .6, 1.6, 1.65, 2, shut=True), win(-2.1, F + .6, 1.0, 1.65), door(.4, F, 1.0), win(4.2, F + .6, 2.2, 1.65, 3, lit=True)], "N": [win(-4, F + .9, 1.2, 1.2), door(0, F), win(4, F + .9, 1.6, 1.2, 2)], "E": [win(0, F + .8, 1.8, 1.4, 2)], "W": [win(-1.8, F + .8, 1.1, 1.4), win(1.8, F + .8, 1.1, 1.4)]}, base=.8)
    top = b.hip(-x, -y, x, y, z, .55, .55)
    b.porch(-x, x, 2.3, F, 2.45, -y, 6, "shed", True, .4, rise=.62); b.chimney(-3.0, 1.0, z + .6, top + .7); b.fittings(-x, -y, x, y, F, z)
    return b, (7.0, 4.5, 2.3)


def lantern(M):
    b = _start(M, 6); x = 5.5; z = F + H1
    b.body(-x, -x, x, x, F, z, {"S": [win(-3.3, F + .75, 1.7, 1.45, 2), door(0, F), win(3.3, F + .75, 1.7, 1.45, 2, lit=True)], "N": [win(-3.2, F + .9, 1.1, 1.2), door(0, F, 1.5), win(3.2, F + .9, 1.1, 1.2)], "E": [win(-2.5, F + .8, 1.1, 1.4), win(2.5, F + .8, 1.1, 1.4)], "W": [win(-2.5, F + .8, 1.1, 1.4), win(2.5, F + .8, 1.1, 1.4, lit=True)]}, base=.8)
    b.hip(-x, -x, x, x, z, .52, .55); q = z + 1.9
    ws = [win(0, q + .55, 1.9, .85, 2, (1, 0), False, lit=True)]
    b.body(-1.4, -1.4, 1.4, 1.4, q - .6, q + 1.6, {s: ws for s in "SNEW"}, skirt=False); b.hip(-1.4, -1.4, 1.4, 1.4, q + 1.6, .75, .35)
    b.porch(-1.8, 1.8, 2.0, F, 2.4, -x, 2, "hip", True, 0, rise=.6); b.fittings(-x, -x, x, x, F, z)
    return b, (5.5, 5.5, 2.0)


def carriage_house(M):
    b = _start(M, 7); x, y = 5.0, 4.5; z = F + H1
    b.body(-x, -y, x, y, F, z, {"S": [win(-2.9, F + .75, 2.0, 1.45, 2, shut=True, lit=True), door(.2, F), win(3.0, F + .75, 1.7, 1.45, 2, shut=True)], "N": [win(-3, F + .9, 1.1, 1.2), door(0, F), win(3, F + .9, 1.6, 1.2, 2)], "E": [win(0, F + .8, 1.1, 1.4)]}, base=.8)
    top = b.gable(-x, -y, x, y, z, .62, .5, "x")
    b.push((-x - 2.1, .6, 0)); b.body(-2.1, -3.4, 2.1, 3.3, .12, 2.85, {"S": [garage(0, .12, 3.0, 2.25)], "W": [win(0, 1.2, 1.0, 1.0)], "N": [door(.8, .12)]}, base=.3); b.gable(-2.1, -3.4, 2.1, 3.3, 2.85, .78, .4, "y"); b.pop()
    b.deck(-1.3, -y - 1.6, 1.7, -y, F); b.steps(.2, -y - 1.6, F, 1.8); b.gable(-1.1, -y - 1.4, 1.5, -y + 1, F + 2.5, .6, .25, "y", vent=False, gutters=False)
    for px in (-1.0, 1.4):
        b.post(px, -y - 1.3, F, F + 2.5)
    b.chimney(3.4, .8, z + .8, top + .6); b.fittings(-x, -y, x, y, F, z)
    return b, (9.2, 4.5, 1.6)


def sunroom(M):
    b = _start(M, 8); x, y = 6.5, 4.0; z = F + H1
    b.body(-x, -y, x, y, F, z, {"S": [win(-4.0, F + .6, 2.4, 1.65, 3, lit=True), door(-.6, F)], "N": [win(-4, F + .9, 1.2, 1.2), door(0, F, 1.5), win(4, F + .9, 1.2, 1.2)], "E": [win(1.8, F + .8, 1.1, 1.4)], "W": [win(-1.6, F + .8, 1.1, 1.4), win(1.6, F + .8, 1.1, 1.4)]}, base=.8)
    top = b.gable(-x, -y, x, y, z, .66, .5, "x")
    pane = lambda n, w, u=0: win(u, F + .55, w, 1.75, n, (0, 1), False)
    b.push((4.0, -y - 1.5, 0)); b.body(-2.4, -1.5, 2.4, 1.5, F, F + 2.5, {"S": [pane(5, 4.5)], "E": [pane(3, 2.6)], "W": [pane(3, 2.6)]}, mat=M["trim"], base=.8, skip="N"); b.shed(-2.4, -1.5, 2.4, 1.5, F + 2.5, F + 3.35, .25, mat=M["metal"]); b.pop()
    b.deck(-2.0, -y - 1.5, 1.4, -y, F); b.steps(-.6, -y - 1.5, F, 1.6); b.shed(-1.9, -y - 1.4, .8, -y, F + 2.45, F + 2.8, .1)
    for px in (-1.8, .7):
        b.post(px, -y - 1.3, F, F + 2.42)
    b.chimney(-2.5, 1.0, z + .9, top + .6); b.fittings(-x, -y, x, y, F, z)
    return b, (6.5, 4.0, 3.0)


def saltbox(M):
    b = _start(M, 9); x, y = 6.0, 5.0; z, zb = F + 4.2, F + 2.3; r = -1.4
    b.body(-x, -y, x, y, F, zb, {"S": [win(-3.9, F + .7, 1.2, 1.5), win(-1.8, F + .7, 1.2, 1.5, lit=True), door(.8, F), win(3.9, F + .7, 1.9, 1.5, 2)], "N": [win(-3, F + .9, 1.2, 1.1), door(1, F, h=2.05), win(4, F + .9, 1.2, 1.1)], "E": [win(-1.6, F + .7, 1.1, 1.4), win(2.4, F + .7, 1.1, 1.3)], "W": [win(-1.4, F + .7, 1.1, 1.3), win(1.8, F + .7, 1.1, 1.4)]}, base=.8)
    b.facade("S", y, -x, x, zb, z, [win(-3.9, zb + .45, 1.1, 1.1), win(0, zb + .45, 1.1, 1.1), win(3.9, zb + .45, 1.1, 1.1, lit=True)])
    pk = z + 1.9
    import math
    for y0, z0, y1, z1 in ((-y - .45, z - .25, r, pk), (r, pk, y + .45, zb - .15)):
        n = math.hypot(y1 - y0, z1 - z0); a, c, t = -x - .45, x + .45, .13
        b.poly([(a, y0, z0 + t), (c, y0, z0 + t), (c, y1, z1 + t), (a, y1, z1 + t)], M["roof"], [(a, 0), (c, 0), (c, n), (a, n)]); b.poly([(a, y0, z0), (a, y1, z1), (c, y1, z1), (c, y0, z0)], M["trim"])
        for e in (a, c):
            b.beam((e, y0, z0 + .05), (e, y1, z1 + .05), .06, M["trim"], .26)
    b.eaves(-x - .45, x + .45, -y - .45, z - .23, -1, spouts=False); b.eaves(-x - .45, x + .45, y + .45, zb - .13, 1, spouts=False)
    for s in (1, -1):
        p = [(s * x, -y, zb), (s * x, y, zb), (s * x, r, pk - .03), (s * x, -y, z)]
        b.poly(p if s > 0 else p[::-1], M["wall"])
    b.deck(-2.2, -y - 2.6, 5.4, -y, F); b.steps(.8, -y - 2.6, F, 1.9)
    for px in (-2.0, 1.9 + .3, 5.2):
        b.cbox(px, -y - 2.4, F, .15, .15, 2.35, M["wood"])
    b.beam((-2.4, -y - 2.4, F + 2.42), (5.6, -y - 2.4, F + 2.42), .10, M["wood"], .18); b.beam((-2.4, -y - .06, F + 2.42), (5.6, -y - .06, F + 2.42), .08, M["wood"], .18)
    for i in range(13):
        px = -2.2 + i * .63
        b.beam((px, -y - 2.85, F + 2.56), (px, -y, F + 2.56), .05, M["wood"], .14)
    b.chimney(2.2, r + .5, pk - .6, pk + 1.2); b.fittings(-x, -y, x, y, F, zb)
    return b, (6.0, 5.0, 2.8)


def courtyard(M):
    b = _start(M, 10); z = F + H1
    b.body(-6, -.5, 6, 4.5, F, z, {"S": [door(0, F, 1.7), win(-1.7, F + .7, .9, 1.5), win(1.7, F + .7, .9, 1.5, lit=True)], "N": [win(-4, F + .9, 1.6, 1.2, 2), door(0, F, 1.5), win(4, F + .9, 1.2, 1.2)], "E": [win(2, F + .8, 1.1, 1.4)], "W": [win(-2, F + .8, 1.1, 1.4)]}, base=.8)
    top = b.gable(-6, -.5, 6, 4.5, z, .62, .5, "x")
    for s in (-1, 1):
        b.push((s * 4.1, 0, 0)); b.body(-1.9, -4.5, 1.9, -.4, F, z, {"S": [win(0, F + .6, 2.2, 1.65, 3, lit=s > 0)], "E": [win(-2.4, F + .7, 1.5, 1.5, 2)], "W": [win(2.4, F + .7, 1.5, 1.5, 2)]}, base=.8, skip="N"); b.gable(-1.9, -4.5, 1.9, 2.0, z, .62, .45, "y"); b.pop()
    b.box(-2.15, -4.4, -.1, 2.15, -.5, .16, M["stone"]); b.box(-1.2, -1.5, .16, 1.2, -.5, .36, M["stone"]); b.box(-1.2, -1.1, .36, 1.2, -.5, F, M["stone"])
    b.chimney(-1.5, 2.6, z + .9, top + .6); b.fittings(-6, -.5, 6, 4.5, F, z)
    return b, (6.0, 4.5, .6)


def lookout(M):
    b = _start(M, 11); x, y = 5.5, 5.0; z = F + H1
    b.body(-x, -y, 2.4, y, F, z, {"S": [win(-3.7, F + .75, 1.7, 1.45, 2, shut=True), door(-1.0, F), win(1.3, F + .75, 1.0, 1.45)], "N": [win(0, F + .9, 1.1, 1.2), door(3, F)], "W": [win(-1.8, F + .8, 1.1, 1.4), win(1.8, F + .8, 1.1, 1.4, lit=True)]}, base=.8)
    b.body(2.4, -1.0, x, y, F, z, {"E": [win(2, F + .8, 1.1, 1.4)], "N": [win(-4, F + .9, 1.1, 1.2)]}, base=.8, skip="WS")
    top = b.gable(-x, -y, x - .1, y, z, .60, .5, "x")
    b.push((4.0, -3.4, 0)); t = F + 7.6
    b.body(-1.75, -1.75, 1.75, 1.75, F, t, {"S": [win(0, F + .7, 1.5, 1.7, 2), win(0, F + 3.3, 1.0, 1.5), win(0, t - 1.65, 2.6, 1.2, 3, (1, 0), False, lit=True)], "E": [win(0, F + 3.3, 1.0, 1.5), win(0, t - 1.65, 2.6, 1.2, 3, (1, 0), False, lit=True)], "W": [win(0, t - 1.65, 2.6, 1.2, 3, (1, 0), False, lit=True)], "N": [win(0, t - 1.65, 2.6, 1.2, 3, (1, 0), False)]}, mat=M["wall2"], base=.8); b.hip(-1.75, -1.75, 1.75, 1.75, t, .9, .45); b.pop()
    b.porch(-2.6, .6, 1.8, F, 2.4, -y, 2, "gable", True, -1.0, rise=.7); b.chimney(-3.4, 1.4, z + .8, top + .6); b.fittings(-x, -y, x, y, F, z)
    return b, (5.8, 5.2, 1.8)


def twin_peaks(M):
    b = _start(M, 12); z = F + H1
    b.body(-7, -3.3, 7, 4.5, F, z, {"S": [door(0, F, 1.0), win(-1.45, F + .75, .8, 1.45), win(1.45, F + .75, .8, 1.45, lit=True)], "N": [win(-5, F + .9, 1.6, 1.2, 2), door(0, F, 1.6), win(5, F + .9, 1.6, 1.2, 2)], "E": [win(.5, F + .8, 1.6, 1.4, 2)], "W": [win(-.5, F + .8, 1.6, 1.4, 2)]}, base=.8, mat=M["brick"])
    top = b.gable(-7, -3.3, 7, 4.5, z, .62, .5, "x")
    for s in (-1, 1):
        b.push((s * 4.6, 0, 0)); b.body(-2.4, -4.6, 2.4, -3.2, F, z, {"S": [win(0, F + .6, 2.8, 1.65, 3, lit=s < 0)]}, base=.8, skip="N", mat=M["brick"]); b.gable(-2.4, -4.6, 2.4, 1.0, z, .85, .4, "y"); b.pop()
    b.porch(-2.0, 2.0, 1.6, F, 2.4, -3.3, 2, "shed", False, 0, rise=.35); b.chimney(2.6, 2.2, z + .8, top + .7); b.fittings(-7, -3.3, 7, 4.5, F, z)
    return b, (7.0, 4.6, .8)


def homestead(M):
    b = _start(M, 13); x, y = 6.5, 5.0; z = F + 2.9; z2 = z + 2.6
    b.body(-x, -y, x, y, F, z, {"S": [win(-4.6, F + .6, 1.8, 1.7, 2, lit=True), win(-2.0, F + .6, 1.0, 1.7), door(0, F, 1.05), win(2.0, F + .6, 1.0, 1.7), win(4.6, F + .6, 1.8, 1.7, 2)], "N": [win(-4.4, F + .9, 1.6, 1.2, 2), door(0, F), win(4, F + .9, 1.1, 1.2)], "E": [win(-2.6, F + .8, 1.1, 1.5), win(2.0, F + .8, 1.1, 1.5)], "W": [win(-2.0, F + .8, 1.1, 1.5), win(2.6, F + .8, 1.1, 1.5)]}, base=.8)
    b.body(-x, -y, x, y, z, z2, {"S": [win(-4.6, z + .65, 1.1, 1.45), win(-1.6, z + .65, 1.1, 1.45, lit=True), win(1.6, z + .65, 1.1, 1.45), win(4.6, z + .65, 1.1, 1.45)], "N": [win(-3.5, z + .7, 1.1, 1.3), win(3.5, z + .7, 1.1, 1.3)], "E": [win(-2, z + .65, 1.0, 1.4), win(2, z + .65, 1.0, 1.4)], "W": [win(0, z + .65, 1.0, 1.4)]}, skirt=False)
    top = b.gable(-x, -y, x, y, z2, .72, .55, "x"); b.porch(-x, x, 2.2, F, 2.5, -y, 6, "shed", True, 0, rise=.5)
    b.chimney(-4.2, .6, z2 + 1.2, top + .7); b.fittings(-x, -y, x, y, F, z2)
    return b, (6.5, 5.0, 2.2)


DESIGNS = [cedar_lodge, canal_house, glasshouse, hayloft, veranda, lantern, carriage_house, sunroom, saltbox, courtyard, lookout, twin_peaks, homestead]
SIZE = {}         # name -> half width, half depth, porch depth


def build_kit():
    M, col = roles(), collection("Kit_Houses", collection("Kit"), clear=True)
    tris = {}
    for i, fn in enumerate(DESIGNS):
        b, size = fn(M)
        ob = b.finish(f"House{i:02d}_{fn.__name__}", col)
        ob["half"] = size
        tris[fn.__name__] = sum(len(f) - 2 for f in b.f)
    return tris
