"""Downtown, school, hospital, industry, motel, garage, lumber yard, lake, camp, research station and the parks.

Buildings grow from rules (a shape grammar): a wall splits into bays, a bay into windows, doors or a shopfront,
then come the cornice, the parapet and the roof. The same rules with other numbers give a different building.
"""
import math
import random
import time

import bpy

import layout as L
import nature
import terrain as T
from arch import Arch, door, dress, gap, garage, shop, win
from core import collection, flat, painted, place, sign, siding, smooth, textured
import interiors as I
from homes import Yard
from props import PAINTS, ac_roof, mats, repaint, smooth_by_angle

BRICKS = ["6e4438", "7d5140", "8a6a55", "5d3d36", "9b8a78", "74594a", "b3a596", "7f463a", "4f4a48", "a27862"]
AWN = ["7a2e26", "2f5a3c", "2c5273", "8a6a2a", "4c4a48", "6a3a52"]
T_ = I.T
FRONT = dict(B_narrow=8, B_shop2=9, B_shop3=10, B_corner=10, B_low=8, B_bank=9, B_hotel=10, B_slim=9, B_wide=9, B_loft=11)      # half depth: how far the front wall is from the middle
SPOTS = []          # (name, x, y, turn, kind) for the routines, the map markers and the doors


def extra(M):
    I.looks(M)
    M.update(
        awning=flat("P_awning", "7a2e26", .8), band=flat("P_band", "2b3a34", .5), metalwall=painted("P_metalwall", "9aa3a6", "metal", .55, metal=.3), tin=painted("barn_tin", "7f8486", "metal", .5, 1.0, metal=.5),
        roofing=textured("roof_gravel", "gravel_embedded_concrete", 2.4, "77746c", .6), panel=flat("panel_white", "dcdbd4", .5, wear=.10), panel2=flat("panel_grey", "8b9296", .5, wear=.10),
        asphalt=textured("lot_asphalt", "asphalt_02", 3.0, "4e4d4a", .8), line=flat("lot_line", "d8d4c4", .8), track=flat("track_red", "8f4a38", .9, wear=.12), turf=flat("turf", "4a6a2c", .95, wear=.12),
        sandy=textured("sand_pit", "coast_sand_01", 3.0, "c9b187", .8), church=siding("church_white", "e9e5da"))
    return M


# ------------------------------------------------------------- the grammar
def bays(a, b, step):
    n = max(1, int((b - a) / step))
    return [a + (b - a) * (i + .5) / n for i in range(n)]


def openings(side, x0, y0, x1, y1, z, fh, floors, step, w, h, sill, rnd, lit=.25, ground=None, skip=(), **k):
    """Windows for every floor of one side. u is measured the way Arch.body wants it."""
    a, b = {"S": (x0, x1), "N": (-x1, -x0), "E": (y0, y1), "W": (-y1, -y0)}[side]
    out = list(ground or [])
    for f in range(floors):
        if f == 0 and ground is not None:
            continue
        for u in bays(a + .5, b - .5, step):
            if not any(p <= u <= q for p, q in skip):
                out.append(win(u, z + f * fh + sill, w, h, lit=rnd.random() < lit, **k))
    return out


