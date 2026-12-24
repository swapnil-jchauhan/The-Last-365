"""Real rooms: walls, floors and stairs you can walk through, and the furniture in them.

Furniture meshes are called IN_*. Wall pieces have their back on y = 0 and look along -Y; the others stand round their middle.
Unreal draws them only from close by, so a street of furnished shops costs little.
"""
import math
import random

from arch import Arch
from cars import blob
from core import collection, flat, glass, textured

T = .16                                                             # wall thickness, as in Arch.facade
GOODS = ["a63a2c", "d8b23c", "3f6d8a", "4f7a45", "e6dfcc", "7a4a7c", "c9702a", "2f3b45", "b9a07a", "8fb0b8"]


def looks(M):
    M.update(
        clear=glass("clear_glass"), plaster=flat("in_plaster", "d9d2c0", .9), sage=flat("in_sage", "a9b19a", .9), cream=flat("in_cream", "d6c8a8", .9), rose=flat("in_rose", "c4a79c", .9), sky=flat("in_sky", "a3b4bc", .9),
        ceiling=flat("in_ceiling", "e4e1d8", .95), boards=textured("in_boards", "weathered_brown_planks", 1.5, "7d5a3c", .75), tiles=flat("in_tiles", "b3ab98", .28), tiles2=flat("in_tiles2", "54605c", .28), lino=flat("in_lino", "8e9788", .5), carpet=flat("in_carpet", "6e5a50", .98),
        oak=flat("in_oak", "7a5434", .5), walnut=flat("in_walnut", "4b3021", .45), pine=flat("in_pine", "b08a5a", .6), cloth=flat("in_cloth", "5a6a62", .95), cloth2=flat("in_cloth2", "8a4f3e", .95), linen=flat("in_linen", "ddd6c6", .95), quilt=flat("in_quilt", "6f7f96", .95),
        leather=flat("in_leather", "5b3a28", .45), enamel=flat("in_enamel", "e9e7df", .22), iron=flat("in_iron", "26282a", .5, .7), brass=flat("in_brass", "b08d45", .3, .9), screen=flat("in_screen", "10161a", .15), paper=flat("in_paper", "e2dac3", .9),
        glow=flat("in_glow", "ffe2b0", .4, emit=5.0), tube=flat("in_tube", "f4f6ee", .4, emit=4.0), leaf=flat("in_leaf", "3f5c30", .8), **{f"g{i}": flat(f"in_goods_{i}", c, .55) for i, c in enumerate(GOODS)})
    return M


# ------------------------------------------------------------------ rooms
def inner(b, side, plane, u0, u1, z0, z1, holes, mat):
    """The inside face of an outer wall, with the same openings."""
    W = b.wall(side, plane)
    us = sorted({u0, u1, *[c for h in holes for c in (max(u0, min(u1, h["u"] - h["w"] / 2)), max(u0, min(u1, h["u"] + h["w"] / 2)))]})
    zs = sorted({z0, z1, *[c for h in holes for c in (max(z0, min(z1, h["z"])), max(z0, min(z1, h["z"] + h["h"])))]})
    for a, c in zip(us, us[1:]):
        for d, e in zip(zs, zs[1:]):
            m, k = (a + c) / 2, (d + e) / 2
            if c - a > .004 and e - d > .004 and not any(abs(m - h["u"]) < h["w"] / 2 and h["z"] < k < h["z"] + h["h"] for h in holes):
                b.poly([W(c, d, -T), W(a, d, -T), W(a, e, -T), W(c, e, -T)], mat)


def shell(b, x0, y0, x1, y1, z0, z1, holes, wall, floor, ceil, hole=None, dado=None, check=None, up_hole=None):
    """Inside of a whole floor. up_hole: the same in the ceiling. hole: (x0, y0, x1, y1) left open in the floor for a staircase. dado: panelling up to 1 m. check: second tile colour."""
    for s, (plane, u0, u1) in dict(S=(-y0, x0 + T, x1 - T), N=(y1, -x1 + T, -x0 - T), E=(x1, y0 + T, y1 - T), W=(-x0, -y1 + T, -y0 - T)).items():
        cut = z0 + 1.0 if dado else z0
        inner(b, s, plane, u0, u1, cut, z1, holes.get(s, ()), wall)
        if dado:
            inner(b, s, plane, u0, u1, z0, cut, holes.get(s, ()), dado)
            W = b.wall(s, plane)
            k = u0 + .4
            while k < u1 - .1:                                           # battens and a rail, clear of doors and shop windows
                if all(abs(k - h["u"]) > h["w"] / 2 + .05 or h["z"] > cut for h in holes.get(s, ())):
                    b.wbox(W, k - .03, z0 + .13, k + .03, cut, -T - .015, -T, dado, "s"); b.poly([W(k + .03, z0 + .13, -T - .015), W(k - .03, z0 + .13, -T - .015), W(k - .03, cut, -T - .015), W(k + .03, cut, -T - .015)], dado)
                k += .8
    if check:
        n, m = round((x1 - x0) / .6), round((y1 - y0) / .6)
        for i in range(n):
            for j in range(m):
                b.poly([(x0 + (x1 - x0) * p / n, y0 + (y1 - y0) * q / m, z0) for p, q in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))], check if (i + j) % 2 else floor)
    else:
        plate(b, x0 + T, y0 + T, x1 - T, y1 - T, z0, floor, True, hole)
    plate(b, x0 + T, y0 + T, x1 - T, y1 - T, z1, ceil, False, up_hole)


def plate(b, x0, y0, x1, y1, z, mat, up=True, hole=None):
    parts = [(x0, y0, x1, y1)]
    if hole:
        a, c, d, e = hole
        parts = [(x0, y0, a, y1), (d, y0, x1, y1), (a, y0, d, c), (a, e, d, y1)]
    for a, c, d, e in parts:
        if d - a > .01 and e - c > .01:
            q = [(a, c, z), (d, c, z), (d, e, z), (a, e, z)]
            b.poly(q if up else q[::-1], mat)


def partition(b, p, q, z0, z1, mats, doors=(), h=2.1, t=.12):
    """A wall between rooms along x or y. mats: the two sides. doors: (middle, width) measured along the wall."""
    M = b.M
    along = abs(q[0] - p[0]) > abs(q[1] - p[1])
    a, c = (p[0], q[0]) if along else (p[1], q[1])
    a, c, at = min(a, c), max(a, c), p[1] if along else p[0]
    def slab(s, e, lo, hi):
        if e - s < .01:
            return
        for side, m in ((-1, mats[0]), (1, mats[1])):
            o = sorted((at, at + side * t / 2))
            box = (s, o[0], lo, e, o[1], hi) if along else (o[0], s, lo, o[1], e, hi)
            b.box(*box, m)
            o = sorted((at + side * t / 2, at + side * (t / 2 + .018)))        # skirting
            if lo == z0:
                b.box(*((s, o[0], lo, e, o[1], lo + .13) if along else (o[0], s, lo, o[1], e, lo + .13)), M["ceiling"])
    s = a
    for mid, w in sorted(doors):
        slab(s, mid - w / 2, z0, z1); slab(mid - w / 2, mid + w / 2, z0 + h, z1)
        for k in (-1, 1):                                                   # casing
            e = mid + k * (w / 2 + .04)
            bx = (e - .05, at - t / 2 - .025, z0, e + .05, at + t / 2 + .025, z0 + h + .06)
            b.box(*(bx if along else (bx[1], bx[0], bx[2], bx[4], bx[3], bx[5])), M["ceiling"])
        bx = (mid - w / 2 - .09, at - t / 2 - .025, z0 + h, mid + w / 2 + .09, at + t / 2 + .025, z0 + h + .10)
        b.box(*(bx if along else (bx[1], bx[0], bx[2], bx[4], bx[3], bx[5])), M["ceiling"])
        s = mid + w / 2
    slab(s, c, z0, z1)


