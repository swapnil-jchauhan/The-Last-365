"""Neighbourhoods: which house stands where, and the yard around it. Also Will's farmhouse and the farms."""
import json
import math
import os
import random

import bpy

import interiors as I
import layout as L
import nature
import terrain as T
from arch import DOORS, ROOFS, TRIMS, WALLS, Arch, door, dress, garage, palette, win
from core import ROOT, collection, place, sign, textured
from houses import DESIGNS
from props import PAINTS, mats, repaint

# streets with homes: name, metres between lots, set-back from the road edge
STREETS = [("Maple_Drive", 56, 12), ("Birch_Lane", 52, 11), ("Cedar_Loop", 50, 11), ("Willow_Way", 50, 11), ("Hillcrest", 54, 12), ("Aspen_Court", 52, 11), ("Juniper_Road", 52, 11),
           ("Spruce_Loop", 52, 11), ("Park_Row", 52, 11), ("Garden_Street", 52, 11), ("Meadow_Lane", 52, 11), ("Fern_Close", 50, 11), ("Heather_Close", 50, 11), ("School_Road", 59, 13), ("North_Road", 59, 13),
           ("Lake_Road", 67, 14), ("First_Street", 52, 11), ("Fourth_Street", 52, 11), ("Elm_Street", 52, 11), ("Oak_Street", 52, 11), ("Mill_Road", 63, 13), ("Hospital_Drive", 63, 12), ("Second_Street", 52, 11), ("Third_Street", 52, 11)]
HOUSES = []       # (id, x, y, rot, design, street) for the routines


def lots(path, gap, off):
    """Evenly spaced points on both sides of a road, each facing it."""
    out = []
    for side in (1, -1):
        acc, nxt = 0.0, gap * (0.7 if side > 0 else 0.95)
        for a, b in zip(path, path[1:]):
            d = math.dist(a, b)
            while acc + d >= nxt:
                t = (nxt - acc) / d
                ang = math.atan2(b[1] - a[1], b[0] - a[0])
                nx, ny = -math.sin(ang) * side, math.cos(ang) * side
                x, y = a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t
                out.append((x + nx * off, y + ny * off, nx, ny))
                nxt += gap
            acc += d
    return out


class Yard:
    """Places things in a lot's own frame: +X right, +Y away from the road, seen from the street."""

    def __init__(self, x, y, rot, z, col):
        self.x, self.y, self.r, self.z, self.col = x, y, rot, z, col
        self.c, self.s = math.cos(rot), math.sin(rot)

    def at(self, u, v):
        return self.x + u * self.c - v * self.s, self.y + u * self.s + v * self.c

    def put(self, src, u, v, turn=0.0, scale=1.0, dz=0.0, z=None):
        x, y = self.at(u, v)
        return place(src, (x, y, (T.ground(x, y) if z is None else z) + dz), self.r + turn, self.col, scale)

    def slab(self, b, u0, v0, u1, v1, mat, up=0.05, step=2.0):
        """Path or drive laid on the ground, following its slope."""
        nu, nv = max(1, int((u1 - u0) / step)), max(1, int((v1 - v0) / step))
        P = [[(*self.at(u0 + (u1 - u0) * i / nu, v0 + (v1 - v0) * j / nv), 0) for j in range(nv + 1)] for i in range(nu + 1)]
        P = [[(x, y, T.ground(x, y) + up) for x, y, _ in r] for r in P]
        for i in range(nu):
            for j in range(nv):
                q = [P[i][j], P[i + 1][j], P[i + 1][j + 1], P[i][j + 1]]
                b.poly(q, mat, [(p[0], p[1]) for p in q])
        cx, cy = self.at((u0 + u1) / 2, (v0 + v1) / 2)
        nature.hard(cx, cy, (u1 - u0) / 2, (v1 - v0) / 2, self.r)

    def row(self, src, a, b, ln):
        """Fence panels between two points."""
        d = math.dist(a, b)
        n = max(1, round(d / ln))
        t = math.atan2(b[1] - a[1], b[0] - a[0])
        for i in range(n):
            k = (i + 0.5) / n
            o = self.put(src, a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k, t)
            o.scale[0] = d / n / ln
            p0, p1 = (self.at(a[0] + (b[0] - a[0]) * q, a[1] + (b[1] - a[1]) * q) for q in (i / n, (i + 1) / n))
            o.rotation_euler[1] = -math.atan2(T.ground(*p1) - T.ground(*p0), d / n)


