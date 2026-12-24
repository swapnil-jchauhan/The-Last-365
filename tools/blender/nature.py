"""Trees, bushes, rocks, grass and crops, and where they grow."""
import json
import math
import os

import bpy
import numpy as np
from mathutils import Vector, noise as mnoise

import layout as L
import terrain as T
from core import ROOT, Mesh, collection, fbm, foliage, scan, scatter, smooth, textured
from core import cards as _cards

CELL = 4.0
OCC_N = int(2 * L.HALF / CELL)
OCC = np.zeros((OCC_N, OCC_N), dtype=bool)     # True where something is already built


OCC_YARD = np.zeros_like(OCC)                   # mown lawn
HARD = np.zeros((5000, 5000), dtype=bool)       # 1 m cells: floors, drives, paths
TREE_FILE = os.path.join(ROOT, "assets", "trees.npz")


def _hij(v):
    return np.clip((np.asarray(v) + L.HALF).astype(int), 0, 4999)


def reset():
    OCC[:] = OCC_YARD[:] = False
    HARD[:] = False


def hard(cx, cy, hw, hd, rot=0.0):
    u, v = np.meshgrid(np.arange(-hw, hw + 0.4, 0.45), np.arange(-hd, hd + 0.4, 0.45))
    c, s = math.cos(rot), math.sin(rot)
    HARD[_hij(cx + u * c - v * s), _hij(cy + u * s + v * c)] = True


def yard(cx, cy, hw, hd, rot=0.0):
    i, j, _, _ = _cells(cx, cy, hw, hd, rot)
    OCC_YARD[i, j] = True


def _cells(cx, cy, hw, hd, rot, grow=0.0):
    hw, hd = hw + grow, hd + grow
    nx, ny = max(2, int(hw / 1.5) + 2), max(2, int(hd / 1.5) + 2)
    u, v = np.meshgrid(np.linspace(-hw, hw, nx), np.linspace(-hd, hd, ny))
    c, s = math.cos(rot), math.sin(rot)
    x, y = cx + u * c - v * s, cy + u * s + v * c
    return (np.clip(((x + L.HALF) / CELL).astype(int), 0, OCC_N - 1).ravel(), np.clip(((y + L.HALF) / CELL).astype(int), 0, OCC_N - 1).ravel(), x, y)


def free(cx, cy, hw, hd, rot=0.0, grow=0.0, road=0.5, water=8.0):
    """Is this rotated rectangle clear of buildings, roads, water, rail and crops?"""
    i, j, x, y = _cells(cx, cy, hw, hd, rot, grow)
    if np.abs(x).max() > L.HALF - 6 or np.abs(y).max() > L.HALF - 6 or OCC[i, j].any():
        return False
    s = lambda k: T.sample(T.H[k], x, y)
    return bool((s("droad") > road).all() and (s("dlake") > water).all() and (s("driver") > 28 + water).all()
                and (s("drail") > 7).all() and (s("field") < 0.05).all())


def occupy(cx, cy, hw, hd, rot=0.0, grow=0.0):
    i, j, _, _ = _cells(cx, cy, hw, hd, rot, grow)
    OCC[i, j] = True


# -------------------------------------------------------------------- plants
def _mats(far=False):
    # far away, small pictures average the holes into the leaves, so the cut-off must drop or trees vanish
    def cards(name, *a):
        return _cards(name + "_far", *a, cut_at=0.10) if far else _cards(name, *a)
    return dict(
        bark=textured("bark_pine", "pine_bark", 1.6, "7d6350", 0.85),
        bark2=textured("bark_broadleaf", "bark_brown_02", 1.2, "857564", 0.85),
        birch=textured("bark_birch", "bark_brown_01", 1.6, "d8d2c4", 0.75),
        pine=cards("needles", "card_conifer.png", "37572a", 0.03, 0.4, 0.25),
        leaf=cards("leaves_oak", "card_oak.png", "587233", 0.05, 0.35),
        light=cards("leaves_birch", "card_leaf.png", "7f9440", 0.05, 0.3),
        gold=cards("leaves_gold", "card_oak.png", "b07c2c", 0.06, 0.35),
        blossom=cards("leaves_blossom", "card_blossom.png", "d9b3bb", 0.03, 0.2, 0.35, 0.3),
        bush=cards("leaves_bush", "card_leaf.png", "4c6430", 0.05, 0.4),
        fern=cards("fern", "card_fern.png", "56702f", 0.04, 0.4),
        grass=foliage("grass_blades", "2e3620", "757a4a", 0.05, 0.45, 0.3),
        wheat=foliage("wheat", "7d6428", "dcb863", 0.02, 0.25, 0.35),
        corn=foliage("corn", "23421a", "6f9a38", 0.03, 0.3, 0.3),
        dry=foliage("dry_grass", "57503a", "a89a72", 0.03, 0.4, 0.3),
        flower=foliage("flowers", "6a3f7a", "d9a2d6", 0.35, 0.3, 0.3),
        rock=textured("boulder", "rock_face_03", 3.2, "85817a", 0.3))