def leaf(b, hx, hy, z, w, h, ang, mat, glazed=None):
    """A door standing open on its hinge at (hx, hy). ang: the way it points."""
    b.push((hx, hy, z), ang)
    if glazed:
        for x0, z0, x1, z1 in ((0, .02, .11, h), (w - .11, .02, w, h), (.11, .02, w - .11, .30), (.11, h - .13, w - .11, h), (.11, 1.0, w - .11, 1.09)):
            b.box(x0, -.022, z0, x1, .022, z1, mat)
        for z0, z1 in ((.30, 1.0), (1.09, h - .13)):
            b.poly([(.11, 0, z0), (w - .11, 0, z0), (w - .11, 0, z1), (.11, 0, z1)], glazed)
    else:
        b.box(0, -.018, .01, w, .018, h, mat)
        for x0, x1 in ((.10, w / 2 - .04), (w / 2 + .04, w - .10)):
            for z0, z1 in ((.16, .85), (1.02, h - .14)):
                for s in (-1, 1):
                    b.box(x0, min(s * .018, s * .030), z0, x1, max(s * .018, s * .030), z1, mat)
    for s in (-1, 1):
        b.tube((w - .07, 0, 1.0), (w - .07, s * .07, 1.0), .012, b.M["brass"], 6); blob(b, w - .07, s * .08, 1.0, .028, .028, .028, b.M["brass"], 8, 1)
    b.pop()


def stairs(b, x0, x1, y0, z0, z1, run=.28, n=16):
    """Straight flight climbing along +Y, closed underneath, with a handrail on the open (low x) side."""
    M, r = b.M, (z1 - z0) / n
    for i in range(n):
        y = y0 + i * run
        b.box(x0, y, z0, x1, y + run + .001, z0 + r * (i + 1) - .035, M["plaster"], "n")
        b.box(x0 - .03, y - .03, z0 + r * (i + 1) - .035, x1, y + run, z0 + r * (i + 1), M["oak"])
        for k in (.25, .75):
            b.box(x0 + .02, y + run * k - .014, z0 + r * (i + 1), x0 + .048, y + run * k + .014, z0 + r * (i + 1) + .78 + r * (k - .5), M["ceiling"])
    a, c = (x0 + .034, y0, z0 + r + .80), (x0 + .034, y0 + n * run, z1 + .80)
    b.beam(a, c, .055, M["walnut"], .06)
    b.box(x0 - .02, y0 - .06, z0, x0 + .09, y0 + .05, z0 + 1.08, M["walnut"]); blob(b, x0 + .035, y0 - .005, z0 + 1.13, .055, .055, .055, M["walnut"], 10, 1)


def railing(b, p, q, z):
    M, n = b.M, max(2, int(math.dist(p, q) / .13))
    for i in range(n + 1):
        x, y = p[0] + (q[0] - p[0]) * i / n, p[1] + (q[1] - p[1]) * i / n
        s = .045 if i in (0, n) else .014
        b.box(x - s, y - s, z, x + s, y + s, z + (.98 if s > .03 else .90), M["walnut"] if s > .03 else M["ceiling"])
    b.beam((*p, z + .92), (*q, z + .92), .06, M["walnut"], .05)


def beading(b, x0, y0, x1, y1, z, holes=()):
    """Skirting round a room is part of the partitions; outer walls get theirs here."""
    M = b.M
    for s, (plane, u0, u1) in dict(S=(-y0, x0 + T, x1 - T), N=(y1, -x1 + T, -x0 - T), E=(x1, y0 + T, y1 - T), W=(-x0, -y1 + T, -y0 - T)).items():
        W, a = b.wall(s, plane), u0
        for h in sorted((h for h in holes.get(s, ()) if h["z"] - z < .15), key=lambda h: h["u"]):
            b.wbox(W, a, z, h["u"] - h["w"] / 2, z + .13, -T - .018, -T, M["ceiling"], "s"); inner_skirt(b, W, a, h["u"] - h["w"] / 2, z); a = h["u"] + h["w"] / 2
        inner_skirt(b, W, a, u1, z)


def inner_skirt(b, W, a, c, z):
    if c - a > .02:
        b.poly([W(c, z, -T - .018), W(a, z, -T - .018), W(a, z + .13, -T - .018), W(c, z + .13, -T - .018)], b.M["ceiling"]); b.poly([W(c, z + .13, -T - .018), W(a, z + .13, -T - .018), W(a, z + .13, -T), W(c, z + .13, -T)], b.M["ceiling"])


# ------------------------------------------------------------------ small parts
def legs(b, w, d, h, r, mat, sq=True):
    for sx in (-1, 1):
        for sy in (-1, 1):
            x, y = sx * (w / 2 - r * 1.6), sy * (d / 2 - r * 1.6)
            b.cbox(x, y, 0, 2 * r, 2 * r, h, mat) if sq else b.cyl(x, y, 0, h, r * .7, mat, r, 8, False)


def goods(b, x0, x1, y0, y1, z, top, rnd, kind="mix"):
    """Fills a shelf."""
    x = x0 + .02
    while x < x1 - .05:
        m = b.M[f"g{rnd.randrange(10)}"]
        d = y1 - y0
        if kind == "book":
            w, h = rnd.uniform(.022, .05), top * rnd.uniform(.62, .92)
            b.box(x, y0 + .02, z, x + w, y0 + min(d, .19), z + h, m); x += w + .003
            continue
        k = rnd.random()
        if kind == "bottle" or k < .30:
            r = rnd.uniform(.032, .045); h = min(top * .92, rnd.uniform(.20, .30))
            for j in range(max(1, int(d / .13)) if kind != "bottle" else 1):
                y = y0 + r + .01 + j * .12
                b.cyl(x + r, y, z, z + h * .66, r, m, r, 8, False); b.cyl(x + r, y, z + h * .66, z + h, r, m, r * .34, 8)
            x += 2 * r + .012
        else:
            w, h, n = rnd.uniform(.07, .22), top * rnd.uniform(.45, .9), rnd.randint(1, 3)
            for _ in range(n):
                if x + w < x1:
                    b.box(x, y0 + .01, z, x + w - .006, y1 - .01, z + h, m)
                    b.box(x + w * .15, y0 + .006, z + h * .3, x + w * .8, y0 + .011, z + h * .72, b.M["paper"]); x += w
            x += .02


def chair(b, x=0.0, y=0.0, ang=0.0, wood="oak", seat="cloth"):
    M = b.M
    b.push((x, y, 0), ang)                                                   # looks along -Y
    for sx in (-1, 1):
        b.beam((sx * .19, -.19, 0), (sx * .18, -.18, .44), .034, M[wood]); b.beam((sx * .19, .21, 0), (sx * .18, .18, .46), .034, M[wood]); b.beam((sx * .18, .18, .46), (sx * .175, .25, .96), .032, M[wood])
    b.box(-.21, -.21, .43, .21, .21, .46, M[wood]); blob(b, 0, 0, .475, .20, .20, .028, M[seat], 12, .5)
    for z in (.62, .74, .88):
        b.beam((-.175, .20 + (z - .46) * .10, z), (.175, .20 + (z - .46) * .10, z), .016, M[wood], .06)
    b.pop()


