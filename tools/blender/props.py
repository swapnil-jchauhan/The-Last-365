"""Vehicles, street furniture, farm and camp things. Vehicles face +X; everything else faces -Y."""
import math

from mathutils import Vector

import arch
from arch import Arch, door, win
from core import cards, collection, flat, glass, painted, scan, sign, textured


def mats():
    M = arch.roles()
    M.update(
        paint=flat("V_paint", "7c2f2a", 0.22, 0.35, wear=0.05), paint2=flat("V_paint2", "e4e1d8", 0.3, 0.2, wear=0.06), tyre=flat("tyre", "17181a", 0.9), rim=flat("rim", "a9adb0", 0.3, 0.85),
        vglass=glass("car_glass"), head=flat("headlight", "f3f1e4", 0.12, 0.1), tail=flat("taillight", "7d1210", 0.2), chrome=flat("chrome", "c6cacc", 0.18, 0.9), black=flat("plastic_black", "1b1c1e", 0.6),
        pole=textured("pole_wood", "bark_brown_01", 1.2, "5c4a3a", 0.6), galv=painted("galvanised", "8f979b", "metal", 0.5, 0.25, metal=0.6), steel=flat("steel_grey", "8b9094", 0.45, 0.7),
        rust=flat("rust", "6b3a22", 0.9, 0.2, wear=0.3), red=flat("paint_red", "9a241c", 0.45), white=flat("paint_white", "e9e7e0", 0.5), green=flat("paint_green", "2f5a3c", 0.5), blue=flat("paint_blue", "2c5273", 0.45),
        yellow=flat("paint_yellow", "d9a321", 0.45), orange=flat("paint_orange", "c75c1e", 0.5), porcelain=flat("porcelain", "7a4a35", 0.25), plank=textured("planks", "weathered_brown_planks", 1.8, "7a6047", 0.5),
        grey_plank=textured("planks_grey", "weathered_brown_planks", 1.8, "8f8a80", 0.7), hay=textured("hay", "forrest_ground_03", 0.7, "b8944a", 0.75), canvas=flat("canvas", "8a7f5c", 0.9), canvas2=flat("canvas_blue", "4c6a7a", 0.9),
        fence=arch.siding("fence_boards", "8a7258", True), lamp=arch.window_glass("H_lit", 1), wire=flat("wire", "101112", 0.7), beacon=flat("beacon", "ff3b20", 0.3, emit=6.0))
    return M


# ------------------------------------------------------------------ vehicles
def wheel(b, x, y, r, w, s):
    """Tyre and rim; s is the side it faces (-1 or 1)."""
    M, n = b.M, 18
    a = [2 * math.pi * i / n for i in range(n + 1)]
    P = lambda t, rr, yy: (x + rr * math.cos(t), y + s * yy, r + rr * math.sin(t))
    prof = [(r * 0.62, w * 0.42, M["tyre"]), (r * 0.94, w * 0.5, M["tyre"]), (r, w * 0.36, M["tyre"]), (r, -w * 0.36, M["tyre"])]
    for (r0, y0, m), (r1, y1, _) in zip(prof, prof[1:]):
        for i in range(n):
            q = [P(a[i], r0, y0), P(a[i + 1], r0, y0), P(a[i + 1], r1, y1), P(a[i], r1, y1)]
            b.poly(q if s < 0 else q[::-1], m)
    q = [P(t, r * 0.62, w * 0.30) for t in a[:-1]]
    b.poly(q if s < 0 else q[::-1], M["black"])
    for k in range(5):
        t = k * 2 * math.pi / 5
        b.beam(P(t, 0, w * 0.38), P(t, r * 0.60, w * 0.36), r * 0.22, M["rim"], 0.04)
    for i in range(n):
        q = [P(a[i], r * 0.54, w * 0.40), P(a[i + 1], r * 0.54, w * 0.40), P(a[i + 1], r * 0.64, w * 0.42), P(a[i], r * 0.64, w * 0.42)]
        b.poly(q if s < 0 else q[::-1], M["rim"])


def shell(b, st, mat, half=0.90):
    """Smooth body from stations (x, bottom, top, half-width factor)."""
    ring = lambda x, zb, zt, k: [(x, half * k * u, zb + (zt - zb) * v) for u, v in ((-.84, 0), (-.97, .16), (-1, .42), (-.985, .72), (-.93, .90), (-.80, .985), (-.4, 1.02), (0, 1.03))]
    full = lambda r: r + [(p[0], -p[1], p[2]) for p in r[-2::-1]]
    R = [full(ring(*s)) for s in st]
    for A, B in zip(R, R[1:]):
        for i in range(len(A) - 1):
            b.poly([A[i], B[i], B[i + 1], A[i + 1]][::-1], mat)
    b.poly(R[0], mat); b.poly(R[-1][::-1], mat)


def cabin(b, xs, z0, z1, wb, wr, pillars, mat, roof=None, glassy=True):
    """Glasshouse. xs = windscreen foot, roof front, roof rear, rear foot."""
    M = b.M
    a, c, d, e = xs
    for s in (-1, 1):
        lo, hi = lambda x: (x, s * wb, z0), lambda x: (x, s * wr, z1)
        top = lambda x: a + (c - a) * (x - a) / (c - a) if x > c else x
        q = [lo(a), lo(e), hi(d), hi(c)]
        b.poly(q if s > 0 else q[::-1], M["vglass"] if glassy else mat)
        for x in pillars:
            b.beam((x, s * (wb + 0.004), z0), (x, s * (wr + 0.004), z1), 0.07, mat, 0.03)
        b.beam(lo(a), hi(c), 0.07, mat, 0.05); b.beam(lo(e), hi(d), 0.09, mat, 0.05)
        b.beam((a, s * wb, z0), (e, s * wb, z0), 0.03, M["black"], 0.03)
    b.poly([(a, -wb, z0), (a, wb, z0), (c, wr, z1), (c, -wr, z1)], M["vglass"])
    b.poly([(e, wb, z0), (e, -wb, z0), (d, -wr, z1), (d, wr, z1)], M["vglass"])
    m = roof or mat
    for y0, y1, h0, h1 in ((-wr - .02, -wr * .6, 0, .035), (-wr * .6, wr * .6, .035, .035), (wr * .6, wr + .02, .035, 0)):
        b.poly([(d - .03, y0, z1 + h0), (c + .03, y0, z1 + h0), (c + .03, y1, z1 + h1), (d - .03, y1, z1 + h1)], m)
    b.box(d - .03, -wr - .02, z1 - .05, c + .03, wr + .02, z1 + .002, m, "t")