def neighbourhoods():
    rnd = random.Random(21)
    M = mats()
    K = collection("Homes")
    hc, yc = collection("Homes_Houses", K, clear=True), collection("Homes_Yards", K, clear=True)
    src = sorted(bpy.data.collections["Kit_Houses"].objects, key=lambda o: o.name)[:12]     # the thirteenth design is the player's
    Pr, V = bpy.data.collections["Kit_Props"].objects, bpy.data.collections["Kit_Vehicles"].objects
    hedge = bpy.data.collections["Kit_Hedge"].objects[0]
    bushes = sorted(bpy.data.collections["Kit_Bushes"].objects, key=lambda o: o.name)
    trees = sorted(bpy.data.collections["Kit_TreesFar"].objects, key=lambda o: o.name)
    flat_b = Arch(M, 1)
    recent, n = [], 0
    for street, gap, back in STREETS:
        kind, path = T.ROAD_PATHS[street]
        for x, y, nx, ny in lots(path, gap, L.WIDTH[kind] / 2 + 2 + back):
            u, v = L.px(x + nx * 8, y + ny * 8)
            if any(a < u < c and b_ < v < d for a, b_, c, d in L.RESERVED):
                continue
            pick = [i for i in range(12) if i not in recent[-5:]]
            i = rnd.choice(pick)
            half = tuple(src[i]["half"])
            fit = False
            for i in [i] + rnd.sample(pick, 3):                            # narrower design if the first does not fit
                half = tuple(src[i]["half"])
                cx, cy = x + nx * (half[1] + half[2] * 0.6), y + ny * (half[1] + half[2] * 0.6)
                rot = math.atan2(ny, nx) - math.pi / 2                     # front faces the road
                hs = [T.ground(cx + math.cos(rot) * u - math.sin(rot) * v, cy + math.sin(rot) * u + math.cos(rot) * v) for u in (-half[0], 0, half[0]) for v in (-half[1], 0, half[1])]
                if max(hs) - min(hs) < 1.5 and nature.free(cx, cy, half[0] + 1.5, half[1] + half[2] * 0.5 + 1, rot, 0, 1.5, 10):
                    fit = True
                    break
            if not fit or max(abs(cx), abs(cy)) > L.HALF - 100:
                continue
            recent.append(i)
            z = max(hs) - 0.18
            rot += rnd.uniform(-0.03, 0.03)
            ob = place(src[i], (cx, cy, z), rot, hc, 1.0, f"Home_{n:03d}")
            if i not in (6, 10) and rnd.random() < 0.5:                    # mirrored twin
                ob.scale[0] = -1
            wall = rnd.choice(WALLS)
            dress(ob, palette(wall, rnd.choice(ROOFS), rnd.choice(DOORS), rnd.choice(TRIMS), brick=False, metal_roof=rnd.random() < 0.16, wall2=rnd.choice(WALLS + TRIMS)))
            ob["street"], ob["number"] = street, n
            HOUSES.append((n, cx, cy, rot, i, street))
            Y = Yard(cx, cy, rot, z, yc)
            f = -(half[1] + half[2])                                       # front edge of the porch
            road = f - back + 0.8
            wide = min(gap / 2 - 1, half[0] + 9)
            nature.occupy(cx, cy, half[0] + 1, half[1] + 1, rot)
            nature.yard(*Y.at(0, 1.5), wide, half[1] + back * 0.5 + 6, rot)
            nature.hard(cx, cy, half[0] + 0.2, half[1] + 0.2, rot)
            nature.hard(*Y.at(0, f + half[2] / 2), 3.0 if half[2] < 2.1 else half[0], half[2] / 2 + 0.6, rot)
            Y.slab(flat_b, -0.75, road, 0.75, f - 0.9, M["conc"], 0.06)    # garden path
            side = 1 if rnd.random() < 0.5 else -1
            if i == 6:
                side, du = -1, 7.1
            else:
                du = half[0] + 2.4
            if du + 1.6 < gap / 2 + 1.5:                                   # drive with a car on it
                a, b_ = sorted((side * (du - 1.5), side * (du + 1.5)))
                Y.slab(flat_b, a, road - 1, b_, -half[1] + (0 if i == 6 else 3.5), M["conc"] if rnd.random() < 0.6 else M["black_top"], 0.055)
                if rnd.random() < 0.72:
                    k = rnd.choice(["V_sedan"] * 4 + ["V_suv"] * 3 + ["V_pickup"] * 3 + ["V_van"])
                    if rnd.random() < 0.07:
                        Y.put(Pr["P_covered_car"], side * du, f + 1.5, math.pi / 2)
                    else:
                        repaint(Y.put(V[k], side * du, (f if i == 6 else -half[1]) + rnd.uniform(-1.5, 0.5), math.pi / 2 + (math.pi if rnd.random() < 0.7 else 0) + rnd.uniform(-0.03, 0.03), dz=0.05), rnd.choice(PAINTS))
            o = Y.put(Pr["P_mailbox"], 1.5 * -side, road + 0.2, 0)
            repaint(o, rnd.choice(PAINTS))
            front = rnd.choice(["picket", "picket", "hedge", "none", "none", "ranch"])
            for a, c in ((-wide, -1.4), (1.4, wide)):
                lo, hi = (a, c)
                if du + 1.6 < gap / 2 + 1.5:                               # leave the drive open
                    if side > 0 and lo > 0:
                        hi = min(hi, du - 1.9)
                    if side < 0 and hi < 0:
                        lo = max(lo, -du + 1.9)
                if hi - lo < 1.5 or front == "none":
                    continue
                Y.row({"picket": Pr["P_picket"], "hedge": hedge, "ranch": Pr["P_ranch"]}[front], (lo, road + 0.4), (hi, road + 0.4), {"picket": 2.4, "hedge": 2.0, "ranch": 3.0}[front])
            deep = half[1] + rnd.uniform(8, 13)
            if rnd.random() < 0.55:                                        # back garden fence
                for a, c in (((-wide, -half[1]), (-wide, deep)), ((-wide, deep), (wide, deep)), ((wide, deep), (wide, -half[1]))):
                    mid = Y.at((a[0] + c[0]) / 2, (a[1] + c[1]) / 2)
                    if nature.free(*mid, 1.5, 1.5, rot, 0, 1.5):
                        Y.row(Pr["P_boards"], a, c, 2.4)
            for k in range(rnd.randint(4, 8)):                             # planting against the house
                u = rnd.uniform(-half[0], half[0])
                if abs(u) > 2.4:
                    Y.put(rnd.choice(bushes[:3]), u, f + half[2] - 0.9 - (half[2] if half[2] > 2.1 and i in (4, 1) else 0), rnd.uniform(0, 6), rnd.uniform(0.5, 0.85))
            extras = rnd.sample(["swing", "picnic", "hoop", "propane", "bin", "shed", "acorn", "rowboat", "firepit", "logs"], 3)
            for e, (u, v) in zip(extras, ((-half[0] * 0.6, half[1] + 4.2), (half[0] * 0.55, half[1] + 4.6), (side * (half[0] + 1.6), half[1] - 1.5))):
                if e == "shed":
                    Y.put(SHED(M), u, v + 1, 0)
                    nature.hard(*Y.at(u, v + 1), 1.6, 1.4, rot)
                elif e == "bin":
                    Y.put(Pr["P_bin"], u, v, 0); Y.put(Pr["P_bin"], u + 0.7, v, 0)
                elif e in ("logs",):
                    Y.put(Pr["P_logs"], u, v, 0, 0.4)
                elif e != "acorn":
                    Y.put(Pr["P_" + e], u, v, rnd.uniform(-0.4, 0.4))
            for u, v in ((-wide + 2.5, f - 2.5), (wide - 2.5, half[1] + 6), (-wide + 3, half[1] + 7)):       # garden trees
                x_, y_ = Y.at(u, v)
                if rnd.random() < 0.6 and nature.free(x_, y_, 1, 1, 0, 0, 3.5) and abs(u - side * du) > 3:
                    GARDEN.append((x_, y_, T.ground(x_, y_) - 0.2, rnd.uniform(0, 6.28), rnd.uniform(0.5, 0.85), rnd.choice([3, 4, 5, 3, 2])))
            n += 1
    flat_b.finish("Home_Paths", yc)
    return n