# ------------------------------------------------------------------ furniture
def shelf(b, r, kind="mix"):
    M = b.M
    b.box(-1.2, -.42, 0, 1.2, .42, .12, M["g7"]); b.box(-1.2, -.015, .12, 1.2, .015, 1.55, M["linen"])
    for z, d in ((.12, .42), (.50, .36), (.86, .33), (1.20, .30)):
        b.box(-1.2, -d, z, 1.2, d, z + .02, M["linen"]); b.box(-1.2, -d - .012, z - .01, 1.2, -d, z + .035, M["g0"]); b.box(-1.2, d, z - .01, 1.2, d + .012, z + .035, M["g0"])
        goods(b, -1.18, 1.18, -d + .03, -.03, z + .02, .31, r, kind)
        b.push((0, 0, 0), math.pi); goods(b, -1.18, 1.18, -d + .03, -.03, z + .02, .31, r, kind); b.pop()


def wall_shelf(b, r, kind="mix"):
    M = b.M
    for x in (-1.2, 0, 1.2):
        b.box(x - .02, -.34, 0, x + .02, 0, 2.15, M["oak"])
    b.box(-1.2, -.015, 0, 1.2, 0, 2.15, M["walnut"]); b.box(-1.25, -.37, 2.15, 1.25, 0, 2.20, M["oak"]); b.box(-1.2, -.32, 0, 1.2, 0, .10, M["walnut"])
    for z in (.10, .46, .80, 1.14, 1.48, 1.80):
        b.box(-1.2, -.33, z, 1.2, 0, z + .025, M["oak"])
        for x in (-1.18, .02):
            goods(b, x, x + 1.14, -.31, -.03, z + .025, .30, r, kind)


def counter(b, r):
    M = b.M
    b.box(-1.2, -.30, 0, 1.2, .30, .94, M["oak"]); b.box(-1.28, -.38, .94, 1.28, .34, .99, M["walnut"])
    for x in (-.9, -.3, .3, .9):
        b.box(x - .25, -.315, .14, x + .25, -.30, .82, M["walnut"])
    b.box(-.75, -.20, .99, -.30, .18, 1.13, M["iron"]); b.hexa([(-.72, -.16, 1.13), (-.33, -.16, 1.13), (-.33, .16, 1.13), (-.72, .16, 1.13), (-.70, .0, 1.38), (-.35, .0, 1.38), (-.35, .16, 1.38), (-.70, .16, 1.38)], M["g7"])
    for i in range(4):
        for j in range(3):
            b.cbox(-.63 + i * .07, -.14 + j * .05, 1.17 + j * .075, .045, .03, .02, M["paper"])
    b.box(.45, -.22, .99, .75, .02, 1.02, M["paper"]); b.cyl(1.0, 0, .99, 1.10, .045, M["g0"], .05, 10); b.tube((1.0, 0, 1.08), (1.03, .01, 1.22), .006, M["g7"], 5)


def fridge_case(b, r):
    M = b.M
    b.box(-1.2, -.70, 0, 1.2, 0, .22, M["iron"]); b.box(-1.2, -.06, .22, 1.2, 0, 2.05, M["enamel"]); b.box(-1.2, -.74, 2.02, 1.2, 0, 2.18, M["enamel"]); b.box(-1.15, -.70, 1.97, 1.15, -.60, 2.02, M["tube"])
    for x in (-1.2, 1.16):
        b.box(x, -.70, .22, x + .04, 0, 2.02, M["enamel"])
    for z in (.24, .62, 1.0, 1.38, 1.70):
        b.box(-1.16, -.58, z, 1.16, -.06, z + .015, M["iron"]); goods(b, -1.14, 1.14, -.55, -.10, z + .015, .29, r, "mix")
    for i in range(4):
        x = -1.16 + i * .58
        b.box(x, -.72, .24, x + .03, -.69, 2.02, M["iron"]); b.tube((x + .52, -.76, .9), (x + .52, -.76, 1.4), .012, M["brass"], 6)
        b.poly([(x + .03, -.70, .24), (x + .58, -.70, .24), (x + .58, -.70, 2.02), (x + .03, -.70, 2.02)], M["clear"])


def cafe_table(b, r):
    M = b.M
    b.cyl(0, 0, .72, .75, .38, M["walnut"], .38, 24); b.cyl(0, 0, .03, .72, .035, M["iron"], .035, 10, False); b.cyl(0, 0, 0, .03, .24, M["iron"], .20, 16)
    chair(b, 0, .58, 0); chair(b, 0, -.58, math.pi)
    b.cyl(.12, .08, .75, .84, .036, M["enamel"], .042, 10); b.cyl(-.10, -.10, .75, .755, .08, M["enamel"], .10, 14); b.cyl(-.10, -.10, .755, .83, .034, M["enamel"], .04, 10); b.box(.0, -.05, .75, .05, .0, .86, M["g0"])


def booth(b, r):
    M = b.M
    b.box(-.38, -.62, .72, .38, .62, .76, M["linen"]); b.box(-.39, -.63, .715, .39, .63, .755, M["brass"]); b.cyl(0, 0, 0, .72, .05, M["iron"], .05, 10, False)
    for s in (-1, 1):
        b.box(min(s * .55, s * 1.05), -.62, 0, max(s * .55, s * 1.05), .62, .30, M["g7"]); blob(b, s * .78, 0, .40, .27, .62, .10, M["cloth2"], 12, .4); blob(b, s * 1.02, 0, .80, .10, .62, .40, M["cloth2"], 12, .4)
    b.cyl(0, .45, .76, .90, .03, M["g0"], .03, 8); b.cyl(.09, .45, .76, .87, .025, M["enamel"], .025, 8); b.box(-.12, .42, .76, -.02, .50, .90, M["paper"])


def bar(b, r):
    M = b.M
    b.box(-1.5, -.25, 0, 1.5, .30, 1.04, M["walnut"]); b.box(-1.56, -.40, 1.04, 1.56, .34, 1.10, M["oak"]); b.tube((-1.5, -.40, .22), (1.5, -.40, .22), .025, M["brass"], 8)
    for i in range(6):
        b.box(-1.45 + i * .5, -.265, .30, -1.05 + i * .5, -.25, .95, M["oak"])
    for x in (-1.1, -.37, .37, 1.1):
        b.cyl(x, -.78, .0, .03, .21, M["iron"], .19, 14); b.cyl(x, -.78, .03, .70, .025, M["brass"], .025, 8, False); blob(b, x, -.78, .76, .19, .19, .055, M["cloth2"], 14, .8)
    for x in (.6, .8, 1.0):
        b.tube((x, .05, 1.10), (x, .05, 1.42), .018, M["brass"], 8); b.box(x - .02, -.02, 1.42, x + .02, .06, 1.60, M["g0"])


def back_bar(b, r):
    M = b.M
    b.box(-1.5, -.45, 0, 1.5, 0, .92, M["walnut"]); b.box(-1.5, -.48, .92, 1.5, 0, .97, M["oak"]); b.box(-1.5, -.02, .97, 1.5, 0, 2.3, M["screen"])
    for z in (1.05, 1.42, 1.79):
        b.box(-1.45, -.24, z - .03, 1.45, 0, z, M["oak"]); goods(b, -1.4, 1.4, -.20, -.06, z, .32, r, "bottle")
    b.box(-1.55, -.30, 2.25, 1.55, 0, 2.38, M["walnut"])


