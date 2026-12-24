"""Road vehicles and boats as smooth curved surfaces. Everything faces +X; +Y is the driver's side.

A body is a closed outline (bowed nose, round corners, slightly bulging sides) swept up through its height, so
wheel arches, lamps, door gaps and windows all follow the same curved surface instead of being stuck on boxes.
"""
import math
from bisect import bisect

PI = math.pi


def curve(pts):
    """Smooth curve through (x, value) points, monotone enough for car lines."""
    pts = sorted(pts)
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    n = len(xs)
    d = [(ys[i + 1] - ys[i]) / (xs[i + 1] - xs[i]) for i in range(n - 1)]
    m = [d[0]] + [0 if d[i - 1] * d[i] <= 0 else 2 * d[i - 1] * d[i] / (d[i - 1] + d[i]) for i in range(1, n - 1)] + [d[-1]]

    def f(x):
        if x <= xs[0]:
            return ys[0]
        if x >= xs[-1]:
            return ys[-1]
        i = min(bisect(xs, x) - 1, n - 2)
        h = xs[i + 1] - xs[i]
        t = (x - xs[i]) / h
        return (2 * t ** 3 - 3 * t * t + 1) * ys[i] + (t ** 3 - 2 * t * t + t) * h * m[i] + (3 * t * t - 2 * t ** 3) * ys[i + 1] + (t ** 3 - t * t) * h * m[i + 1]
    return f


SIDE = curve([(0, .075), (.10, .030), (.30, .004), (.52, 0), (.68, .010), (.74, .024), (.90, .034), (.97, .055), (1, .095)])