GARDEN = []       # garden trees: x, y, z, rot, size, kind. Added to the forest so they get the same detail levels


def SHED(M):
    ob = bpy.data.objects.get("GardenShed")
    if ob is None:
        b = Arch(M, 2)
        b.body(-1.5, -1.2, 1.5, 1.2, 0.08, 2.1, {"S": [door(0, 0.08, 0.9, 1.85, False)], "E": [win(0, 1.0, 0.6, 0.6, hung=False)]}, mat=M["fence"], base=0.2)
        b.gable(-1.5, -1.2, 1.5, 1.2, 2.1, 0.55, 0.25, "x", wall=M["fence"], vent=False, gutters=False)
        ob = b.finish("GardenShed", collection("Kit_Extra", collection("Kit")))
    return ob


# ------------------------------------------------------------------ Will's house
def farmhouse_rooms(b, x, y, F, z, z2, down, up):
    """The rooms of the agreed floor plan. Below: entry, stair hall, living room, dining room, kitchen, pantry, laundry, bath, study. Above: master bedroom with closet and ensuite, June's room, second bedroom, bath."""
    M = b.M
    lo, hi, top = F + .005, z - .16, z2 - .02
    void = (.58, -2.5, 1.64, .44)
    I.shell(b, -x, -y, x, y, lo, hi, down, M["cream"], M["boards"], M["ceiling"], up_hole=void)
    I.shell(b, -x, -y, x, y, z, top, up, M["plaster"], M["boards"], M["ceiling"], void)
    I.beading(b, -x, -y, x, y, lo, down); I.beading(b, -x, -y, x, y, z, up)
    e, n = x - I.T, y - I.T
    def P(p, q, m, doors=(), upper=False, h=2.1):
        I.partition(b, p, q, z if upper else lo, top if upper else hi, [M[k] for k in m], doors, h=h)
    P((-2.6, -n), (-2.6, -.7), ("cream", "sage"), [(-1.6, .9)]); P((-e, -.7), (-2.6, -.7), ("cream", "plaster")); P((-3.75, -.7), (-3.75, n), ("plaster", "cream"), [(.3, .8), (3.4, .85)])
    P((-e, 2.34), (-3.75, 2.34), ("plaster", "plaster")); P((-3.75, 1.14), (1.7, 1.14), ("sage", "cream"), [(-1.0, 1.5)]); P((1.7, -n), (1.7, 1.14), ("sage", "cream"), [(-4.6, 1.4)])
    P((1.7, 1.14), (e, 1.14), ("cream", "sky"), [(4.4, 1.8)]); P((-2.6, -3.4), (1.7, -3.4), ("sage", "sage"), [(-.9, 1.6), (1.16, 1.08)], h=2.5)
    P((.9, 3.0), (.9, n), ("cream", "plaster")); P((.9, 3.0), (2.5, 3.0), ("cream", "plaster"), [(1.7, .75)]); P((2.5, 3.0), (2.5, n), ("plaster", "sky"))
    P((-2.6, -n), (-2.6, 1.6), ("plaster", "cream"), [(-4.6, .8), (-.9, .8)], True); P((-e, -3.4), (1.7, -3.4), ("plaster", "cream"), (), True); P((1.7, -n), (1.7, 1.6), ("cream", "sky"), [(-4.6, .8), (1.02, .85)], True)
    P((-e, 1.6), (-1.5, 1.6), ("plaster", "sage"), [(-2.05, .85)], True); P((-1.5, 1.6), (-1.5, n), ("sage", "cream"), (), True); P((1.7, 1.6), (1.7, n), ("cream", "rose"), [(2.6, .85)], True); P((1.7, 1.6), (e, 1.6), ("sky", "rose"), (), True)
    I.stairs(b, .62, 1.64, -3.2, lo, z, .26, 14)
    x0, y0, x1, y1 = void
    b.box(x0 - .02, y0 - .02, hi, x1, y0 + .03, z, M["ceiling"]); b.box(x0 - .02, y0, hi, x0 + .02, y1, z, M["ceiling"]); b.box(x0, y1 - .02, hi, x1, y1 + .02, z, M["ceiling"])
    I.railing(b, (x0, y0), (x0, y1), z); I.railing(b, (x0, y0), (x1 - .05, y0), z)
    for hx, hy, zz, w, ang in ((-2.6, -1.6 - .43, lo, .86, math.pi + .25), (-3.75, .3 + .38, lo, .76, math.pi - .2), (-3.75, 3.4 + .41, lo, .81, math.pi - .3), (-2.6, -.9 - .38, z, .76, math.pi + .15), (-2.6, -4.6 - .38, z, .76, math.pi + .2), (1.7, -4.6 - .38, z, .76, .2), (1.7, 1.02 - .4, z, .81, -.12),
                               (-2.05 - .41, 1.6, z, .81, math.pi / 2 + .15), (1.7, 2.6 + .41, z, .81, .15)):
        I.leaf(b, hx, hy, zz, w, 2.06, ang, M["pine"])