def clothes_rack(b, r):
    M = b.M
    for s in (-1, 1):
        b.tube((s * .85, 0, .06), (s * .85, 0, 1.5), .018, M["brass"], 8); b.tube((s * .85, -.28, .05), (s * .85, .28, .05), .018, M["brass"], 8)
    b.tube((-.85, 0, 1.5), (.85, 0, 1.5), .018, M["brass"], 8)
    x = -.78
    while x < .78:
        m, w, h = M[f"g{r.randrange(10)}"], r.uniform(.20, .25), r.uniform(.62, 1.0)
        b.hexa([(x - .02, -w, 1.42 - h), (x + .02, -w, 1.42 - h), (x + .02, w, 1.42 - h), (x - .02, w, 1.42 - h), (x - .012, -w * .75, 1.40), (x + .012, -w * .75, 1.40), (x + .012, w * .75, 1.40), (x - .012, w * .75, 1.40)], m)
        b.tube((x, 0, 1.40), (x, 0, 1.50), .004, M["iron"], 4); x += r.uniform(.055, .10)


def desk(b, r):
    M = b.M
    b.box(-.80, -.40, .72, .80, .40, .76, M["oak"])
    for s in (-1, 1):
        b.box(min(s * .45, s * .78), -.36, .05, max(s * .45, s * .78), .36, .72, M["oak"])
        for k in range(3):
            b.box(min(s * .47, s * .76), .36, .10 + k * .20, max(s * .47, s * .76), .375, .28 + k * .20, M["walnut"]); b.tube((s * .57, .39, .19 + k * .2), (s * .67, .39, .19 + k * .2), .007, M["brass"], 5)
    b.box(-.25, -.30, .76, .05, .05, .775, M["paper"]); b.cyl(.55, -.18, .76, .78, .09, M["iron"], .08, 14); b.tube((.55, -.18, .78), (.50, -.12, 1.14), .010, M["brass"], 6); b.cyl(.48, -.10, 1.06, 1.20, .10, M["g3"], .04, 14)
    b.box(-.70, -.26, .76, -.42, -.02, .82, M["g7"]); b.push((0, .72, 0)); chair(b, 0, 0, 0, "walnut", "leather"); b.pop()


def cabinet(b, r):
    M = b.M
    b.box(-.46, -.58, 0, .46, 0, 1.34, M["g7"])
    for s in (-1, 1):
        for k in range(4):
            x = s * .23
            b.box(x - .21, -.60, .05 + k * .32, x + .21, -.58, .34 + k * .32, M["iron"]); b.tube((x - .05, -.62, .22 + k * .32), (x + .05, -.62, .22 + k * .32), .008, M["brass"], 5)
    b.box(-.30, -.45, 1.34, .05, -.10, 1.52, M["pine"])


def salon_chair(b, r):
    M = b.M
    b.cyl(0, -1.0, 0, .05, .30, M["iron"], .28, 20); b.cyl(0, -1.0, .05, .42, .05, M["brass"], .05, 12, False); blob(b, 0, -1.0, .52, .29, .28, .09, M["cloth2"], 12, .5); blob(b, 0, -1.27, .88, .27, .07, .32, M["cloth2"], 12, .5)
    for s in (-1, 1):
        blob(b, s * .33, -.98, .70, .045, .23, .035, M["iron"], 10, .6)
    b.box(-.55, -.32, .80, .55, 0, .85, M["walnut"]); b.box(-.48, -.02, .95, .48, 0, 2.0, M["oak"]); b.box(-.42, -.028, 1.0, .42, -.02, 1.95, M["screen"]); goods(b, -.5, .1, -.26, -.10, .85, .22, r, "bottle")


def washer(b, r):
    M = b.M
    b.box(-.34, -.68, 0, .34, 0, .98, M["enamel"]); b.box(-.34, -.16, .98, .34, 0, 1.14, M["enamel"])
    for k, m in ((.24, "iron"), (.20, "screen")):
        n = 20
        b.poly([(k * math.cos(t), -.685 - (.24 - k) * .3, .50 + k * math.sin(t)) for t in (2 * math.pi * i / n for i in range(n))], M[m])
    b.box(-.28, -.69, .84, .28, -.68, .94, M["g7"]); b.cyl(.2, -.08, 1.14, 1.16, .03, M["brass"], .03, 10)


def waiting(b, r):
    for x in (-.55, 0, .55):
        chair(b, x, -.26, 0, "iron", "cloth")


def tube_lamp(b, r):
    M = b.M
    b.box(-.62, -.10, -.06, .62, .10, 0, M["enamel"]); b.box(-.60, -.075, -.085, .60, -.025, -.06, M["tube"]); b.box(-.60, .025, -.085, .60, .075, -.06, M["tube"])


def pendant(b, r):
    M = b.M
    b.tube((0, 0, 0), (0, 0, -.55), .008, M["iron"], 5); b.cyl(0, 0, -.78, -.55, .20, M["g3"], .04, 20, False); blob(b, 0, 0, -.72, .055, .055, .07, M["glow"], 10, 1)


def sofa(b, r):
    M = b.M
    b.box(-1.0, -.86, .06, 1.0, -.04, .30, M["cloth"]); blob(b, 0, -.14, .60, .98, .14, .34, M["cloth"], 14, .45)
    for s in (-1, 1):
        blob(b, s * .96, -.46, .42, .11, .42, .24, M["cloth"], 12, .5); blob(b, s * .43, -.52, .40, .42, .36, .10, M["cloth"], 12, .45); b.cbox(s * .9, -.8, 0, .06, .06, .08, M["walnut"])
    blob(b, -.70, -.36, .62, .20, .09, .18, M["cloth2"], 10, .55); blob(b, .66, -.38, .60, .20, .09, .18, M["linen"], 10, .55)
    b.box(.2, -.30, .92, .8, -.02, .95, M["quilt"]); b.box(.2, -.31, .52, .8, -.28, .93, M["quilt"])


def armchair(b, r):
    M = b.M
    b.box(-.40, -.40, .08, .40, .40, .28, M["leather"]); blob(b, 0, -.04, .38, .32, .36, .11, M["leather"], 12, .45); blob(b, 0, .34, .72, .38, .12, .42, M["leather"], 12, .5)
    for s in (-1, 1):
        blob(b, s * .38, -.02, .44, .10, .40, .20, M["leather"], 12, .5); b.cbox(s * .32, -.32, 0, .05, .05, .08, M["walnut"])


def low_table(b, r):
    M = b.M
    b.box(-.60, -.32, .40, .60, .32, .44, M["walnut"]); b.box(-.54, -.27, .14, .54, .27, .16, M["walnut"]); legs(b, 1.2, .64, .40, .026, M["walnut"])
    b.box(-.30, -.12, .44, -.02, .10, .47, M["g2"]); b.box(-.28, -.10, .47, -.04, .08, .49, M["g4"]); b.cyl(.32, .05, .44, .53, .038, M["enamel"], .045, 12); b.box(-.4, -.2, .16, .0, .2, .22, M["paper"])


def rug(b, r, look=("cloth2", "cream", "quilt", "cloth2", "cream")):
    M = b.M
    for k, m, z in zip((1.0, .90, .84, .50, .44), look, (.010, .013, .016, .019, .022)):
        b.box(-1.5 * k, -1.05 * k, 0, 1.5 * k, 1.05 * k, z, M[m], "b")