def strip(b, mat, base, out, side, ln, wd, segs, sag, lift=0.0):
    """One leaf card, bent downwards along its length."""
    base, out, side = Vector(base), Vector(out), Vector(side)
    prev = None
    for i in range(segs + 1):
        t = i / segs
        c = base + out * (ln * t) + Vector((0, 0, lift * ln * t - sag * ln * t * t))
        a, d = c - side * wd / 2, c + side * wd / 2
        if prev:
            b.poly([prev[0], prev[1], d, a], mat, [(0, prev[2]), (1, prev[2]), (1, t), (0, t)])
        prev = (a, d, t)


def pine(name, seed, h, hi, M, col, spread=0.21, bare=0.10):
    b = Mesh(seed)
    R = b.rnd
    r0 = h * 0.017 + 0.05
    b.cyl(0, 0, -0.4, 0.5, r0 * 1.45, M["bark"], r0, 10 if hi else 6, False)
    b.cyl(0, 0, 0.5, h * 0.96, r0, M["bark"], 0.02, 10 if hi else 5, False)
    n = 250 if hi else 74
    ang = R.random() * 6
    reach = lambda t: h * spread * (1 - t) ** 0.78 * (0.70 + 0.30 * math.sin(min(1, t * 8 + 0.3) * 1.57)) + 0.25
    for i in range(n):
        ang += 2.39996 + R.uniform(-0.3, 0.3)
        tt = min(0.985, ((i + R.random()) / n) ** 1.12)
        z = h * (bare + (1 - bare) * tt)
        ln = reach(tt) * (R.uniform(0.86, 1.16) if i % 3 else R.uniform(0.45, 0.8))
        ca, sa = math.cos(ang), math.sin(ang)
        out = Vector((ca, sa, 0))
        lift = -0.30 + 0.85 * tt + R.uniform(-0.30, 0.30)
        roll = R.uniform(-1.15, 1.15) if hi else R.choice((-1, 1)) * R.uniform(0.5, 0.9)
        side = Vector((-sa * math.cos(roll), ca * math.cos(roll), math.sin(roll)))
        strip(b, M["pine"], out * r0 * 0.5 + Vector((0, 0, z)), out, side, ln, (ln * 0.72 + 0.35) * (1 if hi else 1.5), 3 if hi else 1, R.uniform(0.14, 0.30), lift)
    for k in range(3):                                            # the leader at the top
        a = k * 1.05
        strip(b, M["pine"], (0, 0, h * 0.90), (0, 0, 1), (math.cos(a), math.sin(a), 0), h * 0.12, h * 0.07, 1, 0)

    def shade(p):
        t = min(1, max(0, (p.z / h - bare) / (1 - bare)))
        return min(1.1, 0.30 + 0.62 * math.hypot(p.x, p.y) / reach(t) + 0.25 * t)
    return b.finish(name, col, lambda p: Vector((p.x, p.y, 0.30 * h * spread + 0.4)).normalized(), shade=shade)


def limbs(b, blobs, zt, r, h, bark):
    """Space colonization: buds fill the crown, the wood grows towards them, and each limb is as thick as the twigs it carries."""
    R = b.rnd
    buds = []
    while len(buds) < 230:
        c, s = R.choice(blobs)
        d = Vector((R.gauss(0, 1), R.gauss(0, 1), R.gauss(0, 1))).normalized()
        buds.append(c + d * s * 0.92 * R.random() ** 0.4)
    step = h * 0.045
    at, back = [Vector((0, 0, zt * k)) for k in (0.55, 0.7, 0.85, 1.0)], [None, 0, 1, 2]
    for _ in range(60):
        pull = {}
        for q in buds:
            i = min(range(len(at)), key=lambda k: (at[k] - q).length_squared)
            pull[i] = pull.get(i, Vector()) + (q - at[i]).normalized()
        before = len(at)
        for i, v in pull.items():
            d = v + Vector((R.uniform(-1, 1), R.uniform(-1, 1), R.uniform(-0.6, 1))) * 0.25 + Vector((0, 0, 0.12))
            p = at[i] + d.normalized() * step
            if min((p - a).length for a in at) > step * 0.4:
                at.append(p)
                back.append(i)
        buds = [q for q in buds if min((q - a).length for a in at) > step * 1.25]
        if len(at) == before or not buds:
            break
    kids = [[] for _ in at]
    for i, p in enumerate(back):
        if p is not None:
            kids[p].append(i)
    area = [0.0] * len(at)
    for i in reversed(range(len(at))):                               # children always come after their parent
        area[i] = sum(area[k] for k in kids[i]) or (0.0045 * h ** 0.5) ** 2.4
    thick = [a ** (1 / 2.4) for a in area]
    scale = min(1.0, r * 0.85 / thick[0])
    todo = [(0, 0)]
    while todo:                                                      # one bar per two steps of growth, thinner twigs with fewer sides
        a, i = todo.pop()
        if len(kids[i]) == 1 and (at[i] - at[a]).length < step * 1.9:
            todo.append((a, kids[i][0]))
            continue
        if a != i:
            w = thick[i] * scale
            b.tube(at[a], at[i] + (at[i] - at[a]).normalized() * w * 0.5, w, bark, 7 if w > r * 0.4 else 5 if w > r * 0.2 else 3)
        todo += [(i, k) for k in kids[i]]