class Hull:
    """u runs round one half: 0 nose centre, 1-2 front corner, 2-3 side, 3-4 rear corner, 5 tail centre. Negative u is the other side."""

    def __init__(self, xf, xr, w, z0, top, rcf=.42, rcr=.34, bow=.12, bowr=.07, taper=.055, sec=SIDE, slide=None, lean=0.0, leanr=0.0):
        self.xf, self.xr, self.w, self.z0, self.top = xf, xr, w, z0, top
        self.rcf, self.rcr, self.bow, self.bowr, self.taper, self.sec, self.slide, self.lean, self.leanr = rcf, rcr, bow, bowr, taper, sec, slide, lean, leanr

    def ends(self, r):
        """(front x, rear x, half width) at relative height r."""
        if self.slide:
            return self.slide(r)
        up = max(0.0, r - .45)
        return self.xf - self.lean * up * up * 3, self.xr + self.leanr * up * up * 3, self.w

    def x_at(self, u):
        xf, xr, _ = self.ends(0)
        a, b = xf - self.rcf - self.bow, xr + self.rcr + self.bowr
        u = abs(u)
        return a + (b - a) * (u - 2) if 2 <= u <= 3 else (xf - .1 if u < 2 else xr + .1)

    def u_at(self, x):
        xf, xr, _ = self.ends(0)
        a, b = xf - self.rcf - self.bow, xr + self.rcr + self.bowr
        return 2 + (x - a) / (b - a)

    def zt(self, u):
        """Height of the upper edge: falls from the wings to the middle of the nose."""
        u, a, b = abs(u), self.x_at(2), self.x_at(3)
        if 2 <= u <= 3:
            return self.top(self.x_at(u))
        end, k = (self.xf, min(1, (2 - u) * .8)) if u < 2 else (self.xr, min(1, (u - 3) * .8))
        base = a if u < 2 else b
        return self.top(base + (end - base) * k)

    def pt(self, u, z, off=0.0):
        s, u = (-1 if u < 0 else 1), abs(u)
        zt = self.zt(u)
        r = (z - self.z0) / max(zt - self.z0, .01)
        e = self.sec(min(max(r, 0), 1)) - off
        xf, xr, w = self.ends(r)
        fixed = self.slide is None
        a = (self.xf if fixed else xf) - self.rcf - self.bow
        b = (self.xr if fixed else xr) + self.rcr + self.bowr
        mid, hl = (xf + xr) / 2, (xf - xr) / 2
        half = lambda x: (w - e) * (1 - self.taper * abs((x - mid) / hl) ** 3)
        if u <= 1:
            x, y = xf - e - self.bow * u * u, u * (half(a) - self.rcf)
        elif u < 2:
            t = (u - 1) * PI / 2
            x, y = a + (xf - e - self.bow - a) * math.cos(t), half(a) - self.rcf * (1 - math.sin(t))
        elif u <= 3:
            x = a + (b - a) * (u - 2)
            y = half(x)
        elif u < 4:
            t = (4 - u) * PI / 2
            x, y = b + (xr + e + self.bowr - b) * math.cos(t), half(b) - self.rcr * (1 - math.sin(t))
        else:
            k = 5 - u
            x, y = xr + e + self.bowr * k * k, k * (half(b) - self.rcr)
        return x, s * y, z

    def patch(self, b, u0, u1, z0, z1, off, mat, both=True, nu=None, nv=2, deep=.03):
        """A panel lying on the surface: lamp, grille, trim, window. z0 and z1 may be functions of u."""
        f0 = z0 if callable(z0) else lambda u: z0
        f1 = z1 if callable(z1) else lambda u: z1
        nu, nv = nu or max(2, int(abs(u1 - u0) * 9)), max(nv, int(abs(f1(u0) - f0(u0)) / .035))
        for s in (1, -1) if both else (1,):
            P = [[self.pt(s * (u0 + (u1 - u0) * i / nu) if s * (u0 + (u1 - u0) * i / nu) != 0 else 0.0, f0(u0 + (u1 - u0) * i / nu) + (f1(u0 + (u1 - u0) * i / nu) - f0(u0 + (u1 - u0) * i / nu)) * j / nv, off) for j in range(nv + 1)] for i in range(nu + 1)]
            B = [[self.pt(s * (u0 + (u1 - u0) * i / nu), f0(u0 + (u1 - u0) * i / nu) if j == 0 else f1(u0 + (u1 - u0) * i / nu), off - deep) for j in (0, 1)] for i in range(nu + 1)]
            flip = lambda q: q if s > 0 else q[::-1]
            run = [0.0]                                                     # metres along the panel, for the lamps, grilles and plates that Unreal draws with depth
            for i in range(nu):
                run.append(run[-1] + math.dist(P[i][nv // 2][:2], P[i + 1][nv // 2][:2]))
            mid = 0 if u0 == 0 else run[-1] if u1 == 5 else run[-1] / 2
            way = s * (1 if u0 < 2.5 else -1) if u0 == 0 or u1 == 5 else 1  # plates read left to right from outside at both ends
            if u1 == 5:
                way = -way
            zc = (f0((u0 + u1) / 2) + f1((u0 + u1) / 2)) / 2
            U = lambda i, j: (way * (run[i] - mid), P[i][j][2] - zc)
            for i in range(nu):
                for j in range(nv):
                    q = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]
                    b.poly(flip([P[a][c] for a, c in q]), mat, flip([U(a, c) for a, c in q]) if mat.name in DETAIL else None)
                if deep > .004:
                    b.poly(flip([B[i][0], B[i + 1][0], P[i + 1][0], P[i][0]]), mat)
                    b.poly(flip([P[i][nv], P[i + 1][nv], B[i + 1][1], B[i][1]]), mat)
            if deep > .004:
                b.poly(flip([B[0][0], P[0][0], P[0][nv], B[0][1]]), mat)
                b.poly(flip([P[nu][0], B[nu][0], B[nu][1], P[nu][nv]]), mat)


DETAIL = ("headlight", "lamp_amber", "taillight", "car_grille", "lamp_white", "car_plate", "car_mirror")      # one Unreal material draws them all: export.py stores the number

FRONT = [0, .2, .4, .6, .78, .9, .95, 1, 1.2, 1.4, 1.6, 1.8, 2]
REAR = [3, 3.25, 3.5, 3.75, 4, 4.05, 4.1, 4.3, 4.65, 5]


def skin(b, h, side, rows, low, high, paint):
    """Sweeps the outline up through rows (0..1 between low(u) and high(u)). paint(u, v) picks the material of each face."""
    half = sorted(set(FRONT + [round(u, 5) for u in side] + REAR))
    P = {}
    for u in half:
        z0, z1 = low(u), high(u)
        for s in (1, -1):
            P[s, u] = [h.pt(s * u if u else 0.0, z0 + (z1 - z0) * v) for v in rows]
    for u, q in zip(half, half[1:]):
        for j in range(len(rows) - 1):
            m = paint((u + q) / 2, (rows[j] + rows[j + 1]) / 2)
            if m:
                b.poly([P[1, u][j], P[1, q][j], P[1, q][j + 1], P[1, u][j + 1]], m)
                b.poly([P[-1, q][j], P[-1, u][j], P[-1, u][j + 1], P[-1, q][j + 1]], m)
    return half, {k: v[-1] for k, v in P.items()}


def lid(b, half, edge, crown, mat, hole=lambda x, f: False, low=None):
    """Closes the top: strips from side to side with a gentle crown, and curved pieces at nose and tail."""
    F, S, R = [u for u in half if u <= 2], [u for u in half if 2 <= u <= 3], [u for u in half if u >= 3]
    fr = [edge[1, u][1] / edge[1, 2][1] for u in F]
    fr = [-f for f in fr[:0:-1]] + fr
    zz = low or (lambda x, z: z)

    def across(u):
        x, y, z = edge[1, u]
        return [(x, f * y, zz(x, z) + crown * (1 - f * f)) for f in fr]
    lines = [across(u) for u in S]
    for A, B in zip(lines, lines[1:]):
        for i in range(len(fr) - 1):
            if not hole((A[0][0] + B[0][0]) / 2, (fr[i] + fr[i + 1]) / 2):
                b.poly([A[i], A[i + 1], B[i + 1], B[i]], mat)
    for line, us, sg in ((lines[0], F, 1), (lines[-1], R[::-1], -1)):       # nose and tail
        n = len(line)
        ends = [edge[-1, u] for u in us[:0:-1]] + [edge[1, u] for u in us]
        yl = [p[1] for p in ends]

        def on(y):                                                          # the end outline at this y
            for p, q in zip(ends, ends[1:]):
                if p[1] <= y <= q[1] + 1e-9:
                    t = (y - p[1]) / max(q[1] - p[1], 1e-9)
                    return [p[k] + (q[k] - p[k]) * t for k in range(3)]
            return list(ends[0] if y < yl[0] else ends[-1])
        G = []
        for i, p in enumerate(line):
            e = on(p[1] * yl[-1] / max(line[-1][1], 1e-6))
            G.append([(p[0] + (e[0] - p[0]) * k / 4, p[1] + (e[1] - p[1]) * k / 4, p[2] + (e[2] - p[2]) * (k / 4) ** 1.6) for k in range(5)])
        for i in range(n - 1):
            for k in range(4):
                q = [G[i][k], G[i][k + 1], G[i + 1][k + 1], G[i + 1][k]]
                b.poly(q if sg > 0 else q[::-1], mat)


def lathe(b, x, y, z, s, prof, n=32):
    """Rings about the axle. prof: (radius, distance out from the middle, material)."""
    a = [2 * PI * i / n for i in range(n + 1)]
    P = lambda t, r, o: (x + r * math.cos(t), y + s * o, z + r * math.sin(t))
    for (r0, o0, m), (r1, o1, _) in zip(prof, prof[1:]):
        if m is None:
            continue
        for i in range(n):
            q = [P(a[i], r0, o0), P(a[i + 1], r0, o0), P(a[i + 1], r1, o1), P(a[i], r1, o1)]
            if r1 < 1e-4:
                q = q[:3]
            elif r0 < 1e-4:
                q = [q[0], q[2], q[3]]
            b.poly(q if s < 0 else q[::-1], m)


def wheel(b, x, y, r, w, s, style=0, rim=None):
    """A tyre with rounded shoulders and grooves over a deep rim, disc brake behind the spokes."""
    M = b.M
    T, k, R = M["tyre"], w / 2, rim or M["rim"]
    n = 32 if r < .6 else 28
    q = r * (.68 if r < .42 else .60)                                       # rim radius
    g = r - .012
    tread = [(r, k * .72), (r, k * .52), (g, k * .50), (g, k * .42), (r, k * .40), (r, k * .06), (g, k * .04), (g, -k * .04), (r, -k * .06), (r, -k * .40), (g, -k * .42), (g, -k * .50), (r, -k * .52), (r, -k * .72)]
    side = [(q * .995, k * .78), (q + (r - q) * .20, k * .96), (q + (r - q) * .50, k * 1.03), (q + (r - q) * .82, k * .97), (r - .010, k * .87)]
    lathe(b, x, y, r, s, [(a, o, T) for a, o in side + tread + [(a, -o) for a, o in side[::-1]]], n)
    ring = [(q * 1.015, k * .76), (q * 1.015, k * .86), (q * .965, k * .86), (q * .915, k * .60), (q * .90, -k * .25)]
    lathe(b, x, y, r, s, [(a, o, R) for a, o in ring[::-1]], n)
    lathe(b, x, y, r, s, [(1e-5, -k * .20, M["black"]), (q * .92, -k * .20, M["black"])], n)
    lathe(b, x, y, r, s, [(1e-5, k * .02, M["steel"]), (q * .62, k * .02, M["steel"]), (q * .62, -k * .10, M["steel"])], n)
    P = lambda t, a, o: (x + a * math.cos(t), y + s * o, r + a * math.sin(t))

    def spoke(t, a0, a1, w0, w1, o0, o1, m):
        """Tapered, slightly dished arm."""
        rows = []
        for i in range(4):
            f = i / 3
            a, wd, o = a0 + (a1 - a0) * f, (w0 + (w1 - w0) * f) / 2, o0 + (o1 - o0) * f - math.sin(f * PI) * k * .10
            rows.append([P(t - wd / a, a, o - .022), P(t - wd / a * .62, a, o), P(t + wd / a * .62, a, o), P(t + wd / a, a, o - .022)])
        for A, B in zip(rows, rows[1:]):
            for i in range(3):
                c = [A[i], B[i], B[i + 1], A[i + 1]]
                b.poly(c if s < 0 else c[::-1], m)
    if style == 0:                                                          # five broad arms
        for i in range(5):
            spoke(i * 2 * PI / 5 + .3, q * .17, q * .95, .085, .115, k * .66, k * .70, R)
    elif style == 1:                                                        # five pairs
        for i in range(5):
            for d in (-.17, .17):
                spoke(i * 2 * PI / 5 + d, q * .20, q * .95, .040, .046, k * .62, k * .74, R)
    elif style == 2:                                                        # ten thin arms, dark
        for i in range(10):
            spoke(i * 2 * PI / 10, q * .17, q * .95, .030, .050, k * .58, k * .76, R)
    else:                                                                   # pressed steel wheel with round holes
        lathe(b, x, y, r, s, [(q * .93, k * .30, R), (q * .74, k * .46, R), (q * .46, k * .44, R), (q * .34, k * .62, R), (q * .16, k * .64, R)][::-1], n)
        for i in range(8):
            t = i * PI / 4
            c = [(x + q * .60 * math.cos(t) + q * .085 * math.cos(j * PI / 4), y + s * (k * .475), r + q * .60 * math.sin(t) + q * .085 * math.sin(j * PI / 4)) for j in range(8)]
            b.poly(c if s < 0 else c[::-1], M["black"])
    lathe(b, x, y, r, s, [(1e-5, k * .72, M["black"]), (q * .10, k * .71, M["black"]), (q * .13, k * .68, R), (q * .20, k * .60, R), (q * .20, k * .30, R)], 16)
    for i in range(5):
        t = i * 2 * PI / 5
        c = [(x + q * .155 * math.cos(t) + .009 * math.cos(j * PI / 3), y + s * k * .69, r + q * .155 * math.sin(t) + .009 * math.sin(j * PI / 3)) for j in range(6)]
        b.poly(c if s < 0 else c[::-1], M["steel"])


def blob(b, x, y, z, sx, sy, sz, mat, n=10, e=.75):
    """Rounded block: mirrors, seats, head rests."""
    p = lambda v: math.copysign(abs(v) ** e, v)
    G = [[(x + sx * p(math.cos(t)) * p(math.cos(f)), y + sy * p(math.sin(t)) * p(math.cos(f)), z + sz * p(math.sin(f))) for t in (2 * PI * i / n for i in range(n + 1))] for f in (-PI / 2 + PI * j / 6 for j in range(7))]
    for j in range(6):
        for i in range(n):
            q = [G[j][i], G[j][i + 1], G[j + 1][i + 1], G[j + 1][i]]
            b.poly(q[1:] if j == 0 else q[:3] if j == 5 else q, mat)


def cabin_inside(b, xs, w, floor, belt, roof):
    """Seats, dash and steering wheel, so the glass has something behind it."""
    M = b.M
    dash, front, back = xs
    c, k = M["seat"], M["black"]
    H = min(1.02, roof - floor - .24)
    back_ = back or front - .1
    b.box(back_ - .75, -w + .10, floor, dash + .15, w - .10, floor + .04, k)
    for s in (-1, 1):
        b.poly([(dash + .2, s * (w - .09), floor), (back_ - .8, s * (w - .09), floor), (back_ - .8, s * (w - .09), belt), (dash + .2, s * (w - .09), belt)][::s], k)
    for i in range(5):                                                      # rounded dash
        a, c0 = i * PI / 10, (i + 1) * PI / 10
        A, B = (dash - .10 - .22 * math.cos(a), belt - .20 + .20 * math.sin(a)), (dash - .10 - .22 * math.cos(c0), belt - .20 + .20 * math.sin(c0))
        b.poly([(A[0], w - .1, A[1]), (A[0], -w + .1, A[1]), (B[0], -w + .1, B[1]), (B[0], w - .1, B[1])], k)
    b.poly([(dash - .10, w - .1, belt), (dash - .10, -w + .1, belt), (dash + .5, -w + .1, belt + .01), (dash + .5, w - .1, belt + .01)], k)
    b.poly([(dash - .32, w - .1, floor), (dash - .32, -w + .1, floor), (dash - .32, -w + .1, belt - .20), (dash - .32, w - .1, belt - .20)], k)
    for x, ys, wd in ((front, (-.38, .38), .25), (back, (0,), w - .20)) if back else ((front, (-.38, .38), .25),):
        for y in ys:
            blob(b, x, y * w / .9, floor + .30, .27, wd, .10, c); blob(b, x - .30, y * w / .9, floor + H * .60, .085, wd, H * .34, c)
            for h in ((0,) if wd < .4 else (-.42, 0, .42)):
                blob(b, x - .34, y * w / .9 + h, floor + H, .05, .13, .075, c, 8)
    cx, cy, cz = dash - .42, .38 * w / .9, belt - .06                       # steering wheel
    R = [(cx + .06 * math.sin(t), cy + .18 * math.cos(t), cz + .17 * math.sin(t)) for t in (2 * PI * i / 14 for i in range(15))]
    for p, q in zip(R, R[1:]):
        b.tube(p, q, .014, k, 5)
    b.tube((cx, cy, cz), (cx + .22, cy, cz - .08), .03, k, 6); b.beam(R[0], R[7], .03, k, .012)


def vehicle(b, s, wheels=True):
    """Builds a car, van, pickup or cab from its numbers."""
    M = b.M
    p, w = M[s.get("paint", "paint")], s["w"]
    r, ax, tw, zs = s["r"], s["axles"], s.get("tw", .23), s["sill"]
    arch = r + s.get("gap", .055)
    top = curve(s["top"])
    h = Hull(s["xf"], s["xr"], w, zs, top, s.get("rcf", .42), s.get("rcr", .30), s.get("bow", .12), s.get("bowr", .07), s.get("taper", .055), lean=s.get("lean", .10), leanr=s.get("leanr", .05))

    def low(u):
        x = h.x_at(u)
        z = zs + (.05 if u < 1.6 or u > 3.4 else 0)
        if 2 <= u <= 3:
            for a in ax:
                if abs(x - a) < arch - 1e-6:
                    z = max(z, r + math.sqrt(arch * arch - (x - a) ** 2))
        return z
    marks = [a + arch * math.cos(PI * i / 12) for a in ax for i in range(13)] + [a + g * (arch + .004) for a in ax for g in (-1, 1)]
    xa, xb = h.x_at(2), h.x_at(3)
    marks += [xb + (xa - xb) * i / 14 for i in range(15)] + s.get("marks", [])
    hole = s.get("hole")
    if hole:
        marks += list(hole)
    side = [h.u_at(x) for x in marks if xb - 1e-6 <= x <= xa + 1e-6]
    rows = [0, .08, .18, .32, .46, .58, .66, .71, .76, .84, .91, .95, .975, 1]
    half, edge = skin(b, h, side, rows, low, h.zt, lambda u, v: p)
    in_hole = lambda x, f: bool(hole) and hole[1] < x < hole[0] and abs(f) < .93
    bed = s.get("bed")
    lid(b, half, edge, s.get("crown", .05), p, lambda x, f: in_hole(x, f) or bool(bed) and bed[1] < x < bed[0] and abs(f) < .88)
    # wheel wells, arch lips, floor
    b.box(h.xr + .25, -w * .84, zs - .02, h.xf - .25, w * .84, zs + .03, M["black"])
    for a in ax:
        for sg in (-1, 1):
            t = [PI * i / 12 for i in range(13)]
            C = lambda k, y, rr=arch: (a + rr * math.cos(k), sg * y, r + rr * math.sin(k))
            y1, y0 = w * .985, w - .42
            for k, q in zip(t, t[1:]):
                f = [C(k, y1), C(q, y1), C(q, y0), C(k, y0)]
                b.poly(f if sg > 0 else f[::-1], M["black"])
                out = lambda g, rr, o: h.pt(sg * h.u_at(a + rr * math.cos(g)), r + rr * math.sin(g), o)
                if s.get("lip", True) and r + arch * math.sin(k) > zs - .02 and r + arch * math.sin(q) > zs - .02:
                    for (r0, o0), (r1, o1) in (((arch - .012, .012), (arch + .022, .016)), ((arch + .022, .016), (arch + .045, .001))):
                        f = [out(k, r0, o0), out(k, r1, o1), out(q, r1, o1), out(q, r0, o0)]
                        b.poly(f if sg < 0 else f[::-1], M[s.get("lipmat", "black")])
            f = [C(k, y0) for k in t]
            b.poly(f if sg > 0 else f[::-1], M["black"])
            if wheels:
                wheel(b, a, sg * (w - tw / 2 - .015), r, tw, sg, s.get("wheel", 0), M.get(s.get("rim", "rim")))
    if s.get("cab"):
        glasshouse(b, h, top, s, p)
    face(b, h, s, p)
    return h


def glasshouse(b, h, top, s, p):
    """Windscreen, side glass, pillars and roof as one smooth shape. cab: (foot x, roof front x, roof rear x, rear foot x, roof z, half width at belt, at roof)."""
    M = b.M
    a, c, d, e, zr, wb, wr = s["cab"]
    z0 = min(top(a), top(e))
    pillars, solid = s.get("pillars", ()), s.get("solid", ())
    k = lambda t: t ** 1.12
    roof = Hull(a, e, wb, z0, lambda x: zr, s.get("rg", .20), s.get("rgr", .18), s.get("gbow", .16), .08, .03, sec=curve([(0, .012), (.5, 0), (.90, .004), (.95, .018), (1, .07)]),
                slide=lambda r: (a + (c - a) * k(max(r, 0)), e + (d - e) * k(max(r, 0)), wb + (wr - wb) * max(r, 0) ** 1.25))
    G, K = M["vglass"], M["black"]
    side = []
    for f0, f1 in pillars + solid:
        side += [2 + f0 - .008, 2 + f0, 2 + f1, 2 + f1 + .008]
    side += [2.010, 2.018, 2.982, 2.990] + [2 + i / 12 for i in range(13)]
    side = [u for u in side if 2 <= u <= 3]
    lo, hi = s.get("glass_rows", (.08, .88))
    rows = [0, lo - .035, lo, .3, .5, .7, hi, hi + .03, .955, .98, 1]
    drop = s.get("roofdrop", .05)

    def paint(u, v):
        if v < lo - .035 or v > hi + .03:
            return p
        band = v < lo or v > hi
        if u < 2:
            g = u < .95
            return p if u > 1.15 else K if band or not g else G
        if u > 3:
            if s.get("blind_rear"):
                return p
            return p if u < 3.75 else K if band or u < 4.05 else G
        f = u - 2
        if any(x <= f <= y for x, y in pillars):
            return s.get("pillar_mat") and M[s["pillar_mat"]] or p
        if any(x <= f <= y for x, y in solid):
            return p
        edge_ = f < .018 or f > .982 or any(x - .008 <= f <= y + .008 for x, y in pillars + solid)
        return K if band or edge_ else G
    foot = lambda u: top(roof.pt(u, z0)[0]) - .035
    end = lambda u: zr - drop * max(0.0, (u - 2.2) / 2.8) ** 1.5
    half, edge = skin(b, roof, side, rows, foot, end, paint)
    lid(b, half, edge, s.get("roofcrown", .055), M[s["roofmat"]] if s.get("roofmat") else p)
    if s.get("inside"):
        cabin_inside(b, s["inside"], wb, s["sill"] + .10, z0, zr)
    return roof


def face(b, h, s, p):
    """Lamps, grille, bumpers, door gaps, handles, plates, mirrors."""
    M = b.M
    K, C = M["black"], M["chrome"]
    zf, zr = s["lamp"], s["tail"]
    hh = s.get("lamp_h", .075)
    tilt = lambda z, k=.05: (lambda u: z + max(0, u - .8) * k)
    u0, u1 = s.get("lamp_u", (.66, 1.62))
    h.patch(b, u0 - .03, u1 + .04, tilt(zf - hh - .014), tilt(zf + hh * .75 + .014), .006, K, nv=6, deep=.02)
    h.patch(b, u0, u1, tilt(zf - hh), tilt(zf + hh * .75), .017, M["head"], nv=6, deep=.02)
    h.patch(b, u1 - .16, u1, tilt(zf - hh), tilt(zf + hh * .75), .020, M["amber"], nv=6, deep=.012)
    g0, g1 = s.get("grille", (zf - .10, zf + .055))
    gu = min(u0 - .05, s.get("grille_u", .60))
    h.patch(b, 0, gu, g0, g1, .006, M["grille"], nv=2, deep=.02)
    n = min(2, s.get("bars", 4))
    for i in range(n):
        z = g0 + (g1 - g0) * (i + .5) / n
        h.patch(b, 0, gu - .02, z - .007, z + .007, .016, C, nv=1, deep=.02)
    for z in (g0 - .008, g1 - .004):
        h.patch(b, 0, gu + .02, z, z + .012, .018, C, nv=1, deep=.02)
    bz, bh = s.get("bumper", (s["sill"] + .10, .17))
    bm = M[s.get("bumpermat", "black")]
    h.patch(b, 0, 1.92, bz, bz + bh, .045, p if s.get("bumpermat") is None else bm, nv=3, deep=.05)
    h.patch(b, 0, .72, bz + .02, bz + bh * .60, .052, M["grille"], nv=1, deep=.02)
    for u in (.90,):
        h.patch(b, u, u + .16, bz + .035, bz + bh * .55, .053, M["head"], nv=1, deep=.012)
    h.patch(b, 3.12, 5, bz + .03, bz + bh + .05, .045, p if s.get("bumpermat") is None else bm, nv=3, deep=.05)
    h.patch(b, 4.3, 5, bz + .03, bz + .09, .052, K, nv=1, deep=.02)
    t0, t1 = s.get("tail_u", (3.55, 4.28))
    th = s.get("tail_h", .075)
    h.patch(b, t0 - .03, t1 + .03, zr - th - .012, zr + th + .012, .003, K, nv=1, deep=.02)
    h.patch(b, t0, t1, zr - th, zr + th, .012, M["tail"], nv=2, deep=.012)
    h.patch(b, t1 - .22, t1 - .04, zr - th * .45, zr + th * .25, .016, M["reverse"], nv=1, deep=.01)
    z = bz + bh * .48
    h.patch(b, 0, .175 / (h.w - h.rcf), z - .065, z + .065, .056, K, nu=2, nv=1, deep=.03)
    h.patch(b, 0, .155 / (h.w - h.rcf), z - .055, z + .055, .060, M["plate"], nu=2, nv=1, deep=.01)
    z = s.get("plate", zr - .16)
    k = h.w - h.rcr
    h.patch(b, 5 - .175 / k, 5, z - .072, z + .072, .008, K, nu=2, nv=1, deep=.02)
    h.patch(b, 5 - .155 / k, 5, z - .055, z + .055, .013, M["plate"], nu=2, nv=1, deep=.01)
    top = h.top
    for x in s.get("doors", ()):                                            # gaps between the panels
        u, du = h.u_at(x), .006 / (h.x_at(2) - h.x_at(3))
        h.patch(b, u - du, u + du, s["sill"] + .09, top(x) - .015, .0025, K, nu=1, nv=8, deep=.004)
    if s.get("doors"):
        a, c = h.u_at(max(s["doors"])), h.u_at(min(s["doors"]))
        h.patch(b, a, c, s["sill"] + .085, s["sill"] + .097, .0025, K, nu=8, nv=1, deep=.004)
        if s.get("moulding", True):
            z = s["sill"] + (top(0) - s["sill"]) * .36
            h.patch(b, a + .01, c - .01, z, z + .035, .012, M[s.get("trimmat", "black")], nu=8, nv=1, deep=.012)
    for x in s.get("handles", ()):
        u, du = h.u_at(x), .085 / (h.x_at(2) - h.x_at(3))
        z = top(x) - .115
        h.patch(b, u - du * 1.15, u + du * 1.15, z - .022, z + .026, .002, K, nu=2, nv=1, deep=.004)
        for sg in (-1, 1):                                                  # a grip you could get your fingers behind
            y = h.pt(h.u_at(x), z)[1]
            grip = C if s.get("trimmat") == "chrome" or s.get("bumpermat") == "chrome" else p
            blob(b, x, sg * (y + .034), z + .003, .100, .011, .015, grip, 8, .45)
            for e in (-.082, .082):
                b.beam((x + e, sg * (y - .01), z + .003), (x + e, sg * (y + .032), z + .003), .022, grip, .022)
    if s.get("hood"):                                                       # bonnet and boot lines
        for x in s["hood"]:
            z = top(x)
            for i in range(8):
                y0, y1 = (-.9 + i * .225) * (h.w - .10), (-.9 + (i + 1) * .225) * (h.w - .10)
                f = lambda y: z + s.get("crown", .05) * (1 - (y / (h.w - .1)) ** 2) + .003
                b.poly([(x - .005, y0, f(y0)), (x + .005, y0, f(y0)), (x + .005, y1, f(y1)), (x - .005, y1, f(y1))], K)
    if s.get("mirror"):
        x, z = s["mirror"]
        big = s.get("mirror_size", 1.0)
        for sg in (-1, 1):
            y = h.pt(h.u_at(x), z - .1)[1]
            blob(b, x, sg * (y + .13 * big), z + .04, .055 * big, .105 * big, .070 * big, p if big < 1.3 else K)
            b.beam((x + .03, sg * (y - .05), z - .03), (x + .01, sg * (y + .08 * big), z + .01), .05, K, .03)
            c = [(x - .053 * big, sg * (y + .13 * big + dy * big), z + .04 + dz * big) for dy, dz in ((-.08, -.05), (.08, -.05), (.08, .05), (-.08, .05))]
            b.poly(c[::-1] if sg > 0 else c, M["mirror"])
    if s.get("exhaust", True):
        b.tube((h.xr + .30, -.45, s["sill"] + .02), (h.xr + .02, -.45, s["sill"] + .02), .028, C, 10)
    if s.get("wipers", True) and s.get("cab"):
        a, c, _, _, zr_, _, _ = s["cab"]
        for y in (-.32, .30):
            z = top(a) + .06
            b.beam((a - .02, y, z), (a - .10, y + .42, z + .07), .014, K, .012)


SEDAN = dict(xf=2.38, xr=-2.36, w=.915, sill=.24, r=.325, axles=(1.42, -1.38), top=[(-2.36, .86), (-2.1, .95), (-1.5, .985), (-.6, .955), (.6, .93), (1.0, .90), (1.7, .82), (2.15, .72), (2.38, .62)],
             cab=(1.14, .30, -.92, -1.72, 1.435, .845, .64), pillars=((.395, .445),), hole=(.95, -1.35), inside=(.72, .04, -.72), lamp=.60, lamp_h=.06, tail=.745, tail_h=.064, tail_u=(3.35, 4.30), doors=(.98, -.18, -1.10),
             handles=(-.02, -.98), hood=(1.06, -1.80), mirror=(.72, .98), wheel=1, lip=False, moulding=False, lamp_u=(.62, 1.75), plate=.62)
SUV = dict(xf=2.34, xr=-2.32, w=.945, sill=.30, r=.365, axles=(1.42, -1.36), tw=.245, top=[(-2.32, 1.08), (-1.6, 1.10), (-.4, 1.075), (.7, 1.06), (1.05, 1.05), (1.7, 1.02), (2.15, .97), (2.34, .90)], lean=.05,
           cab=(1.18, .46, -2.00, -2.27, 1.70, .885, .735), pillars=((.335, .372), (.665, .700)), hole=(1.0, -1.95), inside=(.78, .10, -.85), lamp=.78, tail=1.0, tail_u=(3.30, 4.12), tail_h=.12, grille=(.62, .86), grille_u=.56,
           doors=(1.02, -.12, -1.02), handles=(.06, -.86), hood=(1.12,), mirror=(.80, 1.12), wheel=0, lipmat="black", trimmat="black", bumper=(.38, .20), plate=.80, roofdrop=.04)
FAMILY = dict(SUV, wheel=2, trimmat="chrome", rcf=.46, bow=.15, lamp=.80, lamp_h=.060, lamp_u=(.52, 1.80), grille=(.64, .885), bars=5)
PICKUP = dict(xf=2.68, xr=-2.74, w=.985, sill=.40, r=.395, axles=(1.76, -1.72), tw=.265, top=[(-2.74, 1.13), (-.75, 1.13), (-.4, 1.14), (.9, 1.13), (1.35, 1.12), (2.0, 1.10), (2.5, 1.06), (2.68, 1.01)], lean=.03, rcr=.14, bowr=.02, taper=.03,
              cab=(1.52, .92, -.42, -.66, 1.80, .92, .775), pillars=((.505, .555),), hole=(1.36, -.46), inside=(1.12, .30, 0), lamp=.84, tail=.95, tail_u=(3.55, 4.16), tail_h=.14, grille=(.66, .96), bars=3, grille_u=.58,
              doors=(1.36, .16, -.62), handles=(.30, -.46), hood=(1.45,), mirror=(1.16, 1.18), mirror_size=1.15, wheel=0, bed=(-.80, -2.62), marks=[-.80, -2.62, -.70], bumper=(.48, .20), bumpermat="chrome", plate=.72)
VAN = dict(xf=2.58, xr=-2.60, w=.985, sill=.33, r=.355, axles=(1.68, -1.62), top=[(-2.6, 1.14), (.9, 1.14), (1.6, 1.12), (2.2, 1.02), (2.58, .84)], lean=.14, rcr=.12, bowr=.02, taper=.025,
           cab=(2.02, 1.12, -2.50, -2.58, 2.16, .965, .86), pillars=((.150, .168),), solid=((.365, .999),), hole=(1.82, .30), inside=(1.45, .78, 0), lamp=.76, tail=1.02, tail_u=(3.62, 4.02), tail_h=.16, blind_rear=False, rgr=.10,
           doors=(1.55, .52, -.80), handles=(.70, .36), hood=(2.0,), mirror=(1.60, 1.24), mirror_size=1.35, wheel=3, bumper=(.42, .20), bumpermat="black", plate=.78, moulding=True)
BOXTRUCK = dict(xf=3.50, xr=1.48, w=1.06, sill=.58, r=.455, axles=(2.55,), tw=.28, top=[(1.48, 1.44), (2.6, 1.42), (3.1, 1.34), (3.50, 1.14)], rcr=.10, rcf=.34, bowr=.01, taper=.02,
                cab=(3.12, 2.62, 1.66, 1.56, 2.30, 1.0, .92), pillars=(), solid=((.72, .999),), hole=(2.95, 1.62), inside=(2.70, 2.12, 0), lamp=.98, tail=1.0, tail_u=(3.6, 3.7), tail_h=.01, blind_rear=True, grille=(.80, 1.14),
                doors=(2.95, 1.85), handles=(2.02,), hood=(3.08,), mirror=(2.82, 1.62), mirror_size=1.7, wheel=3, bumper=(.62, .20), bumpermat="black", exhaust=False)
BUSBODY = dict(xf=4.90, xr=-5.25, w=1.19, sill=.62, r=.50, axles=(3.95, -3.15), tw=.30, top=[(-5.25, 1.72), (3.2, 1.72), (3.6, 1.62), (4.3, 1.52), (4.90, 1.28)], rcf=.40, rcr=.16, bowr=.03, taper=.02, lean=.06, paint="yellow",
               cab=(3.52, 3.40, -5.18, -5.22, 3.0, 1.175, 1.10), pillars=tuple((.150 + i * .0935, .150 + i * .0935 + .013) for i in range(9)), hole=(3.2, -5.0), lamp=1.08, tail=1.12, tail_u=(3.60, 4.02), tail_h=.09, blind_rear=True,
               grille=(.82, 1.30), bars=6, glass_rows=(.10, .62), rg=.22, rgr=.18, roofmat="white", roofcrown=.17, roofdrop=0, mirror=(3.75, 2.02), mirror_size=1.9, wheel=3, bumper=(.66, .24), bumpermat="black", plate=.86, wipers=False,
               pillar_mat="yellow", gbow=.10, moulding=False)
CAB = dict(xf=7.30, xr=4.10, w=1.22, sill=.70, r=.52, axles=(6.32,), tw=.32, top=[(4.10, 1.78), (5.6, 1.76), (6.3, 1.68), (7.0, 1.50), (7.30, 1.34)], rcr=.10, rcf=.42, bowr=.01, taper=.03,
           cab=(6.02, 5.66, 4.26, 4.16, 2.92, 1.10, 1.02), pillars=((.45, .49),), hole=(5.85, 4.25), inside=(5.50, 4.95, 0), lamp=1.14, tail=1.1, tail_u=(3.6, 3.7), tail_h=.01, grille=(.92, 1.42), bars=8, blind_rear=True,
           doors=(5.82, 4.85), handles=(5.0,), hood=(6.0,), mirror=(5.65, 2.02), mirror_size=2.0, wheel=1, bumper=(.72, .26), bumpermat="chrome", exhaust=False)


def sedan(b, police=False, wheels=True):
    M = b.M
    h = vehicle(b, dict(SEDAN, wheel=3 if police else 1, rim="rim_dark" if police else "rim"), wheels)
    if police:
        a, c = h.u_at(.98), h.u_at(-1.10)
        h.patch(b, a + .004, c - .004, .345, .93, .004, M["paint2"], nu=10, nv=8, deep=.004)
        z = 1.50
        b.cbox(-.26, 0, z - .02, .30, 1.06, .035, M["black"])
        for s, m in ((-1, "red"), (1, "blue")):
            blob(b, -.26, s * .29, z + .065, .125, .235, .055, M[m], 12, .5)
        blob(b, -.26, 0, z + .06, .11, .06, .05, M["white"], 8, .5)
        for y in (-.36, .36):                                               # push bar
            b.tube((2.50, y, .34), (2.50, y, .84), .030, M["black"], 8); b.tube((2.50, y, .40), (2.25, y, .40), .025, M["black"], 6)
        for z in (.44, .64, .84):
            b.tube((2.50, -.46, z), (2.50, .46, z), .026, M["black"], 8)
        b.tube((-1.9, -.5, .98), (-1.98, -.5, 1.75), .006, M["black"], 4)
    return h


def suv(b, family=False, wheels=True):
    M = b.M
    h = vehicle(b, dict(FAMILY if family else SUV, rim="rim_dark" if family else "rim"), wheels)
    for s in (-1, 1):                                                       # roof rails
        P = [(.22, 1.735), (.10, 1.79), (-1.72, 1.775), (-1.86, 1.715)]
        for (x0, z0), (x1, z1) in zip(P, P[1:]):
            b.tube((x0, s * .60, z0), (x1, s * .60, z1), .017, M["chrome"] if family else M["black"], 7)
    b.beam((-2.02, -.55, 1.70), (-2.02, .55, 1.70), .16, M["paint"], .03)   # tail spoiler
    if family:
        for x in (-.1, -1.2):                                               # cross bars for ladders and bikes
            b.tube((x, -.61, 1.80), (x, .61, 1.80), .016, M["black"], 7)
    return h


def pickup(b, utility=False, wheels=True):
    M, p = b.M, b.M["paint"]
    s = dict(PICKUP, wheel=3 if utility else 0)
    h = vehicle(b, s, wheels)
    x1, x0, y, z0, z1 = -.80, -2.62, h.w * .845, .70, 1.128               # the bed
    b.box(x0, -y, z0 - .02, x1, y, z0, M["black"])
    for q in ([(x0, -y, z0), (x1, -y, z0), (x1, -y, z1 + .02), (x0, -y, z1 + .02)], [(x1, y, z0), (x0, y, z0), (x0, y, z1 + .02), (x1, y, z1 + .02)], [(x1, -y, z0), (x1, y, z0), (x1, y, z1 + .02), (x1, -y, z1 + .02)], [(x0, y, z0), (x0, -y, z0), (x0, -y, z1 + .02), (x0, y, z1 + .02)]):
        b.poly(q[::-1], M["black"]); b.poly(q, M["black"])
    for sg in (-1, 1):
        b.beam((x0 + .06, sg * (y + .05), z1 + .030), (x1, sg * (y + .05), z1 + .030), .11, M["black"], .02)
        for a in s["axles"][1:]:
            b.box(a - .46, min(sg * y, sg * (y - .2)), z0, a + .46, max(sg * y, sg * (y - .2)), z0 + .16, M["black"])
    if utility:                                                             # the line crew's truck: lockers, ladder rack, work light
        for sg in (-1, 1):
            b.box(-2.66, min(sg * .50, sg * 1.03), 1.13, -.78, max(sg * .50, sg * 1.03), 1.60, M["paint2"])
            for k in range(3):
                x = -2.62 + k * .62
                a, c = sorted((sg * 1.03, sg * 1.045))
                b.box(x, a, 1.17, x + .57, c, 1.56, M["white"]); b.cbox(x + .285, sg * 1.055, 1.34, .11, .02, .035, M["chrome"])
        for x in (-2.55, -.88):
            for sg in (-1, 1):
                b.tube((x, sg * .92, 1.60), (x, sg * .92, 2.02), .024, M["black"], 8)
            b.tube((x, -.95, 2.02), (x, .95, 2.02), .024, M["black"], 8)
        for q in (.30, .70):
            b.beam((-2.95, q, 2.07), (1.45, q, 2.07), .035, M["orange"], .075)
        for k in range(14):
            b.tube((-2.80 + k * .31, .30, 2.07), (-2.80 + k * .31, .70, 2.07), .014, M["steel"], 6)
        blob(b, .25, 0, 1.92, .10, .30, .05, M["orange"], 10, .5)
    return h


def van(b, wheels=True):
    return vehicle(b, VAN, wheels)


def box_truck(b):
    M = b.M
    vehicle(b, BOXTRUCK)
    x0, x1, w, z0, z1, R = -3.65, 1.42, 1.22, 1.02, 3.36, .07
    b.box(x0, -w, z0, x1, w, z1, M["paint2"])
    for y in (-w, w):                                                       # aluminium edges, posts and rivet lines
        for z in (z0, z1):
            b.tube((x0, y, z), (x1, y, z), .035, M["steel"], 8)
        for x in (x0, x1):
            b.tube((x, y, z0), (x, y, z1), .035, M["steel"], 8)
        for i in range(1, 8):
            x = x0 + (x1 - x0) * i / 8
            b.box(x - .02, min(y, y * 1.006), z0 + .05, x + .02, max(y, y * 1.006), z1 - .05, M["steel"])
    for i in range(9):                                                      # roller door
        b.box(x0 - .02, -1.05, 1.12 + i * .235, x0, 1.05, 1.12 + i * .235 + .225, M["white"])
    b.box(x0 - .30, -w, z0 - .30, x0 - .02, w, z0 - .18, M["black"]); b.box(-3.5, -.45, .72, 2.4, .45, .98, M["black"])
    for s in (-1, 1):
        b.cbox(x0 - .31, s * 1.02, z0 - .28, .02, .22, .10, M["tail"])
        for y in (.86, 1.13):
            wheel(b, -2.2, s * y, .455, .25, s, 3)
        b.tube((.9, s * 1.1, .55), (-1.4, s * 1.1, .55), .03, M["steel"], 6)


def bus(b):
    """The school bus that takes June."""
    M, Y, K, G = b.M, b.M["yellow"], b.M["black"], b.M["vglass"]
    h = vehicle(b, BUSBODY)
    for z in (.98, 1.34, 1.64):                                             # rub rails, following the body
        h.patch(b, 2.33, 3.9, z, z + .055, .022, K, nu=14, nv=1, deep=.022)
    # folding door on the kerb side: a frame set into the body, two glass leaves with rubber edges and steps behind
    x0, x1, y, z0, z1 = 2.52, 3.32, -1.205, .60, 2.62
    b.box(x0 - .07, y - .012, z0 - .02, x1 + .07, y + .05, z1 + .07, K)
    for a, c in ((x0, (x0 + x1) / 2 - .012), ((x0 + x1) / 2 + .012, x1)):
        b.box(a, y - .045, z0, c, y - .012, z1, Y)
        for q0, q1 in ((z0 + .12, z0 + .92), (z0 + 1.02, z1 - .10)):
            b.box(a + .055, y - .052, q0, c - .055, y - .044, q1, K); b.box(a + .068, y - .057, q0 + .013, c - .068, y - .051, q1 - .013, G)
    b.tube(((x0 + x1) / 2 - .03, y - .07, z0 + .9), ((x0 + x1) / 2 - .03, y - .07, z0 + 1.3), .012, M["chrome"], 6)
    b.box(x0, y + .02, .36, x1, y + .34, .42, K); b.box(x0, y + .02, .42, x0 + .03, y + .34, .62, K); b.box(x1 - .03, y + .02, .42, x1, y + .34, .62, K)
    for x, sg in ((3.44, 1), (-5.27, -1)):                                  # warning lamps in black hoods
        for q, m in ((-.86, "tail"), (-.58, "orange"), (.58, "orange"), (.86, "tail")):
            b.push((x, q, 2.83)); c = [(sg * .02, .085 * math.cos(2 * PI * i / 14), .085 * math.sin(2 * PI * i / 14)) for i in range(14)]
            b.poly(c if sg > 0 else c[::-1], M[m]); b.box(-.05, -.13, -.11, .012, .13, .11, K); b.pop()
    b.push((-1.2, 1.215, 0))                                                # stop arm
    o = [(.21 * math.cos(PI / 8 + k * PI / 4), .03, 1.50 + .21 * math.sin(PI / 8 + k * PI / 4)) for k in range(8)]
    b.poly(o[::-1], M["red"]); b.poly([(q[0] * .8, .034, 1.5 + (q[2] - 1.5) * .8) for q in o][::-1], M["red"]); b.beam((.2, .02, 1.5), (.42, 0, 1.5), .04, K); b.pop()
    for i in range(9):                                                      # seats seen through the windows
        for s in (-1, 1):
            blob(b, 2.0 - i * .78, s * .66, 1.70, .07, .42, .42, M["seat"], 8); blob(b, 2.18 - i * .78, s * .66, 1.32, .22, .42, .08, M["seat"], 8)
    b.box(-5.1, -1.08, .95, 3.3, 1.08, 1.0, K)
    b.box(-5.275, -.47, .95, -5.20, .47, 2.64, K); b.box(-5.30, -.43, .99, -5.26, .43, 2.60, Y)         # emergency door at the back
    for y0, y1, z0, z1 in ((-.34, .34, 1.88, 2.48), (-.34, .34, 1.16, 1.60), (-.88, -.58, 1.92, 2.44), (.58, .88, 1.92, 2.44)):
        x = -5.30 if abs(y0) < .5 else -5.228
        b.box(x - .012, y0 - .03, z0 - .03, x + .05, y1 + .03, z1 + .03, K); b.box(x - .02, y0, z0, x, y1, z1, G)
    b.tube((-5.34, .37, 1.68), (-5.34, .37, 1.84), .012, M["chrome"], 6)
    b.box(-3.4, -.62, 3.14, -2.7, .62, 3.21, M["white"]); b.box(.6, -.62, 3.14, 1.3, .62, 3.21, M["white"])


def semi(b, tanker=False):
    M, p, C = b.M, b.M["paint"], b.M["chrome"]
    vehicle(b, CAB)
    b.box(3.05, -1.14, 1.0, 4.18, 1.14, 3.42, p)                            # sleeper, rounded by its roof fairing
    for i in range(6):
        t0, t1 = i * PI / 12, (i + 1) * PI / 12
        A, B = (4.18 - .55 * (1 - math.cos(t0)) + .0, 3.42 + .30 * math.sin(t0)), (4.18 - .55 * (1 - math.cos(t1)), 3.42 + .30 * math.sin(t1))
        b.poly([(A[0], -1.14, A[1]), (A[0], 1.14, A[1]), (B[0], 1.14, B[1]), (B[0], -1.14, B[1])], p)
        for s in (-1, 1):
            q = [(A[0], s * 1.14, A[1]), (B[0], s * 1.14, B[1]), (3.05, s * 1.14, B[1]), (3.05, s * 1.14, A[1])]
            b.poly(q if s > 0 else q[::-1], p)
    b.poly([(3.63, -1.14, 3.72), (3.63, 1.14, 3.72), (3.05, 1.14, 3.72), (3.05, -1.14, 3.72)], p)
    for s in (-1, 1):
        lathe_x(b, 4.0, 5.5, s * 1.12, .72, .29, C)                         # fuel tanks
        b.cyl(4.10, s * 1.24, .9, 3.9, .085, C, n=14); b.cyl(4.10, s * 1.24, 1.5, 2.7, .12, M["steel"], n=14)
        b.box(4.2, min(s * 1.0, s * 1.3), 1.02, 5.3, max(s * 1.0, s * 1.3), 1.05, M["steel"])
    if tanker:
        rings = [(-7.05, .02), (-7.0, .55), (-6.85, .92), (-6.6, 1.14), (-6.3, 1.20), (2.1, 1.20), (2.4, 1.14), (2.6, .92), (2.72, .55), (2.75, .02)]
        n = 32
        P = lambda x, r, t: (x, r * math.cos(t), 2.42 + r * .93 * math.sin(t))
        for (x0, r0), (x1, r1) in zip(rings, rings[1:]):
            for i in range(n):
                a, c = 2 * PI * i / n, 2 * PI * (i + 1) / n
                b.poly([P(x0, r0, a), P(x1, r1, a), P(x1, r1, c), P(x0, r0, c)][::-1], C)
        for x in (-4.2, -2.1, 0):
            b.cyl(x, 0, 3.5, 3.68, .28, M["steel"], n=16); lathe_ring(b, x + 1.0, 2.42, 1.215, .93, .05, M["steel"])
        b.box(-6, -.32, 3.60, 1.8, .32, 3.63, M["steel"])
    else:
        b.box(-7.25, -1.29, 1.25, 2.75, 1.29, 4.02, M["paint2"])
        for y in (-1.29, 1.29):
            for z in (1.25, 4.02):
                b.tube((-7.25, y, z), (2.75, y, z), .045, M["steel"], 8)
            for i in range(21):
                b.box(-7.2 + i * .49, min(y, y * 1.008), 1.32, -7.165 + i * .49, max(y, y * 1.008), 3.95, M["steel"])
            b.tube((2.75, y, 1.25), (2.75, y, 4.02), .045, M["steel"], 8); b.tube((-7.25, y, 1.25), (-7.25, y, 4.02), .045, M["steel"], 8)
        for s in (-1, 1):                                                   # rear doors
            b.box(-7.28, min(s * .02, s * 1.22), 1.33, -7.25, max(s * .02, s * 1.22), 3.94, M["white"])
            for q in (.35, .85):
                b.tube((-7.30, s * q, 1.33), (-7.30, s * q, 3.94), .016, M["steel"], 6)
    b.box(-7.1, -.5, .92, 3.9, .5, 1.2, M["black"]); b.box(-7.3, -1.2, .52, -7.2, 1.2, .64, M["steel"])
    for s in (-1, 1):
        b.cbox(-7.28, s * 1.0, .95, .04, .34, .11, M["tail"])
        for x in (-6.2, -5.0, 3.15, 4.45):
            for y in (.80, 1.09):
                wheel(b, x, s * y, .52, .27, s, 3)


def lathe_x(b, x0, x1, y, z, r, mat, n=20):
    """Round tank lying along X with domed ends."""
    R = [(x0, .02), (x0 + .03, r * .7), (x0 + .09, r), (x1 - .09, r), (x1 - .03, r * .7), (x1, .02)]
    P = lambda x, q, t: (x, y + q * math.cos(t), z + q * math.sin(t))
    for (a, ra), (c, rc) in zip(R, R[1:]):
        for i in range(n):
            t, u = 2 * PI * i / n, 2 * PI * (i + 1) / n
            b.poly([P(a, ra, t), P(c, rc, t), P(c, rc, u), P(a, ra, u)][::-1], mat)


def lathe_ring(b, x, z, r, k, w, mat, n=32):
    P = lambda q, t: (q, r * math.cos(t), z + r * k * math.sin(t))
    for i in range(n):
        t, u = 2 * PI * i / n, 2 * PI * (i + 1) / n
        b.poly([P(x, t), P(x + w, t), P(x + w, u), P(x, u)][::-1], mat)


# ---------------------------------------------------------------- boats
def boat_hull(b, st, mats, deck_in=.06, floor=None, inner=None, n=14, water=None, strakes=0):
    """Stations (x, half width, keel z, gunwale z, fullness): a real curved hull with a keel line.

    mats: topsides, bottom, rim. water: height of the painted waterline, with a pale stripe over it. strakes: spray rails on each side."""
    f = [curve([(q[0], q[k]) for q in st]) for k in range(1, 5)]
    m = 44
    xs = [st[0][0] + (st[-1][0] - st[0][0]) * (1 - (1 - i / m) ** 1.35) for i in range(m + 1)]
    G, cut = [], n // 2                                                    # rows up to `cut` lie under the waterline, the next one is the stripe
    for x in xs:
        w, k, g, full = (q(x) for q in f)
        e = max(.35, full)
        at = lambda z: math.acos(1 - max(0.0, min(1.0, (z - k) / (g - k))) ** e) * 2 / PI
        t0, t1 = (at(water), at(water + .055)) if water else (cut / n, (cut + 1) / n)
        ts = [t0 * j / cut for j in range(cut + 1)] + [t1 + (1 - t1) * j / (n - cut - 1) for j in range(n - cut)]
        G.append([(x, w * math.sin(t * PI / 2) ** full if t > 0 else 0.0, k + (g - k) * max(0.0, 1 - math.cos(t * PI / 2)) ** (1.0 / e)) for t in ts])
    paint = lambda j: mats[1] if j < cut else b.M["white"] if j == cut and water else mats[0]
    for A, B in zip(G, G[1:]):
        for j in range(n):
            q = [A[j], B[j], B[j + 1], A[j + 1]]
            if math.dist(A[j], A[j + 1]) + math.dist(B[j], B[j + 1]) > 1e-4:
                b.poly(q, paint(j)); b.poly([(p[0], -p[1], p[2]) for p in q][::-1], paint(j))
    for k in range(strakes):
        for A, B in zip(G[2:m - 6], G[3:m - 5]):
            j = 3 + 2 * k
            for s in (1, -1):
                b.beam((A[j][0], s * A[j][1], A[j][2] - .004), (B[j][0], s * B[j][1], B[j][2] - .004), .035, mats[1], .018)
    T = G[0]
    for j in range(n):                                                      # transom, in rows
        a, c = T[j], T[j + 1]
        b.poly([a, c, (c[0], -c[1], c[2]), (a[0], -a[1], a[2])], paint(j))
    rim = [r[-1] for r in G]
    ins = [(p[0] + (.05 if i == 0 else -.05 if i > m - 4 else 0), max(p[1] - deck_in, 0.0), p[2]) for i, p in enumerate(rim)]
    for i in range(len(rim) - 1):
        for s in (1, -1):
            q = [rim[i], rim[i + 1], ins[i + 1], ins[i]]
            q = [(p[0], s * p[1], p[2] + .012) for p in q]
            b.poly(q if s > 0 else q[::-1], mats[2])
            if inner:
                q = [ins[i], ins[i + 1], (ins[i + 1][0], ins[i + 1][1] * .86, max(floor, f[1](ins[i + 1][0]) + .03)), (ins[i][0], ins[i][1] * .86, max(floor, f[1](ins[i][0]) + .03))]
                q = [(p[0], s * p[1], p[2] + .012 * (k < 2)) for k, p in enumerate(q)]
                b.poly(q if s > 0 else q[::-1], inner)
        if inner:
            a, c = ins[i], ins[i + 1]
            za, zc = max(floor, f[1](a[0]) + .03), max(floor, f[1](c[0]) + .03)
            b.poly([(a[0], -a[1] * .86, za), (c[0], -c[1] * .86, zc), (c[0], c[1] * .86, zc), (a[0], a[1] * .86, za)], b.M["grey_plank"] if floor else inner)
    if inner:                                                               # inside of the transom
        a = ins[0]
        b.poly([(a[0], a[1], a[2] + .012), (a[0], a[1] * .86, floor), (a[0], -a[1] * .86, floor), (a[0], -a[1], a[2] + .012)][::-1], inner)
        b.poly([(rim[0][0], rim[0][1], a[2] + .012), (a[0], a[1], a[2] + .012), (a[0], -a[1], a[2] + .012), (rim[0][0], -rim[0][1], a[2] + .012)], mats[2])
    return rim, ins


def fender_rail(b, rim, r, mat, bead=None):
    """Rubbing strake along the gunwale, round the stern too."""
    P = [(p[0], p[1] + r * .4, p[2] - r) for p in rim]
    P = [(P[0][0], -P[0][1], P[0][2])] + P
    for p, q in zip(P, P[1:]):
        for s in (1, -1):
            if p[1] < 0 and s < 0:
                continue
            b.tube((p[0], s * p[1], p[2]), (q[0], s * q[1], q[2]), r, mat, 8)
            if bead:
                b.tube((p[0], s * p[1] + s * r * .85, p[2]), (q[0], s * q[1] + s * r * .85, q[2]), r * .32, bead, 6)


def loft(b, rings, mat, cap=True):
    """Skin over rings of points, bottom ring first."""
    for A, B in zip(rings, rings[1:]):
        k = len(A)
        for i in range(k):
            b.poly([A[i], A[(i + 1) % k], B[(i + 1) % k], B[i]], mat)
    if cap:
        b.poly(rings[-1], mat); b.poly(rings[0][::-1], mat)


def outboard(b, x, z):
    """Outboard motor hung on the transom at x, z = top of the transom."""
    M = b.M
    def ring(cx, zz, lx, ly, e=.62, nose=0.0, n=20):
        p = lambda v: math.copysign(abs(v) ** e, v)
        return [(x + cx + lx * p(math.cos(t)) * (1 + nose * (math.cos(t) < 0)), ly * p(math.sin(t)), z + zz) for t in (2 * PI * i / n for i in range(n))]
    loft(b, [ring(-.30, .02, .19, .125), ring(-.31, .05, .225, .15), ring(-.32, .20, .245, .165), ring(-.33, .36, .25, .165), ring(-.34, .47, .225, .15), ring(-.35, .535, .17, .115), ring(-.36, .555, .08, .05)], M["black"])
    loft(b, [ring(-.318, .155, .249, .169), ring(-.319, .185, .250, .170)], M["steel"], False); loft(b, [ring(-.325, .27, .250, .168), ring(-.326, .33, .2515, .168)], M["paint"], False)
    loft(b, [ring(-.29, -.62, .10, .035, .8), ring(-.29, -.30, .115, .055, .8), ring(-.29, .03, .15, .095, .8)], M["black"])
    loft(b, [ring(-.35, -.64, .24, .10, .9), ring(-.35, -.62, .24, .10, .9)], M["black"])                        # plate over the propeller
    loft(b, [ring(-.30, -1.0, .07, .012, .9), ring(-.28, -.86, .13, .02, .9), ring(-.29, -.64, .10, .034, .9)], M["black"]); lathe_x(b, x - .50, x - .12, 0, z - .78, .058, M["black"], 14)
    for i in range(3):
        t = 2 * PI * i / 3
        c, s = math.cos(t), math.sin(t)
        q = [(x - .53, .03 * c, z - .78 + .03 * s), (x - .50, .15 * c - .06 * s, z - .78 + .15 * s + .06 * c), (x - .53, .175 * c + .01 * s, z - .78 + .175 * s - .01 * c), (x - .57, .13 * c + .07 * s, z - .78 + .13 * s - .07 * c)]
        b.poly(q, M["steel"]); b.poly(q[::-1], M["steel"])
    for s in (-1, 1):
        b.box(x - .16, min(s * .07, s * .11), z - .30, x - .02, max(s * .07, s * .11), z + .06, M["steel"]); b.box(x - .02, min(s * .06, s * .12), z - .02, x + .09, max(s * .06, s * .12), z + .035, M["steel"])


def cleat(b, x, y, z):
    M = b.M["chrome"]
    b.tube((x - .07, y, z + .035), (x + .07, y, z + .035), .010, M, 8); b.tube((x - .025, y, z), (x - .025, y, z + .035), .009, M, 6); b.tube((x + .025, y, z), (x + .025, y, z + .035), .009, M, 6)


def rowboat(b):
    M = b.M
    st = [(-1.95, .52, .10, .56, .62), (-1.0, .70, .03, .52, .60), (.2, .73, .0, .51, .62), (1.2, .52, .06, .57, .72), (1.75, .24, .20, .66, .9), (2.05, .02, .42, .74, 1.0)]
    rim, ins = boat_hull(b, st, (M["paint"], M["paint"], M["plank"]), .045, .10, M["plank"], water=.16)
    fender_rail(b, rim, .020, M["plank"])
    wide, keel, top = (curve([(q[0], q[k]) for q in st]) for k in (1, 2, 3))
    for i in range(11):                                                     # steamed ribs
        x = -1.75 + i * .31
        for s in (-1, 1):
            w = max(0, wide(x) - .055)
            b.beam((x, s * w * .84, max(.115, keel(x) + .045)), (x, s * w, top(x) - .01), .035, M["wood"], .02)
        b.box(x - .018, -wide(x) * .8, max(.10, keel(x) + .03), x + .018, wide(x) * .8, max(.115, keel(x) + .045), M["wood"])
    for x in (-1.45, -.35, .75):
        w = wide(x) - .075
        b.box(x - .14, -w, .345, x + .14, w, .375, M["plank"]); b.box(x - .02, -.03, .10, x + .02, .03, .345, M["wood"])
        for s in (-1, 1):
            b.beam((x, s * (w - .02), .375), (x, s * (w + .02), .50), .03, M["wood"], .10)
    for s in (-1, 1):                                                       # oars resting on the seats, blades with a rib
        b.tube((-1.55, s * .24, .43), (.95, s * .31, .44), .019, M["wood"], 10); b.tube((-1.62, s * .238, .43), (-1.50, s * .24, .43), .024, M["black"], 10)
        b.hexa([(.92, s * .31 - .025, .425), (1.55, s * .33 - .075, .435), (1.55, s * .33 + .075, .435), (.92, s * .31 + .025, .425), (.92, s * .31 - .025, .45), (1.55, s * .33 - .075, .447), (1.55, s * .33 + .075, .447), (.92, s * .31 + .025, .45)], M["wood"])
        b.tube((-.05, s * (wide(-.05) - .02), .50), (-.05, s * (wide(-.05) - .02), .60), .010, M["steel"], 8); b.tube((-.09, s * (wide(-.05) - .02), .62), (-.01, s * (wide(-.05) - .02), .62), .009, M["steel"], 8)
    b.tube((2.0, 0, .70), (1.6, .05, .20), .012, M["canvas"], 6)
    for k in range(4):                                                      # coiled line in the bow
        for i in range(12):
            t, u = 2 * PI * i / 12, 2 * PI * (i + 1) / 12
            b.tube((1.35 + .13 * math.cos(t), .13 * math.sin(t), .22 + k * .02), (1.35 + .13 * math.cos(u), .13 * math.sin(u), .22 + k * .02), .011, M["canvas"], 5)


def motorboat(b):
    M = b.M
    st = [(-2.75, .98, .16, 1.02, .50), (-1.2, 1.08, .10, 1.02, .50), (.6, 1.04, .08, 1.08, .55), (1.7, .76, .18, 1.17, .72), (2.5, .36, .48, 1.27, .95), (3.05, .02, .86, 1.34, 1.1)]
    rim, ins = boat_hull(b, st, (M["paint"], M["dark"], M["white"]), .13, .42, M["white"], water=.42, strakes=2)
    fender_rail(b, rim, .030, M["black"], M["chrome"])
    wide, top = curve([(q[0], q[1]) for q in st]), curve([(q[0], q[3]) for q in st])
    dk = [p for p in ins if p[0] > .55]
    row = lambda p, t: (p[0], p[1] * t, p[2] + .012 + .11 * (1 - t * t) * min(1, p[1] * 2.2))
    for p, q in zip(dk, dk[1:]):                                            # fore deck, crowned
        for i in range(6):
            t, u = i / 6, (i + 1) / 6
            f = [row(p, t), row(q, t), row(q, u), row(p, u)]
            b.poly(f, M["white"]); b.poly([(v[0], -v[1], v[2]) for v in f][::-1], M["white"])
    b.box(.50, -.93, .42, .58, .93, 1.10, M["white"])                       # bulkhead under the screen
    b.hexa([(1.25, -.24, 1.27), (1.75, -.20, 1.30), (1.75, .20, 1.30), (1.25, .24, 1.27), (1.27, -.22, 1.315), (1.73, -.18, 1.34), (1.73, .18, 1.34), (1.27, .22, 1.315)], M["dark"])      # deck hatch
    n = 20
    A = [(.34 + .72 * max(0.0, math.cos(t)) ** .75, .90 * math.sin(t)) for t in (-PI / 2 + PI * i / n for i in range(n + 1))]
    lo = [(x, y, 1.14 + .10 * max(0, x - .5)) for x, y in A]; hi = [(x - .34, y * .90, 1.58) for x, y in A]
    for i in range(n):                                                      # wrap-round screen in a metal frame
        q = [lo[i], lo[i + 1], hi[i + 1], hi[i]]
        b.poly(q, M["vglass"]); b.tube(hi[i], hi[i + 1], .014, M["chrome"], 8); b.tube(lo[i], lo[i + 1], .018, M["chrome"], 8)
    for i in (0, 6, 14, n):
        b.tube(lo[i], hi[i], .014, M["chrome"], 8)
    for s in (-1, 1):                                                       # bucket seats on posts
        b.cyl(-.42, s * .43, .42, .66, .05, M["chrome"], .05, 12, False); blob(b, -.42, s * .43, .75, .25, .24, .085, M["white"], 14, .5); blob(b, -.40, s * .43, .79, .19, .18, .07, M["seat"], 14, .5)
        blob(b, -.68, s * .43, 1.03, .075, .24, .26, M["white"], 14, .5); blob(b, -.63, s * .43, 1.04, .05, .17, .20, M["seat"], 14, .5)
    for y, w in ((-.46, .36), (.46, .36), (0, .06)):                        # stern bench with stitched cushions
        blob(b, -2.05, y, .74, .26, w, .085, M["seat"] if w > .1 else M["white"], 14, .4); blob(b, -2.36, y, .97, .075, w, .19, M["seat"] if w > .1 else M["white"], 14, .4)
    b.box(-2.40, -.84, .42, -1.82, .84, .66, M["white"])
    b.hexa([(.20, .12, .42), (.52, .12, .42), (.52, .78, .42), (.20, .78, .42), (.24, .14, 1.00), (.52, .14, 1.12), (.52, .76, 1.12), (.24, .76, 1.00)], M["white"]); b.hexa([(.235, .16, .98), (.45, .16, 1.075), (.45, .74, 1.075), (.235, .74, .98), (.23, .16, .99), (.445, .16, 1.09), (.445, .74, 1.09), (.23, .74, .99)], M["black"])
    for y in (.27, .45, .63):                                               # gauges
        b.tube((.335, y, 1.03), (.325, y, 1.055), .045, M["chrome"], 14); blob(b, .324, y, 1.054, .012, .036, .036, M["white"], 10, 1)
    R = [(.13 + .07 * math.sin(t), .45 + .17 * math.cos(t), .98 + .155 * math.sin(t)) for t in (2 * PI * i / 20 for i in range(21))]
    for p, q in zip(R, R[1:]):
        b.tube(p, q, .015, M["black"], 8)
    for t in (0, 7, 13):
        b.tube((.15, .45, .97), R[t], .009, M["chrome"], 6)
    b.tube((.15, .45, .97), (.26, .45, .93), .022, M["black"], 8); b.box(.06, .82, .86, .20, .90, .98, M["black"]); b.tube((.13, .84, .96), (.10, .80, 1.14), .010, M["chrome"], 6); blob(b, .10, .80, 1.15, .025, .025, .03, M["black"], 8, 1)
    b.box(-3.16, .30, .47, -2.72, .86, .52, M["white"]); b.box(-3.16, -.86, .47, -2.72, -.30, .52, M["white"])      # swim platforms and a ladder
    for y in (-.72, -.46):
        b.tube((-3.14, y, .52), (-3.14, y, .05), .012, M["chrome"], 6)
    for z in (.10, .28):
        b.tube((-3.14, -.72, z), (-3.14, -.46, z), .012, M["chrome"], 6)
    outboard(b, -2.75, 1.02)
    P = [(x, y) for x in [.95 + i * .16 for i in range(13)] for y in [max(0.0, wide(x) - .16)] if x < 2.92]
    for s in (-1, 1):                                                       # bow rail and its posts
        for (x0, y0), (x1, y1) in zip(P, P[1:]):
            b.tube((x0, s * y0, top(x0) + .06 + .20 * min(1, (x0 - .95) * 3)), (x1, s * y1, top(x1) + .06 + .20 * min(1, (x1 - .95) * 3)), .013, M["chrome"], 8)
        for x0, y0 in P[3::3]:
            b.tube((x0, s * y0, top(x0) + .02), (x0, s * y0, top(x0) + .26), .011, M["chrome"], 6)
        cleat(b, 2.2, s * (wide(2.2) - .10), top(2.2) + .02); cleat(b, -2.45, s * (wide(-2.45) - .06), 1.035)
        b.box(1.98, min(s * .50, s * .53), 1.19, 2.08, max(s * .50, s * .53), 1.23, M["red"] if s > 0 else M["green"])
    x, y = P[-1]
    b.tube((x, y, top(x) + .26), (x, -y, top(x) + .26), .013, M["chrome"], 8); b.cyl(-2.62, .5, 1.03, 1.70, .010, M["chrome"], .010, 6); blob(b, -2.62, .5, 1.72, .03, .03, .035, M["lamp"], 8, 1)


def sailboat(b):
    M = b.M
    rim, ins = boat_hull(b, [(-3.3, .82, .30, 1.02, .55), (-1.6, 1.12, .06, .96, .55), (.6, 1.14, .02, .98, .58), (2.0, .74, .14, 1.06, .75), (3.1, .26, .48, 1.16, .95), (3.7, .02, .86, 1.24, 1.1)], (M["white"], M["blue"], M["plank"]), .12, .50, M["white"], water=.55)
    fender_rail(b, rim, .026, M["plank"], M["chrome"])
    dk = [p for p in ins if p[0] > -.9]
    for p, q in zip(dk, dk[1:]):
        for s in (1, -1):
            f = [(p[0], 0, p[2] + .07), (q[0], 0, q[2] + .07 * (q[1] > .02)), (q[0], s * q[1], q[2]), (p[0], s * p[1], p[2])]
            b.poly(f[::-1] if s > 0 else f, M["plank"])
    h = Hull(1.7, -.85, .66, 1.0, curve([(-.85, 1.50), (1.0, 1.42), (1.7, 1.22)]), .35, .10, .2, .02, .15)
    side = [2 + i / 10 for i in range(11)]
    half, edge = skin(b, h, side, [0, .35, .7, .9, 1], lambda u: 1.0, lambda u: h.top(h.x_at(u)), lambda u, v: M["vglass"] if .35 < v < .7 and 2.15 < u < 2.85 else M["white"])
    lid(b, half, edge, .06, M["white"])
    b.cyl(.55, 0, 1.0, 9.6, .055, M["steel"], .035, 12); b.tube((.55, 0, 1.75), (-2.9, 0, 1.72), .045, M["steel"], 10)
    n = 9                                                                   # mainsail with a belly
    S = lambda i, j: (lambda v, a: (.50 - (3.35 * (1 - v) ** .9) * a, .30 * math.sin(a * PI) * (1 - v) ** .5, 1.95 + 7.3 * v))(i / n, j / n)
    for i in range(n):
        for j in range(n):
            q = [S(i, j), S(i, j + 1), S(i + 1, j + 1), S(i + 1, j)]
            b.poly(q, M["sail"]); b.poly(q[::-1], M["sail"])
    J = lambda i, j: (lambda v, a: (3.55 - 2.9 * v - (2.3 * (1 - v)) * a, .22 * math.sin(a * PI) * (1 - v) ** .5, 1.35 + 7.0 * v))(i / n, j / n)
    for i in range(n):
        for j in range(n):
            q = [J(i, j), J(i, j + 1), J(i + 1, j + 1), J(i + 1, j)]
            b.poly(q, M["sail"]); b.poly(q[::-1], M["sail"])
    for p in ((3.65, 0, 1.25), (-3.25, 0, 1.05), (.5, 1.1, 1.0), (.5, -1.1, 1.0)):
        b.tube(p, (.55, 0, 9.4), .006, M["steel"], 4)
    b.beam((-3.35, 0, .25), (-3.55, 0, 1.15), .05, M["plank"], .30); b.tube((-3.4, 0, 1.18), (-2.4, 0, 1.24), .022, M["plank"], 6)