def tv(b, r):
    M = b.M
    b.box(-.60, -.48, 0, .60, 0, .50, M["walnut"]); b.box(-.36, -.46, .50, .36, -.06, 1.04, M["oak"]); blob(b, -.05, -.445, .78, .26, .035, .20, M["screen"], 16, .45)
    for z in (.92, .80):
        b.cyl(.29, -.47, z, z + .001, .001, M["brass"]); blob(b, .29, -.465, z, .028, .02, .028, M["brass"], 8, 1)
    for s in (-1, 1):
        b.tube((0, -.25, 1.04), (s * .28, -.22, 1.52), .005, M["brass"], 5)


def bookcase(b, r):
    M = b.M
    for x in (-.5, .47):
        b.box(x, -.28, 0, x + .03, 0, 2.05, M["walnut"])
    b.box(-.5, -.012, 0, .5, 0, 2.05, M["walnut"]); b.box(-.54, -.31, 2.05, .54, 0, 2.10, M["walnut"])
    for z in (.08, .44, .80, 1.14, 1.46, 1.76):
        b.box(-.48, -.27, z - .02, .48, 0, z, M["walnut"]); goods(b, -.46, .46, -.25, -.03, z, .29, r, "book")


def dining(b, r):
    M = b.M
    b.box(-.95, -.48, .72, .95, .48, .765, M["oak"]); b.box(-.86, -.40, .63, .86, .40, .72, M["oak"], "tb"); legs(b, 1.8, .86, .72, .036, M["oak"], False)
    for x in (-.45, .45):
        chair(b, x, .66, 0); chair(b, x, -.66, math.pi)
    chair(b, 1.22, 0, -math.pi / 2); b.box(-.7, -.14, .765, .7, .14, .77, M["linen"]); b.cyl(0, 0, .77, .90, .06, M["g2"], .085, 14)
    for k in range(9):
        t = k * 2.4
        b.beam((0, 0, .88), (.13 * math.cos(t), .13 * math.sin(t), 1.12 + .05 * math.sin(k * 5)), .008, M["leaf"]); blob(b, .13 * math.cos(t), .13 * math.sin(t), 1.13 + .05 * math.sin(k * 5), .035, .035, .03, M["g1" if k % 3 else "g0"], 7, 1)


def kitchen(b, r):
    """3.4 m: cupboards, sink, stove."""
    M = b.M
    b.box(-1.7, -.60, .10, .85, 0, .88, M["sage"]); b.box(-1.7, -.54, 0, .85, 0, .10, M["iron"]); b.box(-1.74, -.64, .88, .86, 0, .92, M["pine"]); b.box(-1.7, -.02, .92, 1.7, 0, 1.45, M["enamel"])
    for i in range(5):
        x = -1.68 + i * .505
        b.box(x, -.615, .16, x + .47, -.60, .66, M["sage"]); b.box(x + .05, -.622, .21, x + .42, -.615, .61, M["plaster"]); b.box(x, -.615, .70, x + .47, -.60, .85, M["sage"])
        blob(b, x + .235, -.63, .775, .016, .014, .016, M["brass"], 6, 1); blob(b, x + .42, -.63, .55, .016, .014, .016, M["brass"], 6, 1)
    b.box(-.85, -.52, .905, -.15, -.12, .925, M["iron"]); b.box(-.81, -.48, .80, -.19, -.16, .927, M["screen"]); b.tube((-.5, -.08, .92), (-.5, -.08, 1.20), .014, M["brass"], 8); b.tube((-.5, -.08, 1.20), (-.5, -.28, 1.14), .012, M["brass"], 8)
    b.box(.90, -.64, 0, 1.66, 0, .92, M["enamel"]); b.box(.96, -.655, .20, 1.60, -.64, .66, M["screen"]); b.tube((.98, -.68, .72), (1.58, -.68, .72), .013, M["brass"], 6); b.box(.90, -.08, .92, 1.66, 0, 1.14, M["enamel"])
    for x in (1.09, 1.47):
        for y in (-.46, -.20):
            b.cyl(x, y, .92, .935, .10, M["iron"], .09, 14)
    b.cyl(1.09, -.20, .935, 1.08, .10, M["g0"], .10, 16); b.tube((1.19, -.20, 1.04), (1.36, -.24, 1.05), .012, M["iron"], 6)
    for x0, x1 in ((-1.7, -.95), (.0, .85)):
        b.box(x0, -.33, 1.45, x1, 0, 2.10, M["sage"]); b.box(x0 + .03, -.345, 1.48, (x0 + x1) / 2 - .01, -.33, 2.07, M["plaster"]); b.box((x0 + x1) / 2 + .01, -.345, 1.48, x1 - .03, -.33, 2.07, M["plaster"])
    goods(b, -1.6, -1.0, -.24, -.06, .92, .26, r, "bottle"); b.box(.2, -.4, .92, .6, -.14, .945, M["oak"])


def fridge(b, r):
    M = b.M
    b.box(-.38, -.66, .04, .38, 0, 1.70, M["enamel"]); b.box(-.385, -.69, 1.22, .385, -.66, 1.69, M["enamel"]); b.box(-.385, -.69, .10, .385, -.66, 1.20, M["enamel"]); b.tube((-.31, -.73, .80), (-.31, -.73, 1.14), .014, M["brass"], 6); b.tube((-.31, -.73, 1.27), (-.31, -.73, 1.45), .014, M["brass"], 6)
    b.box(.02, -.695, .82, .22, -.69, 1.06, M["paper"]); b.box(-.1, -.695, 1.40, .04, -.69, 1.56, M["g1"])


def bed(b, r, w=1.6, cover="quilt"):
    M = b.M
    h = w / 2
    b.box(-h - .04, -.06, 0, h + .04, 0, 1.12, M["walnut"]); b.box(-h - .04, -2.12, 0, h + .04, -2.06, .62, M["walnut"]); b.box(-h, -2.06, .20, h, -.06, .32, M["walnut"])
    blob(b, 0, -1.06, .44, h, 1.0, .15, M["linen"], 16, .3); blob(b, 0, -1.30, .52, h + .05, .80, .13, M[cover], 16, .32)
    for s in ((-.38, .38) if w > 1.2 else (0,)):
        blob(b, s, -.32, .62, .32, .20, .09, M["linen"], 12, .55)
    b.box(-h - .03, -.68, .58, h + .03, -.50, .645, M["linen"])


def night_table(b, r):
    M = b.M
    b.box(-.24, -.40, .16, .24, 0, .56, M["walnut"]); legs(b, .48, .40, .16, .02, M["walnut"]); b.box(-.20, -.415, .36, .20, -.40, .52, M["oak"]); blob(b, 0, -.425, .44, .014, .012, .014, M["brass"], 6, 1)
    b.cyl(0, -.2, .56, .74, .055, M["g2"], .03, 12); b.cyl(0, -.2, .74, .94, .13, M["glow"], .08, 18, False); b.box(-.19, -.34, .56, -.06, -.16, .60, M["g0"])


def wardrobe(b, r):
    M = b.M
    b.box(-.62, -.58, .08, .62, 0, 2.0, M["pine"]); b.box(-.67, -.62, 2.0, .67, 0, 2.08, M["pine"]); b.box(-.62, -.56, 0, .62, 0, .08, M["walnut"])
    for s in (-1, 1):
        b.box(min(s * .01, s * .59), -.60, .12, max(s * .01, s * .59), -.58, 1.96, M["pine"]); b.box(min(s * .09, s * .51), -.608, .24, max(s * .09, s * .51), -.60, 1.84, M["oak"]); blob(b, s * .05, -.625, 1.02, .016, .016, .016, M["brass"], 6, 1)