def seams(b, xs, z0, z1, w):
    for s in (-1, 1):
        for x in xs:
            b.box(x - .006, s * w - .012, z0, x + .006, s * w + .012, z1, b.M["black"])


def lights(b, xf, xr, w, zf, zr, grille=True):
    M = b.M
    for s in (-1, 1):
        b.cbox(xf, s * (w - .24), zf - .07, .10, .36, .16, M["head"]); b.cbox(xf + .01, s * (w - .24), zf - .09, .06, .42, .03, M["chrome"])
        b.cbox(xr, s * (w - .20), zr - .08, .10, .28, .20, M["tail"])
    if grille:
        b.cbox(xf, 0, zf - .10, .08, w * 1.05, .20, M["black"])
        for k in range(4):
            b.cbox(xf + .035, 0, zf - .08 + k * .05, .03, w * 1.03, .014, M["chrome"])
    b.cbox(xf - .02, 0, zf - .38, .20, w * 1.86, .20, M["black"]); b.cbox(xr + .02, 0, zr - .42, .20, w * 1.84, .20, M["black"])
    b.cbox(xf + .085, 0, zf - .35, .01, .46, .12, M["white"]); b.cbox(xr - .085, 0, zr - .38, .01, .46, .12, M["white"])


def mirrors(b, x, z, w):
    for s in (-1, 1):
        b.cbox(x, s * (w + .10), z, .10, .20, .15, b.M["black"])


def under(b, x0, x1, w, axles, r, tw=.22):
    b.box(x0, -w * .86, r * .55, x1, w * .86, r * 1.2, b.M["black"])
    for x in axles:
        for s in (-1, 1):
            t = [math.pi * i / 10 for i in range(11)]                # dark wheel arch with a lip
            q = [(x + r * 1.17 * math.cos(k), s * (w + .008), r + r * 1.17 * math.sin(k)) for k in t]
            b.poly(q[::-1] if s > 0 else q, b.M["black"])
            for k in range(10):
                b.beam((q[k][0], s * (w + .01), q[k][2]), (q[k + 1][0], s * (w + .01), q[k + 1][2]), .045, b.M["paint"], .05)
            wheel(b, x, s * (w - tw * .30), r, tw, s)


def sedan(b, police=False):
    p, w = b.M["paint"], .90
    shell(b, [(-2.36, .42, .82, .84), (-2.28, .34, .95, .94), (-1.7, .30, 1.00, .99), (-.9, .28, .97, 1), (.7, .28, .97, 1), (1.4, .30, .93, .99), (2.05, .33, .84, .95), (2.30, .38, .74, .86), (2.36, .44, .66, .80)], p, w)
    cabin(b, (1.02, .28, -.98, -1.72), .95, 1.42, .82, .66, (-.28,), p); seams(b, (.92, -.28, -1.2), .42, .94, w * .995)
    under(b, -2.1, 2.1, w, (-1.42, 1.42), .33); lights(b, 2.33, -2.34, w * .86, .68, .80); mirrors(b, .78, .98, w)
    for x in (-.05, -1.02):
        for s in (-1, 1):
            b.cbox(x, s * (w + .005), .82, .17, .03, .03, b.M["chrome"])
    if police:
        for s in (-1, 1):
            b.box(-1.18, s * (w + .006) - .004, .42, .90, s * (w + .006) + .004, .93, b.M["paint2"])
        b.cbox(-.1, 0, 1.46, .26, 1.1, .05, b.M["black"]); b.cbox(-.1, -.30, 1.50, .22, .48, .11, b.M["red"]); b.cbox(-.1, .30, 1.50, .22, .48, .11, b.M["blue"])
        for y in (-.35, .35):
            b.cbox(2.46, y, .40, .06, .07, .48, b.M["black"])
        b.cbox(2.46, 0, .62, .05, .9, .06, b.M["black"])


def suv(b):
    p, w = b.M["paint"], .95
    shell(b, [(-2.30, .50, .98, .90), (-2.24, .42, 1.10, .97), (-1.2, .38, 1.12, 1), (.8, .38, 1.12, 1), (1.5, .40, 1.08, .99), (2.10, .44, 1.00, .95), (2.30, .50, .90, .88)], p, w)
    cabin(b, (1.10, .52, -2.02, -2.22), 1.10, 1.72, .88, .76, (-.25, -1.25), p); seams(b, (1.0, -.25, -1.2), .52, 1.08, w * .995)
    under(b, -2.0, 2.1, w, (-1.38, 1.42), .38, .25); lights(b, 2.27, -2.27, w * .88, .84, 1.0); mirrors(b, .9, 1.14, w)
    for s in (-1, 1):
        b.beam((-1.9, s * .62, 1.80), (.3, s * .62, 1.80), .04, b.M["black"])


def pickup(b, utility=False):
    p, w = b.M["paint"], .98
    shell(b, [(-.72, .50, 1.14, .985), (-.3, .46, 1.14, 1), (1.2, .46, 1.14, 1), (1.7, .48, 1.12, .99), (2.45, .52, 1.05, .95), (2.62, .56, .96, .90)], p, w)
    cabin(b, (1.42, .86, -.48, -.70), 1.12, 1.76, .90, .78, (.12,), p); seams(b, (1.3, .12, -.62), .56, 1.10, w * .995)
    under(b, -2.6, 2.4, w * .98, (-1.75, 1.75), .40, .27); lights(b, 2.60, -2.74, w * .90, .86, .94); mirrors(b, 1.15, 1.16, w)
    if utility:                                                    # the line crew's truck: tool lockers and a ladder rack
        for s in (-1, 1):
            b.box(-2.72, s * .72 - .26, .62, -.76, s * .72 + .26, 1.42, b.M["paint2"])
            for k in range(3):
                x = -2.62 + k * .64
                b.box(x, s * .985 - .012, .74, x + .56, s * .985 + .012, 1.34, b.M["white"]); b.cbox(x + .28, s * 1.0, 1.0, .10, .03, .04, b.M["black"])
        b.box(-2.72, -.46, .62, -.76, .46, .72, b.M["steel"])
        for x in (-2.6, -.85):
            for s in (-1, 1):
                b.beam((x, s * .9, 1.42), (x, s * .9, 2.0), .06, b.M["black"])
            b.beam((x, -.92, 2.0), (x, .92, 2.0), .06, b.M["black"])
        for y in (.35, .75):
            b.beam((-2.9, y, 2.07), (1.5, y, 2.07), .05, b.M["orange"], .08)
        for k in range(14):
            b.beam((-2.75 + k * .31, .35, 2.07), (-2.75 + k * .31, .75, 2.07), .035, b.M["orange"])
        b.cbox(.2, 0, 1.80, .22, .6, .10, b.M["orange"])
    else:
        for y0, y1 in ((-w, -w + .09), (w - .09, w)):
            b.box(-2.72, y0, .60, -.72, y1, 1.16, p)
        b.box(-2.74, -w, .60, -2.66, w, 1.14, p); b.box(-2.7, -w + .08, .60, -.72, w - .08, .70, b.M["black"])