def farmhouse_mesh(M):
    """15 x 12 m, two floors, wraparound porch, cross gables. Agreed blueprint; the player's home for the whole game."""
    b = Arch(M, 42)
    F, H1, H2, x, y = 0.75, 3.0, 2.7, 7.5, 6.0
    z, z2 = F + H1, F + H1 + H2
    down, up = {
        "S": [win(-4.9, F + .55, 1.9, 1.75, 2), win(-2.0, F + .55, .7, 1.75), door(0, F, 1.1, open=.1), win(2.75, F + .55, 1.05, 1.75), win(5.2, F + .55, 1.9, 1.75, 2)],
        "N": [win(4.9, F + 1.46, .9, .95), win(1.95, F + 1.1, .9, 1.05), win(-4.9, F + .8, 1.9, 1.4, 2)],
        "E": [win(-4.2, F + .7, 1.0, 1.6), win(.55, F + .7, .8, 1.6), win(3.5, F + .7, 1.9, 1.6, 2)],
        "W": [win(2.9, F + .7, 1.5, 1.6, 2), win(-1.1, F + 1.2, .8, 1.0), door(-3.66, F, 1.0, open=-.1)]}, {
        "S": [win(-5.3, z + 1.1, 1.0, 1.0), win(-3.6, z + 1.1, .7, 1.0), win(0, z + .75, .8, 1.2), win(3.0, z + .6, .95, 1.5), win(5.3, z + .6, 1.1, 1.5)],
        "N": [win(-4.8, z + .6, 1.3, 1.4), win(0, z + .8, .8, 1.1), win(4.8, z + .6, 1.3, 1.4)],
        "E": [win(-4.0, z + .6, 1.1, 1.5), win(2.9, z + .6, 1.1, 1.5)], "W": [win(-2.4, z + .6, 1.1, 1.5), win(1.6, z + 1.0, .8, 1.1)]}
    for h in [h for f in (down, up) for s in f.values() for h in s]:
        h["clear"] = True
    b.body(-x, -y, x, y, F, z, down, base=1.1)
    b.body(-x, -y, x, y, z, z2, up, skirt=False)
    farmhouse_rooms(b, x, y, F, z, z2, down, up)
    for s, p in (("S", y), ("N", y), ("E", x), ("W", x)):                   # belt between the floors
        hw = x if s in "SN" else y
        b.wbox(b.wall(s, p), -hw - .04, z - .10, hw + .04, z + .10, 0, .045, M["trim"], "n")
    top = b.gable(-x, -y, x, y, z2, .80, .55, "x")
    for cx in (-5.0, 5.0):                                                 # two front cross gables
        w = 2.35
        b.push((cx, 0, 0))
        b.gable_roof(-w, -y - .02, w, 0, z2, .95, M["roof"], M["trim"], M["wall"], .42, .12, "y")
        b._win(b.wall("S", y + .18), win(0, z2 + .45, .8, 1.0, lit=cx < 0), .16)
        for s in (-1, 1):
            b.beam((s * (w + .42), -y - .46, z2 - .38), (0, -y - .46, z2 + w * .95 + .05), .05, M["trim"], .24)
        b.pop()
    b.chimney(x + .42, -1.7, -.6, top + .9, .84, 1.3)
    b.chimney(3.2, 1.6, z2 + 1.8, top + .7)
    D, zr = 2.4, F + 2.62                                                  # wraparound porch: front and both sides
    b.deck(-x - D, -y - D, x + D, -y, F)
    b.deck(x, -y, x + D, y - 1.5, F, lattice=True); b.deck(-x - D, -y, -x, -1.2, F, lattice=True)
    e, f = x + D - .14, -y - D + .14
    xs = [-e, -5.0, -1.6, 1.6, 5.0, e]
    for px in xs:
        b.post(px, f, F, zr - .2)
    for py in (-3.4, .4, y - 1.64):
        b.post(e, py, F, zr - .2)
    for py in (-3.6, -1.34):
        b.post(-e, py, F, zr - .2)
    for p, q in zip(xs, xs[1:]):
        if p != -1.6:
            b.rail((p, f), (q, f), F)
    b.rail((e, f), (e, y - 1.64), F); b.rail((e, y - 1.64), (x, y - 1.64), F); b.rail((-e, f), (-e, -1.34), F); b.rail((-e, -1.34), (-x, -1.34), F)
    b.steps(0, -y - D, F, 2.6)
    T_ = M["trim"]
    b.box(-e - .1, f - .09, zr - .2, e + .1, f + .09, zr + .02, T_); b.box(e - .09, f, zr - .2, e + .09, y - 1.55, zr + .02, T_); b.box(-e - .09, f, zr - .2, -e + .09, -1.25, zr + .02, T_)
    O, zi = .30, zr + .98                                                  # hipped porch roof, one piece round the corners
    A = [(-e - O, -1.0), (-e - O, f - O), (e + O, f - O), (e + O, y - 1.3)]
    I = [(-x, -1.0), (-x, -y), (x, -y), (x, y - 1.3)]
    for k in range(3):
        a, c, d, g = A[k], A[k + 1], I[k + 1], I[k]
        ln = math.dist(a, c)
        t = .12
        q = [(*a, zr + t), (*c, zr + t), (*d, zi + t), (*g, zi + t)]
        dp = math.hypot(D + O, zi - zr)
        i0, i1 = (math.dist(a, c) - math.dist(g, d)) if k == 0 else D + O, 0
        uv = [(0, 0), (ln, 0), (ln - (D + O if k < 2 else 0), dp), ((D + O if k > 0 else 0), dp)]
        b.poly(q, M["roof"], uv)
        b.poly([(*a, zr - .01), (*g, zr - .01), (*d, zr - .01), (*c, zr - .01)], T_)
        b.beam((*a, zr + .05), (*c, zr + .05), .06, T_, .2)
    b.poly([(*A[0], zr), (*A[0], zr + .12), (*I[0], zi + .12), (*I[0], zr)], T_); b.poly([(*A[3], zr), (*I[3], zr), (*I[3], zi + .12), (*A[3], zr + .12)], T_)
    b.deck(-x - 1.5, 2.6, -x, 4.7, F, lattice=False)                       # side step by the laundry door
    b.push((-x - 1.5, 3.66, 0), -math.pi / 2); b.steps(0, 0, F, 1.4); b.pop()
    b.push((5.2, y, 0))                                                    # cellar hatch: the way down to the laboratory
    b.box(-1.0, 0, -.3, 1.0, 1.9, .22, M["stone"]); b.hexa([(-.9, .05, .22), (.9, .05, .22), (.9, 1.85, .22), (-.9, 1.85, .22), (-.9, .05, .95), (.9, .05, .95), (.9, 1.85, .30), (-.9, 1.85, .30)], M["wood"])
    for s in (-1, 1):
        b.beam((s * .45, .1, .97), (s * .45, 1.8, .33), .78, M["door"], .05); b.cbox(s * .12, .9, .66, .05, .22, .06, M["metal"])
    b.pop()
    for px, m in ((-3.4, "wood"), (-4.5, "wood")):                         # two chairs and a lamp table
        b.push((px, -y - .9, F))
        b.box(-.3, -.32, .36, .3, .28, .42, M[m])
        for sx in (-1, 1):
            b.box(sx * .3 - .04, -.36, 0, sx * .3 + .04, -.28, .6, M[m]); b.box(sx * .3 - .04, .24, 0, sx * .3 + .04, .32, .62, M[m]); b.box(sx * .3 - .06, -.38, .58, sx * .3 + .06, .32, .63, M[m])
        for k in range(5):
            b.beam((-.24 + k * .12, .28, .42), (-.24 + k * .12, .46, 1.15), .10, M[m], .02)
        b.pop()
    for s in (-1, 1):                                                      # porch swing June picked
        b.tube((3.6 + s * .75, -y - 1.2, zr - .1), (3.6 + s * .75, -y - 1.2, F + .5), .012, M["steel"], 4)
    b.box(2.8, -y - 1.5, F + .45, 4.4, -y - .95, F + .51, M["wood"]); b.box(2.8, -y - .97, F + .5, 4.4, -y - .92, F + 1.0, M["wood"])
    b.tube((x - 1, y - 1.2, z2 + .8), (x - 1, y - 1.2, top + 3.2), .035, M["steel"])     # radio mast: the numbers station
    for k in range(5):
        b.tube((x - 1 - .7 + k * .06, y - 1.2, top + 1.4 + k * .4), (x - 1 + .7 - k * .06, y - 1.2, top + 1.4 + k * .4), .012, M["steel"], 4)
    b.fittings(-x, -y, x + D, y, F, z2)
    return b