def broadleaf(name, seed, h, hi, M, col, leaf="leaf", bark="bark2", width=0.36, trunk=0.30):
    b = Mesh(seed)
    R = b.rnd
    zt, r = h * trunk, h * 0.021 + 0.05
    rings = [(-0.4, 2.1), (0.12, 1.55), (0.45, 1.22), (1.0, 1.06), (zt * 0.65, 0.92), (zt, 0.8)] if hi else [(-0.4, 1.6), (0.6, 1.05), (zt, 0.8)]
    for (z0, k0), (z1, k1) in zip(rings, rings[1:]):
        b.cyl(0, 0, z0, z1, r * k0, M[bark], r * k1, 12 if hi else 6, False)
    blobs = []
    n = 11 if hi else 8
    for i in range(n):
        a, q = i * 2.4 + R.random(), (i + 0.5) / n
        rr = h * width * (0.62 if i else 0.0) * R.uniform(0.7, 1.05) * math.sin(math.pi * (0.25 + 0.65 * q))
        c = Vector((math.cos(a) * rr, math.sin(a) * rr, zt + h * (0.10 + (0.56 - trunk * 0.1) * q)))
        blobs.append((c, h * width * R.uniform(0.42, 0.58) * (1.1 - 0.4 * q)))
        if not hi:
            p0 = Vector((0, 0, zt * R.uniform(0.75, 0.98)))
            mid = p0.lerp(c, 0.5) + Vector((0, 0, h * 0.03))
            b.tube(p0, mid, r * 0.50, M[bark], 4)
            b.tube(mid, c, r * 0.28, M[bark], 4)
    if hi:
        limbs(b, blobs, zt, r, h, M[bark])
    core = sum((c for c, _ in blobs), Vector()) / len(blobs)
    per, size = (44, h * 0.052 + 0.95) if hi else (12, h * 0.12 + 1.5)
    for c, s in blobs:
        for k in range(per):
            z = 1 - 2 * (k + 0.5) / per
            f, q = k * 2.39996 + R.random(), math.sqrt(max(0, 1 - z * z))
            d = Vector((q * math.cos(f), q * math.sin(f), z * 0.82))
            p = c + d * s * R.uniform(0.60, 0.98)
            if min((p - c2).length / s2 for c2, s2 in blobs if c2 is not c) < 0.55:
                continue
            out = (d + Vector((R.uniform(-0.7, 0.7), R.uniform(-0.7, 0.7), R.uniform(-0.5, 0.5)))).normalized()
            side = out.cross(Vector((R.uniform(-1, 1), R.uniform(-1, 1), R.uniform(-1, 1))))
            if side.length < 0.05:
                continue
            w = size * R.uniform(0.8, 1.25)
            strip(b, M[leaf], p - out * w * 0.45, out, side.normalized(), w, w, 2 if hi else 1, 0.12)

    def shade(p):
        near = min((p - c).length / s for c, s in blobs)
        return min(1.15, 0.30 + 0.42 * min(1.2, near) + 0.45 * max(0, min(1, (p.z - zt) / (h - zt))))
    return b.finish(name, col, lambda p: ((p - core) + Vector((0, 0, h * 0.14))).normalized(), shade=shade)


def bush(name, seed, M, col, r=0.9, leaf="bush", n=46):
    b = Mesh(seed)
    R = b.rnd
    for k in range(n):
        z, f = R.random(), R.random() * 6.283
        q = math.sqrt(1 - z * z)
        d = Vector((q * math.cos(f), q * math.sin(f), z * 0.9 + 0.1))
        out = (d + Vector((R.uniform(-0.5, 0.5), R.uniform(-0.5, 0.5), R.uniform(0, 0.6)))).normalized()
        side = out.cross(Vector((R.uniform(-1, 1), R.uniform(-1, 1), R.uniform(-1, 1))))
        if side.length < 0.05:
            continue
        w = r * R.uniform(0.75, 1.15)
        strip(b, M[leaf], d * r * R.uniform(0.15, 0.5), out, side.normalized(), w, w, 1, 0.1)
    return b.finish(name, col, lambda p: (p + Vector((0, 0, r * 0.4))).normalized(), shade=lambda p: min(1.1, 0.32 + 0.62 * p.length / (r * 1.3) + 0.15 * p.z / r))


def fern(name, seed, M, col, r=0.75):
    b = Mesh(seed)
    R = b.rnd
    for k in range(11):
        a = k * 2.39996 + R.uniform(-0.2, 0.2)
        out = Vector((math.cos(a), math.sin(a), 0))
        ln = r * R.uniform(0.75, 1.1)
        strip(b, M["fern"], out * 0.04, out, (-math.sin(a), math.cos(a), 0), ln, ln * 0.62, 4, R.uniform(0.75, 0.95), R.uniform(0.75, 1.1))
    return b.finish(name, col, lambda p: Vector((0.2 * p.x, 0.2 * p.y, 1)).normalized(), shade=lambda p: 0.45 + 0.6 * min(1, math.hypot(p.x, p.y) / r))