def van(b):
    p, w = b.M["paint"], .98
    shell(b, [(-2.6, .42, 1.18, .96), (-2.5, .38, 1.2, 1), (1.6, .38, 1.2, 1), (2.2, .42, 1.08, .97), (2.55, .48, .92, .88)], p, w)
    b.box(-2.56, -w * .97, 1.15, .95, w * .97, 2.15, p, "b"); cabin(b, (1.95, 1.15, .95, .90), 1.14, 2.05, .93, .84, (), p)
    under(b, -2.3, 2.2, w, (-1.6, 1.6), .36, .24); lights(b, 2.52, -2.6, w * .88, .82, 1.0); mirrors(b, 1.5, 1.2, w); seams(b, (1.6, .8, -.4), .5, 2.0, w * .985)


def box_truck(b):
    p, w = b.M["paint"], 1.08
    shell(b, [(1.55, .6, 1.4, .98), (1.7, .55, 1.4, 1), (3.1, .55, 1.35, .98), (3.45, .6, 1.15, .92)], p, w); cabin(b, (3.05, 2.55, 1.62, 1.58), 1.36, 2.25, 1.0, .92, (), p)
    b.box(-3.6, -1.2, 1.05, 1.45, 1.2, 3.35, b.M["paint2"]); b.box(-3.6, -1.22, .98, 1.45, 1.22, 1.10, b.M["steel"])
    for z in (1.5, 2.0, 2.5, 3.0):
        b.box(-3.63, -1.1, z, -3.59, 1.1, z + .03, b.M["steel"])
    under(b, -3.4, 3.2, w, (-2.2, 2.5), .46, .30); lights(b, 3.42, -3.62, w * .9, 1.0, 1.0); mirrors(b, 2.8, 1.5, w)


def bus(b):
    """The school bus that takes June."""
    Y, w = b.M["yellow"], 1.18
    b.box(-5.2, -w, .62, 3.4, w, 2.85, Y, "t")
    for y0, y1, h0, h1 in ((-w, -w * .7, 0, .16), (-w * .7, w * .7, .16, .16), (w * .7, w, .16, 0)):
        b.poly([(-5.2, y0, 2.85 + h0), (3.4, y0, 2.85 + h0), (3.4, y1, 2.85 + h1), (-5.2, y1, 2.85 + h1)], b.M["white"])
    for x, f in ((-5.2, 1), (3.4, 0)):
        q = [(x, -w, 2.85), (x, -w * .7, 3.01), (x, w * .7, 3.01), (x, w, 2.85)]
        b.poly(q if f else q[::-1], Y)
    shell(b, [(3.3, .6, 1.62, .86), (3.5, .58, 1.62, .88), (4.6, .58, 1.48, .84), (4.85, .62, 1.3, .78)], Y, w)
    for s in (-1, 1):
        for i in range(10):
            x = -4.9 + i * .82
            b.box(x, s * (w + .004) - .008, 1.75, x + .70, s * (w + .004) + .008, 2.45, b.M["vglass"])
        for z in (.95, 1.3, 1.62):
            b.box(-5.2, s * (w + .012) - .012, z, 3.4, s * (w + .012) + .012, z + .06, b.M["black"])
    b.box(3.40, -1.0, 1.75, 3.42, 1.0, 2.62, b.M["vglass"]); b.box(-5.23, -.95, 1.7, -5.2, .95, 2.5, b.M["vglass"])
    b.box(2.55, -w - .02, .7, 3.25, -w, 2.6, b.M["vglass"])
    for x in (3.42, -5.22):
        for y in (-.9, -.6, .6, .9):
            b.cbox(x, y, 2.70, .05, .18, .15, b.M["tail"] if abs(y) > .8 else b.M["orange"])
    under(b, -5.0, 4.4, w, (-3.2, 3.9), .50, .30); lights(b, 4.83, -5.22, w * .8, 1.0, 1.0); mirrors(b, 3.6, 2.0, w)


def semi(b, tanker=False):
    p, w = b.M["paint"], 1.22
    shell(b, [(5.0, .75, 1.75, .96), (5.2, .7, 1.75, .97), (6.9, .7, 1.6, .92), (7.25, .75, 1.4, .86)], p, w); cabin(b, (6.0, 5.6, 4.2, 4.15), 1.72, 2.75, 1.10, 1.02, (4.9,), p)
    b.box(3.1, -1.15, .95, 4.3, 1.15, 3.35, p)
    for s in (-1, 1):
        b.cyl(4.15, s * 1.25, .9, 3.8, .09, b.M["chrome"], n=10); b.push((4.6, s * 1.12, .45)); b.box(-.75, -.25, 0, .75, .25, .5, b.M["chrome"]); b.pop()
    if tanker:
        n = 20; a = [2 * math.pi * i / n for i in range(n + 1)]; P = lambda x, r, t: (x, r * math.cos(t), 2.35 + r * .92 * math.sin(t))
        for (x0, r0), (x1, r1) in (((-7.0, .8), (-6.7, 1.2)), ((-6.7, 1.2), (2.4, 1.2)), ((2.4, 1.2), (2.7, .8))):
            for i in range(n):
                b.poly([P(x0, r0, a[i]), P(x1, r1, a[i]), P(x1, r1, a[i + 1]), P(x0, r0, a[i + 1])][::-1], b.M["chrome"])
        b.poly([P(-7.0, .8, t) for t in a[:-1]], b.M["chrome"]); b.poly([P(2.7, .8, t) for t in a[:-1]][::-1], b.M["chrome"])
    else:
        b.box(-7.2, -1.28, 1.25, 2.7, 1.28, 4.0, b.M["paint2"])
        for i in range(17):
            for s in (-1, 1):
                b.box(-7.1 + i * .6, s * 1.29 - .012, 1.3, -7.05 + i * .6, s * 1.29 + .012, 3.95, b.M["steel"])
    b.box(-7.1, -.5, .9, 3.6, .5, 1.2, b.M["black"])
    for x in (-6.2, -5.0, 3.2, 4.3, 6.3):
        for s in (-1, 1):
            wheel(b, x, s * 1.05, .50, .34, s)
    lights(b, 7.22, -7.2, 1.05, 1.15, 1.1)