def barn_mesh(M, w=9.0, d=6.5, h=4.2, big=True):
    """Gambrel barn, ridge along Y, wide doors at the front, hay loft above."""
    b = Arch(M, 5)
    W_ = M["bwall"]
    hole = lambda: [dict(kind="gap", u=0, z=0.1, w=3.8, h=3.6, mat=M["white"])]
    b.body(-w, -d * 1.6, w, d * 1.6, 0.1, h, {"S": hole(), "N": [], "E": [win(u, 1.6, 1.0, .9, bars=(1, 1), hung=False) for u in (-7, -3.5, 0, 3.5, 7)], "W": [win(u, 1.6, 1.0, .9, bars=(1, 1), hung=False) for u in (-7, -3.5, 0, 3.5, 7)]}, mat=W_, base=.5)
    yy, o = d * 1.6, .6
    prof = [(-w - .5, h - .5), (-w * .60, h + 3.5), (0, h + 5.6), (w * .60, h + 3.5), (w + .5, h - .5)]
    for (x0, z0), (x1, z1) in zip(prof, prof[1:]):
        n = math.hypot(x1 - x0, z1 - z0)
        nx, nz = -(z1 - z0) / n * .14, (x1 - x0) / n * .14
        b.poly([(x0 + nx, yy + o, z0 + nz), (x0 + nx, -yy - o, z0 + nz), (x1 + nx, -yy - o, z1 + nz), (x1 + nx, yy + o, z1 + nz)], M["tin"], [(0, 0), (2 * (yy + o), 0), (2 * (yy + o), n), (0, n)])
        b.poly([(x0, yy + o, z0), (x1, yy + o, z1), (x1, -yy - o, z1), (x0, -yy - o, z0)], M["grey_plank"])
        for e in (-yy - o, yy + o):
            b.beam((x0 + nx * .5, e, z0 + nz * .5), (x1 + nx * .5, e, z1 + nz * .5), .06, M["white"], .28)
    pts = [(-w, h), (w, h), (w * .60, h + 3.45), (0, h + 5.5), (-w * .60, h + 3.45)]
    b.poly([(p, -yy, q) for p, q in pts], W_); b.poly([(p, yy, q) for p, q in pts][::-1], W_)
    S = b.wall("S", yy)
    b.wbox(S, -1.1, h + .6, 1.1, h + 2.9, 0, .06, M["dark"], "n")
    for q in (-1.15, 1.05):
        b.wbox(S, q, h + .5, q + .12, h + 3.0, 0, .1, M["white"], "n")
    b.wbox(S, -1.2, h + 2.9, 1.2, h + 3.05, 0, .1, M["white"], "n"); b.beam((0, -yy, h + 4.6), (0, -yy - 1.7, h + 4.6), .16, M["grey_plank"])
    for s in (-1, 1):                                                      # sliding doors, one half open
        u = s * (2.9 if s > 0 else 1.0)
        b.wbox(S, u - .95, .15, u + .95, 3.75, .08, .16, W_, "n")
        for a, c in (((-.9, .2), (.9, 3.7)), ((.9, .2), (-.9, 3.7))):
            b.beam(S(u + a[0], a[1], .19), S(u + c[0], c[1], .19), .10, M["white"], .05)
        for q in (-.93, .83):
            b.wbox(S, u + q, .15, u + q + .1, 3.75, .16, .20, M["white"], "n")
        for q in (.15, 1.9, 3.65):
            b.wbox(S, u - .95, q, u + .95, q + .1, .16, .20, M["white"], "n")
    b.wbox(S, -4.6, 3.86, 4.6, 3.98, .05, .22, M["steel"], "n")
    b.poly([(-w + .2, -yy + .2, .12), (w - .2, -yy + .2, .12), (w - .2, yy - .2, .12), (-w + .2, yy - .2, .12)], M["hay"])
    for v in (-6, 0, 6):                                                   # a cupola and a vane
        if v == 0:
            b.push((0, 0, h + 5.4)); b.body(-.8, -.8, .8, .8, 0, 1.3, {s: [win(0, .35, .9, .7, hung=False)] for s in "SNEW"}, mat=W_, skirt=False); b.hip_roof(-.8, -.8, .8, .8, 1.3, .9, M["tin"], M["white"], .25, .08); b.tube((0, 0, 2.2), (0, 0, 3.2), .025, M["black"]); b.beam((-.5, 0, 2.9), (.5, 0, 2.9), .04, M["black"], .12); b.pop()
    return b