def flat_roof(b, x0, y0, x1, y1, z, mat, up=.7, t=.28, cap=None, units=0, cornice=False):
    M = b.M
    b.poly([(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)], M["roofing"])
    for a in ((x0, y0, x1, y0 + t), (x0, y1 - t, x1, y1), (x0, y0 + t, x0 + t, y1 - t), (x1 - t, y0 + t, x1, y1 - t)):
        b.box(a[0], a[1], z, a[2], a[3], z + up, mat)
        b.box(a[0] - .05, a[1] - .05, z + up, a[2] + .05, a[3] + .05, z + up + .08, M[cap or "conc"])
    if cornice:                                                             # stepped cornice with small brackets
        for d, q0, q1 in ((.10, -.42, -.28), (.20, -.28, -.12), (.30, -.12, .06)):
            b.box(x0 - .02, y0 - d, z + q0, x1 + .02, y0, z + q1, M["trim"])
        for x in bays(x0 + .1, x1 - .1, .55):
            b.box(x - .07, y0 - .22, z - .62, x + .07, y0, z - .28, M["trim"])
    for i in range(units):
        b.push((x0 + (x1 - x0) * (.28 + .44 * (i % 2)), y0 + (y1 - y0) * (.45 + .3 * (i // 2)), z), .02 * i)
        ac_roof(b)
        b.pop()


def awning(b, x0, x1, y, z, mat, out=1.3, drop=.55):
    n = max(3, int((x1 - x0) / .4))
    for i in range(n):
        a, c = x0 + (x1 - x0) * i / n, x0 + (x1 - x0) * (i + 1) / n
        m = mat if i % 2 else b.M["white"]
        q = [(a, y - out, z - drop), (c, y - out, z - drop), (c, y, z), (a, y, z)]
        b.poly(q, m); b.poly([(p[0], p[1], p[2] - .02) for p in q[::-1]], m)
        b.poly([(a, y - out, z - drop - .20), ((a + c) / 2, y - out, z - drop - .28), (c, y - out, z - drop - .20), (c, y - out, z - drop), (a, y - out, z - drop)], m)
    for x in (x0, x1):
        b.tube((x, y, z - .02), (x, y - out, z - drop - .02), .015, b.M["metal"], 5)


def storefront(M, w, d, floors, step, arched=False, aw=True, seed=1, top="cornice"):
    """A main-street building: shopfront, painted sign band, upper floors, cornice. Front faces -Y, back edge open to an alley."""
    b, rnd = Arch(M, seed), random.Random(seed)
    x0, x1, y0, y1, z = -w / 2, w / 2, -d / 2, d / 2, .12
    g, fh = 4.3, 3.5
    H = z + g + fh * (floors - 1) + (1.0 if floors == 1 else 0)               # room for the cornice above the sign
    doors = [0.0] if w < 11 else [-w * .25, w * .25] if w > 15 else [w * .22]
    hole, edge = [], x0 + .45
    for u in doors + [None]:
        r = (u - .75) if u is not None else x1 - .45
        if r - edge > .9:
            hole.append({**shop((edge + r) / 2, z + .55, r - edge - .1, 2.75), "clear": True})
        if u is not None:
            hole.append(door(u, z, 1.1, 2.35, open=.12)); hole.append({**win(u, z + 2.55, 1.1, .68, bars=(0, 0), hung=False), "clear": True})
            edge = u + .75
    up = [win(u, z + g + fh * f + .85, min(1.25, step * .5), 1.95, bars=(1, 0) if seed % 2 else (0, 0), lit=rnd.random() < .3) for f in range(floors - 1) for u in bays(x0 + .5, x1 - .5, step)]
    back = [door(-w * .3, z, 1.0, 2.1, False), garage(w * .2, z, 2.6, 2.6)] + [win(u, z + g + fh * f + 1.0, 1.0, 1.4) for f in range(floors - 1) for u in bays(x0 + .8, x1 - .8, step * 1.6)]
    sidew = lambda s: [win(u, z + g + fh * f + 1.0, .95, 1.5, lit=rnd.random() < .2) for f in range(floors - 1) for u in bays(y0 + 1, y1 - 1, 4.2)]
    W = M["brick"]
    b.body(x0, y0, x1, y1, z - .0, H, {"S": hole + up, "N": back, "E": sidew("E"), "W": sidew("W")}, mat=W, corners=False, skirt=False, base=1.6)
    deep = y0 + min(d - 4.0, 10.0)                                          # the shop itself; the stock room behind it stays shut
    I.shell(b, x0, y0, x1, deep, z + .005, z + 3.36, {"S": hole}, M["cream" if seed % 3 == 0 else "sage" if seed % 3 == 1 else "plaster"], M["tiles" if seed % 2 else "boards"], M["ceiling"],
            dado=M[("oak", "sage", "walnut", "plaster")[seed % 4]], check=M["tiles2"] if seed % 2 else None)
    I.beading(b, x0, y0, x1, deep, z + .005, {"S": hole})
    b.box(x1 - 1.5, deep - T_ - .04, z, x1 - .6, deep - T_, z + 2.1, M["walnut"])
    b.room = [x0 + T_, y0 + T_, x1 - T_, deep - T_, z + .005, z + 3.36, *doors]
    S = b.wall("S", -y0)
    b.wbox(S, x0, z + 3.45, x1, z + 4.10, 0, .14, M["band"], "n"); b.wbox(S, x0, z + 4.10, x1, z + 4.24, 0, .26, M["trim"], "n"); b.wbox(S, x0, z + 3.36, x1, z + 3.45, 0, .18, M["trim"], "n")
    for u in (x0, x1 - .42):                                                # corner piers with a base and a cap
        b.wbox(S, u, z, u + .42, H, 0, .11, W, "n"); b.wbox(S, u - .03, z, u + .45, z + .55, 0, .16, M["stone"], "n"); b.wbox(S, u - .03, z + 3.3, u + .45, z + 3.46, 0, .20, M["trim"], "n")
    for f in range(1, floors):                                              # brick belts and heads over the windows
        q = z + g + fh * (f - 1)
        b.wbox(S, x0 + .42, q + .62, x1 - .42, q + .74, 0, .06, M["trim"], "n")
        for u in bays(x0 + .5, x1 - .5, step):
            ww = min(1.25, step * .5) / 2 + .12
            if arched:
                P = [(u + ww * math.cos(t), q + 2.80 + .34 * math.sin(t)) for t in (math.pi * i / 8 for i in range(9))]
                for (a, c), (e, h) in zip(P, P[1:]):
                    b.beam(S(a, c, .06), S(e, h, .06), .13, M["trim"], .14)
                b.wbox(S, u - .10, q + 3.02, u + .10, q + 3.34, 0, .16, M["trim"], "n")
            else:
                b.wbox(S, u - ww, q + 2.90, u + ww, q + 3.08, 0, .10, M["trim"], "n")
    flat_roof(b, x0, y0, x1, y1, H, W, 1.0 if top == "cornice" else .7, units=1 + (w > 14), cornice=top == "cornice")
    if top == "step":                                                       # stepped front wall with a date stone
        for a, h in ((w * .30, 1.35), (w * .16, 1.9)):
            b.box(-a, y0, H + .7, a, y0 + .3, H + h, W); b.box(-a - .05, y0 - .05, H + h, a + .05, y0 + .35, H + h + .09, M["trim"])
        b.box(-.6, y0 - .06, H + .75, .6, y0, H + 1.25, M["trim"])
    if aw:
        for h in hole:
            if h["kind"] == "shop":
                awning(b, h["u"] - h["w"] / 2, h["u"] + h["w"] / 2, y0 - .14, z + 3.42, M["awning"])
    for u in doors:
        b.wbox(S, u + .72, z + 2.7, u + .84, z + 3.0, .1, .34, M["metal"], "n"); b.wbox(S, u + .70, z + 2.55, u + .86, z + 2.72, .14, .36, M["lamp"], "n")
    b.pipe(x1 - .15, y1 + .06, 0, H)
    return b


def hall(M, w, d, h, doors=(), offices=True, ribbon=True, seed=1, wall="metalwall", pitch=.10, docks=0, store=False):
    """Works building: ribbed metal, roller doors, office corner, shallow roof."""
    b, rnd = Arch(M, seed), random.Random(seed)
    x0, x1, y0, y1 = -w / 2, w / 2, -d / 2, d / 2
    S = [garage(u, .1, 4.2, 4.4) for u in doors]
    skip = [(u - 2.6, u + 2.6) for u in doors]
    if offices:
        S += [door(x0 + 2.2, .1, 1.1, 2.2)] + [win(x0 + 4.6 + i * 2.2, 1.0, 1.6, 1.3, 2, hung=False, bars=(0, 0), lit=rnd.random() < .5) for i in range(3) if not any(p < x0 + 4.6 + i * 2.2 < q for p, q in skip)]
    if store:                                                               # glass front, sliding doors, sign panel and canopy
        S = [shop(u, .5, 7.0, 2.9) for u in (-20, -12, 12, 20)] + [door(u, .1, 2.0, 2.5) for u in (-4.4, -1.6, 1.6, 4.4)]
        b.box(-15, y0 - .12, 4.6, 15, y0, h + .5, M["panel2"]); b.box(-15.1, y0 - .2, h + .5, 15.1, y0 + .1, h + .62, M["trim"])
        b.box(x0 + 1, y0 - 2.6, 3.75, x1 - 1, y0, 4.05, M["panel"]); b.box(x0 + .95, y0 - 2.66, 3.82, x1 - .95, y0 - 2.6, 3.98, M["red"])
        for u in (-24, -16, -8, 8, 16, 24):
            b.cyl(u, y0 - 2.3, 0, 3.75, .13, M["panel2"], n=12); b.cyl(u, y0 - 2.3, 0, .5, .24, M["conc"], n=12)
    if ribbon:
        S += [win(u, h - 1.7, 3.2, .9, 3, hung=False, bars=(0, 0)) for u in bays(x0 + 1, x1 - 1, 4.4)]
    side = lambda: [win(u, h - 1.7, 3.2, .9, 3, hung=False, bars=(0, 0)) for u in bays(y0 + 1, y1 - 1, 5.2)] if ribbon else []
    N = [garage(u, 1.15 if docks else .1, 3.2, 3.4) for u in bays(x0 + 3, x1 - 3, w / docks)] if docks else [door(0, .1, 1.0, 2.1, False)]
    b.body(x0, y0, x1, y1, .1, h, {"S": S, "N": N, "E": side(), "W": side()}, mat=M[wall], base=1.0)
    for s, p, a, c in (("S", -y0, x0, x1), ("N", y1, x0, x1), ("E", x1, y0, y1), ("W", -x0, y0, y1)):     # painted plinth
        W = b.wall(s, p)
        hs = sorted([(q["u"] - q["w"] / 2 - .14, q["u"] + q["w"] / 2 + .14) for q in {"S": S, "N": N}.get(s, []) if q["z"] < 1.0])
        e = a
        for q0, q1 in hs + [(c, None)]:
            if q0 - e > .1:
                b.wbox(W, e, .1, q0, 1.0, 0, .05, M["panel2"], "n")
            e = q1
    b.gable(x0, y0, x1, y1, h, pitch, .4, "x" if w >= d else "y", wall=M[wall], mat=M["tin"], vent=False)
    if docks:
        for u in bays(x0 + 3, x1 - 3, w / docks):
            b.box(-u - 1.9, y1, 0, -u + 1.9, y1 + 1.5, 1.15, M["conc"])
            for q in (-1.5, 1.5):
                b.box(-u + q - .12, y1 + 1.5, .7, -u + q + .12, y1 + 1.62, 1.1, M["black"])
            b.box(-u - 2.0, y1, 4.75, -u + 2.0, y1 + 1.6, 4.85, M["tin"])
    top = h + pitch * min(w, d) / 2
    for i in range(int(max(w, d) / 11)):                                     # turning vents along the ridge
        q = -max(w, d) / 2 + 5 + i * 11
        x, y = (q, 0) if w >= d else (0, q)
        b.cyl(x, y, top - .1, top + .45, .26, M["galv"], n=12); b.cyl(x, y, top + .45, top + .85, .40, M["galv"], .28, 14)
    return b


def wing(b, x0, y0, x1, y1, floors, fh, wall, rnd, step=3.4, w=2.4, h=1.7, sill=1.0, skip="", doors=None, z=.1, lit=.3, trim=True, units=0, up=.8, n=2):
    """One arm of a big building. skip names sides joined to another arm."""
    M, H = b.M, z + floors * fh
    holes = {}
    for s in "SNEW":
        d = (doors or {}).get(s, [])
        ow = [win(q["u"], q["z"], q["w"], q["h"], n, hung=False, bars=(0, 1), lit=q["lit"]) for q in openings(s, x0, y0, x1, y1, z, fh, floors, step, w, h, sill, rnd, lit)]
        holes[s] = d + [o for o in ow if not any(abs(o["u"] - q["u"]) < (o["w"] + q["w"]) / 2 + .3 and o["z"] < q["z"] + q["h"] + .2 for q in d)]
    b.body(x0, y0, x1, y1, z, H, holes, mat=M[wall], corners=False, skirt=False, base=1.4, skip=skip)
    if trim:
        for s, p, a, c in (("S", -y0, x0, x1), ("N", y1, -x1, -x0), ("E", x1, y0, y1), ("W", -x0, -y1, -y0)):
            if s not in skip:
                W = b.wall(s, p)
                for f in range(1, floors + 1):
                    b.wbox(W, a, z + f * fh - .22, c, z + f * fh, 0, .07, M["conc"], "n")
                b.wbox(W, a, z, c, z + .5, 0, .06, M["stone"], "n") if not (doors or {}).get(s) else None
    flat_roof(b, x0, y0, x1, y1, H, M[wall], up, units=units)
    return H


def school(M):
    b, r = Arch(M, 31), random.Random(31)
    k = dict(rnd=r, wall="brick")
    ent = [door(-1.3, .1, 1.7, 2.5), door(1.3, .1, 1.7, 2.5), door(-3.6, .1, 1.5, 2.5), door(3.6, .1, 1.5, 2.5)]
    wing(b, -48, -9, 48, 9, 2, 3.9, doors={"S": ent}, units=4, **k)
    wing(b, -48, 9, -30, 52, 2, 3.9, skip="S", doors={"W": [door(-30, .1, 1.8, 2.4)]}, units=2, **k)
    wing(b, 12, 9, 30, 44, 1, 4.2, skip="S", doors={"E": [door(26, .1, 1.8, 2.4)]}, units=2, **k)
    H = wing(b, 34, 9, 72, 40, 1, 9.0, step=5.5, w=3.6, h=1.6, sill=6.4, doors={"E": [door(25, .1, 1.9, 2.5, False), door(27.2, .1, 1.9, 2.5, False)], "S": [door(60, .1, 1.9, 2.5)]}, units=3, **k)
    b.box(-6.5, -14.5, 3.9, 6.5, -9, 4.35, M["panel"]); b.box(-6.6, -14.6, 4.35, 6.6, -9, 4.47, M["trim"])         # entrance canopy
    for x in (-5.6, -2.0, 2.0, 5.6):
        b.cyl(x, -13.6, .0, 3.9, .24, M["panel"], n=16); b.cyl(x, -13.6, .0, .35, .34, M["conc"], n=16)
    b.box(-6.5, -14.5, -.9, 6.5, -9, .1, M["conc"])
    for i in range(3):
        b.box(-6.5, -14.5 - (i + 1) * .34, -.9, 6.5, -14.5 - i * .34, .1 - (i + 1) * .05, M["conc"])
    b.box(-7.5, -9.2, 7.9, 7.5, -8.7, 10.6, M["brick"]); b.box(-7.7, -9.3, 10.6, 7.7, -8.6, 10.8, M["trim"])        # raised front with a clock
    c = [(1.0 * math.cos(math.pi / 12 * i), -9.26, 9.3 + 1.0 * math.sin(math.pi / 12 * i)) for i in range(24)]
    b.poly(c, M["white"]); b.beam((0, -9.29, 9.3), (.42, -9.29, 9.75), .07, M["black"], .03); b.beam((0, -9.29, 9.3), (-.08, -9.29, 10.1), .05, M["black"], .03)
    return b


def hospital(M):
    b, r = Arch(M, 32), random.Random(32)
    k = dict(rnd=r, wall="panel", step=3.6, w=3.0, h=1.7, sill=1.0, lit=.4, n=3)
    wing(b, -14, -34, 14, 34, 5, 3.9, units=4, **k)
    wing(b, -52, -11, -14, 11, 4, 3.9, skip="E", units=3, **k)
    wing(b, 14, -11, 50, 11, 4, 3.9, skip="W", units=3, **k)
    wing(b, -34, -34, -14, -11, 2, 3.9, skip="E", doors={"S": [door(-26, .1, 2.2, 2.6), door(-23.4, .1, 2.2, 2.6)]}, units=2, **k)
    b.box(-5, -28, 19.6, 5, -14, 23.4, M["panel2"]); b.box(-5.2, -28.2, 23.4, 5.2, -13.8, 23.6, M["conc"])          # lift house
    for x0, x1, m in ((-33, -16, "red"),):                                  # ambulance bay
        b.box(x0, -45, 4.0, x1, -34, 4.7, M["panel"]); b.box(x0 - .05, -45.06, 4.15, x1 + .05, -45, 4.55, M[m])
        for x in (x0 + 1, x1 - 1):
            for y in (-44, -36):
                b.cyl(x, y, 0, 4.0, .28, M["panel2"], n=14); b.cyl(x, y, 0, 1.0, .36, M["yellow"], n=14)
    b.box(-1.6, -34.35, 16.2, 1.6, -34.05, 17.2, M["red"]); b.box(-.5, -34.35, 15.1, .5, -34.05, 18.3, M["red"])
    return b


def motel(M):
    b, r = Arch(M, 33), random.Random(33)
    for f in range(2):                                                      # two floors of rooms in an L
        z = .15 + f * 3.0
        S = [q for i in range(9) for q in (door(-29 + i * 6.1, z, .95, 2.1, False), win(-26.4 + i * 6.1, z + .75, 1.7, 1.3, 2, lit=r.random() < .4))]
        b.body(-32, 0, 24, 8, z, z + 3.0, {"S": S, "N": [win(-u, z + 1.4, .7, .6, hung=False) for u in range(-28, 22, 6)]}, corners=False, skirt=False, base=1.2 if f == 0 else 0)
        W = [q for i in range(5) for q in (door(3.0 + i * 6.1, z, .95, 2.1, False), win(5.6 + i * 6.1, z + .75, 1.7, 1.3, 2, lit=r.random() < .4))]
        b.body(24, -34, 32, 8, z, z + 3.0, {"W": W, "S": [win(28, z + 1.0, 1.2, 1.2)]}, corners=False, skirt=False, base=1.2 if f == 0 else 0)
    for z in (.0, 3.02):                                                    # walkways
        b.box(-32, -1.9, z, 24, 0, z + .14, M["conc"]); b.box(22.1, -34, z, 24, -1.9, z + .14, M["conc"])
    for x in [-32 + i * 6.1 for i in range(10)]:
        b.box(x - .07, -1.85, 0, x + .07, -1.71, 6.1, M["trim"])
    for y in [-34 + i * 6.1 for i in range(6)]:
        b.box(22.15, y - .07, 0, 22.29, y + .07, 6.1, M["trim"])
    b.rail((-32, -1.8), (22.2, -1.8), 3.16); b.rail((22.2, -1.8), (22.2, -34), 3.16)
    b.gable(-32, -1.9, 24, 8, 6.15, .32, .4, "x", vent=False); b.gable(22.1, -34, 32, 8, 6.15, .32, .4, "y", vent=False)
    for i in range(17):                                                     # outside stairs
        b.box(-33.4, -1.9 + i * .28, .15 + i * .177, -32.1, -1.9 + (i + 1) * .28, .20 + i * .177, M["conc"])
    b.beam((-33.4, -1.9, 1.0), (-33.4, 2.9, 4.1), .05, M["metal"]); b.box(-33.4, 2.8, 3.02, -32, 4.2, 3.16, M["conc"])
    b.body(-44, -9, -34.5, 3, .15, 3.6, {"S": [door(-41, .15, 1.1, 2.2), shop(-37.6, .7, 4.4, 2.1)], "E": [win(-4, 1.0, 1.6, 1.4, 2, lit=True)], "W": [win(3, 1.0, 1.6, 1.4, 2)]}, corners=False, base=1.0)
    b.hip(-44, -9, -34.5, 3, 3.6, .35, .8)
    return b


def fuel(M):
    b = Arch(M, 34)
    b.body(-11, 6, 11, 17, .12, 4.0, {"S": [shop(-6, .6, 8.5, 2.4), door(0, .12, 1.3, 2.3), shop(5.8, .6, 8.5, 2.4)], "N": [door(4, .12, 1.0, 2.1, False)], "E": [win(12, 1.2, 1.2, 1.0)]}, mat=M["panel"], corners=False, base=1.0)
    flat_roof(b, -11, 6, 11, 17, 4.0, M["panel"], .9, units=2); b.box(-11.1, 5.8, 4.1, 11.1, 6.0, 4.8, M["red"])
    b.box(-11, -12, 4.7, 11, -1, 5.5, M["panel"]); b.box(-11.06, -12.06, 4.85, 11.06, -.94, 5.2, M["red"])          # canopy
    for x in (-7, 7):
        for y in (-9, -4):
            b.box(x - .2, y - .2, 0, x + .2, y + .2, 4.7, M["panel2"])
        b.box(x - .9, -10.6, .02, x + .9, -2.4, .2, M["conc"])
        for y in (-7.6, -5.4):                                              # pumps
            b.box(x - .32, y - .45, .2, x + .32, y + .45, 1.75, M["panel"]); b.box(x - .34, y - .47, 1.75, x + .34, y + .47, 2.0, M["red"])
            for s in (-1, 1):
                a, c = sorted((x + s * .32, x + s * .335))
                b.box(a, y - .28, 1.15, c, y + .28, 1.6, M["black"]); b.tube((x + s * .36, y + .3, 1.3), (x + s * .42, y + .34, .5), .022, M["black"], 6); b.box(min(x + s * .33, x + s * .42), y + .24, 1.2, max(x + s * .33, x + s * .42), y + .36, 1.42, M["black"])
        for y in (-9, -6.5, -4):
            b.box(x - .5, y - .3, 4.66, x + .5, y + .3, 4.70, M["lamp"])
    return b


def garage_bay(M):
    """Coyle's: three lifts, tyres outside."""
    b = Arch(M, 35)
    b.body(-10, -6, 10, 6, .12, 4.8, {"S": [garage(-6.6, .12, 3.6, 3.6), garage(-2.0, .12, 3.6, 3.6), garage(2.6, .12, 3.6, 3.6), door(6.0, .12, 1.0, 2.1), win(8.3, 1.0, 1.6, 1.3, 2, lit=True)], "E": [win(0, 1.4, 2.4, 1.2, 3)], "W": [win(0, 1.8, 2.4, 1.2, 3)], "N": [door(3, .12, 1.0, 2.1, False)]}, mat=M["brick"], corners=False, base=1.0)
    flat_roof(b, -10, -6, 10, 6, 4.8, M["brick"], .9, units=1); b.box(-10.05, -6.14, 4.1, 10.05, -6, 4.75, M["blue"])
    return b


def church_mesh(M):
    b = Arch(M, 36)
    W, z, h = M["church"], .9, 6.2
    side = [win(u, 2.0, 1.1, 3.0, bars=(2, 0), hung=False, lit=True) for u in (-9, -5, -1, 3, 7)]
    b.body(-6, -11, 6, 11, z, h, {"E": side, "W": [dict(q, u=-q["u"]) for q in side], "N": [win(0, 3.0, 2.2, 2.6, 3, hung=False)]}, mat=W, base=1.6, skip="S")
    b.facade("S", 11, -6, 6, z, h, [win(-4.3, 2.0, 1.0, 2.8, bars=(1, 0), hung=False), win(4.3, 2.0, 1.0, 2.8, bars=(1, 0), hung=False)], W)
    top = b.gable(-6, -11, 6, 11, h, 1.05, .45, "y", wall=W)
    b.body(-2.4, -14.2, 2.4, -10.4, z, 11.5, {"S": [door(0, z, 1.9, 2.8), win(0, 5.0, 1.2, 2.0, bars=(1, 0), hung=False)], "E": [win(-12.3, 5.0, .9, 1.8, hung=False)], "W": [win(12.3, 5.0, .9, 1.8, hung=False)]}, mat=W, base=1.6)
    b.body(-1.9, -13.8, 1.9, -10.8, 11.5, 14.6, {s: [gap(0 if s in "SN" else (-12.3 if s == "E" else 12.3), 12.0, 1.5, 2.0, M["trim"])] for s in "SNEW"}, mat=W, skirt=False)
    b.box(-2.6, -14.4, 11.4, 2.6, -10.2, 11.6, M["trim"]); b.box(-2.1, -14.0, 14.5, 2.1, -10.6, 14.7, M["trim"]); b.box(-1.7, -13.6, 11.55, 1.7, -11.0, 11.7, M["dark"])
    b.cyl(0, -12.3, 12.5, 13.3, .55, M["yellow"], .22, 16)                   # the bell
    A = [(-2.0, -13.9, 14.7), (2.0, -13.9, 14.7), (2.0, -10.7, 14.7), (-2.0, -10.7, 14.7)]
    for i in range(4):
        b.poly([A[i], A[(i + 1) % 4], (0, -12.3, 22.6)], M["roof"])
    b.box(-.06, -12.36, 22.4, .06, -12.24, 24.3, M["white"]); b.box(-.5, -12.36, 23.4, .5, -12.24, 23.54, M["white"])
    b.steps(0, -14.2, z, 3.2)
    return b


def civic(M, w=26, d=16, seed=40, columns=6):
    """Town hall and library: brick, columns, pediment, cupola with a clock."""
    b, r = Arch(M, seed), random.Random(seed)
    x, y, z, H = w / 2, d / 2, 1.1, 9.0
    S = [door(0, z, 1.9, 2.8)] + [win(u, z + f * 3.9 + 1.0, 1.25, 2.1, bars=(1, 1), lit=r.random() < .4) for f in (0, 1) for u in bays(-x + 1, x - 1, 3.4) if f or abs(u) > 1.6]
    E = [win(u, z + f * 3.9 + 1.0, 1.25, 2.1, bars=(1, 1)) for f in (0, 1) for u in bays(-y + 1, y - 1, 3.6)]
    b.body(-x, -y, x, y, z, H, {"S": S, "N": [win(u, z + f * 3.9 + 1.0, 1.25, 2.1, bars=(1, 1)) for f in (0, 1) for u in bays(-x + 1, x - 1, 4)], "E": E, "W": E}, mat=M["brick"], base=2.0)
    b.hip(-x, -y, x, y, H, .42, .7)
    pw = columns * 1.55
    b.box(-pw, -y - 3.4, -.8, pw, -y, z, M["conc"]); b.box(-pw - .2, -y - 3.6, 8.0, pw + .2, -y, 8.9, M["trim"])
    for i in range(columns):
        u = -pw + .7 + (2 * pw - 1.4) * i / (columns - 1)
        b.box(u - .42, -y - 3.35, z, u + .42, -y - 2.5, z + .25, M["trim"]); b.cyl(u, -y - 2.92, z + .25, 7.75, .33, M["trim"], .27, 18, False); b.box(u - .40, -y - 3.3, 7.75, u + .40, -y - 2.54, 8.0, M["trim"])
    P = [(-pw - .3, 8.9), (pw + .3, 8.9), (0, 11.6)]
    b.poly([(p, -y - 3.55, q) for p, q in P], M["trim"])
    for s in (1, -1):
        q = [(0, -y - 3.9, 11.75), (s * (pw + .6), -y - 3.9, 8.85), (s * (pw + .6), 0, 8.85), (0, 0, 11.75)]
        b.poly(q[::-1] if s > 0 else q, M["roof"])
    for i in range(7):
        b.box(-pw * .55, -y - 3.4 - (i + 1) * .32, -.8, pw * .55, -y - 3.4 - i * .32, z - (i + 1) * .155, M["conc"])
    t = H + .42 * min(x, y)
    b.body(-1.7, -1.7, 1.7, 1.7, t - 1.2, t + 2.6, mat=M["trim"], skirt=False)
    for s, p in (("S", 1.7), ("N", 1.7), ("E", 1.7), ("W", 1.7)):
        W = b.wall(s, p)
        c = [W(.95 * math.cos(math.pi / 10 * i), t + 1.4 + .95 * math.sin(math.pi / 10 * i), .05) for i in range(20)]
        b.poly(c, M["white"]); b.beam(W(0, t + 1.4, .08), W(.4, t + 1.75, .08), .07, M["black"], .03); b.beam(W(0, t + 1.4, .08), W(-.05, t + 2.15, .08), .05, M["black"], .03)
    b.hip(-1.7, -1.7, 1.7, 1.7, t + 2.6, 1.1, .35)
    return b


def diner(M):
    """Dottie's: a rounded steel railcar with a red stripe and a lit window band."""
    b = Arch(M, 37)
    x, y, C = 9.0, 3.2, M["chrome"]
    ring = [(sx * (x - 1.6) + 1.6 * math.cos(t), sy * (y - 1.6) + 1.6 * math.sin(t)) for sx, sy, t0 in ((1, -1, -90), (1, 1, 0), (-1, 1, 90), (-1, -1, 180)) for t in (math.radians(t0 + a) for a in (0, 18, 36, 54, 72, 90))]
    n = len(ring)
    ln = [0.0]
    for p, q in zip(ring, ring[1:] + ring[:1]):
        ln.append(ln[-1] + math.dist(p, q))
    for z0, z1, m, g in ((-.6, .7, "stone", 0), (.7, 1.45, "steel", 0), (1.45, 1.62, "red", .05), (1.62, 2.75, "lit", -.03), (2.75, 2.92, "red", .05), (2.92, 3.45, "steel", 0)):
        for i in range(n):
            p, q = ring[i], ring[(i + 1) % n]
            k = lambda v: (v[0] * (1 + g / x), v[1] * (1 + g / y))
            p, q = k(p), k(q)
            b.poly([(*p, z0), (*q, z0), (*q, z1), (*p, z1)], M[m], [(ln[i] / 2, 0), (ln[i + 1] / 2, 0), (ln[i + 1] / 2, 1), (ln[i] / 2, 1)] if m == "lit" else None)
    for s in (-1, 1):
        for i in range(8):
            u = -7.0 + i * 2.0
            b.box(u - .05, s * y - .04, 1.6, u + .05, s * y + .04, 2.78, C)
    for k0, k1, z0, z1 in ((1.03, .97, 3.45, 3.62), (.97, .82, 3.62, 3.92), (.82, .45, 3.92, 4.12), (.45, .02, 4.12, 4.18)):
        for i in range(n):
            p, q = ring[i], ring[(i + 1) % n]
            b.poly([(p[0] * k0, p[1] * k0, z0), (q[0] * k0, q[1] * k0, z0), (q[0] * k1, q[1] * k1, z1), (p[0] * k1, p[1] * k1, z1)], C)
    b.body(-1.5, -5.0, 1.5, -3.0, .7, 3.2, {"S": [door(0, .7, 1.2, 2.2)], "E": [win(-4, 1.6, 1.0, 1.1, hung=False)], "W": [win(4, 1.6, 1.0, 1.1, hung=False)]}, mat=M["steel"], corners=False, base=1.2)
    b.box(-1.7, -5.2, 3.2, 1.7, -2.9, 3.36, M["red"]); b.steps(0, -5.0, .7, 1.8)
    b.body(-6, 3.0, 6, 8, .7, 3.6, {"N": [door(0, .7, 1.0, 2.1, False), win(3, 1.6, 1.2, 1.0)]}, mat=M["panel"], corners=False, base=1.2, skip="S"); flat_roof(b, -6, 3.0, 6, 8, 3.6, M["panel"], .4, units=1)
    b.cyl(6.6, -4.4, 0, 6.2, .10, M["steel"], n=10); b.box(5.0, -4.52, 6.0, 8.2, -4.28, 7.7, M["red"])
    return b


def sheriff_mesh(M):
    b = Arch(M, 38)
    S = [door(0, .5, 1.8, 2.4)] + [win(u, 1.4, 1.5, 1.4, 2, lit=True) for u in (-9.5, -6, -3, 3, 6, 9.5)]
    b.body(-12, -8, 12, 8, .5, 4.6, {"S": S, "E": [win(u, 1.4, 1.3, 1.3) for u in (-4, 0, 4)], "W": [win(u, 2.6, .8, .6, hung=False, bars=(4, 0)) for u in (-5, -2, 1, 4)], "N": [garage(6, .1, 3.4, 3), door(-4, .5, 1.0, 2.1, False)]}, mat=M["brick"], base=1.2)
    flat_roof(b, -12, -8, 12, 8, 4.6, M["brick"], .9, units=2)
    b.box(-3.2, -10.6, 3.5, 3.2, -8, 3.95, M["trim"]); b.steps(0, -8 - 2.6, .5, 3.0); b.box(-3.2, -10.6, -.6, 3.2, -8, .5, M["conc"])
    for u in (-2.9, 2.9):
        b.box(u - .18, -10.4, .5, u + .18, -10.04, 3.5, M["brick"])
    for x, y in ((9, 5), (-9, 5)):
        b.cyl(x, y, 4.6, 11.5, .06, M["steel"], .02, 8)
    return b


def cinema(M):
    b = storefront(M, 18, 26, 2, 3.0, True, False, 41, "step")
    y = -13
    b.box(-6.5, y - 2.8, 4.0, 6.5, y, 5.3, M["white"]); b.box(-6.6, y - 2.9, 3.9, 6.6, y + .0, 4.02, M["red"]); b.box(-6.6, y - 2.9, 5.28, 6.6, y, 5.42, M["red"])
    for i in range(24):
        b.box(-6.3 + i * .55, y - 2.93, 5.46, -6.2 + i * .55, y - 2.83, 5.56, M["lamp"])
    b.box(-.9, y - 1.9, 5.4, .9, y - .1, 13.5, M["red"]); b.box(-1.0, y - 2.0, 13.5, 1.0, y, 13.7, M["yellow"])
    return b


def bandstand(M):
    b = Arch(M, 42)
    n, R = 8, 4.0
    P = lambda r, i: (r * math.cos(math.pi / 8 + i * math.pi / 4), r * math.sin(math.pi / 8 + i * math.pi / 4))
    b.cyl(0, 0, -.8, .9, R + .3, M["stone"], n=8); b.poly([(*P(R + .35, i), .95) for i in range(8)], M["wood"])
    for i in range(n):
        p, q = P(R, i), P(R, i + 1)
        b.post(p[0], p[1], .95, 3.9, .16)
        if i != 5:
            b.rail(p, q, .95)
        b.beam((*p, 3.95), (*q, 3.95), .16, M["trim"], .28)
        a, c = P(R + .7, i), P(R + .7, i + 1)
        b.poly([(*a, 3.95), (*c, 3.95), (0, 0, 6.6)], M["roof"]); b.poly([(*c, 3.94), (*a, 3.94), (0, 0, 5.2)], M["trim"])
    b.cyl(0, 0, 6.4, 7.4, .12, M["trim"], .02, 8)
    a = math.pi / 8 + 5.5 * math.pi / 4
    b.push((R * .92 * math.cos(a), R * .92 * math.sin(a), 0), a + math.pi / 2); b.steps(0, 0, .95, 1.8); b.pop()
    return b


def lab(M):
    """The research station: a low white building on the island, one wall of glass towards the lake."""
    b = Arch(M, 43)
    b.body(-13, -6, 13, 6, .4, 4.4, {"S": [shop(-8, .9, 8.4, 2.8), door(-2.2, .4, 1.6, 2.5), shop(5.4, .9, 13.0, 2.8)], "N": [win(u, 2.6, 2.2, .8, 2, hung=False, bars=(0, 0), lit=True) for u in (-9, -4, 1, 6)] + [door(10.5, .4, 1.1, 2.1, False)], "E": [win(0, 1.4, 3, 1.6, 2, hung=False, lit=True)], "W": [door(0, .4, 1.1, 2.1, False)]}, mat=M["panel"], corners=False, base=1.6)
    flat_roof(b, -13.6, -7.4, 13.6, 6.4, 4.4, M["panel2"], .45, units=2)
    b.box(-13, -10, .15, 13, -6, .4, M["wood"]); b.rail((-13, -9.9), (-4, -9.9), .4); b.rail((0, -9.9), (13, -9.9), .4)
    for x in (-13.4, 13.4):
        b.box(x - .12, -7.3, .2, x + .12, -7.06, 4.4, M["metal"])
    b.cyl(10, 3, 4.4, 17, .16, M["steel"], .05, 10)                         # weather mast and dish
    for z in (9, 12, 15):
        b.beam((9.2, 3, z), (10.8, 3, z), .05, M["steel"])
    for i in range(12):
        a, c = i * math.pi / 6, (i + 1) * math.pi / 6
        b.poly([(-9 + 1.3 * math.cos(a), 2 + .5, 6.6 + 1.3 * math.sin(a)), (-9 + 1.3 * math.cos(c), 2 + .5, 6.6 + 1.3 * math.sin(c)), (-9, 2.0 + 1.1, 6.6)], M["white"]); b.poly([(-9 + 1.3 * math.cos(c), 2 + .5, 6.6 + 1.3 * math.sin(c)), (-9 + 1.3 * math.cos(a), 2 + .5, 6.6 + 1.3 * math.sin(a)), (-9, 2.0 + 1.1, 6.6)], M["white"])
    b.cyl(-9, 3, 4.4, 6.6, .12, M["steel"], n=10)
    for i in range(7):                                                      # greenhouse, joined by a short passage
        x = 17 + i * 1.6
        for s in (-1, 1):
            b.beam((x, s * 3.2, .2), (x, s * 3.2, 2.6), .07, M["white"]); b.beam((x, s * 3.2, 2.6), (x, 0, 4.0), .07, M["white"])
            if i < 6:
                q = [(x, s * 3.2, .5), (x + 1.6, s * 3.2, .5), (x + 1.6, s * 3.2, 2.6), (x, s * 3.2, 2.6)]
                b.poly(q if s < 0 else q[::-1], M["vglass"]); q = [(x, s * 3.2, 2.6), (x + 1.6, s * 3.2, 2.6), (x + 1.6, 0, 4.0), (x, 0, 4.0)]
                b.poly(q if s < 0 else q[::-1], M["vglass"])
    b.box(16.9, -3.3, -.8, 26.8, 3.3, .3, M["conc"])
    return b


def pumphouse(M):
    b = Arch(M, 44)
    b.body(-5, -4, 5, 4, .3, 4.2, {"S": [door(-2.6, .3, 1.8, 2.5, False), win(1.8, 1.3, 1.6, 1.7, 2, bars=(1, 1))], "E": [win(0, 1.3, 1.6, 1.7, 2, bars=(1, 1), lit=True)], "W": [win(0, 1.3, 1.6, 1.7, 2, bars=(1, 1))]}, mat=M["brick"], base=2.2)
    b.gable(-5, -4, 5, 4, 4.2, .75, .4, "x", wall=M["brick"], mat=M["tin"])
    for s in (-1, 1):                                                       # intake pipes running down to the water
        b.tube((s * 1.2, 4.0, .9), (s * 1.2, 9.0, .9), .32, M["green"], 14); b.tube((s * 1.2, 9.0, .9), (s * 1.2, 20.0, -4.2), .32, M["green"], 14)
        for y in (5, 7.5):
            b.cyl(s * 1.2, y, -1.5, .7, .22, M["conc"], n=8)
        t = [2 * math.pi * i / 12 for i in range(13)]
        for a, c in zip(t, t[1:]):
            b.tube((s * 1.2 + .42 * math.cos(a), 6.2 + .42 * math.sin(a), 1.65), (s * 1.2 + .42 * math.cos(c), 6.2 + .42 * math.sin(c), 1.65), .03, M["red"], 6)
        b.tube((s * 1.2, 6.2, 1.1), (s * 1.2, 6.2, 1.65), .04, M["steel"], 6)
    return b


def watertower(M):
    b = Arch(M, 45)
    n, h, R = 6, 24.0, 5.2
    P = lambda r, i: (r * math.cos(i * 2 * math.pi / n), r * math.sin(i * 2 * math.pi / n))
    for i in range(n):
        p, q = P(6.0, i), P(4.6, i)
        b.tube((*p, -1), (*q, h), .22, M["panel"], 10); b.cyl(p[0], p[1], -1, .4, .7, M["conc"], n=10)
        for z in (7, 14, 20):
            f = lambda k, zz: tuple(P(6.0 + (4.6 - 6.0) * (zz + 1) / (h + 1), k)) + (zz,)
            b.tube(f(i, z), f(i + 1, z), .09, M["panel"], 6); b.tube(f(i, z), f(i + 1, max(z - 7, 0)), .035, M["steel"], 5)
    b.cyl(0, 0, -1, h, .55, M["panel"], n=14)
    prof = [(1.0, h - 2.2), (3.4, h - 1.0), (R, h + 1.2), (R, h + 6.2), (4.2, h + 8.2), (2.0, h + 9.4), (.02, h + 9.8)]
    for (r0, z0), (r1, z1) in zip(prof, prof[1:]):
        b.cyl(0, 0, z0, z1, r0, M["panel"], r1, 32, False)
    b.cyl(0, 0, h + 1.0, h + 1.15, R + 1.0, M["steel"], n=32)
    for i in range(16):
        a, c = i * math.pi / 8, (i + 1) * math.pi / 8
        b.tube(((R + .95) * math.cos(a), (R + .95) * math.sin(a), h + 1.15), ((R + .95) * math.cos(a), (R + .95) * math.sin(a), h + 2.2), .025, M["steel"], 5); b.tube(((R + .95) * math.cos(a), (R + .95) * math.sin(a), h + 2.2), ((R + .95) * math.cos(c), (R + .95) * math.sin(c), h + 2.2), .025, M["steel"], 5)
    return b


def cabin(M):
    b = Arch(M, 46)
    b.body(-3, -2.6, 3, 2.6, .5, 2.9, {"S": [door(-1.0, .5, .95, 2.0, False), win(1.4, 1.2, 1.1, 1.0, lit=True)], "E": [win(0, 1.3, .9, .9)], "W": [win(0, 1.3, .9, .9)]}, mat=M["fence"], base=.8)
    b.gable(-3, -2.6, 3, 2.6, 2.9, .75, .45, "y", wall=M["fence"], vent=False, gutters=False); b.deck(-3, -4.4, 3, -2.6, .5); b.steps(-1.0, -4.4, .5, 1.2)
    b.post(-2.8, -4.2, .5, 2.7); b.post(2.8, -4.2, .5, 2.7); b.shed(-3, -4.5, 3, -2.6, 2.7, 3.0, .15)
    return b


# ---------------------------------------------------------------- placing
class Site(Yard):
    def __init__(self, px, py, deg, col, name=None):
        x, y = L.W(px, py)
        super().__init__(x, y, math.radians(deg), T.ground(x, y), col)
        self.deg = deg

    def level(self, u, v, hu, hv, r=0.0):
        c, s = math.cos(r), math.sin(r)
        return max(T.ground(*self.at(u + i * hu * c - j * hv * s, v + i * hu * s + j * hv * c)) for i in (-1, -.5, 0, .5, 1) for j in (-1, -.5, 0, .5, 1))

    def build(self, src, u, v, turn=0.0, name=None, kind=None, sink=.12, paint=None):
        """A building: stands on the highest ground under it, keeps plants off, remembers where its door is."""
        lo, hi = src.bound_box[0], src.bound_box[6]
        hu, hv = max(-lo[0], hi[0]), max(-lo[1], hi[1])
        r = self.r + turn
        z = self.level(u, v, hu, hv, turn) - sink
        o = place(src, (*self.at(u, v), z), r, self.col, 1.0, name)
        if paint:
            dress(o, paint)
        nature.occupy(*self.at(u, v), hu + 1, hv + 1, r); nature.hard(*self.at(u, v), hu + .2, hv + .2, r)
        c, s = math.cos(turn), math.sin(turn)
        SPOTS.append((name or src.name, *self.at(u + s * (hv + 2.5), v - c * (hv + 2.5)), r, kind or "building"))
        return o

    def ground(self, b, u0, v0, u1, v1, mat, up=.06, step=4.0):
        self.slab(b, u0, v0, u1, v1, mat, up, step)
        nature.occupy(*self.at((u0 + u1) / 2, (v0 + v1) / 2), (u1 - u0) / 2, (v1 - v0) / 2, self.r)

    def lot(self, g, u0, v0, u1, v1, rnd, full=.45, M=None, cars=None):
        """Parking: rows of painted bays with cars in some of them."""
        self.ground(g, u0, v0, u1, v1, M["asphalt"])
        V = bpy.data.collections["Kit_Vehicles"].objects
        row, v = 0, v0 + 2.6
        while v < v1 - 2.4:
            n = int((u1 - u0 - 2) / 2.8)
            for i in range(n + 1):
                self.ground_line(g, u0 + 1 + i * 2.8, v - 2.4, u0 + 1 + i * 2.8, v + 2.4, M["line"])
                if i < n and rnd.random() < full:
                    k = rnd.choice(cars or ["V_sedan"] * 5 + ["V_suv"] * 4 + ["V_pickup"] * 3 + ["V_van"])
                    repaint(self.put(V[k], u0 + 1 + (i + .5) * 2.8, v + rnd.uniform(-.3, .3), math.pi / 2 * rnd.choice((1, -1)) + rnd.uniform(-.03, .03), dz=.07), rnd.choice(PAINTS))
            row += 1
            v += 5.0 if row % 2 == 0 else 12.0

    def ground_line(self, b, u0, v0, u1, v1, mat, w=.06):
        n = max(1, int(math.dist((u0, v0), (u1, v1)) / 2.5))
        du, dv = u1 - u0, v1 - v0
        ln = math.hypot(du, dv)
        a, c = -dv / ln * w, du / ln * w
        for i in range(n):
            q = [(u0 + du * k / n + s * a, v0 + dv * k / n + s * c) for k, s in ((i, 1), (i, -1), (i + 1, -1), (i + 1, 1))]
            P = [self.at(*p) for p in q]
            b.poly([(x, y, T.ground(x, y) + .075) for x, y in P], mat)


def kit(M):
    """Every building once, hidden, ready to be placed and repainted."""
    X = collection("Kit_Places", collection("Kit"), clear=True)
    out = {}
    fr = dict(narrow=(8, 16, 2, 2.6, True, True, 1), shop2=(12, 18, 2, 2.4, False, True, 2, "step"), shop3=(14, 20, 3, 2.8, True, True, 3), corner=(18, 20, 3, 3.0, False, True, 4), low=(12, 16, 1, 3, False, True, 5, "step"),
              bank=(16, 18, 2, 3.4, True, False, 6), hotel=(20, 20, 4, 2.7, True, True, 7), slim=(9, 18, 3, 2.2, False, False, 8), wide=(22, 18, 1, 3, False, True, 9), loft=(15, 22, 4, 3.6, True, False, 10))
    for k, v in fr.items():
        b = storefront(M, *v)
        out[k] = b.finish("B_" + k, X)
        out[k]["room"] = b.room
    hl = dict(works=(46, 26, 8.5, (-12, -5, 10), True, True, 11), plant=(78, 44, 11.5, (-26, -18, 20, 28), True, True, 12), store=(30, 18, 6.5, (2, 9), True, False, 13), shed=(22, 14, 5.6, (-3, 4), False, True, 14), long=(24, 60, 9.0, (-5, 5), False, True, 15))
    for k, v in hl.items():
        out[k] = hall(M, *v).finish("B_" + k, X)
    out["depot"] = hall(M, 60, 30, 9.5, (-20,), True, True, 16, docks=8).finish("B_depot", X)
    out["market"] = hall(M, 52, 34, 7.5, (), False, False, 17, "panel", store=True).finish("B_market", X)
    for k, f in dict(school=school, hospital=hospital, motel=motel, fuel=fuel, garage=garage_bay, church=church_mesh, civic=civic, diner=diner, sheriff=sheriff_mesh, cinema=cinema, bandstand=bandstand, lab=lab, pumphouse=pumphouse,
                     watertower=watertower, cabin=cabin, library=lambda M: civic(M, 20, 14, 47, 4)).items():
        o = f(M).finish("B_" + k, X)
        out[k] = (smooth_by_angle(o) or o) if k in ("watertower", "diner") else o
    return out


def brickpaint(rnd, i=None):
    c, a, t = BRICKS[rnd.randrange(len(BRICKS)) if i is None else i % len(BRICKS)], rnd.choice(AWN), rnd.choice(["e6e0d2", "d8cfb8", "c9c4b8", "3a3d3c", "ece7da"])
    return {"H_brick": painted("brickwall_" + c, c, "brick", .9), "P_awning": flat("awning_" + a, a, .8), "H_trim": flat("trim_" + t, t, .55, wear=.10), "P_band": flat("band_" + rnd.choice(AWN), rnd.choice(AWN), .5), "H_door": flat("door_" + a, a, .42)}


def facing(Y, text, u, v, z, size, mat, turn=0.0):
    """Raised letters on a wall, looking out along -v."""
    o = sign(text, size, mat, Y.col, (*Y.at(u, v), z), Y.r + turn)
    return o


BLOCKS = ((572, 622, 480, 0), (632, 700, 480, 0), (711, 804, 480, 0), (572, 622, 480, 180), (632, 700, 480, 180), (711, 804, 480, 180), (627, 0, (486, 560), 90), (627, 0, (486, 560), -90), (627, 0, (400, 474), 90), (627, 0, (400, 474), -90))


def pave(M, K, g, rnd):
    """Paving round and behind the shops, so gaps read as alleys and yards. Goes in after every building has found its place."""
    Pr = bpy.data.collections["Kit_Props"].objects
    for i, (px0, px1, py, deg) in enumerate(BLOCKS):
        along = deg in (0, 180)
        a, c = (L.W(px0, py), L.W(px1, py)) if along else (L.W(px0, py[1]), L.W(px0, py[0]))
        Y, h = Site(*L.px((a[0] + c[0]) / 2, (a[1] + c[1]) / 2), deg, K), math.dist(a, c) / 2 - 2
        a0 = -h if along else -h + 30                                       # the side streets start where Main Street's yards end
        Y.slab(g, a0, 8.4, h, 27, M["conc"], .05 + .004 * i, 4.0)
        Y.slab(g, a0, 27, h, 34, M["asphalt"], .05 + .004 * i, 4.0)
        nature.hard(*Y.at((a0 + h) / 2, 21), (h - a0) / 2, 13, Y.r)
        nature.occupy(*Y.at((a0 + h) / 2, 21), (h - a0) / 2, 13, Y.r)
        u = a0 + 6
        while u < h - 6:                                                    # bins and crates along the service lane
            Y.put(Pr["P_bin"], u, 33, rnd.uniform(-.2, .2), dz=.06)
            u += rnd.uniform(9, 20)


def furnish(Y, o, room, kind, rnd):
    IN = bpy.data.collections["Kit_Inside"].objects
    x0, y0, x1, y1, lo, hi, *doors = room
    def put(piece, x, y, turn, z=None):
        place(IN["IN_" + piece], (*Y.at(x, y), o.location.z + (hi if z == "top" else lo)), Y.r + turn, Y.col)
    I.furnish_shop(put, x0, y0, x1, y1, doors, kind, rnd)


def main_street(B, M, K, g, rnd, white):
    """Shops shoulder to shoulder, with an alley or a small car park now and then."""
    names = ["PINEHOLLOW SAVINGS", "BOONE PHARMACY", "THE LANTERN BAR", "VALLEY BOOKS", "PRUITT & SONS SHOES", "MERCER JEWELLERS", "PINE STREET BAKERY", "HOLLOW RECORDS", "THREAD & NEEDLE", "BIRDSALL PHOTO", "THE CORNER TABLE", "RIVERSIDE REALTY",
             "KESTREL COFFEE", "ALPINE OUTFITTERS", "LUND OPTICAL", "THE PAPER MILL", "GOLDEN FORK", "SORENSEN MUSIC", "CEDAR FLOWERS", "VALLEY LAUNDRY", "NORTHWIND TOYS", "OLD MILL ANTIQUES", "FONTAINE TAILORS", "HOLLOW BARBERS",
             "LAKEVIEW TRAVEL", "BLUE HERON GIFTS", "TIMBERLINE BANK", "THE DAILY LEDGER", "STONEBRIDGE LAW", "APPLE CART GROCER", "PINE BOWL", "WILLOW CLINIC",
             "BRASS KETTLE", "HADLEY HARDWARE", "RIDGEWAY TYRES", "MOSS & DAUGHTER", "SILVER BIRCH SALON", "THE LONG SPOON", "PINEHOLLOW PRINT", "HILLTOP HEARING", "TWO RIVERS TACKLE", "MARIGOLD QUILTS", "CORNER VIDEO", "SPARROW STATIONERS",
             "LOFTUS LAMPS", "THE COPPER POT", "WEST GATE PAWN", "FERN & FOX", "DAWSON DRY GOODS", "NIGHT OWL DONUTS", "SUMMIT CYCLES", "HARBOUR FISH", "OAKLEY INSURANCE", "THE TIN SOLDIER", "BRIGHTSIDE DENTAL", "WINDMILL FABRICS",
             "JUNIPER TEA ROOM", "KEEL & ANCHOR", "ROSE STREET SHOES", "TANNER SADDLERY", "GREY GOOSE DELI", "PINE NEEDLE TATTOO", "VALLEY VACUUM", "THE GOOD EGG", "CASTILLO TAQUERIA", "ELM & ASH FRAMES", "MILLER'S MEATS", "LITTLE ACORNS",
             "COLD CREEK DAIRY", "NORTH STAR TAXIS", "HOLT HABERDASHERY", "THE REEL THING", "BLUEBELL BRIDAL", "OKUN TV REPAIR", "WHISTLE STOP CAFE", "PLOUGH & FEED", "LANTERN LANE ART", "SUGAR PINE SWEETS", "CORDWOOD PIZZA", "MAPLE MUTUAL"]
    order = ["bank", "narrow", "shop3", "low", "corner", "slim", "shop2", "loft", "narrow", "wide", "shop3", "hotel", "shop2", "slim", "low", "corner", "narrow", "loft"]
    row, used = 0, 0
    for px0, px1, py, deg in BLOCKS:
        # deg 0 stands north of the street and looks south; 90 stands west of Centre Street and looks east
        along = deg in (0, 180)
        a, c = (L.W(px0, py), L.W(px1, py)) if along else (L.W(px0, py[1]), L.W(px0, py[0]))
        half = 5.0 + 2.0 + 1.6
        length = math.dist(a, c)
        s, k = 6.0 if along else 34.0, row * 5
        row += 1
        rot = {0: 0, 180: 180, 90: 90, -90: -90}[deg]
        while True:
            src = B[order[k % len(order)]]
            d = FRONT[src.name]
            w = 2 * max(-src.bound_box[0][0], src.bound_box[6][0])
            if s + w > length - (4 if along else 2):
                break
            t = (s + w / 2) / length
            mx, my = a[0] + (c[0] - a[0]) * t, a[1] + (c[1] - a[1]) * t
            r = math.radians(rot)
            nx, ny = math.sin(r), -math.cos(r)                              # the way the front looks
            cx, cy = mx - nx * (half + d), my - ny * (half + d)
            q = [T.ground(cx + math.cos(r) * u - math.sin(r) * v, cy + math.sin(r) * u + math.cos(r) * v) for u in (-w / 2, w / 2) for v in (-d, d)]
            if nature.free(cx, cy, w / 2 - .3, d - .5, r, 0, .8) and max(q) - min(q) < 3.0:
                Y = Site(*L.px(cx, cy), rot, K)
                nm = names[used % len(names)]
                used += 1
                o = Y.build(src, 0, 0, 0, "Shop_" + nm.title().replace(" ", "").replace("&", "And"), "shop", .10, brickpaint(rnd))
                furnish(Y, o, src["room"], I.trade(nm), rnd)
                z = Y.level(0, 0, w / 2, d) - .10
                size = min(.46, (w - 1.6) / len(nm) / .62)
                facing(Y, nm, 0, -d - .15, z + 3.90, size, white)
                s += w + .05
            else:
                s += 2.5                                                    # no room here: try the next shape a little further on
            k += 1
            if k % 5 == 0:
                s += 5.0                                                    # alley
            if k % 9 == 0:
                s += 26.0                                                   # corner lot
    return used


def town(B, M, K, g, rnd, white, black):
    Pr, V = bpy.data.collections["Kit_Props"].objects, bpy.data.collections["Kit_Vehicles"].objects
    P = lambda i=None: brickpaint(rnd, i)
    # --- the places the story needs, first, so shops fill in round them
    Y = Site(596, 455, 0, K)                                                # Dottie's diner
    Y.build(B["diner"], 0, 0, 0, "Diner_Dottie", "diner"); Y.lot(g, 14, -12, 40, 12, rnd, .5, M); facing(Y, "DOTTIE'S", 6.6, -4.55, Y.level(0, 0, 9, 8) + 6.75, .62, white)
    Y = Site(596, 512, 180, K)                                              # sheriff
    Y.build(B["sheriff"], 0, 0, 0, "Sheriff_Station", "sheriff", paint=P(4)); facing(Y, "SHERIFF", 0, -10.66, Y.level(0, 0, 12, 11) + 3.60, .55, black)
    Y.lot(g, -44, -14, -15, 12, rnd, 0, M)
    for i in range(3):
        repaint(Y.put(V["V_police"], -40 + i * 5.6, -8, math.pi / 2, dz=.07), "1b1d20", "e9e7e0")
    Y.put(Pr["P_flagpole"], 16, -12)
    Y = Site(664, 372, 0, K)                                                # church, green round it
    Y.build(B["church"], 0, 0, 0, "Church", "church", .3); Y.ground(g, -1.5, -34, 1.5, -15, M["conc"]); nature.yard(*Y.at(0, 0), 26, 32, Y.r)
    for i in range(24):                                                     # graveyard
        u, v = 14 + (i % 4) * 3.6, -8 + (i // 4) * 4.2
        g.push((*Y.at(u, v), T.ground(*Y.at(u, v))), Y.r + rnd.uniform(-.06, .06)); h = rnd.uniform(.6, 1.0)
        g.box(-.35, -.07, -.3, .35, .07, h, M["stone"]); g.box(-.24, -.07, h, .24, .07, h + .12, M["stone"]); g.pop()
    Y = Site(737, 372, 0, K)                                                # town hall and its square
    Y.build(B["civic"], 0, 0, 0, "Town_Hall", "civic", paint=P(0)); facing(Y, "PINEHOLLOW TOWN HALL", 0, -11.62, Y.level(0, 0, 13, 12) + 8.42, .55, black)
    Y.ground(g, -20, -40, 20, -14, M["conc"]); Y.build(B["bandstand"], 34, -24, 0, "Bandstand", "park")
    for u in (-16, -8, 8, 16):
        Y.put(Pr["P_bench"], u, -18, 0, dz=.06); Y.put(Pr["P_lamp"], u, -38, 0)
    Y.put(Pr["P_flagpole"], -12, -30)
    Y = Site(771, 372, 0, K); Y.build(B["library"], 0, 0, 0, "Library", "civic", paint=P(6)); facing(Y, "LIBRARY", 0, -10.62, Y.level(0, 0, 10, 11) + 8.42, .6, black)
    Y = Site(664, 506, 180, K); Y.build(B["cinema"], 0, 0, 0, "Cinema_Orpheum", "shop", paint=P(3)); facing(Y, "ORPHEUM", 0, -15.95, Y.level(0, 0, 9, 14) + 4.36, .62, M["red"])
    for i, ch in enumerate("ORPHEUM"):
        facing(Y, ch, 0, -14.95, Y.level(0, 0, 9, 14) + 12.0 - i * .98, .85, white)
    n = main_street(B, M, K, g, rnd, white)
    # --- the two big stores south of Main Street, with their car parks
    Y = Site(660, 540, 0, K); Y.build(B["market"], 0, 26, 0, "Store_FoodFair", "store"); facing(Y, "FOOD FAIR", 0, 8.85, Y.level(0, 26, 26, 17) + 5.6, 1.7, M["red"]); Y.lot(g, -40, -34, 40, 6, rnd, .5, M)
    for i in range(6):
        Y.put(Pr["P_lamp"], -32 + i * 13, -14, 0)
    Y = Site(662, 612, 0, K); Y.build(B["market"], 0, 32, 0, "Store_Hollow", "store"); facing(Y, "HOLLOW HOME & GARDEN", 0, 14.85, Y.level(0, 32, 26, 17) + 5.6, 1.3, M["green"]); Y.lot(g, -40, -40, 40, 10, rnd, .35, M)
    Y = Site(770, 582, 0, K); Y.build(B["store"], 0, 0, 0, "Post_Office", "post", paint=None); facing(Y, "POST OFFICE", 0, -9.2, Y.level(0, 0, 15, 9) + 5.4, .8, M["blue"]); Y.lot(g, -30, -32, 30, -12, rnd, .4, M)
    Y = Site(596, 594, 0, K); Y.build(B["store"], 0, 0, 0, "Fire_Station", "fire"); facing(Y, "FIRE & RESCUE", 0, -9.2, Y.level(0, 0, 15, 9) + 5.4, .8, M["red"]); Y.ground(g, -14, -22, 14, -9.4, M["conc"])
    Y = Site(664, 430, 0, K)
    for px, py, deg, i in ((585, 420, 0, 2), (601, 420, 0, 7), (664, 425, 0, 3), (742, 425, 0, 1), (764, 425, 180, 9), (538, 440, 0, 5), (538, 530, 0, 8), (742, 530, 180, 0), (764, 532, 0, 6)):
        Y = Site(px, py, deg, K)                                            # flats and offices behind the shops
        src = B[("hotel", "loft", "corner")[i % 3]]
        if nature.free(Y.x, Y.y, 11, 12, Y.r, 0, 1.0):
            Y.build(src, 0, 0, 0, f"Flats_{i}", "flats", .1, P(i)); nature.yard(Y.x, Y.y, 24, 24, Y.r)
    pave(M, K, g, rnd)
    # --- street furniture along the pavements
    for name, gap_ in (("Main_Street", 26), ("Centre_Street", 28), ("Third_Street", 36), ("Second_Street", 36), ("First_Street", 40), ("Fourth_Street", 40)):
        kind, path = T.ROAD_PATHS[name]
        acc, k = 0.0, 0
        for p, q in zip(path, path[1:]):
            acc += math.dist(p, q)
            if acc < gap_:
                continue
            acc, k = 0.0, k + 1
            t = math.atan2(q[1] - p[1], q[0] - p[0])
            for s in (1, -1):
                off = (L.WIDTH[kind] / 2 + 1.0) * s
                x, y = p[0] - math.sin(t) * off, p[1] + math.cos(t) * off
                if near_road(x, y, name):
                    continue
                z = float(T.sample(T.H["deck"], x, y)) + .33
                put = lambda nm, dx=0.0, r=0.0: place(Pr[nm], (x + math.cos(t) * dx, y + math.sin(t) * dx, z), t + (math.pi if s > 0 else 0) + r, K)
                put("P_lamp")
                if name == "Main_Street":
                    j = (k * 2 + (s > 0)) % 6
                    put(("P_bench", "P_bin", "P_newsbox", "P_hydrant", "P_bench", "P_mailbox")[j], 4.0)
                    if rnd.random() < .55:                                  # parked at the kerb
                        off2 = (L.WIDTH[kind] / 2 - 1.25) * s
                        o = place(V[rnd.choice(["V_sedan", "V_suv", "V_pickup", "V_sedan"])], (p[0] - math.sin(t) * off2 + math.cos(t) * 12, p[1] + math.cos(t) * off2 + math.sin(t) * 12, float(T.sample(T.H["deck"], *p)) + .21), t + (math.pi if s > 0 else 0), K)
                        repaint(o, rnd.choice(PAINTS))
    return n


def near_road(x, y, skip, r=1.4):
    for k, (kind, path) in T.ROAD_PATHS.items():
        if k != skip and kind != "trail":
            w = L.WIDTH[kind] / 2 + r
            if any(abs(p[0] - x) < 9 and abs(p[1] - y) < 9 and math.dist(p, (x, y)) < w + 3 for p in path):
                return True
    return False


def school_site(B, M, K, g, rnd, white, black):
    Pr, V = bpy.data.collections["Kit_Props"].objects, bpy.data.collections["Kit_Vehicles"].objects
    Y = Site(700, 226, 0, K)
    Y.build(B["school"], -20, -10, 0, "School", "school", paint=brickpaint(rnd, 7)); facing(Y, "PINEHOLLOW SCHOOL", -20, -24.65, Y.level(-20, -10, 48, 14) + 4.10, .52, black)
    Y.ground(g, -26, -62, -14, -26, M["conc"]); Y.lot(g, -150, -60, -82, 40, rnd, .35, M); Y.lot(g, 20, -90, 110, -40, rnd, .3, M)
    Y.ground(g, -80, -40, 10, -32, M["asphalt"])
    for i in range(3):
        Y.put(V["V_bus"], -70 + i * 13, -36, 0, dz=.07)
    Y.put(Pr["P_flagpole"], -34, -30)
    for u in (-30, -10):
        Y.put(Pr["P_bench"], u, -29, 0, dz=.05)
    for i in range(3):
        Y.put(Pr["P_picnic"], -30 + i * 9, 24, i, dz=.02)
    for u in (-6, 6):
        Y.put(Pr["P_hoop"], u - 60 + 40, 62, 0 if u < 0 else math.pi)
    # running track and field, and the diamond next to it
    F = Site(792, 237, 0, K)
    R, S = 30.0, 42.0
    path = [(R * math.cos(t), S + R * math.sin(t)) for t in (math.pi * i / 24 for i in range(25))] + [(R * math.cos(t), -S + R * math.sin(t)) for t in (math.pi + math.pi * i / 24 for i in range(25))]
    path.append(path[0])
    for (a, c), (e, f) in zip(path, path[1:]):                               # the red ring, then white lanes
        n = max(1, int(math.dist((a, c), (e, f)) / 5))
        for k in range(n):
            p, q = (a + (e - a) * k / n, c + (f - c) * k / n), (a + (e - a) * (k + 1) / n, c + (f - c) * (k + 1) / n)

            def out(v, d):
                cy = max(-S, min(S, v[1]))
                ln = math.hypot(v[0], v[1] - cy) or 1
                return v[0] + v[0] / ln * d, v[1] + (v[1] - cy) / ln * d
            for w0, w1, m, h in ((0, 8, "track", .07),) + tuple((i * 1.22 - .03, i * 1.22 + .03, "line", .085) for i in range(0, 7)):
                Q = [F.at(*out(p, w0)), F.at(*out(p, w1)), F.at(*out(q, w1)), F.at(*out(q, w0))]
                g.poly([(x, y, T.ground(x, y) + h) for x, y in Q], M[m])
    nature.occupy(F.x, F.y, 42, 84, 0); nature.hard(F.x, F.y, 40, 82, 0)
    F.ground(g, -29, -66, 29, 66, M["turf"], .05)
    for u0, v0, u1, v1 in ((-24, -46, 24, -46), (-24, 46, 24, 46), (-24, -46, -24, 46), (24, -46, 24, 46), (-24, 0, 24, 0), (-11, -46, -11, -34), (11, -46, 11, -34), (-11, -34, 11, -34), (-11, 46, -11, 34), (11, 46, 11, 34), (-11, 34, 11, 34)):
        F.ground_line(g, u0, v0, u1, v1, M["line"])
    F.ground_line(g, 6.5, 0, 0, 6.5, M["line"]); F.ground_line(g, 0, 6.5, -6.5, 0, M["line"]); F.ground_line(g, -6.5, 0, 0, -6.5, M["line"]); F.ground_line(g, 0, -6.5, 6.5, 0, M["line"])
    for v in (-47, 47):                                                      # goals with a net frame, floodlights, stand
        z = T.ground(*F.at(0, v))
        g.push((*F.at(0, v), z), F.r)
        for u in (-3.6, 3.6):
            g.cyl(u, 0, 0, 2.4, .06, M["white"], n=8); g.tube((u, 0, 2.4), (u, math.copysign(1.6, v), 0), .03, M["white"], 6)
        g.tube((-3.6, 0, 2.4), (3.6, 0, 2.4), .06, M["white"], 8); g.pop()
    for u, v in ((-44, -50), (-44, 50), (44, -50), (44, 50)):
        g.push((*F.at(u, v), T.ground(*F.at(u, v)))); g.cyl(0, 0, -1, 16, .2, M["steel"], .1, 10); g.box(-1.6, -.2, 15.2, 1.6, .2, 16.6, M["steel"]); g.box(-1.5, -.23, 15.3, 1.5, -.2, 16.5, M["lamp"]); g.pop()
    for i in range(6):
        z = T.ground(*F.at(-44, 0))
        g.push((*F.at(-46 - i * .8, 0), z), F.r); g.box(-.36, -18, .3 + i * .42, .36, 18, .36 + i * .42, M["steel"])
        for q in range(-18, 19, 6):
            g.box(-.05, q - .04, -.3, .05, q + .04, .3 + i * .42, M["steel"])
        g.pop()
    diamond(Site(812, 284, 20, K), g, M, K)


def diamond(Y, g, M, K):
    """Baseball: sandy infield, white lines, backstop."""
    R = 28.0
    P = [(0, -4)] + [(R * math.cos(t), R * math.sin(t)) for t in (math.pi * .22 + math.pi * .56 * i / 12 for i in range(13))]
    for a, c in zip(P[1:], P[2:]):
        for k in range(6):
            q = [(P[0][0] + (p[0] - P[0][0]) * f, P[0][1] + (p[1] - P[0][1]) * f) for p, f in ((a, k / 6), (a, (k + 1) / 6), (c, (k + 1) / 6), (c, k / 6))]
            W = [Y.at(*p) for p in q]
            g.poly([(x, y, T.ground(x, y) + .06) for x, y in W], M["sandy"])
    nature.occupy(*Y.at(0, 12), 30, 22, Y.r); nature.hard(*Y.at(0, 12), 22, 17, Y.r)
    Y.ground_line(g, 0, -3, 24, 21, M["line"]); Y.ground_line(g, 0, -3, -24, 21, M["line"])
    for u, v in ((0, -2), (13, 11), (0, 24), (-13, 11)):
        g.push((*Y.at(u, v), T.ground(*Y.at(u, v)) + .06), Y.r + math.pi / 4); g.box(-.2, -.2, 0, .2, .2, .06, M["white"]); g.pop()
    Pr = bpy.data.collections["Kit_Props"].objects
    for a, c in (((-7, -8), (7, -8)), ((-7, -8), (-13, -1)), ((7, -8), (13, -1))):
        Y.row(Pr["P_chainlink"], a, c, 3.0)
    for s in (-1, 1):
        Y.put(Pr["P_bench"], s * 15, 2, s * .8)


def hospital_site(B, M, K, g, rnd, white, black):
    V, Pr = bpy.data.collections["Kit_Vehicles"].objects, bpy.data.collections["Kit_Props"].objects
    Y = Site(912, 446, 0, K)
    Y.build(B["hospital"], -40, 0, 0, "Hospital", "hospital"); z = Y.level(-40, 0, 52, 34)
    facing(Y, "PINEHOLLOW GENERAL", -40, -34.2, z + 18.9, 1.3, M["blue"]); facing(Y, "EMERGENCY", -64.5, -45.12, z + 4.02, .75, white)
    Y.ground(g, -80, -62, -46, -34.5, M["asphalt"]); Y.lot(g, -20, -70, 60, -40, rnd, .5, M); Y.lot(g, 40, 30, 130, 90, rnd, .45, M); Y.lot(g, -110, 30, -76, 84, rnd, .4, M)
    for i in range(2):
        repaint(Y.put(V["V_van"], -66 + i * 8, -50, math.pi / 2, dz=.07), "e9e7e0", "9a241c")
    n = 36                                                                  # helipad
    u, v = 84, -4
    zz = Y.level(u, v, 13, 13) + .25
    c = [(*Y.at(u + 13 * math.cos(2 * math.pi * i / n), v + 13 * math.sin(2 * math.pi * i / n)), zz) for i in range(n)]
    g.poly(c, M["asphalt"]); [g.poly([(*c[i][:2], zz - 1.5), (*c[(i + 1) % n][:2], zz - 1.5), c[(i + 1) % n], c[i]], M["conc"]) for i in range(n)]
    for i in range(n):
        q = [(u + r * math.cos(2 * math.pi * k / n), v + r * math.sin(2 * math.pi * k / n)) for r, k in ((10.6, i), (11.2, i), (11.2, i + 1), (10.6, i + 1))]
        g.poly([(*Y.at(*p), zz + .015) for p in q], M["white"])
    g.push((*Y.at(u, v), zz), Y.r)
    for a in ((-3.2, -4, -2.0, 4), (2.0, -4, 3.2, 4), (-2.0, -.6, 2.0, .6)):
        g.box(a[0], a[1], 0, a[2], a[3], .02, M["white"], "b")
    g.pop(); nature.occupy(*Y.at(u, v), 15, 15, Y.r); nature.hard(*Y.at(u, v), 13.5, 13.5, Y.r); nature.yard(Y.x, Y.y, 135, 95, Y.r)
    for i in range(5):
        Y.put(Pr["P_bench"], -30 + i * 14, -37.5, 0, dz=.05); Y.put(Pr["P_lamp"], -24 + i * 18, -38.6, 0)


def works(B, M, K, g, rnd, white, black):
    """The industrial east, the bottling plant, the rail yard."""
    V, Pr = bpy.data.collections["Kit_Vehicles"].objects, bpy.data.collections["Kit_Props"].objects
    tint = lambda c: {"P_metalwall": painted("metalwall_" + c, c, "metal", .55, metal=.3)}
    big = [("plant", 1108, 530, 0, "Bottling_Plant", "b9c4c6", "PINEHOLLOW SPRINGS"), ("depot", 1100, 612, 0, "Depot_East", "8d9aa0", "EASTERN FREIGHT"), ("works", 1040, 545, 0, "Works_Machine", "7b8a78", "HOLLOW MACHINE CO"), ("long", 990, 610, 90, "Works_Long", "a39a88", ""),
           ("works", 930, 594, 0, "Works_Timber", "8a7a66", "RIDGELINE TIMBER"), ("depot", 928, 688, 180, "Depot_South", "9aa3a6", ""), ("store", 1180, 596, 90, "Works_Store_A", "6f8290", ""), ("store", 1180, 632, 90, "Works_Store_B", "8a4a3c", ""),
           ("shed", 1030, 588, 0, "Works_Shed_A", "8f8a80", ""), ("shed", 1062, 632, 0, "Works_Shed_B", "9aa3a6", ""), ("works", 1060, 672, 180, "Works_Rail", "77808a", "PINE VALLEY RAIL"), ("shed", 1120, 672, 180, "Works_Shed_C", "8d9aa0", "")]
    for k, px, py, deg, nm, c, text in big:
        Y = Site(px, py, deg, K)
        src = B[k]
        hu, hv = max(-src.bound_box[0][0], src.bound_box[6][0]), max(-src.bound_box[0][1], src.bound_box[6][1])
        best = None
        for r in range(0, 90, 10):                                          # nearest clear spot to the mapped one
            for j in range(max(1, r // 5)):
                a = j * 6.283 / max(1, r // 5)
                x, y = Y.x + r * math.cos(a), Y.y + r * math.sin(a)
                if nature.free(x, y, hu + 2, hv + 4, Y.r, 0, 2.0):
                    best = (x, y)
                    break
            if best:
                break
        if not best:
            print("NO ROOM", nm)
            continue
        Y = Site(*L.px(*best), deg, K)
        Y.ground(g, -hu - 9, -hv - 20, hu + 9, hv + 10, M["asphalt"])
        o = Y.build(src, 0, 0, 0, nm, "works", .06, tint(c))
        z = o.location.z
        if text:
            facing(Y, text, 0, -hv - (.02 if k != "depot" else -.35) + (1.5 if k == "depot" else .35), z + src["wallh"] - 2.75, 1.25 if k != "plant" else 1.9, M["blue"] if k == "plant" else white)
        for i in range(int(hu / 7)):
            u = rnd.uniform(-hu, hu)
            Y.put(Pr[rnd.choice(["P_pallets", "P_crates", "P_barrels", "P_dumpster", "P_pallets"])], u, rnd.choice((-hv - 14 - rnd.random() * 4, hv + 6)), rnd.uniform(0, 3), dz=.05)
        if k in ("depot", "plant"):
            for i, q in enumerate(("V_semi", "V_boxtruck", "V_tanker" if k == "plant" else "V_semi")):
                repaint(Y.put(V[q], -hu + 14 + i * 16, hv + 13 if k == "depot" else -hv - 13, -math.pi / 2 if k == "depot" and q != "V_boxtruck" else 0, dz=.06), rnd.choice(PAINTS), "dcdbd4")
        elif rnd.random() < .7:
            repaint(Y.put(V[rnd.choice(["V_pickup", "V_van", "V_boxtruck"])], rnd.uniform(-hu / 2, hu / 2), -hv - 9, rnd.uniform(-.1, .1), dz=.06), rnd.choice(PAINTS), "dcdbd4")
    Y = Site(1150, 520, 0, K)                                               # silver tanks at the plant
    for i in range(4):
        u, v = i * 7.5 - 12, 8
        z = Y.level(u, v, 3, 3)
        g.push((*Y.at(u, v), z)); g.cyl(0, 0, -.5, .3, 3.2, M["conc"], n=28); g.cyl(0, 0, .3, 11, 2.7, M["galv"], n=32, cap=False); g.cyl(0, 0, 11, 12.2, 2.7, M["galv"], .4, 32); [g.cyl(0, 0, q, q + .12, 2.75, M["steel"], n=32, cap=False) for q in (3.5, 7, 10.4)]
        g.pop(); nature.occupy(*Y.at(u, v), 4, 4, 0); nature.hard(*Y.at(u, v), 3.4, 3.4, 0)
    P = T.RAIL_PATH                                                          # wagons standing on the siding
    kinds, i = ["V_boxcar", "V_boxcar", "V_hopper", "V_tankcar", "V_hopper", "V_boxcar", "V_tankcar", "V_hopper", "V_hopper", "V_boxcar", "V_boxcar", "V_tankcar"], 0
    acc = 0.0
    for a, c in zip(P, P[1:]):
        acc += math.dist(a, c)
        if a[0] > 1500 and acc > 15.6 and i < len(kinds):
            acc = 0.0
            t = math.atan2(c[1] - a[1], c[0] - a[0])
            o = place(V[kinds[i]], (a[0] - math.sin(t) * 1.6, a[1] + math.cos(t) * 1.6, float(T.sample(T.H["deck"], *a)) + .72), t, K)
            repaint(o, ["6b3a2a", "3d4a3c", "2f4a63", "5a5a58"][i % 4]); i += 1
    x, y = L.W(842, 548)
    if nature.free(x, y, 8, 8):
        W = Site(842, 548, 0, K); W.build(B["watertower"], 0, 0, 0, "Water_Tower", "landmark", .4); facing(W, "PINEHOLLOW", 0, -5.35, W.level(0, 0, 6, 6) + 27.6, 1.15, M["blue"])
    else:
        print("NO ROOM Water_Tower")


def roadside(B, M, K, g, rnd, white, black):
    """Motel, fuel and garage, hardware and lumber."""
    V, Pr = bpy.data.collections["Kit_Vehicles"].objects, bpy.data.collections["Kit_Props"].objects
    Y = Site(450, 556, 0, K)
    pal = {"H_wall": siding("wall_d8cfb8", "d8cfb8"), "H_roof": painted("roof_6a4a3c", "6a4a3c", "shingle", .9), "H_door": flat("door_2f5d6b", "2f5d6b", .42)}
    Y.build(B["motel"], 4, 16, 0, "Motel_LakeView", "motel", paint=pal); Y.lot(g, -34, -24, 22, 10, rnd, .35, M)
    z = Y.level(-10, -30, 6, 4)                                             # pool with a paved edge
    for a in ((-20, -40, 4, -37.5), (-20, -30.5, 4, -28), (-20, -37.5, -17.5, -30.5), (1.5, -37.5, 4, -30.5)):
        g.push((Y.x, Y.y, 0), Y.r); g.box(a[0], a[1], z - 1, a[2], a[3], z + .12, M["conc"]); g.pop()
    g.push((Y.x, Y.y, 0), Y.r); g.poly([(-17.5, -37.5, z + .02), (1.5, -37.5, z + .02), (1.5, -30.5, z + .02), (-17.5, -30.5, z + .02)], M["blue"])
    for s in (-.3, .3):
        g.tube((-17.2, -34 + s, z + .1), (-17.2, -34 + s, z + .9), .025, M["chrome"], 8)
    g.pop(); nature.occupy(*Y.at(-8, -34), 13, 7, Y.r); nature.hard(*Y.at(-8, -34), 12, 6, Y.r)
    x, y = Y.at(-46, -30); z = T.ground(x, y)                               # road sign
    g.push((x, y, z), Y.r); g.box(-.2, -.2, -1, .2, .2, 8, M["steel"]); g.box(-3.2, -.25, 5.4, 3.2, .25, 8.0, M["blue"]); g.box(-2.0, -.2, 4.5, 2.0, .2, 5.3, M["white"]); g.pop()
    facing(Y, "LAKE VIEW MOTEL", -46, -30.30, z + 6.9, .62, white); facing(Y, "VACANCY", -46, -30.24, z + 4.9, .5, M["red"])
    Y = Site(768, 700, 0, K)
    Y.ground(g, -34, -36, 44, 14, M["asphalt"]); Y.build(B["fuel"], -10, -6, 0, "Fuel_Station", "fuel"); facing(Y, "RIDGE FUEL", -10, -18.1, Y.level(-10, -6, 11, 17) + 4.88, .55, white)
    Y.build(B["garage"], 28, 4, 0, "Garage_Coyle", "garage", paint={"H_brick": painted("brickwall_9b8a78", "9b8a78", "brick", .9)}); facing(Y, "COYLE'S GARAGE", 28, -2.16, Y.level(28, 4, 10, 6) + 4.3, .6, white)
    for u, v, t, k in ((22, -10, 1.5, "V_sedan"), (30, -12, 1.7, "V_pickup"), (-2, -16, 0, "V_suv"), (38, -10, 1.4, "V_sedan")):
        repaint(Y.put(V[k], u, v, t, dz=.07), rnd.choice(PAINTS))
    for i in range(3):
        Y.put(Pr["P_barrels"], 40, 0 + i * 2.2, i, dz=.05)
    Y = Site(930, 730, 0, K)
    Y.ground(g, -72, -44, 72, 34, M["asphalt"]); Y.build(B["market"], 30, 6, 0, "Hardware_Tanner", "hardware", paint={"panel_white": flat("panel_green", "4e6450", .5)}); facing(Y, "TANNER HARDWARE & LUMBER", 30, -11.15, Y.level(30, 6, 26, 17) + 5.6, 1.3, white)
    for i in range(5):                                                      # timber racks, open sheds
        for j in range(4):
            Y.put(Pr["P_lumber"], -62 + i * 11, 26 - j * 8.5, 0, dz=.05)
    for i in range(8):
        Y.put(Pr[("P_pallets", "P_crates")[i % 2]], -60 + i * 6, -22, i * .4, dz=.05)
    repaint(Y.put(V["V_boxtruck"], 2, -30, .1, dz=.07), "3d4a3c", "dcdbd4"); Y.lot(g, 6, -40, 66, -14, rnd, .4, M)
    for a, c in (((-72, 34), (72, 34)), ((-72, -44), (-72, 34)), ((-72, -44), (-14, -44))):
        Y.row(Pr["P_chainlink"], a, c, 3.0)


def shore(px, py, tx, ty):
    """Where the line from a land point to a lake point crosses the water's edge, and its direction."""
    a, c = L.W(px, py), L.W(tx, ty)
    for i in range(400):
        t = i / 400
        x, y = a[0] + (c[0] - a[0]) * t, a[1] + (c[1] - a[1]) * t
        if T.ground(x, y) < T.H["lake_level"] - .15:
            return x, y, math.atan2(c[1] - a[1], c[0] - a[0])
    raise ValueError("no water that way")


def pier(b, M, x, y, ang, ln, fingers=(), w=2.6, back=7.0, boats=None, K=None):
    """Planks on posts, with side arms and boats tied up."""
    z = T.H["lake_level"] + .55
    Pr = bpy.data.collections["Kit_Props"].objects

    def deck(u0, v0, u1, v1):
        b.box(u0, v0, z - .22, u1, v1, z - .06, M["grey_plank"])
        n = int(max(u1 - u0, v1 - v0) / .32)
        for i in range(n):                                                  # single boards, slightly uneven
            h = z - .06 + b.rnd.uniform(.03, .055)
            if u1 - u0 > v1 - v0:
                a = u0 + (u1 - u0) * i / n
                b.box(a, v0 - .06, z - .06, a + (u1 - u0) / n - .025, v1 + .06, h, M["plank"], "b")
            else:
                a = v0 + (v1 - v0) * i / n
                b.box(u0 - .06, a, z - .06, u1 + .06, a + (v1 - v0) / n - .025, h, M["plank"], "b")
        long = u1 - u0 > v1 - v0
        for i in range(int((u1 - u0 if long else v1 - v0) / 4) + 1):
            for s in (0, 1):
                p = (u0 + .15 + i * 4, v0 if s == 0 else v1) if long else (u0 if s == 0 else u1, v0 + .15 + i * 4)
                b.cyl(p[0], p[1], z - 6, z + .75, .13, M["pole"], n=10)
    b.push((x, y, 0), ang)
    deck(-back, -w / 2, ln, w / 2)
    for f in fingers:
        deck(f - .8, w / 2, f + .8, w / 2 + 9); deck(f - .8, -w / 2 - 9, f + .8, -w / 2)
    b.pop()
    for i, (u, v, t, k) in enumerate(boats or ()):
        o = place(Pr["P_" + k], (x + math.cos(ang) * u - math.sin(ang) * v, y + math.sin(ang) * u + math.cos(ang) * v, T.H["lake_level"] - (.34 if k != "rowboat" else .20)), ang + t, K)
        repaint(o, PAINTS[(i * 3) % len(PAINTS)])


def lake(B, M, K, g, rnd, white, black):
    Pr, V = bpy.data.collections["Kit_Props"].objects, bpy.data.collections["Kit_Vehicles"].objects
    b = Arch(M, 50)
    q = math.pi / 2
    for px, py, tx, ty, ln, fg in ((452, 406, 400, 406, 62, (18, 34, 50)), (430, 492, 372, 470, 58, (18, 34, 50))):   # the two marinas
        x, y, a = shore(px, py, tx, ty)
        bo = [(f + s * 3.0, d * 6.2, q * d, "motorboat" if (i + s) % 3 else "sailboat") for i, f in enumerate(fg) for d in (1, -1) for s in (1,) if rnd.random() < .85]
        pier(b, M, x, y, a, ln, fg, boats=bo, K=K); SPOTS.append(("Marina", x, y, a, "marina"))
        Y = Site(*L.px(x - math.cos(a) * 24, y - math.sin(a) * 24), math.degrees(a) + 90, K)
        if nature.free(Y.x, Y.y, 5, 5, Y.r):
            Y.build(B["cabin"], 0, 0, 0, "Marina_Office", "marina")
    x, y, a = shore(322, 296, 330, 380)                                     # swimming beach: jetty, umbrellas, guard chair
    pier(b, M, x, y, a, 26, (), 2.2, boats=[(12, 2.6, 0, "rowboat"), (18, -2.6, 0, "rowboat")], K=K); SPOTS.append(("Beach", x, y, a, "beach"))
    for i in range(16):
        u = rnd.uniform(-90, 95)
        for back in range(3, 60, 3):
            bx, by = x + u, y + back - abs(u) * .06
            if T.sample(T.H["dlake"], bx, by) > 7 and T.ground(bx, by) > T.H["lake_level"] + .4:
                break
        z = T.ground(bx, by)
        b.push((bx, by, z), rnd.uniform(-.3, .3))
        if i % 2 == 0:
            m = M[rnd.choice(["red", "blue", "yellow", "green"])]
            b.cyl(0, 0, -.2, 2.2, .025, M["white"], n=8)
            for k in range(8):
                p, r = k * math.pi / 4, (k + 1) * math.pi / 4
                f = [(1.3 * math.cos(p), 1.3 * math.sin(p), 1.85), (1.3 * math.cos(r), 1.3 * math.sin(r), 1.85), (0, 0, 2.3)]
                b.poly(f, m if k % 2 else M["white"]); b.poly(f[::-1], M["white"])
        b.box(-.35, -1.0, .28, .35, .4, .33, M["canvas2"]); b.beam((0, .4, .30), (0, 1.0, .75), .68, M["canvas2"], .04)
        for sx in (-.3, .3):
            for sy in (-.9, .3):
                b.box(sx - .02, sy - .02, 0, sx + .02, sy + .02, .3, M["white"])
        b.pop()
    # campground: tents, campers and fires round the loop, a wash house and six cabins
    n = 0
    for road in ("Camp_Loop", "Camp_Cross"):
        path = T.ROAD_PATHS[road][1]
        acc = 0.0
        for p, r in zip(path, path[1:]):
            acc += math.dist(p, r)
            if acc < 21:
                continue
            acc = 0.0
            t = math.atan2(r[1] - p[1], r[0] - p[0])
            for s in (1, -1):
                off = 11.0 * s
                x, y = p[0] - math.sin(t) * off, p[1] + math.cos(t) * off
                if not nature.free(x, y, 5, 4, t, 0, 1.0, 6):
                    continue
                Y = Site(*L.px(x, y), math.degrees(t) + (180 if s < 0 else 0), K)
                nature.occupy(x, y, 5, 4, t); nature.hard(x, y, 3.5, 3, t); n += 1
                if n % 5 == 0:
                    Y.build(B["cabin"], 0, 1, 0, f"Camp_Cabin_{n}", "camp")
                elif n % 5 in (1, 3):
                    Y.put(Pr["P_tent"], 0, 1.5, rnd.uniform(-.3, .3)); Y.put(Pr["P_firepit"], 3.6, -1.5); Y.put(Pr["P_picnic"], -3.8, -1.0, .4)
                    repaint(Y.put(V[rnd.choice(["V_suv", "V_pickup", "V_sedan"])], 5.8, 1.6, q), rnd.choice(PAINTS))
                else:
                    repaint(Y.put(V["V_camper"], 0, 1.5, 0), rnd.choice(PAINTS), "e0ddd2"); Y.put(Pr["P_firepit"], 1.0, -3.6)
    SPOTS.append(("Campground", *L.W(290, 575), 0, "camp"))
    Y = Site(254, 446, 0, K)                                                # Leena's research station on its island
    Y.build(B["lab"], 0, 0, 0, "Research_Station", "lab", .1); nature.hard(*Y.at(22, 0), 6, 4, 0); nature.yard(Y.x, Y.y, 26, 18, 0); facing(Y, "PINEHOLLOW LAKE STATION", -2, -7.55, Y.level(0, 0, 13, 9) + 4.55, .36, black)
    x, y, a = shore(254, 452, 254, 500)
    pier(b, M, x, y, a, 20, (12,), 2.2, boats=[(15.5, 5, q, "motorboat"), (8, -4, q, "rowboat")], K=K); SPOTS.append(("Station_Jetty", x, y, a, "lab"))
    x, y, a = shore(176, 536, 205, 500)                                     # the boat that takes Will across
    pier(b, M, x, y, a, 16, (), 2.2, boats=[(10, 2.5, 0, "motorboat")], K=K); SPOTS.append(("Ferry_Jetty", x, y, a, "lab"))
    x, y, a = shore(150, 500, 200, 480)                                     # pump house at the west shore
    Y = Site(*L.px(x - math.cos(a) * 13, y - math.sin(a) * 13), math.degrees(a) - 90, K)
    Y.build(B["pumphouse"], 0, 0, 0, "Pump_House", "pump", .2); facing(Y, "PUMP HOUSE 1", 1.0, -4.06, Y.level(0, 0, 5, 4) + 3.65, .36, white)
    # boats out on the water
    for px, py, t, k in ((322, 380, .4, "sailboat"), (186, 458, 2.2, "sailboat"), (300, 420, 3.6, "motorboat"), (372, 352, 1.1, "sailboat"), (238, 508, .2, "rowboat")):
        x, y = L.W(px, py)
        if T.sample(T.H["dlake"], x, y) < -12:
            repaint(place(Pr["P_" + k], (x, y, T.H["lake_level"] - (.34 if k != "rowboat" else .2)), t, K), rnd.choice(PAINTS))
    b.finish("Lake_Piers", K)


def park(B, M, K, g, rnd, white, black):
    Pr = bpy.data.collections["Kit_Props"].objects
    diamond(Site(988, 278, 0, K), g, M, K)
    Y = Site(1030, 300, 0, K)
    if nature.free(Y.x, Y.y, 6, 6):
        Y.build(B["bandstand"], 0, 0, 0, "Park_Bandstand", "park")
    nature.yard(*L.W(998, 292), 180, 130, 0)
    for i in range(9):
        x, y = L.W(960 + (i % 3) * 38, 262 + (i // 3) * 26)
        if nature.free(x, y, 2, 2):
            Y = Site(*L.px(x, y), rnd.uniform(0, 360), K)
            Y.put(Pr[("P_bench", "P_picnic", "P_swing")[i % 3]], 0, 0)
    SPOTS.append(("Park", *L.W(998, 292), 0, "park"))


def build():
    """Everything above, in an order that lets the small things fit round the big ones."""
    SPOTS.clear()
    rnd = random.Random(1001)
    M = extra(mats())
    B = kit(M)
    for k, h in dict(works=8.5, plant=11.5, store=6.5, shed=5.6, long=9.0, depot=9.5, market=7.5).items():
        B[k]["wallh"] = h
    K = collection("Places", clear=True)
    white, black = flat("letters_white", "efece2", .5), flat("letters_black", "1c1d1e", .5)
    g = Arch(M, 9)
    for f in (school_site, hospital_site, works, roadside, lake, park, town):
        t0 = time.time()
        sub = collection("Places_" + f.__name__.replace("_site", "").title(), K, clear=True)
        f(B, M, sub, g, rnd, white, black)
        print("STAGE part", f.__name__, len(sub.objects), "things", round(time.time() - t0, 1), "s", flush=True)
    g.finish("Places_Ground", K)
    return SPOTS