def tractor(b):
    G, k = b.M["paint"], b.M["black"]
    b.box(.1, -.36, .85, 2.1, .36, 1.55, G); b.box(2.08, -.33, .88, 2.14, .33, 1.5, k); b.box(-1.1, -.3, .6, 2.0, .3, .9, k)
    cabin(b, (.2, .05, -1.05, -1.15), 1.35, 2.55, .68, .66, (-.5,), G, b.M["white"]); b.box(-1.15, -.66, .95, .2, .66, 1.36, G); b.cyl(1.5, .28, 1.5, 2.5, .05, b.M["chrome"], n=8)
    for s in (-1, 1):
        wheel(b, -.75, s * .95, .85, .48, s); wheel(b, 1.65, s * .82, .50, .30, s); b.cbox(-.75, s * .95, 1.72, 1.2, .5, .06, G)
    b.cbox(2.15, .2, 1.2, .04, .18, .14, b.M["head"]); b.cbox(2.15, -.2, 1.2, .04, .18, .14, b.M["head"])


def wagon(b, kind="box"):
    """Freight car, 14 m, wheels on two bogies."""
    M = b.M
    b.box(-7, -1.35, 1.0, 7, 1.35, 1.25, M["black"])
    if kind == "box":
        b.box(-6.9, -1.45, 1.25, 6.9, 1.45, 4.0, M["paint"], "b")
        for i in range(24):
            for s in (-1, 1):
                b.cbox(-6.6 + i * .574, s * 1.47, 1.3, .07, .06, 2.62, M["paint"])
        for s in (-1, 1):
            b.cbox(0, s * 1.53, 1.35, 3.0, .08, 2.5, M["paint"]); b.box(-3.2, s * 1.52 - .05, 3.86, 3.2, s * 1.52 + .05, 3.95, M["steel"])
        b.box(-6.95, -1.5, 4.0, 6.95, 1.5, 4.08, M["galv"])
    elif kind == "hopper":
        b.box(-6.7, -1.45, 2.0, 6.7, 1.45, 3.7, M["paint"], "bt")
        b.poly([(-6.6, -1.4, 3.35), (6.6, -1.4, 3.35), (6.6, 1.4, 3.35), (-6.6, 1.4, 3.35)], flat("coal", "1c1b1a", .95, wear=.4))
        for x in (-4, 0, 4):
            b.hexa([(x - .6, -.6, 1.1), (x + .6, -.6, 1.1), (x + .6, .6, 1.1), (x - .6, .6, 1.1), (x - 2.2, -1.42, 2.05), (x + 2.2, -1.42, 2.05), (x + 2.2, 1.42, 2.05), (x - 2.2, 1.42, 2.05)], M["paint"])
        for i in range(13):
            for s in (-1, 1):
                b.cbox(-6.4 + i * 1.066, s * 1.48, 2.0, .09, .08, 1.7, M["paint"])
    else:
        n = 22; a = [2 * math.pi * i / n for i in range(n + 1)]; P = lambda x, r, t: (x, r * math.cos(t), 2.75 + r * math.sin(t))
        for (x0, r0), (x1, r1) in (((-6.6, .7), (-6.1, 1.4)), ((-6.1, 1.4), (6.1, 1.4)), ((6.1, 1.4), (6.6, .7))):
            for i in range(n):
                b.poly([P(x0, r0, a[i]), P(x1, r1, a[i]), P(x1, r1, a[i + 1]), P(x0, r0, a[i + 1])][::-1], M["paint"])
        b.poly([P(-6.6, .7, t) for t in a[:-1]], M["paint"]); b.poly([P(6.6, .7, t) for t in a[:-1]][::-1], M["paint"])
        b.cyl(0, 0, 4.1, 4.5, .5, M["paint"], n=14); b.box(-5, -.35, 4.2, 5, .35, 4.25, M["galv"])
        for x in (-5.2, 5.2):
            b.box(x - .3, -1.3, 1.25, x + .3, 1.3, 1.9, M["black"])
    for x in (-5, 5):
        b.box(x - 1.3, -1.0, .45, x + 1.3, 1.0, .85, M["black"])
        for dx in (-.85, .85):
            for s in (-1, 1):
                wheel(b, x + dx, s * .74, .46, .14, s)
    for s in (-1, 1):
        b.box(s * 7.0, -.15, .95, s * 7.5, .15, 1.2, M["black"]) if s > 0 else b.box(-7.5, -.15, .95, -7.0, .15, 1.2, M["black"])
        for k in range(7):
            b.beam((s * 6.96, .9, 1.3 + k * .4), (s * 6.96, 1.35, 1.3 + k * .4), .03, M["steel"])