def silo_mesh(M, r=2.7, h=13.0):
    b = Arch(M, 6)
    b.cyl(0, 0, -.5, .5, r + .15, M["conc"], n=28); b.cyl(0, 0, .5, h, r, M["galv"], n=28, cap=False)
    for k in range(int(h / 1.1)):
        b.cyl(0, 0, .9 + k * 1.1, .97 + k * 1.1, r + .035, M["steel"], n=28, cap=False)
    for z0, z1, a, c in ((h, h + .9, r + .12, r * .82), (h + .9, h + 1.7, r * .82, r * .4), (h + 1.7, h + 1.95, r * .4, .02)):
        b.cyl(0, 0, z0, z1, a, M["galv"], c, 28, False)
    for k in range(int(h / .35)):
        b.beam((-.22, -r - .25, .6 + k * .35), (.22, -r - .25, .6 + k * .35), .03, M["steel"])
    for s in (-.22, .22):
        b.beam((s, -r - .25, .4), (s, -r - .25, h + .3), .045, M["steel"])
    return b


# what each farm keeps: kind, how many, half length and half width of its fenced pen in metres
STOCK = dict(Hadley_Farm=(("cow", 9, 30, 22), ("horse", 4, 24, 18), ("chicken", 12, 8, 7)), North_Barns=(("sheep", 14, 28, 20), ("goat", 7, 16, 13), ("pig", 6, 12, 10)),
             Orchard_Farm=(("goat", 6, 16, 13), ("chicken", 14, 8, 7), ("duck", 6, 8, 7)), Cut_Farm=(("cow", 7, 28, 20), ("pig", 6, 12, 10)),
             Lakeside_Farm=(("sheep", 12, 26, 20), ("horse", 3, 22, 16), ("duck", 7, 9, 8)), Will=(("chicken", 8, 7, 6), ("goat", 4, 12, 10), ("sheep", 8, 22, 16)))
PENS = []