def dresser(b, r):
    M = b.M
    b.box(-.60, -.46, .10, .60, 0, .86, M["oak"]); b.box(-.63, -.49, .86, .63, 0, .90, M["walnut"]); legs(b, 1.2, .46, .1, .03, M["walnut"])
    for k in range(3):
        for s in (-1, 1):
            b.box(min(s * .02, s * .57), -.475, .13 + k * .24, max(s * .02, s * .57), -.46, .34 + k * .24, M["walnut"]); blob(b, s * .30, -.49, .235 + k * .24, .018, .014, .018, M["brass"], 6, 1)
    b.box(-.36, -.05, .98, .36, -.02, 1.72, M["walnut"]); b.box(-.31, -.058, 1.03, .31, -.05, 1.67, M["screen"]); b.box(.30, -.28, .90, .46, -.25, 1.10, M["g4"])


def bath(b, r):
    M = b.M
    b.box(-.85, -.76, .0, .85, 0, .50, M["enamel"], "t")
    o, i = [(-.85, -.76), (.85, -.76), (.85, 0), (-.85, 0)], [(-.75, -.66), (.75, -.66), (.75, -.10), (-.75, -.10)]
    for k in range(4):
        a, c, d, e = o[k], o[(k + 1) % 4], i[(k + 1) % 4], i[k]
        b.poly([(*a, .50), (*c, .50), (*d, .50), (*e, .50)], M["enamel"]); b.poly([(*e, .50), (*d, .50), (d[0] * .9, d[1] * .9 - .03, .14), (e[0] * .9, e[1] * .9 - .03, .14)], M["enamel"])
    b.poly([(p[0] * .9, p[1] * .9 - .03, .14) for p in i], M["enamel"]); b.tube((-.68, -.38, .50), (-.68, -.38, .66), .016, M["brass"], 8); b.tube((-.68, -.38, .66), (-.55, -.38, .62), .014, M["brass"], 8)
    b.tube((-.85, -.76, 1.95), (.85, -.76, 1.95), .012, M["brass"], 6)
    for k in range(9):
        b.box(.30 + k * .06, -.775 + .02 * (k % 2), .22, .36 + k * .06, -.765 + .02 * (k % 2), 1.94, M["linen"])


def toilet(b, r):
    M = b.M
    b.cyl(0, -.42, 0, .30, .12, M["enamel"], .18, 18, False); b.cyl(0, -.42, .30, .40, .18, M["enamel"], .20, 18); blob(b, 0, -.42, .42, .20, .24, .025, M["enamel"], 18, .9); b.box(-.21, -.20, .36, .21, 0, .78, M["enamel"]); b.box(-.23, -.22, .78, .23, 0, .82, M["enamel"]); b.tube((-.15, -.21, .72), (-.15, -.25, .70), .01, M["brass"], 6)


def basin(b, r):
    M = b.M
    b.cyl(0, -.22, 0, .74, .09, M["enamel"], .07, 14, False); blob(b, 0, -.24, .80, .28, .23, .08, M["enamel"], 18, .6); blob(b, 0, -.26, .87, .20, .15, .015, M["iron"], 16, .8); b.tube((0, -.05, .86), (0, -.05, 1.0), .013, M["brass"], 6); b.tube((0, -.05, 1.0), (0, -.17, .97), .011, M["brass"], 6)
    b.box(-.28, -.035, 1.22, .28, 0, 1.92, M["walnut"]); b.box(-.24, -.042, 1.26, .24, -.035, 1.88, M["screen"])


def fireplace(b, r):
    M = b.M
    for s in (-1, 1):
        b.box(min(s * .48, s * .90), -.42, 0, max(s * .48, s * .90), 0, 1.18, M["stone"])
    b.box(-.90, -.42, .92, .90, 0, 1.18, M["stone"]); b.box(-.48, -.06, 0, .48, 0, .92, M["screen"]); b.box(-1.02, -.52, 1.18, 1.02, 0, 1.27, M["walnut"]); b.box(-.62, -.34, 1.27, .62, 0, 2.86, M["stone"]); b.box(-1.0, -.85, 0, 1.0, -.42, .05, M["stone"])
    for k in range(4):
        b.tube((-.30, -.30 + k * .06, .10 + .05 * (k % 2)), (.30, -.18 - k * .03, .12 + .06 * (k % 2)), .045, M["oak"], 8)
    blob(b, 0, -.22, .17, .20, .07, .05, M["glow"], 10, .8); b.box(-.8, -.2, 1.27, -.55, -.17, 1.50, M["walnut"]); b.box(-.77, -.205, 1.30, -.58, -.2, 1.47, M["paper"]); b.cyl(.6, -.25, 1.27, 1.42, .05, M["brass"], .03, 12); b.cyl(.6, -.25, 1.42, 1.58, .018, M["linen"], .018, 8)


def radio(b, r):
    M = b.M
    b.box(-.75, -.60, .72, .75, 0, .76, M["pine"]);
    for x in (-.70, .65):
        b.box(x, -.58, 0, x + .05, 0, .72, M["pine"])
    b.box(-.40, -.42, .76, .22, -.08, 1.12, M["g7"]); b.box(-.36, -.43, .94, .02, -.42, 1.08, M["glow"])
    for k in range(5):
        blob(b, -.32 + k * .11, -.435, .84, .025, .02, .025, M["brass"], 8, 1)
    b.box(.32, -.35, .76, .62, -.10, 1.05, M["oak"]); b.cyl(.0, -.52, .76, .78, .05, M["iron"], .05, 10); b.tube((.0, -.52, .78), (.02, -.50, 1.0), .007, M["brass"], 5); blob(b, .02, -.50, 1.03, .03, .03, .045, M["iron"], 8, 1)
    b.box(-.70, -.015, 1.20, .70, 0, 2.0, M["paper"]); b.beam((-.5, -.02, 1.4), (.2, -.02, 1.8), .006, M["g0"], .01); b.beam((.2, -.02, 1.8), (.5, -.02, 1.35), .006, M["g0"], .01); b.push((0, -.95, 0), math.pi); chair(b, 0, 0, 0, "walnut", "leather"); b.pop()


def pot_plant(b, r):
    M = b.M
    b.cyl(0, 0, 0, .30, .13, M["cloth2"], .18, 16, False); b.cyl(0, 0, .27, .28, .16, M["walnut"], .16, 16)
    for k in range(16):
        t, l, u = k * 2.4, r.uniform(.22, .42), r.uniform(.35, .75)
        p, q = (0, 0, .28), (l * .6 * math.cos(t), l * .6 * math.sin(t), .28 + u)
        e = (l * 1.2 * math.cos(t), l * 1.2 * math.sin(t), .24 + u * .85)
        w = (-math.sin(t) * .045, math.cos(t) * .045)
        for a, c, f, g in ((p, q, .3, 1.0), (q, e, 1.0, .05)):
            v = [(a[0] - w[0] * f, a[1] - w[1] * f, a[2]), (a[0] + w[0] * f, a[1] + w[1] * f, a[2]), (c[0] + w[0] * g, c[1] + w[1] * g, c[2]), (c[0] - w[0] * g, c[1] - w[1] * g, c[2])]
            b.poly(v, M["leaf"]); b.poly(v[::-1], M["leaf"])