def camper(b):
    b.box(-2.7, -1.1, .55, 2.5, 1.1, 2.6, b.M["paint2"]); b.box(-2.72, -1.12, 1.25, 2.52, 1.12, 1.5, b.M["paint"]); b.box(-2.75, -1.15, 2.6, 2.55, 1.15, 2.72, b.M["white"])
    for x, w in ((-1.7, 1.1), (1.5, .9)):
        b.box(x - w / 2, -1.125, 1.6, x + w / 2, -1.1, 2.2, b.M["glass"])
    b.box(-.4, -1.125, .7, .3, -1.1, 2.4, b.M["white"]); b.box(-.25, -1.135, 1.7, .15, -1.12, 2.25, b.M["glass"]); b.box(-.45, -1.6, .3, .35, -1.15, .38, b.M["steel"])
    for s in (-1, 1):
        wheel(b, 0, s * 1.0, .34, .2, s)
    b.beam((2.5, -.5, .5), (3.7, 0, .5), .08, b.M["black"]); b.beam((2.5, .5, .5), (3.7, 0, .5), .08, b.M["black"]); b.cyl(3.5, 0, 0, .5, .05, b.M["black"])
    b.poly([(-2.4, -1.12, 2.5), (-2.4, -3.0, 2.15), (.5, -3.0, 2.15), (.5, -1.12, 2.5)], b.M["canvas2"]); b.tube((-2.35, -2.95, 0), (-2.35, -2.95, 2.15), .025, b.M["steel"]); b.tube((.45, -2.95, 0), (.45, -2.95, 2.15), .025, b.M["steel"])


VEHICLES = dict(sedan=sedan, police=lambda b: sedan(b, True), suv=suv, pickup=pickup, linetruck=lambda b: pickup(b, True), van=van, boxtruck=box_truck, bus=bus, semi=semi, tanker=lambda b: semi(b, True), tractor=tractor,
                boxcar=wagon, hopper=lambda b: wagon(b, "hopper"), tankcar=lambda b: wagon(b, "tank"), camper=camper)
PAINTS = ["7c2f2a", "2f4a63", "c9cac6", "3d4a3c", "1f2226", "8a8f92", "a58a5a", "5a2f3f", "e0ddd2", "41707a", "6d5a48", "b8652a"]


def repaint(ob, colour, second=None):
    pal = {"V_paint": flat("car_" + colour, colour, 0.22, 0.35, wear=0.05)}
    if second:
        pal["V_paint2"] = flat("car2_" + second, second, 0.35, 0.1, wear=0.08)
    return arch.dress(ob, pal)


# ------------------------------------------------------------- street furniture
def power_pole(b, transformer=False):
    M = b.M
    b.cyl(0, 0, -1, 10.2, .17, M["pole"], .11, 10); b.box(-1.25, -.07, 9.35, 1.25, .07, 9.50, M["pole"]); b.box(-.9, -.06, 8.35, .9, .06, 8.48, M["pole"])
    for s in (-1, 1):
        b.beam((s * .75, -.09, 9.36), (0, -.13, 8.75), .05, M["steel"])
    for x in (-1.1, -.45, 1.1):
        b.cyl(x, 0, 9.5, 9.58, .045, M["porcelain"], .06, 8); b.cyl(x, 0, 9.58, 9.72, .06, M["porcelain"], .03, 8)
    for x in (-.8, .8):
        b.cyl(x, 0, 8.48, 8.60, .05, M["porcelain"], .03, 8)
    if transformer:
        b.cyl(.34, -.24, 7.2, 8.05, .24, M["steel"], n=16); b.cyl(.34, -.24, 8.05, 8.12, .26, M["steel"], .1, 16); b.box(.05, -.2, 7.4, .2, -.05, 7.9, M["steel"])
        for x in (.24, .44):
            b.cyl(x, -.24, 8.08, 8.28, .035, M["porcelain"], n=8); b.tube((x, -.24, 8.28), (x * 2.2, -.02, 9.5), .010, M["wire"], 4)
    b.box(-.12, -.21, 1.5, .12, -.185, 1.75, M["yellow"])
    for k in range(9):
        b.box(-.28 if k % 2 else .10, -.02, 3 + k * .45, -.10 if k % 2 else .28, .02, 3.03 + k * .45, M["steel"])


POLE_TOPS = [(-1.1, 9.72), (-.45, 9.72), (1.1, 9.72), (-.8, 8.6), (.8, 8.6)]


def wire(b, p, q, sag, mat, r=.012, n=7):
    p, q = Vector(p), Vector(q)
    pts = [p.lerp(q, i / n) - Vector((0, 0, sag * 4 * (i / n) * (1 - i / n))) for i in range(n + 1)]
    for a, c in zip(pts, pts[1:]):
        b.tube(a, c, r, mat, 3)


def street_lamp(b):
    M = b.M
    b.cyl(0, 0, 0, .5, .16, M["green"], .11, 10); b.cyl(0, 0, .5, 4.6, .07, M["green"], .05, 10); b.cyl(0, 0, 4.6, 4.7, .10, M["green"], .16, 8); b.cyl(0, 0, 4.7, 5.15, .14, M["lamp"], .20, 8); b.cyl(0, 0, 5.15, 5.42, .26, M["green"], .03, 8)
    b.beam((-.45, 0, 4.1), (.45, 0, 4.1), .04, M["green"]); b.box(-.42, -.012, 3.1, -.08, .012, 4.05, M["red"])


def road_lamp(b):
    M = b.M
    b.cyl(0, 0, 0, 8.2, .11, M["steel"], .07, 10); b.tube((0, 0, 8.15), (0, -2.2, 8.7), .045, M["steel"]); b.cbox(0, -2.5, 8.62, .3, .8, .14, M["steel"]); b.cbox(0, -2.5, 8.60, .22, .6, .03, M["lamp"])


def mailbox(b):
    M = b.M
    b.cbox(0, 0, 0, .10, .10, 1.05, M["wood"]); b.box(-.10, -.32, 1.05, .10, .22, 1.22, M["paint"]); n = 8
    for i in range(n):
        a, c = math.pi * i / n, math.pi * (i + 1) / n
        b.poly([(.1 * math.cos(a), -.32, 1.22 + .1 * math.sin(a)), (.1 * math.cos(a), .22, 1.22 + .1 * math.sin(a)), (.1 * math.cos(c), .22, 1.22 + .1 * math.sin(c)), (.1 * math.cos(c), -.32, 1.22 + .1 * math.sin(c))][::-1], M["paint"])
    b.poly([(.1 * math.cos(math.pi * i / n), -.32, 1.22 + .1 * math.sin(math.pi * i / n)) for i in range(n + 1)][::-1], M["white"]); b.box(.10, -.1, 1.15, .115, .0, 1.4, M["red"])