def pens(farm, cx, cy, rot, stock, K, g, Pr, M):
    """Fenced pens as close to the yard as the land allows, each with a gateway, a trough, a shelter and hay."""
    for kind, n, hu, hv in stock:
        spot = None
        for r in range(int(26 + hu), 260, 7):
            m = max(8, r // 5)
            for k in range(m):
                a = rot + k * 6.283 / m
                q = (cx + r * math.cos(a), cy + r * math.sin(a))
                if nature.free(*q, hu + 1.5, hv + 1.5, rot, 0, 3.0, 12):
                    h = [T.ground(q[0] + u, q[1] + v) for u in (-hu, 0, hu) for v in (-hv, 0, hv)]
                    if max(h) - min(h) < 1.5 + .13 * hu:
                        spot = q
                        break
            if spot:
                break
        if not spot:
            print("NO PEN", farm, kind)
            continue
        Y = Yard(*spot, rot, 0, K)
        fence, step = (Pr["P_boards"], 2.4) if kind in ("chicken", "duck", "pig") else (Pr["P_ranch"], 3.0)
        for a, c in (((-hu, -hv), (-2, -hv)), ((2, -hv), (hu, -hv)), ((hu, -hv), (hu, hv)), ((hu, hv), (-hu, hv)), ((-hu, hv), (-hu, -hv))):
            Y.row(fence, a, c, step)
        z = lambda u, v: T.ground(*Y.at(u, v))
        g.push((*Y.at(-1.9, -hv), z(-1.9, -hv)), rot)                   # the gate, shut
        for h in (.25, .55, .85, 1.15):
            g.box(0, -.03, h, 3.8, .03, h + .09, M["grey_plank"])
        for u in (.05, 1.9, 3.7):
            g.box(u - .05, -.05, .1, u + .05, .05, 1.35, M["grey_plank"])
        g.pop()
        g.push((*Y.at(hu * .3, -hv + 1.6), z(hu * .3, -hv + 1.6)), rot)  # trough
        g.box(-1.1, -.3, -.2, 1.1, .3, .12, M["grey_plank"])
        for s in (-1, 1):
            g.box(-1.15, s * .32 - .04, .05, 1.15, s * .32 + .04, .55, M["grey_plank"]); g.box(s * 1.12 - .04, -.32, .05, s * 1.12 + .04, .32, .55, M["grey_plank"])
        g.box(-1.1, -.29, .40, 1.1, .29, .42, M["dark"]); g.pop()
        big = kind not in ("chicken", "duck", "pig")
        w, d, hh = (3.6, 1.8, 2.5) if big else (1.5, 1.0, 1.3)            # open shelter against the back fence
        top = max(z(u, hv - 1 - d + v) for u in (-w, w) for v in (-d, d))
        g.push((*Y.at(0, hv - 1 - d), top), rot)
        for u in (-w, w):
            g.box(u - .08, -d - .08, -1.2, u + .08, -d + .08, hh, M["grey_plank"]); g.box(u - .08, d - .08, -1.2, u + .08, d + .08, hh * .8, M["grey_plank"])
            g.box(u - .03, -d, .1, u + .03, d, hh * .78, M["bwall"])
        g.box(-w, d - .03, .1, w, d + .03, hh * .8, M["bwall"])
        g.poly([(-w - .3, -d - .4, hh + .05), (w + .3, -d - .4, hh + .05), (w + .3, d + .3, hh * .78), (-w - .3, d + .3, hh * .78)], M["tin"])
        g.poly([(-w - .3, -d - .4, hh - .02), (w + .3, -d - .4, hh - .02), (w + .3, d + .3, hh * .78 - .07), (-w - .3, d + .3, hh * .78 - .07)][::-1], M["grey_plank"])
        g.pop()
        if big:
            Y.put(Pr["P_bale"], -hu * .5, hv - 2.5, .3)
        nature.occupy(*spot, hu + 1, hv + 1, rot); nature.yard(*spot, hu, hv, rot); nature.hard(*Y.at(0, hv - 1 - d), w, d, rot)
        PENS.append(dict(farm=farm, kind=kind, n=n, x=spot[0], y=spot[1], hu=hu, hv=hv, rot=rot))


def farms():
    PENS.clear()
    rnd = random.Random(148)
    M = mats()
    from core import siding, painted
    I.build_kit(M)                                                         # the furniture, for this house and for the shops that come later
    M["bwall"] = siding("barn_red", "7a2f28", True)
    M["tin"] = painted("barn_tin", "7f8486", "metal", 0.5, 1.0, metal=0.5)
    K = collection("Farms", clear=True)
    X = collection("Kit_Extra", collection("Kit"))
    for nm in ("Will_Farmhouse", "Barn", "Silo", "Workshop"):
        if nm in bpy.data.objects:
            bpy.data.objects.remove(bpy.data.objects[nm])
    from props import smooth_by_angle
    will, barn = farmhouse_mesh(M).finish("Will_Farmhouse", X), barn_mesh(M).finish("Barn", X)
    silo = smooth_by_angle(silo_mesh(M).finish("Silo", X)) or bpy.data.objects["Silo"]
    Pr, V = bpy.data.collections["Kit_Props"].objects, bpy.data.collections["Kit_Vehicles"].objects
    bushes = sorted(bpy.data.collections["Kit_Bushes"].objects, key=lambda o: o.name)
    hedge = bpy.data.collections["Kit_Hedge"].objects[0]
    g = Arch(M, 3)
    # --- Will's place. The front looks east, over the fields, towards town.
    x, y = L.FARMHOUSE
    rot = math.radians(68)
    Y = Yard(x, y, rot, T.ground(x, y), K)
    o = place(will, (x, y, T.ground(x, y) + .02), rot, K, 1.0, "Home_Will")
    inside = bpy.data.collections["Kit_Inside"].objects
    for piece, u, v, deg, up in I.FARMHOUSE:
        lift = {0: .755, 1: 3.75, .9: 3.59, 1.9: 6.43}[up]                  # floor, upper floor, and the two ceilings for lamps
        place(inside["IN_" + piece], (*Y.at(u, v), o.location.z + lift), rot + math.radians(deg), K)
    dress(o, palette("8e2f28", "3a3a3c", "2f4a3a", "ece7da"))
    nature.occupy(x, y, 20, 17, rot); nature.yard(x, y, 24, 21, rot); nature.hard(x, y, 10.2, 8.8, rot)
    for a, c in (((-1.3, -20), (1.3, -9.4)), ((9.5, -21), (13.5, 3)), ((-15.5, 4), (-11.5, 15))):
        Y.slab(g, a[0], a[1], c[0], c[1], M["gravel"], .06)
    Y.put(Pr["P_well"], -13.5, -8.0); nature.hard(*Y.at(-13.5, -8), 1.6, 1.6, rot)
    Y.put(Pr["P_propane"], 10.8, 8.5, math.pi / 2); Y.put(Pr["P_swing"], -12, 12.5, .3); Y.put(Pr["P_logs"], 3.0, 11.5, 0, .5); Y.put(Pr["P_picnic"], -6.5, 12.0, .2); Y.put(Pr["P_firepit"], -9.0, 15.5)
    Y.put(Pr["P_mailbox"], 2.4, -20.4); Y.put(Pr["P_pole_t"], 16, -18)
    b = Arch(M, 8)                                                         # workshop and dog house
    b.body(-3.5, -3, 3.5, 3, .1, 3.0, {"S": [dict(kind="garage", u=-1.2, z=.1, w=3.2, h=2.5), door(2.2, .1, .95, 2.1, False)], "E": [win(0, 1.1, 1.4, 1.0, 2)], "W": [win(0, 1.1, 1.4, 1.0, 2, lit=True)]}, mat=M["bwall"], base=.4)
    b.gable(-3.5, -3, 3.5, 3, 3.0, .6, .4, "x", wall=M["bwall"], mat=M["tin"]); b.push((5.2, -1.4, 0)); b.body(-.5, -.6, .5, .6, .05, .75, {"S": [dict(kind="gap", u=0, z=.06, w=.45, h=.55, mat=M["dark"])]}, mat=M["fence"], corners=False, skirt=False); b.gable(-.5, -.6, .5, .6, .75, .7, .12, "y", wall=M["fence"], vent=False, gutters=False); b.pop()
    Y.put(b.finish("Workshop", X), 14.5, 12.5, 0); nature.hard(*Y.at(14.5, 12.5), 4.2, 3.6, rot)
    for r in range(5):                                                     # vegetable beds, the year's food
        g.push((*Y.at(-15 + r * 1.9, 19), T.ground(*Y.at(-15 + r * 1.9, 19))), rot)
        g.box(-.6, -3, -.1, .6, 3, .28, M["fence"]); g.box(-.54, -2.94, .2, .54, 2.94, .30, M["soil"]); g.pop()
        for k in range(8):
            Y.put(bushes[k % 2 + 3 if r % 2 else 1], -15 + r * 1.9 + rnd.uniform(-.2, .2), 16.4 + k * .72, rnd.uniform(0, 6), rnd.uniform(.22, .36), .28)
        nature.hard(*Y.at(-15 + r * 1.9, 19), .8, 3.2, rot)
    for a, c in (((-24, -21), (-1.8, -21)), ((1.8, -21), (9.2, -21)), ((13.8, -21), (24, -21)), ((24, -21), (24, 24)), ((24, 24), (-24, 24)), ((-24, 24), (-24, -21))):
        Y.row(Pr["P_ranch"], a, c, 3.0)
    for u in (-8.6, -6.4, 3.4, 5.2, 7.2):
        Y.put(bushes[0 if u < 0 else 2], u, -9.6, u, .75)
    for u, v, k in ((-20, 3, 3), (20, 20, 4), (-19, -16, 5), (18, -14, 3)):
        GARDEN.append((*Y.at(u, v), T.ground(*Y.at(u, v)) - .2, u, .95, k))
    rot0 = rot
    # --- working farms: barn, silos, house, machines, bales. (px, turn, silos, colour, name)
    H = sorted(bpy.data.collections["Kit_Houses"].objects, key=lambda o: o.name)
    names = {}
    for px, py, deg, ns, house, nm, wall in ((590, 852, 200, 3, 12, "Hadley_Farm", "e3ddcf"), (352, 700, 100, 2, 4, "North_Barns", "b9c2b0"), (1024, 868, 15, 2, 3, "Orchard_Farm", "d8cfb8"), (782, 922, 160, 1, 8, "Cut_Farm", "8fa3ad"), (236, 726, 80, 2, 5, "Lakeside_Farm", "c9b48a")):
        cx, cy = L.W(px, py)
        best = None
        for r in range(0, 200, 12):                                        # nearest clear, level yard to the mapped spot
            for k in range(max(1, r // 6)):
                a = k * 6.283 / max(1, r // 6)
                qx, qy = cx + r * math.cos(a), cy + r * math.sin(a)
                if nature.free(qx, qy, 31, 24, math.radians(deg), 0, 1.0, 12):
                    q = [T.ground(qx + u, qy + v) for u in (-28, 0, 28) for v in (-22, 0, 22)]
                    if max(q) - min(q) < 4.5:
                        best = (qx, qy)
                        break
            if best:
                break
        if not best:
            print("NO ROOM", nm)
            continue
        cx, cy = best
        rot = math.radians(deg)
        Y = Yard(cx, cy, rot, 0, K)
        top = lambda u, v, hu, hv: max(T.ground(*Y.at(u + i * hu, v + j * hv)) for i in (-1, 0, 1) for j in (-1, 0, 1))
        o = Y.put(barn, -14, 6, 0, z=top(-14, 6, 9, 10) - .25); o.name = nm + "_Barn"
        for k in range(ns):
            Y.put(silo, -1.0 + (k % 2) * 6.2, 13 - (k // 2) * 6.4, k, 1 - .12 * k)
        hf = tuple(H[house]["half"])
        o = Y.put(H[house], 19, 4, 0, z=top(19, 4, hf[0], hf[1]) - .2); o.name = "Home_" + nm
        dress(o, palette(wall, rnd.choice(ROOFS), rnd.choice(DOORS), "ece7da"))
        HOUSES.append((nm, *Y.at(19, 4), rot, house, "farm"))
        repaint(Y.put(V["V_tractor"], -7, -11, .6), ("2f5a3c", "8a2f22", "2f5a3c", "c08a22", "2c5273")[ns]); repaint(Y.put(V["V_pickup"], 9, -7, 1.4), rnd.choice(PAINTS))
        for k in range(7):
            Y.put(Pr["P_bale"], -24 + (k % 4) * 1.35, -12 - (k // 4) * 1.6, .1 * k)
        Y.put(Pr["P_propane"], 28, 10, 1.5); Y.put(Pr["P_barrels"], -3.5, -4); Y.put(Pr["P_crates"], -20, -7, .4); Y.put(Pr["P_lumber"], 6, 17, .1); Y.put(Pr["P_pole_t"], 8, -16)
        for a, c in (((-30, -22), (4, -22)), ((12, -22), (31, -22)), ((-30, -22), (-30, 22)), ((31, -22), (31, 22))):
            Y.row(Pr["P_ranch"], a, c, 3.0)
        Y.slab(g, -18, -21, 12, -5.5, M["gravel"], .05, 3.0)
        nature.occupy(cx, cy, 32, 24, rot); nature.hard(*Y.at(-14, 6), 9.4, 11, rot); nature.hard(*Y.at(19, 4), hf[0] + .5, hf[1] + 1.8, rot); nature.yard(*Y.at(19, 2), 11, 14, rot); nature.hard(*Y.at(2, 11), 6.5, 6.5, rot)
        names[nm] = best
        pens(nm, cx, cy, rot, STOCK[nm], K, g, Pr, M)
    pens("Will", x, y, rot0, STOCK["Will"], K, g, Pr, M)
    cx, cy = L.W(909, 846)                                             # a hunters' camp in the Blackpine forest
    Y = Yard(cx, cy, .6, 0, K)
    for nm, u, v, a in (("P_tent", -4, 2, .4), ("P_tent", 3.5, 4, -.5), ("P_firepit", 0, -1.5, 0), ("P_logs", 5.5, -2, 1.2), ("P_crates", -5.5, -2.5, .3), ("P_picnic", 2.5, -5.5, .2)):
        Y.put(Pr[nm], u, v, a, z=T.ground(*Y.at(u, v)) - .03)
    nature.occupy(cx, cy, 11, 10, .6)
    json.dump(PENS, open(os.path.join(ROOT, "assets", "pens.json"), "w"), indent=0)
    print("pens", [(p["farm"], p["kind"]) for p in PENS])
    g.finish("Farm_Ground", K)
    return names