def hedge(name, seed, M, col, ln=2.0, wd=0.8, h=1.15):
    """Two metres of clipped hedge; place several in a row."""
    b = Mesh(seed)
    R = b.rnd
    b.box(-ln / 2, -wd * 0.36, 0, ln / 2, wd * 0.36, h * 0.86, foliage("hedge_core", "18260f", "22341a", 0.02, 0.2, 0.0), "b")
    for k in range(130):
        f = R.choice("tttnnnsssew")
        x, y, z = R.uniform(-ln / 2, ln / 2), R.uniform(-wd / 2, wd / 2), R.uniform(0.05, h)
        n = {"t": (0, 0, 1), "n": (0, 1, 0), "s": (0, -1, 0), "e": (1, 0, 0), "w": (-1, 0, 0)}[f]
        p = {"t": (x, y, h * 0.86), "n": (x, wd * 0.36, z * 0.85), "s": (x, -wd * 0.36, z * 0.85), "e": (ln / 2 - 0.05, y, z * 0.85), "w": (-ln / 2 + 0.05, y, z * 0.85)}[f]
        out = (Vector(n) + Vector((R.uniform(-1, 1), R.uniform(-1, 1), R.uniform(-0.2, 1.0))) * 0.9).normalized()
        side = out.cross(Vector((R.uniform(-1, 1), R.uniform(-1, 1), R.uniform(-1, 1)))).normalized()
        w = R.uniform(0.28, 0.42)
        strip(b, M["bush"], Vector(p) - out * w * 0.6, out, side, w, w, 1, 0.0)
    return b.finish(name, col, lambda p: Vector((0.4 * p.x, p.y * 2, p.z - h * 0.3)).normalized(), shade=lambda p: 0.55 + 0.45 * p.z / h)


def tuft(name, seed, M, col, mat, n=26, h=0.45, r=0.45, w=0.022, bend=0.5, heads=None):
    b = Mesh(seed)
    R = b.rnd
    for _ in range(n):
        a, q = R.random() * 6.283, r * math.sqrt(R.random())
        x, y = q * math.cos(a), q * math.sin(a)
        f = R.random() * 6.283
        hh = h * R.uniform(0.6, 1.15)
        dx, dy = math.cos(f) * hh * bend * R.random(), math.sin(f) * hh * bend * R.random()
        sx, sy = -math.sin(f) * w, math.cos(f) * w
        p0, p1 = (x - sx, y - sy, -0.03), (x + sx, y + sy, -0.03)
        m0, m1 = (x + dx * 0.35 - sx * 0.8, y + dy * 0.35 - sy * 0.8, hh * 0.6), (x + dx * 0.35 + sx * 0.8, y + dy * 0.35 + sy * 0.8, hh * 0.6)
        t = (x + dx, y + dy, hh)
        b.poly([p0, p1, m1, m0], M[mat], [(0.05, 0), (0.05, 0), (0.55, 0), (0.55, 0)])
        b.poly([m0, m1, t], M[mat], [(0.55, 0), (0.55, 0), (1, 0)])
        if heads:
            k = w * 2.4
            b.poly([(t[0] - k, t[1], hh * 0.86), (t[0] + k * 0.2, t[1] - k, hh * 0.98), (t[0] + k, t[1], hh * 0.86), (t[0], t[1] + k * 0.4, hh * 1.1)], M[heads], [(0.8, 0), (1, 0), (0.8, 0), (1, 0)])
    return b.finish(name, col, lambda p: Vector((0.15 * p.x, 0.15 * p.y, 1)).normalized())


def grass_patch(name, seed, M, col, n, h, w, size=1.5, mat="grass", heads=0):
    """A square of single blades, for the grass Unreal grows round the player. The far version has fewer, wider blades."""
    b = Mesh(seed)
    R = b.rnd
    for k in range(n):
        x, y, f = (R.random() - .5) * size, (R.random() - .5) * size, R.random() * 6.283
        hh, lean = h * R.uniform(.55, 1.2), h * R.uniform(.1, .6)
        cx, cy = math.cos(f), math.sin(f)
        sx, sy = -cy * w, cx * w
        mid = (x + cx * lean * .35, y + cy * lean * .35, hh * .62)
        t = (x + cx * lean, y + cy * lean, hh)
        b.poly([(x - sx, y - sy, -.04), (x + sx, y + sy, -.04), (mid[0] + sx * .7, mid[1] + sy * .7, mid[2]), (mid[0] - sx * .7, mid[1] - sy * .7, mid[2])], M[mat], [(.05, 0), (.05, 0), (.6, 0), (.6, 0)])
        b.poly([(mid[0] - sx * .7, mid[1] - sy * .7, mid[2]), (mid[0] + sx * .7, mid[1] + sy * .7, mid[2]), t], M[mat], [(.6, 0), (.6, 0), (1, 0)])
        if k < heads:
            q = max(w * 2.2, .016)
            b.poly([(t[0] - q, t[1], hh), (t[0], t[1] - q, hh + q), (t[0] + q, t[1], hh), (t[0], t[1] + q, hh + q * .4)], M["flower"], [(.7, 0), (1, 0), (.7, 0), (1, 0)])
    return b.finish(name, col, lambda p: Vector((0.15 * p.x, 0.15 * p.y, 1)).normalized())