def picket(b, ln=2.4):
    T = b.M["white"]
    n = int(ln / .16)
    for i in range(n):
        x = -ln / 2 + (i + .5) * ln / n
        b.box(x - .045, -.012, .08, x + .045, .012, .86, T, "t"); b.poly([(x - .045, -.012, .86), (x + .045, -.012, .86), (x, -.012, .95)], T); b.poly([(x + .045, .012, .86), (x - .045, .012, .86), (x, .012, .95)], T)
    for z in (.25, .68):
        b.box(-ln / 2, .012, z, ln / 2, .05, z + .07, T)
    b.cbox(-ln / 2, .03, 0, .10, .10, 1.05, T)


def ranch(b, ln=3.0):
    W = b.M["grey_plank"]
    b.cbox(-ln / 2, 0, -.2, .15, .15, 1.45, W)
    for z in (.35, .72, 1.08):
        b.box(-ln / 2, -.10, z, ln / 2 + .02, -.07, z + .13, W)


def board_fence(b, ln=2.4):
    W = b.M["fence"]
    for i in range(16):
        x = -ln / 2 + i * ln / 16
        b.box(x + .004, -.012, .04, x + ln / 16 - .004, .012, 1.75 + b.rnd.uniform(-.015, .015), W)
    b.cbox(-ln / 2, .06, 0, .1, .1, 1.8, W); b.box(-ln / 2, .012, .4, ln / 2, .05, .5, W); b.box(-ln / 2, .012, 1.4, ln / 2, .05, 1.5, W)


def chainlink(b, ln=3.0, h=2.2):
    S = b.M["steel"]
    b.cyl(-ln / 2, 0, 0, h + .1, .035, S, n=6)
    for z in (.05, h):
        b.tube((-ln / 2, 0, z), (ln / 2, 0, z), .02, S, 4)
    n = 14
    for i in range(-6, n):
        for s in (0, 1):
            x0, x1 = -ln / 2 + i * ln / n, -ln / 2 + (i + h / ln * n) * ln / n
            a, c = max(0, (-ln / 2 - x0) / (x1 - x0)), min(1, (ln / 2 - x0) / (x1 - x0))
            if c > a:
                z0, z1 = (a * h, c * h) if s else (h - a * h, h - c * h)
                b.tube((x0 + (x1 - x0) * a, 0, z0), (x0 + (x1 - x0) * c, 0, z1), .005, S, 3)


def bench(b):
    for i in range(4):
        b.box(-.8, -.22 + i * .12, .43, .8, -.12 + i * .12, .47, b.M["plank"])
    for i in range(3):
        b.box(-.8, .26, .56 + i * .13, .8, .29, .66 + i * .13, b.M["plank"])
    for x in (-.65, .65):
        b.box(x - .03, -.2, 0, x + .03, -.14, .43, b.M["black"]); b.box(x - .03, .24, 0, x + .03, .30, .95, b.M["black"]); b.box(x - .03, -.2, .38, x + .03, .28, .43, b.M["black"])


def bin_(b):
    b.cyl(0, 0, 0, .85, .24, b.M["green"], .27, 14); b.cyl(0, 0, .85, 1.02, .29, b.M["green"], .12, 14)


def dumpster(b):
    b.hexa([(-1, -.6, .15), (1, -.6, .15), (1, .6, .15), (-1, .6, .15), (-1, -.8, 1.3), (1, -.8, 1.3), (1, .6, 1.5), (-1, .6, 1.5)], b.M["green"]); b.hexa([(-1.03, -.84, 1.3), (1.03, -.84, 1.3), (1.03, .62, 1.52), (-1.03, .62, 1.52), (-1.03, -.84, 1.36), (1.03, -.84, 1.36), (1.03, .62, 1.58), (-1.03, .62, 1.58)], b.M["black"])
    for x in (-.6, 0, .6):
        b.box(x - .05, -.78, .2, x + .05, -.66, 1.2, b.M["green"])


def picnic(b):
    W = b.M["plank"]
    for i in range(5):
        b.box(-.95, -.4 + i * .16, .74, .95, -.26 + i * .16, .78, W)
    for s in (-1, 1):
        b.box(-.95, s * .72 - .13, .43, .95, s * .72 + .13, .47, W)
        for x in (-.7, .7):
            b.beam((x, s * .15, .74), (x, s * .7, 0), .09, W, .04)
    for x in (-.7, .7):
        b.box(x - .02, -.8, .36, x + .02, .8, .43, W)


def swing(b):
    S = b.M["red"]
    for x in (-1.8, 1.8):
        for s in (-1, 1):
            b.tube((x, s * 1.0, 0), (x, 0, 2.4), .04, S)
    b.tube((-1.9, 0, 2.4), (1.9, 0, 2.4), .045, S)
    for x in (-.9, .9):
        for d in (-.22, .22):
            b.tube((x + d, 0, 2.4), (x + d, .06, .5), .008, b.M["steel"], 4)
        b.box(x - .24, -.04, .47, x + .24, .16, .5, b.M["black"])


def hoop(b):
    b.cyl(0, 0, 0, 3.2, .06, b.M["black"], n=8); b.beam((0, 0, 3.1), (0, -.7, 3.4), .07, b.M["black"]); b.box(-.6, -.75, 2.95, .6, -.70, 3.75, b.M["white"]); b.box(-.25, -.76, 3.1, .25, -.755, 3.45, b.M["red"])
    p = [(.22 * math.cos(k * math.pi / 6), -1.0 + .22 * math.sin(k * math.pi / 6), 3.05) for k in range(13)]
    for a, c in zip(p, p[1:]):
        b.tube(a, c, .012, b.M["orange"], 4)


def propane(b):
    n = 16; a = [2 * math.pi * i / n for i in range(n + 1)]; P = lambda x, r, t: (x, r * math.cos(t), .85 + r * math.sin(t))
    for (x0, r0), (x1, r1) in (((-1.5, .1), (-1.35, .38)), ((-1.35, .38), (-1.1, .5)), ((-1.1, .5), (1.1, .5)), ((1.1, .5), (1.35, .38)), ((1.35, .38), (1.5, .1))):
        for i in range(n):
            b.poly([P(x0, r0, a[i]), P(x1, r1, a[i]), P(x1, r1, a[i + 1]), P(x0, r0, a[i + 1])][::-1], b.M["white"])
    for x in (-.9, .9):
        b.box(x - .1, -.4, 0, x + .1, .4, .45, b.M["conc"])
    b.cyl(0, 0, 1.33, 1.55, .13, b.M["white"], n=10)


