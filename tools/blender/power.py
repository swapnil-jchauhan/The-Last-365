"""The transmission line Will looks after: thirteen pylons, Tower Fourteen, and the wooden poles through town."""
import math

import bpy
import numpy as np
from mathutils import Matrix, Vector

import layout as L
import terrain as T
import nature
from arch import Arch
from core import collection, place
from props import POLE_TOPS, mats, wire

ARMS = [(20.5, 6.2), (25.0, 7.4), (29.5, 5.6)]            # height and half length of each crossarm
TOP = 35.0


def lattice(b, h, w0, w1, z0=0.0, panel=3.4, t=0.13, mat="galv"):
    """Four tapering legs with crossed bracing on every face."""
    M = b.M[mat]
    W = lambda z: w0 + (w1 - w0) * ((z - z0) / h) ** 0.72
    zs = [z0]
    while zs[-1] < z0 + h - 0.1:
        zs.append(min(z0 + h, zs[-1] + max(1.3, panel * (W(zs[-1]) / w0) ** 0.7)))
    C = lambda z: [(s * W(z), q * W(z), z) for s, q in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    for a, c in zip(zs, zs[1:]):
        A, B = C(a), C(c)
        for i in range(4):
            j = (i + 1) % 4
            b.beam(A[i], B[i], t * 1.35, M)
            b.beam(A[i], B[j], t * 0.55, M); b.beam(A[j], B[i], t * 0.55, M)
            b.beam(B[i], B[j], t * 0.55, M)
    return W


def insulator(b, x, y, z, n=9):
    """Hanging string of porcelain discs; the wire clamps at the bottom."""
    for k in range(n):
        b.cyl(x, y, z - 0.22 - k * 0.16, z - 0.15 - k * 0.16, 0.14, b.M["porcelain"], 0.05, 8)
    b.tube((x, y, z), (x, y, z - 0.2 - n * 0.16), 0.025, b.M["steel"], 5)


HANG = 1.7


def pylon(M, final=False):
    b = Arch(M, 14 if final else 1)
    W = lattice(b, TOP, 3.1, 0.55)
    G = M["galv"]
    for z, a in ARMS:
        w = W(z)
        for s in (-1, 1):
            for q in (-w, w):
                b.beam((s * w, q, z), (s * a, 0, z), 0.10, G); b.beam((s * w, q, z + 1.7), (s * a, 0, z), 0.09, G)
            for k in range(1, 4):
                f = k / 4
                x = s * (w + (a - w) * f)
                b.beam((x, -w * (1 - f), z), (x, w * (1 - f), z), 0.05, G); b.beam((x, 0, z + 1.7 * (1 - f)), (x, w * (1 - f), z), 0.05, G); b.beam((x, 0, z + 1.7 * (1 - f)), (x, -w * (1 - f), z), 0.05, G)
            insulator(b, s * a, 0, z)
    for x in (-1, 1):
        for y in (-1, 1):
            b.cbox(x * 3.1, y * 3.1, -1.6, 1.3, 1.3, 1.95, M["conc"])
    b.box(-0.45, -3.16, 2.4, 0.45, -3.10, 3.1, M["yellow"])                 # danger plate
    for k in range(int((TOP - 3.4) / 0.42)):                                # climbing pegs on one leg
        z = 3.4 + k * 0.42
        q = W(z)
        b.box(q, -q - 0.02, z, q + 0.26, -q + 0.02, z + 0.035, M["steel"])
    if final:                                                             # Danny fell here. Ladder, landing, switch box, warning light
        S, Y = M["steel"], M["yellow"]
        L0 = lambda z: W(z) + 0.35
        for k in range(int((TOP - 5) / 0.33)):
            z = 0.4 + k * 0.33
            b.beam((-0.26, L0(z), z), (0.26, L0(z), z), 0.03, S)
        for a_, c_ in zip(range(0, 30, 3), range(3, 33, 3)):
            for s in (-0.26, 0.26):
                b.beam((s, L0(a_), a_), (s, L0(c_), c_), 0.05, S)
            if a_ > 2:                                                    # safety hoops, two of them missing
                if a_ not in (18, 21):
                    p = [(0.42 * math.cos(math.pi * i / 6), L0(a_) + 0.72 * math.sin(math.pi * i / 6), a_) for i in range(7)]
                    for u, v in zip(p, p[1:]):
                        b.beam(u, v, 0.03, Y, 0.05)
        for z in (15.0, 30.6):
            w = W(z) + 1.5
            b.box(-w, -w, z, w, w, z + 0.06, M["galv"])
            for s in (-1, 1):
                b.rail((-w, s * w), (w, s * w), z + 0.06, Y, 1.05, 0.9); b.rail((s * w, -w), (s * w, w), z + 0.06, Y, 1.05, 0.9)
        b.box(-0.55, -3.9, 0.35, 0.55, -3.3, 2.0, M["gutter"]); b.box(-0.47, -3.94, 0.5, 0.47, -3.9, 1.85, M["green"]); b.box(0.28, -3.99, 1.05, 0.36, -3.93, 1.3, M["black"])
        b.tube((0.3, -3.6, 2.0), (0.3, -W(15), 15.0), 0.04, M["black"])
        b.cyl(0, 0, TOP, TOP + 5.5, 0.09, S, 0.04, 8); b.cyl(0, 0, TOP + 0.1, TOP + 0.75, 0.32, M["beacon"], 0.24, 12)
        for s in (-1, 1):
            b.cyl(s * 0.9, 0.2, 31.2, 32.1, 0.0, M["white"], 0.62, 14, False)
    return b


def poles_along(name, side, gap, col, M, kit, rnd, used):
    """Wooden poles beside one street, wired together."""
    kind, path = T.ROAD_PATHS[name]
    off = L.WIDTH[kind] / 2 + 3.0
    pts, acc, nxt = [], 0.0, 14.0
    for a, b in zip(path, path[1:]):
        d = math.dist(a, b)
        while acc + d >= nxt:
            t = (nxt - acc) / d
            ang = math.atan2(b[1] - a[1], b[0] - a[0])
            pts.append((a[0] + (b[0] - a[0]) * t - math.sin(ang) * off * side, a[1] + (b[1] - a[1]) * t + math.cos(ang) * off * side, ang))
            nxt += gap
        acc += d
    b = Arch(M)
    prev, n = None, 0
    for i, (x, y, a) in enumerate(pts):
        ok = float(T.sample(T.H["droad"], x, y)) > 2.2 and float(T.sample(T.H["dlake"], x, y)) > 6 and float(T.sample(T.H["driver"], x, y)) > 34 and max(abs(x), abs(y)) < L.HALF - 95
        ok = ok and all(math.dist((x, y), u) > 16 for u in used)
        if not ok:
            if prev and math.dist((x, y), prev[:2]) > gap * 1.6:
                prev = None
            continue
        z = T.ground(x, y)
        o = place(kit["P_pole_t" if rnd.random() < 0.3 else "P_pole"], (x, y, z), a + math.pi / 2, col)
        o.rotation_euler[0], o.rotation_euler[1] = rnd.uniform(-0.02, 0.02), rnd.uniform(-0.02, 0.02)
        used.append((x, y)); nature.hard(x, y, 0.5, 0.5); n += 1
        tops = [Vector((x, y, z)) + Matrix.Rotation(a + math.pi / 2, 3, "Z") @ Vector((u, 0, v)) for u, v in POLE_TOPS]
        if prev and math.dist((x, y), prev[:2]) < gap * 1.7:
            for p, q in zip(prev[2], tops):
                wire(b, p, q, 0.55 + 0.12 * rnd.random(), M["wire"])
        prev = (x, y, tops)
    if b.f:
        b.finish("Wires_" + name, col)
    return n


def build():
    import random
    rnd = random.Random(14)
    M = mats()
    K = collection("Power")
    line, town, src = collection("Power_Line", K, clear=True), collection("Power_Town", K, clear=True), collection("Kit_Power", collection("Kit"), clear=True)
    std, last = pylon(M).finish("Pylon", src), pylon(M, True).finish("Tower_Fourteen", src)
    P, ends = L.TOWERS, []
    for i, (x, y) in enumerate(P):
        a, c = P[max(0, i - 1)], P[min(len(P) - 1, i + 1)]
        rot = math.atan2(c[1] - a[1], c[0] - a[0]) - math.pi / 2          # crossarms square to the line
        z = min(T.ground(x + dx, y + dy) for dx in (-3, 3) for dy in (-3, 3)) + 0.5
        k = 1.35 if i == 13 else 1.0
        o = place(last if i == 13 else std, (x, y, z), rot, line, k, f"Tower_{i + 1:02d}")
        nature.occupy(x, y, 7, 7); nature.hard(x, y, 3.6 * k, 3.6 * k, rot)
        R = Matrix.Rotation(rot, 3, "Z")
        ends.append([Vector((x, y, z)) + R @ Vector((s * arm * k, 0, (h - HANG) * k)) for h, arm in ARMS for s in (-1, 1)] + [Vector((x, y, z + TOP * k))])
    b = Arch(M)
    for A, B in zip(ends, ends[1:]):
        for p, q in zip(A, B):
            wire(b, p, q, (q - p).length * 0.026, M["wire"], 0.035, 14)
    a, c = Vector((*P[0], 0)), Vector((*P[1], 0))                          # the line enters over the southern cliffs
    d = (a - c).normalized() * 190
    for p in ends[0]:
        wire(b, p, p + d + Vector((0, 0, 45)), 6, M["wire"], 0.035, 10)
    b.finish("Wires_Transmission", line)
    used, n = [], 0
    kit = bpy.data.collections["Kit_Props"].objects
    for nm, side in (("Main_Street", 1), ("Highway_East", 1), ("Highway_West", 1), ("Highway_South", -1), ("Lake_Road", 1), ("Centre_Street", -1), ("First_Street", -1), ("Third_Street", 1), ("Fourth_Street", 1), ("School_Road", 1), ("North_Road", 1), ("Maple_Drive", 1), ("Birch_Lane", 1),
                     ("Cedar_Loop", 1), ("Hillcrest", 1), ("Juniper_Road", 1), ("Spruce_Loop", 1), ("Park_Row", 1), ("Garden_Street", 1), ("Meadow_Lane", 1), ("Mill_Road", 1), ("Supply_Road", 1), ("Works_Road_N", 1), ("Works_Road_S", -1), ("Farm_Road", 1), ("Orchard_Road", 1), ("Camp_Loop", 1), ("Elm_Street", 1), ("Oak_Street", 1), ("Aspen_Court", 1)):
        n += poles_along(nm, side, 42 if not nm.startswith("Farm") else 50, town, M, kit, rnd, used)
    print("POLES", n)