def pictures(b, r):
    M = b.M
    for x, z, w, h in ((-.55, 1.45, .5, .38), (.10, 1.62, .32, .42), (.62, 1.40, .42, .32)):
        b.box(x - w / 2, -.025, z - h / 2, x + w / 2, 0, z + h / 2, M["walnut"]); b.box(x - w / 2 + .04, -.03, z - h / 2 + .04, x + w / 2 - .04, -.025, z + h / 2 - .04, M[f"g{r.randrange(10)}"])


def june_desk(b, r):
    M = b.M
    b.box(-.55, -.52, .68, .55, 0, .71, M["pine"]); [b.box(x, y, 0, x + .045, y + .045, .68, M["pine"]) for x in (-.54, .495) for y in (-.51, -.06)]
    for k in range(4):
        b.box(-.40 + k * .16, -.40 + .05 * (k % 2), .71, -.28 + k * .16, -.24 + .05 * (k % 2), .713, M["paper"])
    b.cyl(.42, -.12, .71, .81, .04, M["g1"], .04, 10); [b.tube((.42, -.12, .74), (.42 + .03 * math.cos(k), -.12 + .03 * math.sin(k), .92), .004, M[f"g{k}"], 5) for k in range(6)]
    b.box(-.50, -.012, 1.0, .50, 0, 1.6, M["pine"])
    for k in range(7):
        b.box(-.46 + (k % 4) * .24, -.016, 1.04 + .28 * (k // 4), -.27 + (k % 4) * .24, -.012, 1.27 + .28 * (k // 4), M["paper"] if k % 2 else M[f"g{k}"])
    b.push((0, -.78, 0), math.pi); chair(b, 0, 0, 0, "pine", "quilt"); b.pop()


PIECES = dict(shelf=shelf, books=lambda b, r: shelf(b, r, "book"), wall=wall_shelf, wallbooks=lambda b, r: wall_shelf(b, r, "book"), wallbottles=lambda b, r: wall_shelf(b, r, "bottle"), counter=counter, cold=fridge_case, table=cafe_table, booth=booth, bar=bar,
              backbar=back_bar, rack=clothes_rack, desk=desk, cabinet=cabinet, salon=salon_chair, washer=washer, waiting=waiting, tube=tube_lamp, pendant=pendant, sofa=sofa, armchair=armchair, lowtable=low_table, rug=rug, rug2=lambda b, r: rug(b, r, ("cloth", "linen", "cloth", "paper", "cloth")), rug3=lambda b, r: rug(b, r, ("walnut", "paper", "cloth2", "paper", "leather")), tv=tv, bookcase=bookcase, dining=dining,
              kitchen=kitchen, fridge=fridge, bed=bed, junebed=lambda b, r: bed(b, r, 1.0, "cloth2"), night=night_table, wardrobe=wardrobe, dresser=dresser, bath=bath, toilet=toilet, basin=basin, fireplace=fireplace, radio=radio, plant=pot_plant, pictures=pictures, junedesk=june_desk)


def build_kit(M):
    looks(M)
    X, out = collection("Kit_Inside", collection("Kit"), clear=True), {}
    for i, (k, f) in enumerate(PIECES.items()):
        b = Arch(M, 700 + i)
        f(b, random.Random(700 + i))
        out[k] = b.finish("IN_" + k, X)
    return out


# ------------------------------------------------------------------ what stands where
SHOPS = dict(food="FOOD GROCER MEATS DAIRY FISH DELI SWEETS EGG", cafe="COFFEE BAKERY FORK TABLE KETTLE SPOON POT TEA DONUTS CAFE PIZZA TAQUERIA", bar="LANTERN\u00a0BAR BOWL ANCHOR", books="BOOKS RECORDS MUSIC VIDEO STATIONERS PRINT MILL REEL",
             clothes="SHOES THREAD TAILORS OUTFITTERS DRY HABERDASHERY BRIDAL FABRICS QUILTS SADDLERY", office="SAVINGS BANK REALTY TRAVEL LEDGER LAW INSURANCE MUTUAL TAXIS", salon="BARBERS SALON TATTOO", laundry="LAUNDRY", clinic="CLINIC DENTAL HEARING OPTICAL")


def trade(name):
    """The sort of shop a sign promises. Anything not in the list sells mixed goods."""
    words = name.split()
    return next((k for k, v in SHOPS.items() if any(w in words for w in v.replace("\u00a0", " ").split())), "goods")


def furnish_shop(put, x0, y0, x1, y1, doors, kind, rnd):
    """put(piece, x, y, turn, z). The room is x0..x1 by y0..y1 with the street at y0; aisles in front of the doors stay free."""
    w, d = x1 - x0, y1 - y0
    P = math.pi
    free = lambda x, r: all(abs(x - u) > r for u in doors)
    lamps = [(x0 + w * (i + .5) / max(1, round(w / 3.4)), y0 + d * (j + .5) / max(1, round(d / 3.4))) for i in range(max(1, round(w / 3.4))) for j in range(max(1, round(d / 3.4)))]
    for x, y in lamps:
        put("pendant" if kind in ("cafe", "bar", "books") else "tube", x, y, 0, "top")
    sides = lambda piece, step=2.5, start=1.6: [(put(piece, x0 + .02, y, P / 2), put(piece, x1 - .02, y, -P / 2)) for y in [y0 + start + step * k + step / 2 for k in range(int((d - start - 1.0) / step))]]
    back = lambda piece, n=99, step=2.5: [put(piece, x0 + w / 2 + (k - (min(n, int((w - 1.6) / step)) - 1) / 2) * step, y1 - .02, 0) for k in range(min(n, int((w - 1.6) / step)))]
    xs = lambda gap, edge: [x0 + edge + (w - 2 * edge) * (i + .5) / max(1, int((w - 2 * edge) / gap)) for i in range(max(1, int((w - 2 * edge) / gap)))]
    if kind in ("food", "goods", "books"):
        side = {"food": "wall", "goods": "wall", "books": "wallbooks"}[kind]
        sides(side); back("cold" if kind == "food" else side)
        for x in xs(2.4, 1.3):
            for y in ([y0 + 3.4 + 2.5 * k for k in range(int((d - 5.4) / 2.5))]):
                put("books" if kind == "books" else "shelf", x, y, P / 2)
        put("counter", next((x for x in (x0 + 2.2, x1 - 2.2) if free(x, 1.9)), x0 + 2.2), y0 + 1.5, 0)
    elif kind == "cafe":
        back("backbar", 2, 3.1); put("counter", x0 + w / 2 - 1.3, y1 - 1.6, 0); put("counter", x0 + w / 2 + 1.3, y1 - 1.6, 0)
        for x in xs(1.9, .9):
            for k in range(int((d - 3.6) / 2.2)):
                y = y0 + 1.2 + 2.2 * k
                if free(x, .95) or k > 1:
                    put("table", x, y, rnd.uniform(-.5, .5))
        put("plant", x0 + .4, y0 + .4, 0); put("pictures", x0 + .01, y0 + d / 2, P / 2); put("pictures", x1 - .01, y0 + d / 2, -P / 2)
    elif kind == "bar":
        back("backbar", 3, 3.1)
        for x in xs(3.1, .5)[:3]:
            put("bar", x, y1 - 1.55, 0)
        for y in [y0 + 1.6 + 1.5 * k for k in range(int((d - 4.8) / 1.5))]:
            put("booth", x0 + 1.25, y, 0); put("booth", x1 - 1.25, y, 0)
        put("pictures", x0 + .01, y0 + d * .4, P / 2)
    elif kind == "clothes":
        sides("wall", 2.5, 3.0)
        for x in xs(2.3, 1.4):
            for k in range(int((d - 3.4) / 1.6)):
                put("rack", x, y0 + 2.6 + 1.6 * k, rnd.uniform(-.06, .06))
        put("counter", x0 + w / 2, y1 - .9, 0); put("plant", x0 + .4, y0 + .4, 0)
    elif kind == "office":
        for x in xs(2.6, .8):
            for k in range(int((d - 2.6) / 2.6)):
                put("desk", x, y0 + 3.3 + 2.6 * k, P)
        put("waiting", x0 + .06, y0 + 1.5, P / 2); put("plant", x1 - .5, y0 + .5, 0); back("cabinet", 4, 1.0); put("pictures", x1 - .01, y0 + d / 2, -P / 2)
    elif kind == "salon":
        for y in [y0 + 2.6 + 1.7 * k for k in range(int((d - 3.4) / 1.7))]:
            put("salon", x0 + .02, y, P / 2)
        put("waiting", x1 - .06, y0 + 2.6, -P / 2); put("wallbottles", x0 + w / 2, y1 - .02, 0); put("counter", x1 - 2.0, y1 - 2.2, -P / 2)
    elif kind == "laundry":
        for y in [y0 + 1.6 + .72 * k for k in range(int((d - 2.2) / .72))]:
            put("washer", x0 + .04, y, P / 2); put("washer", x1 - .04, y, -P / 2)
        put("waiting", x0 + w / 2, y1 - .1, 0); put("table", x0 + w / 2, y0 + d / 2, 0)
    else:
        put("waiting", x0 + .06, y0 + 2.2, P / 2); put("waiting", x0 + .06, y0 + 4.2, P / 2); put("counter", x0 + w / 2, y1 - 2.4, 0); put("desk", x1 - 1.6, y0 + 3.6, P); put("cabinet", x0 + w / 2 - 1, y1 - .02, 0); put("cabinet", x0 + w / 2 + 1, y1 - .02, 0); put("plant", x1 - .5, y0 + .5, 0)


# x, y in the house's own frame (metres), turn, height: 0 ground floor, 1 upper floor, .9 and 1.9 their ceilings. One line per room of the plan.
FARMHOUSE = [
    ("fireplace", 7.32, -1.7, -90, 0), ("rug", 4.6, -2.2, 90, 0), ("sofa", 1.80, -1.9, 90, 0), ("lowtable", 4.0, -1.9, 90, 0), ("armchair", 5.7, -4.3, 150, 0), ("tv", 7.30, -4.6, -90, 0),
    ("bookcase", 7.32, .55, -90, 0), ("plant", 2.2, .6, 0, 0), ("plant", 6.8, -5.4, 0, 0), ("pictures", 1.78, .3, 90, 0), ("pendant", 4.5, -2.4, 0, .9),
    ("dining", 4.9, 3.4, 0, 0), ("rug3", 4.9, 3.4, 0, 0), ("dresser", 2.58, 4.6, 90, 0), ("plant", 6.9, 5.4, 0, 0), ("pictures", 6.6, 1.22, 180, 0), ("pendant", 4.9, 3.4, 0, .9),
    ("kitchen", -1.45, 5.82, 0, 0), ("fridge", .82, 3.6, -90, 0), ("table", -1.6, 3.0, 30, 0), ("tube", -1.4, 3.4, 90, .9), ("pictures", -3.67, 1.9, 90, 0), ("wall", 2.42, 4.45, -90, 0),
    ("tube", 1.7, 4.5, 90, .9),
    ("washer", -6.5, 5.82, 0, 0), ("washer", -5.75, 5.82, 0, 0), ("basin", -4.6, 2.42, 180, 0), ("cabinet", -6.6, 2.42, 180, 0), ("tube", -5.5, 4.2, 0, .9),
    ("bath", -6.4, 2.26, 0, 0), ("toilet", -7.32, .1, 90, 0), ("basin", -5.0, -.62, 180, 0), ("tube", -5.5, .8, 0, .9),
    ("junebed", -7.32, -5.2, 90, 0), ("radio", -5.0, -.78, 0, 0), ("night", -7.32, -4.2, 90, 0), ("bookcase", -3.4, -5.82, 180, 0), ("rug2", -4.9, -3.2, 0, 0), ("plant", -7.0, -1.2, 0, 0),
    ("pictures", -2.68, -3.5, -90, 0), ("pendant", -4.9, -3.2, 0, .9),
    ("rug", -1.0, -1.2, 90, 0), ("pictures", -2.52, -2.7, 90, 0), ("pendant", -1.0, -1.2, 0, .9), ("dresser", -2.52, -4.7, 90, 0), ("plant", 1.3, -5.5, 0, 0), ("pendant", -.5, -4.6, 0, .9),
    ("bed", 7.32, -1.2, -90, 1), ("night", 7.32, .05, -90, 1), ("night", 7.32, -2.45, -90, 1), ("dresser", 1.78, -2.4, 90, 1), ("wardrobe", 3.8, 1.52, 0, 1), ("rug2", 4.9, -1.2, 0, 1),
    ("plant", 2.3, -5.4, 0, 1), ("armchair", 6.6, -5.1, 145, 1), ("pictures", 5.4, 1.52, 0, 1), ("pendant", 4.5, -2.0, 0, 1.9),
    ("junebed", 7.32, 4.9, -90, 1), ("night", 7.32, 4.0, -90, 1), ("junedesk", 5.4, 1.68, 180, 1), ("bookcase", 3.9, 1.68, 180, 1), ("wardrobe", 2.45, 5.82, 0, 1), ("rug", 4.5, 3.7, 0, 1),
    ("plant", 6.9, 2.1, 0, 1), ("pendant", 4.5, 3.7, 0, 1.9),
    ("bed", -7.32, 4.3, 90, 1), ("night", -7.32, 3.05, 90, 1), ("dresser", -4.6, 1.68, 180, 1), ("wardrobe", -1.58, 4.5, -90, 1), ("rug3", -4.4, 3.7, 0, 1), ("plant", -2.1, 5.4, 0, 1),
    ("pendant", -4.4, 3.7, 0, 1.9),
    ("bath", -6.4, 1.52, 0, 1), ("toilet", -7.32, -.6, 90, 1), ("basin", -5.0, -3.32, 180, 1), ("plant", -3.1, 1.2, 0, 1), ("tube", -5.0, -.9, 0, 1.9), ("toilet", -7.32, -4.6, 90, 1),
    ("basin", -5.8, -3.48, 0, 1), ("basin", -5.0, -3.48, 0, 1), ("tube", -5.0, -4.6, 0, 1.9),
    ("rack", -.6, -3.8, 0, 1), ("rack", -.6, -5.3, 0, 1), ("tube", -.5, -4.6, 0, 1.9), ("rug3", -1.0, -1.2, 90, 1), ("plant", -1.1, 5.4, 0, 1), ("bookcase", .5, 5.82, 0, 1),
    ("pictures", -2.52, -2.4, 90, 1), ("pendant", -.6, -1.0, 0, 1.9), ("pendant", .1, 3.6, 0, 1.9),
]