def well(b):
    """Will's own well: a stone ring, a crank and a small roof."""
    n = 18
    for i in range(n):
        a = 2 * math.pi * i / n; b.push((.92 * math.cos(a), .92 * math.sin(a), 0), a); b.box(-.17, -.18, -.4, .17, .18, .82 + b.rnd.uniform(-.03, .03), b.M["stone"]); b.pop()
    b.cyl(0, 0, .2, .25, .8, b.M["dark"], n=18)
    for x in (-1.0, 1.0):
        b.cbox(x, 0, 0, .14, .14, 2.3, b.M["wood"])
    b.tube((-1.15, 0, 1.55), (1.3, 0, 1.55), .06, b.M["wood"], 8); b.tube((1.3, 0, 1.55), (1.3, .35, 1.55), .02, b.M["metal"]); b.tube((0, 0, 1.55), (0, 0, .95), .012, b.M["canvas"], 4); b.cyl(0, 0, .7, .98, .13, b.M["galv"], .16, 12)
    b.gable_roof(-1.25, -.85, 1.25, .85, 2.3, .8, b.M["roof"], b.M["trim"], b.M["wood"], .15, .06)


def bale(b):
    b.M["paint"]
    n = 20; a = [2 * math.pi * i / n for i in range(n + 1)]; P = lambda x, t: (x, .75 * math.cos(t), .75 + .75 * math.sin(t))
    for i in range(n):
        b.poly([P(-.6, a[i]), P(.6, a[i]), P(.6, a[i + 1]), P(-.6, a[i + 1])][::-1], b.M["hay"])
    b.poly([P(.6, t) for t in a[:-1]], b.M["hay"]); b.poly([P(-.6, t) for t in a[:-1]][::-1], b.M["hay"])


def tent(b):
    C = b.M["paint"]
    for s in (-1, 1):
        q = [(-1.2, s * 1.1, 0), (1.2, s * 1.1, 0), (1.1, 0, 1.5), (-1.1, 0, 1.5)]; b.poly(q if s < 0 else q[::-1], C)
    b.poly([(-1.2, 1.1, 0), (-1.2, -1.1, 0), (-1.1, 0, 1.5)], C); b.poly([(1.2, -1.1, 0), (1.2, 1.1, 0), (1.1, 0, 1.5)], b.M["dark"]); b.poly([(1.21, -1.1, 0), (1.21, -.35, 0), (1.11, 0, 1.49)], C)
    for s in (-1, 1):
        b.tube((s * 1.1, 0, 1.5), (s * 2.1, 0, 0), .008, b.M["white"], 3)


def bent(st, k=4):
    """Hull stations smoothed into a curve."""
    p = [st[0]] + list(st) + [st[-1]]
    out = []
    for a, b_, c, d in zip(p, p[1:], p[2:], p[3:]):
        for i in range(k):
            t = i / k
            out.append(tuple(.5 * (2 * b_[j] + (c[j] - a[j]) * t + (2 * a[j] - 5 * b_[j] + 4 * c[j] - d[j]) * t * t + (3 * b_[j] - a[j] - 3 * c[j] + d[j]) * t ** 3) for j in range(3)))
    return out + [st[-1]]


def rowboat(b):
    st = bent([(-1.9, .55, .10), (-1.0, .72, .02), (.3, .72, 0), (1.3, .5, .08), (2.0, .04, .30)])
    R = [[(x, -w, .55), (x, -w * .72, z + .05), (x, 0, z), (x, w * .72, z + .05), (x, w, .55)] for x, w, z in st]
    for A, B in zip(R, R[1:]):
        for i in range(4):
            b.poly([A[i], A[i + 1], B[i + 1], B[i]], b.M["paint"]); b.poly([(p[0], p[1] * .94, p[2] + .03) for p in (A[i], B[i], B[i + 1], A[i + 1])], b.M["plank"])
        for k in (0, 4):
            b.beam(A[k], B[k], .05, b.M["white"])
    b.poly(R[0][::-1], b.M["paint"])
    for x in (-1.0, .4):
        b.box(x - .14, -.62, .36, x + .14, .62, .40, b.M["plank"])


def motorboat(b):
    st = bent([(-2.6, 1.0, .1), (-1, 1.1, .05), (.8, 1.0, .05), (2.0, .6, .3), (2.9, .05, .7)])
    R = [[(x, -w, 1.0 + max(0, x) * .08), (x, -w * .8, z + .2), (x, 0, z), (x, w * .8, z + .2), (x, w, 1.0 + max(0, x) * .08)] for x, w, z in st]
    for A, B in zip(R, R[1:]):
        for i in range(4):
            b.poly([A[i], A[i + 1], B[i + 1], B[i]], b.M["paint2"] if i in (1, 2) else b.M["paint"])
    b.poly(R[0][::-1], b.M["paint"]); fd = [r for r in R if r[0][0] >= .75]; b.poly([r[0] for r in fd] + [r[4] for r in fd[::-1]], b.M["white"]); b.box(-2.55, -.95, .5, .8, .95, .55, b.M["plank"])
    b.poly([(.8, -.85, 1.05), (.8, .85, 1.05), (.45, .75, 1.6), (.45, -.75, 1.6)], b.M["vglass"]); b.cbox(-1.0, -.4, .55, .5, .5, .5, b.M["white"]); b.cbox(-1.0, .4, .55, .5, .5, .5, b.M["white"]); b.cbox(-2.75, 0, .5, .35, .35, .8, b.M["black"])


def stop_sign(b):
    b.cyl(0, 0, 0, 2.2, .035, b.M["steel"], n=6)
    o = [(.38 * math.cos(math.pi / 8 + k * math.pi / 4), 0, 2.45 + .38 * math.sin(math.pi / 8 + k * math.pi / 4)) for k in range(8)]
    b.poly([(p[0] * 1.07, -.05, 2.45 + (p[2] - 2.45) * 1.07) for p in o], b.M["white"]); b.poly([(p[0], -.055, p[2]) for p in o], b.M["red"]); b.poly([(p[0], -.04, p[2]) for p in o][::-1], b.M["steel"])