def corn_row(name, seed, M, col):
    b = Mesh(seed)
    R = b.rnd
    for i in range(9):
        x, y = -1.9 + i * 0.47 + R.uniform(-0.06, 0.06), R.uniform(-0.07, 0.07)
        h = R.uniform(1.75, 2.25)
        b.beam((x, y, 0), (x, y, h), 0.03, M["corn"])
        for k in range(7):
            a, z = R.random() * 6.283, h * (0.18 + 0.11 * k)
            ln = R.uniform(0.45, 0.7)
            ca, sa = math.cos(a), math.sin(a)
            p, q, t = (x, y, z), (x + ca * ln * 0.55, y + sa * ln * 0.55, z + 0.28), (x + ca * ln, y + sa * ln, z + 0.02)
            s = (-sa * 0.045, ca * 0.045)
            b.poly([p, (q[0] - s[0], q[1] - s[1], q[2]), t, (q[0] + s[0], q[1] + s[1], q[2])], M["corn"], [(0.1, 0), (0.6, 0), (1, 0), (0.6, 0)])
        b.beam((x, y, h), (x + R.uniform(-0.05, 0.05), y, h + 0.28), 0.035, M["wheat"])
    return b.finish(name, col, lambda p: Vector((0, 0.4 * p.y, 1)).normalized())


def wheat_patch(name, seed, M, col):
    """A 2.5 m block of standing wheat, kept light because fields need thousands of them."""
    b = Mesh(seed)
    R = b.rnd
    for i in range(5):
        y = -1.0 + i * 0.5
        n = 9
        for k in range(n):
            x0, x1 = -1.3 + k * 2.6 / n, -1.3 + (k + 1.25) * 2.6 / n
            z = R.uniform(0.78, 1.0)
            j = R.uniform(-0.1, 0.1)
            b.poly([(x0, y + j, 0), (x1, y + j, 0), (x1 + 0.03, y + j + 0.1, z), ((x0 + x1) / 2, y + j + 0.14, z + 0.12), (x0 - 0.03, y + j + 0.06, z - 0.04)],
                   M["wheat"], [(0.0, 0), (0.0, 0), (0.85, 0), (1, 0), (0.8, 0)])
    return b.finish(name, col, lambda p: Vector((0, -0.25, 1)).normalized())


TREES = [("pine", dict(h=19)), ("pine", dict(h=24, spread=0.205)), ("pine", dict(h=13, spread=0.25)),
         ("oak", dict(h=13, width=0.42)), ("maple", dict(h=11, leaf="gold")), ("birch", dict(h=12, leaf="light", bark="birch", width=0.26, trunk=0.36)),
         ("apple", dict(h=6.2, leaf="blossom", width=0.46, trunk=0.24))]