def barrier(b):
    for x in (-.8, .8):
        b.beam((x, -.3, 0), (x, 0, 1.0), .05, b.M["steel"]); b.beam((x, .3, 0), (x, 0, 1.0), .05, b.M["steel"])
    for z in (.55, .85):
        for i in range(8):
            b.box(-1.0 + i * .25, -.05, z, -.75 + i * .25, -.02, z + .18, b.M["orange"] if i % 2 else b.M["white"])


def jersey(b):
    b.hexa([(-1.5, -.3, 0), (1.5, -.3, 0), (1.5, .3, 0), (-1.5, .3, 0), (-1.5, -.1, .85), (1.5, -.1, .85), (1.5, .1, .85), (-1.5, .1, .85)], b.M["conc"])


def crates(b):
    R = b.rnd
    for x, y, z, s in ((0, 0, 0, .8), (.95, .1, 0, .7), (.3, .05, .8, .6), (-.9, .2, 0, .6)):
        b.push((x, y, z), R.uniform(-.2, .2)); b.cbox(0, 0, 0, s, s, s, b.M["plank"])
        for k in (-1, 1):
            b.cbox(k * (s / 2 - .04), -s / 2 - .01, 0, .08, .03, s, b.M["grey_plank"]); b.cbox(0, -s / 2 - .01, 0 if k < 0 else s - .08, s, .03, .08, b.M["grey_plank"])
        b.pop()


def pallets(b):
    for k in range(6):
        for i in range(6):
            b.box(-.6 + i * .21, -.5, .12 + k * .15, -.45 + i * .21, .5, .14 + k * .15, b.M["plank"])
        for y in (-.45, 0, .45):
            b.box(-.6, y - .04, k * .15, .6, y + .04, .12 + k * .15, b.M["plank"])


def barrels(b):
    for x, y, m in ((0, 0, "blue"), (.65, .1, "red"), (.3, .6, "rust")):
        b.cyl(x, y, 0, .88, .29, b.M[m], n=16)
        for z in (.28, .58, .85):
            b.cyl(x, y, z, z + .03, .305, b.M[m], n=16)


def lumber(b):
    for k in range(5):
        for i in range(6):
            b.box(-2.4, -.72 + i * .24, .15 + k * .13, 2.4, -.50 + i * .24, .26 + k * .13, b.M["plank"])
    for x in (-1.6, 0, 1.6):
        b.box(x - .05, -.75, 0, x + .05, .75, .15, b.M["grey_plank"])


def logs(b):
    for row, n in enumerate((6, 5, 4)):
        for i in range(n):
            y, z = (i - (n - 1) / 2) * .56, .28 + row * .49
            b.push((0, y, 0)); b.tube((-3 + b.rnd.uniform(-.2, .2), 0, z), (3 + b.rnd.uniform(-.2, .2), 0, z), .27, b.M["pole"], 9)
            for s in (-1, 1):
                b.poly([(s * 3.0, .24 * math.cos(s * t * math.pi / 5), z + .24 * math.sin(s * t * math.pi / 5)) for t in range(10)], b.M["hay"])
            b.pop()


def ac_roof(b):
    b.box(-1.1, -.8, 0, 1.1, .8, 1.1, b.M["gutter"]); b.box(-1.0, -.82, .2, 1.0, -.79, .9, b.M["metal"])
    for x in (-.5, .5):
        b.cyl(x, 0, 1.1, 1.18, .38, b.M["dark"], n=16)


def vending(b):
    b.box(-.45, -.4, 0, .45, .4, 1.85, b.M["red"]); b.box(-.38, -.42, .7, .2, -.4, 1.7, b.M["lamp"]); b.box(-.35, -.42, .15, .35, -.4, .45, b.M["black"])


def newsbox(b):
    b.box(-.25, -.2, .35, .25, .2, 1.05, b.M["blue"]); b.box(-.2, -.21, .62, .2, -.2, .98, b.M["glass"]); b.box(-.05, -.05, 0, .05, .05, .35, b.M["black"])


def flagpole(b):
    b.cyl(0, 0, 0, 9, .07, b.M["white"], .04, 10); b.cyl(0, 0, 0, .3, .3, b.M["conc"], n=12)
    for i in range(8):
        x0, x1, y0, y1 = i * .28, (i + 1) * .28, .12 * math.sin(i * .9), .12 * math.sin((i + 1) * .9)
        q = [(x0, y0, 7.6), (x1, y1, 7.6), (x1, y1, 8.8), (x0, y0, 8.8)]; b.poly(q, b.M["green"]); b.poly(q[::-1], b.M["green"])


PROPS = dict(pole=power_pole, pole_t=lambda b: power_pole(b, True), lamp=street_lamp, roadlamp=road_lamp, mailbox=mailbox, picket=picket, ranch=ranch, boards=board_fence, chainlink=chainlink, bench=bench, bin=bin_, dumpster=dumpster,
             picnic=picnic, swing=swing, hoop=hoop, propane=propane, well=well, bale=bale, tent=tent, rowboat=rowboat, motorboat=motorboat, stop=stop_sign, barrier=barrier, jersey=jersey, crates=crates, pallets=pallets, barrels=barrels,
             lumber=lumber, logs=logs, acroof=ac_roof, vending=vending, newsbox=newsbox, flagpole=flagpole)


def build_kit():
    M, K = mats(), collection("Kit")
    v, p = collection("Kit_Vehicles", K, clear=True), collection("Kit_Props", K, clear=True)
    for nm, fn in VEHICLES.items():
        b = Arch(M); fn(b); o = b.finish("V_" + nm, v)
        smooth_by_angle(o)
    for nm, fn in PROPS.items():
        b = Arch(M, len(nm)); fn(b); smooth_by_angle(b.finish("P_" + nm, p))
    scan("fire_hydrant", "P_hydrant", p, 2500); scan("stone_fire_pit", "P_firepit", p, 3000); scan("covered_car", "P_covered_car", p, 6000)


def smooth_by_angle(ob, limit=0.6):
    """Weld, then keep edges sharper than `limit` radians sharp."""
    import bmesh
    bm = bmesh.new(); bm.from_mesh(ob.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=.0008)
    for f in bm.faces:
        f.smooth = True
    for e in bm.edges:
        e.smooth = len(e.link_faces) == 2 and e.calc_face_angle(3.2) < limit and e.link_faces[0].material_index == e.link_faces[1].material_index
    bm.to_mesh(ob.data); bm.free()