def build_kit():
    M = _mats()
    K = collection("Kit")

    def group(n):
        return collection("Kit_" + n, K, clear=True)
    for nm, hi in (("TreesNear", True), ("TreesFar", False)):
        g = group(nm)
        MT = M if hi else _mats(True)
        for i, (kind, kw) in enumerate(TREES):
            kw = dict(kw)
            (pine if kind == "pine" else broadleaf)(f"T{i}_{kind}{'' if hi else '_far'}", i + 1, kw.pop("h"), hi, MT, g, **kw)
    g = group("Rocks")
    for i, a in enumerate(("boulder_01", "namaqualand_boulder_02", "namaqualand_boulder_03", "namaqualand_boulder_04", "namaqualand_boulder_06")):
        scan(a, f"R{i}_{a}", g, 1500, 2.0)
    g = group("Cliffs")
    scan("namaqualand_cliff_01", "K0_cliff", g, 3500, 9.0); scan("namaqualand_cliff_02", "K1_cliff", g, 5000, 20.0); scan("mountainside", "K2_cliff", g, 4000, 12.0)
    g = group("Deadwood")
    scan("tree_stump_01", "D0_stump", g, 2500); scan("tree_stump_02", "D1_stump", g, 2500); scan("dead_tree_trunk", "D2_log", g, 2500); scan("dead_tree_trunk_02", "D3_log", g, 3000)
    g = group("Bushes")
    bush("B0_bush", 1, M, g); bush("B1_bush", 2, M, g, 0.7); bush("B2_light", 3, M, g, 0.8, "light"); fern("B3_fern", 4, M, g); fern("B4_fern", 5, M, g, 1.0)
    g = group("Grass")
    tuft("G0_grass", 1, M, g, "grass", 30, 0.30, 0.42, 0.010); tuft("G1_grass", 2, M, g, "grass", 26, 0.46, 0.40, 0.010); tuft("G2_dry", 3, M, g, "dry", 16, 0.55, 0.32, 0.005, 0.5)
    tuft("G3_flowers", 4, M, g, "grass", 18, 0.36, 0.40, 0.009, 0.4, "flower")
    g = group("Lawn")
    for i in range(3):
        tuft(f"L{i}_lawn", 10 + i, M, g, "grass", 42, 0.13, 0.36, 0.007, 0.6)
    g = group("GrassPatch")                                        # near and far version of each, only for Unreal
    for nm, n, h, w, kw in (("GP0_wild", 230, .33, .013, {}), ("GP1_tall", 110, .58, .010, {"mat": "dry"}), ("GP2_flowers", 170, .35, .012, {"heads": 9}), ("GP3_lawn", 330, .085, .010, {})):
        grass_patch(nm, 30, M, g, n, h, w, **kw)
        grass_patch(nm + "_far", 31, M, g, n // 5, h * 1.05, w * 3.2, **{k: v if k == "mat" else 2 for k, v in kw.items()})
    g = group("Wheat")
    for i in range(3):
        wheat_patch(f"W{i}_wheat", i, M, g)
    g = group("Corn")
    for i in range(3):
        corn_row(f"C{i}_corn", i, M, g)
    g = group("Hedge")
    hedge("Hedge", 1, M, g)
    collection("Kit", hidden=True)


def kit():
    return {c.name[4:]: c for c in bpy.data.collections if c.name.startswith("Kit_")}


def lod(view, col, reach=130):
    """Same trees, detailed ones near the camera. Unreal does this by itself with LODs."""
    P = np.load(TREE_FILE)["trees"]
    near = np.hypot(P[:, 0] - view[0], P[:, 1] - view[1]) < reach
    names = kit()
    for nm, m in (("TreesNear", near), ("TreesFar", ~near)):
        q = P[m]
        scatter("Forest_" + nm, names[nm], q[:, :3], q[:, 3], q[:, 4], q[:, 5], col)


def view_grass(view, aim, col, reach=48):
    """Dense grass around a review camera. In the game, Unreal's landscape grass does this everywhere."""
    names, rs = kit(), np.random.RandomState(3)
    n = 34000
    q, a = reach * rs.uniform(0.0, 1, n) ** 0.72, math.atan2(aim[1] - view[1], aim[0] - view[0]) + rs.uniform(-0.75, 0.75, n)
    x, y = view[0] + q * np.cos(a), view[1] + q * np.sin(a)
    k = _plantable(x, y)
    x, y = x[k], y[k]
    yard = OCC_YARD[_ij(x), _ij(y)]
    for nm, m, pick, lo, hi in (("Lawn", yard, [0, 1, 2], 0.7, 1.15), ("Grass", ~yard, [0] * 11 + [1] * 8 + [2, 3], 0.7, 1.35)):
        k_ = int(m.sum())
        scatter("View_" + nm, names[nm], _drop(x[m], y[m]), rs.uniform(0, 6.28, k_), rs.uniform(lo, hi, k_), rs.choice(pick, k_), col)


def _ij(v):
    return np.clip(((np.asarray(v) + L.HALF) / CELL).astype(int), 0, OCC_N - 1)


def _plantable(x, y):
    q = lambda k: T.sample(T.H[k], x, y)
    return (q("droad") > 2.3) & (q("dlake") > 5) & (q("driver") > 30) & (q("trail") > 0.4) & (q("field") < 0.02) & (q("slope") < 0.9) & (q("drail") > 5) & ~HARD[_hij(x), _hij(y)]


def _drop(x, y):
    return np.stack([x, y, T.sample(T.H["ground"], x, y)], -1)


def grow(col, seed=5):
    rs = np.random.RandomState(seed)
    H = T.H
    # ---- forest: jittered grid, thinned by the density map
    sp = 9.6
    ax = np.arange(-L.HALF + 8, L.HALF - 8, sp)
    x, y = [a.ravel() for a in np.meshgrid(ax, ax, indexing="ij")]
    x, y = x + rs.uniform(-0.46, 0.46, x.size) * sp, y + rs.uniform(-0.46, 0.46, y.size) * sp
    s = lambda k: T.sample(H[k], x, y)
    dens = s("forest")
    occ = OCC[np.clip(((x + L.HALF) / CELL).astype(int), 0, OCC_N - 1), np.clip(((y + L.HALF) / CELL).astype(int), 0, OCC_N - 1)]
    copse = .26 * smooth(.16, .5, T.fbm(x / 70, y / 70, 3, 77)) * (dens < .3)                       # small groups of trees out in the meadows
    ok = (rs.rand(x.size) < dens * 0.92 + copse) & ~occ & (s("droad") > 5.5) & (s("trail") > 1.8) & (s("driver") > 31) & (s("dlake") > 9) | \
         ((s("disland") < -16) & (rs.rand(x.size) < 0.4) & ~occ)
    ok &= (s("drail") > 9) & (s("slope") < 1.25) & (s("field") < 0.02) & (np.hypot(x - L.PEAK[0], y - L.PEAK[1]) > 34)
    ok &= np.hypot(x - 2432, y - 321) > 34                             # the tunnel mouth
    ok &= ~HARD[_hij(x), _hij(y)] & ~OCC_YARD[_ij(x), _ij(y)]
    for (ax_, ay_), (bx, by) in zip(L.TOWERS, L.TOWERS[1:]):           # keep the power line clear
        t = np.clip(((x - ax_) * (bx - ax_) + (y - ay_) * (by - ay_)) / ((bx - ax_) ** 2 + (by - ay_) ** 2), 0, 1)
        ok &= np.hypot(x - ax_ - t * (bx - ax_), y - ay_ - t * (by - ay_)) > 15
    x, y, d = x[ok], y[ok], dens[ok]
    hgt = T.sample(H["ground"], x, y)
    px, py = (x + 2500) / 5000 * 1200 + 40, (2500 - y) / 5000 * 1020 + 35
    wild = ((px < 430) & (py < 320)) | (px < 130) | (py > 1005) | (px > 1200) | (py < 60)
    pineish = np.where(wild, 0.93, 0.42) + np.clip(hgt / 200, 0, 0.1) + 0.3 * fbm(x / 240, y / 240, 2, 12)
    isp = rs.rand(x.size) < pineish
    idx = np.where(isp, rs.choice([0, 0, 1, 2], x.size), rs.choice([3, 3, 4, 5], x.size))
    size = rs.uniform(0.72, 1.22, x.size) * np.where(hgt > 200, 0.8, 1.0)
    pts = _drop(x, y)
    pts[:, 2] -= 0.25
    rot = rs.uniform(0, 6.283, x.size)
    trees = np.column_stack([pts, rot, size, idx])
    placed = os.path.join(ROOT, "assets", "placed.json")
    if os.path.exists(placed):                                     # garden trees from homes.py
        with open(placed, encoding="utf-8") as f:
            garden = [t for d in json.load(f).values() for t in d["garden"]]
        trees = np.concatenate([trees, np.array(garden).reshape(-1, 6)])
    np.savez(TREE_FILE, trees=trees.astype(np.float32))
    lod(L.FARMHOUSE, col)
    names = kit()
    # ---- fallen logs and stumps between the trees
    k = rs.rand(x.size) < 0.035
    dx, dy = x[k] + 3.5, y[k] + 2.5
    m = _plantable(dx, dy)
    pd = _drop(dx[m], dy[m])
    pd[:, 2] -= 0.08
    scatter("Deadwood", names["Deadwood"], pd, rs.uniform(0, 6.28, len(pd)), rs.uniform(0.8, 1.7, len(pd)), rs.randint(0, 4, len(pd)), col)
    # ---- undergrowth, hugging the trees
    k = rs.rand(x.size) < 0.34
    bx, by = x[k] + rs.normal(0, 4, k.sum()), y[k] + rs.normal(0, 4, k.sum())
    good = (T.sample(H["droad"], bx, by) > 3) & (T.sample(H["dlake"], bx, by) > 4) & (T.sample(H["driver"], bx, by) > 28) & (T.sample(H["trail"], bx, by) > 1)
    good &= ~OCC[np.clip(((bx + L.HALF) / CELL).astype(int), 0, OCC_N - 1), np.clip(((by + L.HALF) / CELL).astype(int), 0, OCC_N - 1)]
    bx, by = bx[good], by[good]
    scatter("Undergrowth", names["Bushes"], _drop(bx, by), rs.uniform(0, 6.28, bx.size), rs.uniform(0.7, 1.9, bx.size), rs.choice([0, 0, 1, 3, 3, 2, 4], bx.size), col)
    # ---- thickets in the open meadows, and hedgerows round the fields, so no open ground is bare
    n = 150000
    mx, my = rs.uniform(-L.HALF + 60, L.HALF - 60, n), rs.uniform(-L.HALF + 60, L.HALF - 60, n)
    patch = T.fbm(mx / 46, my / 46, 3, 41)
    good = rs.rand(n) < .55 * smooth(.10, .42, patch)
    mx, my = mx[good], my[good]
    H_ = [(mx, my)]
    for _, x0, y0, x1, y1 in L.FIELDS:
        a, b = L.W(x0, y1), L.W(x1, y0)
        for p, q in (((a[0], a[1]), (b[0], a[1])), ((b[0], a[1]), (b[0], b[1])), ((b[0], b[1]), (a[0], b[1])), ((a[0], b[1]), (a[0], a[1]))):
            t = np.arange(0, 1, 2.3 / math.dist(p, q))
            t = t[(rs.rand(t.size) < .8) & (np.abs(t - .5) > 5 / math.dist(p, q))]                       # a gate in the middle of each side
            out = np.array([p[1] - q[1], q[0] - p[0]]) / math.dist(p, q) * -4.0
            H_.append((p[0] + (q[0] - p[0]) * t + out[0] + rs.normal(0, .6, t.size), p[1] + (q[1] - p[1]) * t + out[1] + rs.normal(0, .6, t.size)))
    mx, my = np.concatenate([h[0] for h in H_]), np.concatenate([h[1] for h in H_])
    good = _plantable(mx, my) & (T.sample(H["droad"], mx, my) > 3.5) & ~OCC[np.clip(((mx + L.HALF) / CELL).astype(int), 0, OCC_N - 1), np.clip(((my + L.HALF) / CELL).astype(int), 0, OCC_N - 1)]
    mx, my = mx[good], my[good]
    scatter("Thickets", names["Bushes"], _drop(mx, my), rs.uniform(0, 6.28, mx.size), rs.uniform(.6, 1.7, mx.size), rs.choice([0, 1, 1, 2, 3, 4], mx.size), col)
    print("thickets", mx.size)
    # ---- rocks: slopes, river and lake edges
    n = 110000
    rx, ry = rs.uniform(-L.HALF + 5, L.HALF - 5, n), rs.uniform(-L.HALF + 5, L.HALF - 5, n)
    q = lambda k: T.sample(H[k], rx, ry)
    p = 0.62 * smooth(0.40, 1.0, q("slope")) + 0.012 + 0.75 * smooth(34, 20, q("driver")) + 0.35 * smooth(8, 0, np.abs(q("dlake") - 2))
    keep = (rs.rand(n) < p) & (q("droad") > 5) & (q("driver") > 13) & (q("trail") > 2.5) & (q("field") < 0.02)
    rx, ry = rx[keep], ry[keep]
    big = rs.gamma(1.6, 0.8, rx.size) + 0.35
    pr = _drop(rx, ry)
    pr[:, 2] -= big * 0.15
    scatter("Rocks", names["Rocks"], pr, rs.uniform(0, 6.28, rx.size), np.clip(big, 0.3, 6.5), rs.randint(0, 5, rx.size), col, rs.uniform(-0.3, 0.3, (rx.size, 2)))
    # ---- cliffs standing in the rim, turned to face the valley
    P, e = [], L.HALF
    for side in range(4):
        t = np.arange(-e + 20, e - 20, 17.0)
        t = t + rs.uniform(-6, 6, t.size)
        for depth in np.arange(6, 96, 8.0):
            u = np.full(t.size, e - depth)
            cx, cy = [(u, t), (-u, t), (t, u), (t, -u)][side]
            P.append(np.column_stack([cx, cy, np.full(t.size, [math.pi / 2, -math.pi / 2, math.pi, 0][side])]))
    P = np.concatenate(P)
    gx_, gy_ = T.sample(H["gx"], P[:, 0], P[:, 1]), T.sample(H["gy"], P[:, 0], P[:, 1])
    slope = np.hypot(gx_, gy_)
    ok = (slope > 1.0) & (rs.rand(len(P)) < 0.72) & (T.sample(H["droad"], P[:, 0], P[:, 1]) > 16) & (T.sample(H["driver"], P[:, 0], P[:, 1]) > 34) & (T.sample(H["drail"], P[:, 0], P[:, 1]) > 16)
    P, down = P[ok], np.arctan2(-gy_[ok], -gx_[ok]) + math.pi / 2
    pc = _drop(P[:, 0], P[:, 1])
    pick = rs.choice([0, 1, 1, 2], len(P))
    big = rs.uniform(1.0, 1.9, len(P)) * np.where(pick == 0, 1.7, 1.0)
    pc[:, 2] -= 3.2 * big
    scatter("Cliffs", names["Cliffs"], pc, down + rs.uniform(-0.35, 0.35, len(P)), big, pick, col)
    # ---- crops
    for kind, src, dx, dy in (("wheat", "Wheat", 2.6, 2.4), ("corn", "Corn", 4.3, 1.55)):
        P = []
        for f, x0, y0, x1, y1 in L.FIELDS:
            if f == kind:
                a, b = L.W(x0, y1), L.W(x1, y0)
                gx, gy = np.meshgrid(np.arange(a[0] + 3, b[0] - 3, dx), np.arange(a[1] + 3, b[1] - 3, dy), indexing="ij")
                P.append(np.stack([gx.ravel(), gy.ravel()], -1))
        P = np.concatenate(P)
        tr = T.sample(H["droad"], P[:, 0], P[:, 1]) > 3
        tram = np.abs((P[:, 0] / 27.0) % 1 - 0.5) > (0.05 if kind == "wheat" else 0.0)      # tractor tracks
        P = P[tr & tram]
        m = len(P)
        scatter("Field_" + src, names[src], _drop(P[:, 0], P[:, 1]), rs.uniform(-0.06, 0.06, m), rs.uniform(0.92, 1.1, m), rs.randint(0, 3, m), col)
    P = []
    for f, x0, y0, x1, y1 in L.FIELDS:
        if f == "orchard":
            a, b = L.W(x0, y1), L.W(x1, y0)
            gx, gy = np.meshgrid(np.arange(a[0] + 8, b[0] - 5, 13), np.arange(a[1] + 8, b[1] - 5, 15), indexing="ij")
            P.append(np.stack([gx.ravel(), gy.ravel()], -1))
    P = np.concatenate(P)
    scatter("Field_Orchard", names["TreesFar"], _drop(P[:, 0], P[:, 1]), rs.uniform(0, 6.28, len(P)), rs.uniform(0.8, 1.1, len(P)), np.full(len(P), 6), col)
    return dict(trees=len(x), bushes=len(bx), rocks=len(rx), logs=len(pd))
