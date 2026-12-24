"""The land: hills, the north-west mountain, river, lake, roads, railway and the mountains beyond."""
import math
import os

import bpy
import numpy as np

import layout as L
from core import ROOT, Mesh, Nodes, _new_mat, collection, fbm, flat, rgb, smooth, textured, texture_files

STEP = 8.0
N = int(2 * L.HALF / STEP) + 1
AX = np.linspace(-L.HALF, L.HALF, N)
X, Y = np.meshgrid(AX, AX, indexing="ij")

ROAD_PATHS = {name: (kind, L.spline([L.W(*p) for p in pts], 6.0)) for name, kind, pts in L.ROADS}
RIVER_PATH = L.spline([L.W(*p) for p in L.RIVER], 15.0)
LAKE_POLY = L.spline([L.W(*p) for p in L.LAKE], 15.0, closed=True)
ISLAND_POLY = L.spline([L.W(*p) for p in L.ISLAND], 12.0, closed=True)
RAIL_PATH = L.spline([L.W(*p) for p in L.RAIL], 8.0)
H = {}   # height grids, filled by build()


def path_distance(path, reach):
    """Distance to a path on the grid, plus how far along it the nearest point is."""
    d = np.full((N, N), 1e9)
    s = np.zeros((N, N))
    acc = 0.0
    for a, b in zip(path, path[1:]):
        i0, i1 = [int(np.clip((v + L.HALF) / STEP, 0, N - 1)) for v in (min(a[0], b[0]) - reach, max(a[0], b[0]) + reach + STEP)]
        j0, j1 = [int(np.clip((v + L.HALF) / STEP, 0, N - 1)) for v in (min(a[1], b[1]) - reach, max(a[1], b[1]) + reach + STEP)]
        x, y = X[i0:i1 + 1, j0:j1 + 1], Y[i0:i1 + 1, j0:j1 + 1]
        dx, dy = b[0] - a[0], b[1] - a[1]
        ln = math.hypot(dx, dy) or 1e-6
        t = np.clip(((x - a[0]) * dx + (y - a[1]) * dy) / ln ** 2, 0, 1)
        q = np.hypot(x - a[0] - t * dx, y - a[1] - t * dy)
        sub, ss = d[i0:i1 + 1, j0:j1 + 1], s[i0:i1 + 1, j0:j1 + 1]
        m = q < sub
        sub[m] = q[m]
        ss[m] = (acc + t * ln)[m]
        acc += ln
    return d, s


def inside(poly, x, y):
    r = np.zeros_like(x, dtype=bool)
    for (x0, y0), (x1, y1) in zip(poly, poly[1:] + poly[:1]):
        c = ((y0 > y) != (y1 > y)) & (x < (x1 - x0) * (y - y0) / ((y1 - y0) or 1e-9) + x0)
        r ^= c
    return r


def poly_distance(poly, reach):
    """Signed distance: negative inside."""
    d, _ = path_distance(poly + [poly[0]], reach)
    return np.where(inside(poly, X, Y), -d, d)


def blur(a, metres):
    k = max(1, int(metres / STEP / 1.7))
    for _ in range(3):
        for ax in (0, 1):
            p = np.pad(a, [(k + 1, k) if i == ax else (0, 0) for i in (0, 1)], mode="edge")
            c = np.cumsum(p, axis=ax)
            hi = np.take(c, range(2 * k + 1, c.shape[ax]), axis=ax)
            lo = np.take(c, range(0, c.shape[ax] - 2 * k - 1), axis=ax)
            a = (hi - lo) / (2 * k + 1)
    return a


def mountains(x, y):
    """Natural height anywhere, inside the map or far beyond it."""
    h = 5 * fbm(x / 900, y / 900, 4, 3) + 3.0 * fbm(x / 260, y / 260, 3, 9)
    px, py = L.PEAK
    r = np.hypot(x - px, (y - py) * 0.92)
    ridge = fbm(x / 520, y / 520, 6, 21, ridged=True)
    peak = np.clip(1 - r / 1180, 0, 1)
    h += peak ** 1.55 * (330 + 95 * ridge * smooth(40, 260, r)) + peak ** 0.8 * 16 * ridge
    west = smooth(330, 0, x + L.HALF)
    h += west * (46 + 30 * ridge)
    out = np.maximum(np.maximum(np.abs(x) - L.HALF, np.abs(y) - L.HALF), 0)
    north = smooth(-1500, 2600, y) * 0.6 + smooth(1500, -2600, x) * 0.35 + 0.35
    big = fbm(x / 2100, y / 2100, 7, 40, ridged=True)
    h += smooth(0, 3200, out) * north * (420 + 560 * big)
    return h


def rim(x, y):
    """Cliffs just inside the border. Too steep to climb, so the map needs no invisible wall."""
    d = L.HALF - np.maximum(np.abs(x), np.abs(y))
    d = d + 7 * fbm(x / 55, y / 55, 3, 61) + 5 + 26 * fbm(x / 190, y / 190, 2, 63)
    t = smooth(66, 8, d)
    h = t * (78 + 46 * fbm(x / 330, y / 330, 4, 62))
    h += 22 * t * (1 - t) * 2 * fbm(x / 48, y / 48, 4, 64, ridged=True)            # gullies and ribs
    tilt = 13 * fbm(x / 210, y / 210, 3, 65)                                      # ledges wander, so they never read as stripes
    ledge = (h + tilt * t) / 19.0
    step = 19.0 * (np.floor(ledge) + smooth(0.30, 0.90, ledge % 1)) - tilt * t
    keep = 0.62 + 0.3 * fbm(x / 120, y / 120, 3, 66)
    return np.maximum(0, keep * h + (1 - keep) * step) * smooth(0, 0.02, t)


def sample(grid, x, y):
    x, y = np.asarray(x, float), np.asarray(y, float)
    gx, gy = np.clip((x + L.HALF) / STEP, 0, N - 1.001), np.clip((y + L.HALF) / STEP, 0, N - 1.001)
    i, j = gx.astype(int), gy.astype(int)
    u, v = gx - i, gy - j
    return (grid[i, j] * (1 - u) * (1 - v) + grid[i + 1, j] * u * (1 - v) + grid[i, j + 1] * (1 - u) * v + grid[i + 1, j + 1] * u * v)


def ground(x, y):
    """Height of the finished ground: the fine grid Unreal's land is made from, so nothing floats or sinks there."""
    if "fine" not in H:
        return float(sample(H["ground"], x, y))
    g = H["fine"]
    n = g.shape[0] - 1
    u, v = min(max((x + L.HALF) / (2 * L.HALF) * n, 0), n - 1e-3), min(max((y + L.HALF) / (2 * L.HALF) * n, 0), n - 1e-3)
    i, j = int(u), int(v)
    u, v = u - i, v - j
    return float((g[i, j] * (1 - u) + g[i + 1, j] * u) * (1 - v) + (g[i, j + 1] * (1 - u) + g[i + 1, j + 1] * u) * v)


FINE_N = 2017                                    # 32 x 32 landscape pieces of 63 quads, 2.5 m apart


def cubic(grid, n):
    """Bicubic resample of a square grid to n x n, so the 8 m hills get smooth 2.5 m ground."""
    def one(a):
        m = a.shape[0]
        t = np.linspace(0, m - 1, n)
        i = np.minimum(t.astype(int), m - 2)
        f = (t - i)[:, None]
        g = lambda k: a[np.clip(i + k, 0, m - 1)]
        p0, p1, p2, p3 = g(-1), g(0), g(1), g(2)
        return p1 + .5 * f * (p2 - p0 + f * (2 * p0 - 5 * p1 + 4 * p2 - p3 + f * (3 * (p1 - p2) + p3 - p0)))
    return one(one(np.asarray(grid, float)).T).T


def fine():
    """The 8 m hills resampled smoothly to 2.5 m, with small bumps in the wild and ledges on steep rock."""
    ax = np.linspace(-L.HALF, L.HALF, FINE_N)
    A, B = np.meshgrid(ax, ax, indexing="ij")
    up = {k: cubic(H[k], FINE_N) for k in ("ground", "droad", "drail", "trail", "slope", "field")}
    calm = np.ones_like(A)                                      # building sites stay flat
    for px, py, hw, hd in PADS:
        cx, cy = L.W(px, py)
        calm = np.minimum(calm, smooth(0, 40, np.hypot(np.maximum(np.abs(A - cx) - hw, 0), np.maximum(np.abs(B - cy) - hd, 0))))
    wild = calm * smooth(3, 14, np.minimum(up["droad"], up["drail"])) * smooth(1, 5, up["trail"]) * (1 - np.clip(up["field"], 0, 1) * .8)
    h = up["ground"] + wild * (.11 * fbm(A / 9, B / 9, 3, 301) + .5 * np.clip(up["slope"] - .35, 0, 1) * fbm(A / 14, B / 14, 4, 302))
    H["fine"] = (h - .10 * smooth(1.0, -1.0, up["droad"])).astype(np.float32)      # a little lower under the asphalt


# flat building pads: pixel centre, half width, half depth in metres
PADS = [(700, 226, 230, 175), (912, 446, 215, 215), (450, 556, 85, 75), (768, 696, 105, 80), (930, 728, 165, 95), (148, 970, 42, 42),
        (590, 852, 62, 48), (1040, 541, 75, 60), (1112, 541, 135, 80), (925, 600, 120, 120), (990, 572, 100, 110), (1102, 606, 160, 120),
        (1080, 655, 250, 45), (660, 545, 125, 85), (660, 603, 110, 130)]


def build(col):
    h = mountains(X, Y)
    # the town sits on a gentle shelf
    town = smooth(0, 500, X + 1050) * smooth(-900, -300, Y) + 0
    h = h * (1 - 0.55 * town * (1 - np.clip(1 - np.hypot(X - L.PEAK[0], Y - L.PEAK[1]) / 1300, 0, 1)))
    soft = blur(h, 55)
    for px, py, hw, hd in PADS:
        cx, cy = L.W(px, py)
        d = np.hypot(np.maximum(np.abs(X - cx) - hw, 0), np.maximum(np.abs(Y - cy) - hd, 0))
        z = float(sample(soft, cx, cy))
        for g in (h, soft):
            w = smooth(45, 0, d)
            g += (z - g) * w
    pk = np.hypot(X - L.PEAK[0], Y - L.PEAK[1])
    top = float(sample(soft, *L.PEAK)) + 6
    for g in (h, soft):
        g += (top - g) * smooth(75, 24, pk)

    droad = np.full((N, N), 1e9)
    trail = np.full((N, N), 1e9)
    for kind, path in ROAD_PATHS.values():
        d, _ = path_distance(path, 90)
        if kind == "trail":
            trail = np.minimum(trail, d - 1.5)
        else:
            droad = np.minimum(droad, d - L.WIDTH[kind] / 2)
    drail, _ = path_distance(RAIL_PATH, 90)
    near = np.minimum(droad, drail - 4)
    h += (soft - h) * smooth(42, 6, near)
    h += (soft - h) * smooth(12, 1, trail) * 0.6
    # roads, the railway and the river leave through narrow cuttings, which border.py blocks
    h += rim(X, Y) * smooth(5, 34, near)
    H["deck"] = h.copy()          # what roads follow, before water is carved

    # river: the surface only ever falls as it runs south
    along = np.array([sample(soft, *p) for p in RIVER_PATH])
    level = np.minimum.accumulate(np.convolve(np.pad(along, 4, mode="edge"), np.ones(9) / 9, "valid")) - 6.0
    level = np.minimum(level, np.linspace(level[0], level[-1] - 1.0, len(level)) + 4)
    level = np.minimum.accumulate(level)
    H["river_level"] = level
    d, s = path_distance(RIVER_PATH, 230)
    seg = np.linspace(0, sum(math.dist(a, b) for a, b in zip(RIVER_PATH, RIVER_PATH[1:])), len(level))
    lv = np.interp(s, seg, level)
    wob = 6 * fbm(X / 70, Y / 70, 3, 55)
    H["driver"] = d
    bank = lv + 1.6 + (h - lv - 1.6) * smooth(26, 135, d + wob)
    h = np.where(d < 200, np.minimum(h, np.where(d < 24, lv + 1.6 - 5.6 * smooth(26, 8, d), bank)), h)

    # lake, with a beach on the north shore and the island in the middle
    dl = poly_distance(LAKE_POLY, 160)
    lake = float(min(sample(soft, *p) for p in LAKE_POLY)) - 2.5
    H["lake_level"], H["dlake"] = lake, dl
    shore = lake + 0.7 + (h - lake - 0.7) * smooth(2, 75, dl)
    h = np.where(dl > 0, np.where(dl < 80, np.minimum(np.maximum(h, lake + 0.7), shore), h), lake + 0.7 - 13 * smooth(0, 95, -dl))
    di = poly_distance(ISLAND_POLY, 90)
    H["disland"] = di
    h = np.where(di < 30, np.maximum(h, lake - 9 + (12.5 + 1.2 * fbm(X / 45, Y / 45, 3, 8)) * smooth(30, -26, di)), h)

    H.update(ground=h, droad=np.minimum(droad, 200), drail=drail, trail=trail)
    field = np.zeros((N, N))
    for kind, x0, y0, x1, y1 in L.FIELDS:
        a, b = L.W(x0, y1), L.W(x1, y0)
        field = np.maximum(field, ((X > a[0]) & (X < b[0]) & (Y > a[1]) & (Y < b[1])) * {"wheat": 1.0, "corn": 0.6, "orchard": 0.3}[kind])
    H["field"] = field
    gx, gy = np.gradient(h, STEP)
    H["slope"], H["gx"], H["gy"] = np.hypot(gx, gy), gx, gy
    H["forest"] = forest_density()
    fine()
    _ground_mesh(col)
    _beyond(col)
    _water(col, level)
    _roads(col)


def forest_density():
    n = fbm(X / 330, Y / 330, 4, 77)
    px, py = (X + 2500) / 5000 * 1200 + 40, (2500 - Y) / 5000 * 1020 + 35
    f = 0.10 + 0.95 * smooth(0.04, 0.26, n)
    f = np.maximum(f, smooth(420, 330, px) * smooth(330, 270, py))                 # north-west forest
    f = np.maximum(f, smooth(120, 80, px))                                         # west ridge
    f = np.maximum(f, smooth(1008, 1034, py + 14 * n))                             # south edge
    f = np.maximum(f, smooth(1205, 1232, px + 12 * n) * 0.9)                       # east edge
    f = np.maximum(f, smooth(62, 42, py + 10 * n) * 0.9)                           # north edge
    f = np.maximum(f, smooth(75, 18, H["dlake"]) * 0.55 * (H["dlake"] > 6))        # lake shore
    f = np.maximum(f, smooth(120, 40, H["driver"]) * 0.8)                          # river banks
    f = np.maximum(f, (H["disland"] < -14) * 0.55)
    a, b, c, d = L.BLACKPINE
    f = np.maximum(f, smooth(a - 6, a + 14, px + 30 * n) * smooth(c + 6, c - 14, px + 30 * n) * smooth(b, b + 8, py + 16 * n) * smooth(d, d - 8, py + 16 * n))
    town = (px > 495) & (px < 830) & (py > 305) & (py < 650)
    works = (px > 850) & (px < 1215) & (py > 495) & (py < 760)
    f = np.where(town | works, f * 0.12, f)
    f = np.where(H["field"] > 0, 0, f)
    return np.clip(f, 0, 1)


def _grid_mesh(name, xs, ys, zs, keep=None):
    nx, ny = xs.shape
    co = np.stack([xs, ys, zs], -1).reshape(-1, 3).astype(np.float32)
    idx = np.arange(nx * ny).reshape(nx, ny)
    q = np.stack([idx[:-1, :-1], idx[1:, :-1], idx[1:, 1:], idx[:-1, 1:]], -1).reshape(-1, 4)
    if keep is not None:
        q = q[keep.ravel()]
    me = bpy.data.meshes.new(name)
    me.vertices.add(len(co))
    me.vertices.foreach_set("co", co.ravel())
    me.loops.add(q.size)
    me.loops.foreach_set("vertex_index", q.ravel().astype(np.int32))
    me.polygons.add(len(q))
    me.polygons.foreach_set("loop_start", np.arange(0, q.size, 4, dtype=np.int32))
    me.update(calc_edges=True)
    me.validate()
    me.shade_smooth()
    uv = me.uv_layers.new(name="UVMap")            # metres, needed for the normal maps and by Unreal
    uv.uv.foreach_set("vector", co[q.ravel(), :2].ravel())
    return me


def ground_material():
    m, fresh = _new_mat("ground")
    if not fresh:
        return m
    n = Nodes(m)
    pos = n.new("ShaderNodeNewGeometry").outputs["Position"]
    att = n.new("ShaderNodeAttribute", attribute_name="mask")
    sep = n.new("ShaderNodeSeparateColor")
    n.link(att.outputs["Color"], sep.inputs[0])
    forest, rock, soil, sand = sep.outputs[0], sep.outputs[1], sep.outputs[2], att.outputs["Alpha"]
    F = {k: texture_files(v) for k, v in dict(grass="leafy_grass", forest="forrest_ground_03", rock="rock_face_03", soil="brown_mud_dry", sand="coast_sand_01").items()}
    macro = n.noise(pos, 0.006, 5)
    mid = n.noise(pos, 0.07, 4)
    fine = n.noise(pos, 0.45, 4)
    lush, pale = n.tint(F["grass"]["diff"], pos, 2.1, "56702f"), n.tint(F["grass"]["diff"], pos, 3.3, "7c8344")
    grass = n.mix(lush, pale, n.math("MULTIPLY", n.math("SUBTRACT", n.math("ADD", macro, n.math("MULTIPLY", fine, 0.5)), 0.48), 2.2, True))
    grass = n.mix(grass, n.mix((0.62, 0.62, 0.62, 1), (1.22, 1.18, 1.1, 1), mid), 0.8, "MULTIPLY")
    wood = n.mix(n.tint(F["forest"]["diff"], pos, 2.6, "4a4228"), lush, n.math("MULTIPLY", n.math("SUBTRACT", fine, 0.45), 3.0, True))
    dirt = n.tint(F["soil"]["diff"], pos, 2.6, "77603f", 0.9)
    stone = n.mix(n.tint(F["rock"]["diff"], pos, 14.0, "7d7a74", 0.8), n.tint(F["rock"]["diff"], pos, 4.0, "7d7a74", 0.8), 0.45)
    zed = n.new("ShaderNodeSeparateXYZ")
    n.link(pos, zed.inputs[0])
    band = n.math("ADD", n.math("MULTIPLY", zed.outputs[2], 0.16), n.math("MULTIPLY", mid, 1.6))
    stone = n.mix(stone, (0.55, 0.53, 0.50, 1), n.math("MULTIPLY", n.math("SINE", n.math("ADD", n.math("MULTIPLY", band, 3.1), n.math("MULTIPLY", macro, 9.0))), 0.38, True), "MULTIPLY")
    beach = n.tint(F["sand"]["diff"], pos, 6.0, "c9b187", 0.9)
    edge = lambda mask: n.math("MULTIPLY", n.math("ADD", mask, n.math("MULTIPLY", n.math("SUBTRACT", mid, 0.5), 0.55)), 1.0, True)
    col = n.mix(grass, wood, edge(forest))
    col = n.mix(col, dirt, soil)
    col = n.mix(col, beach, sand)
    sharp = n.math("MULTIPLY", n.math("SUBTRACT", edge(rock), 0.3), 2.6, True)
    col = n.mix(col, stone, sharp)
    n.link(col, n.bsdf.inputs["Base Color"])
    nor = n.mix(n.mix(n.tex(F["grass"]["nor"], pos, 2.1, True), n.tex(F["forest"]["nor"], pos, 2.6, True), edge(forest)), n.tex(F["rock"]["nor"], pos, 5.0, True), sharp)
    n.link(n.normal_map(nor, 0.9), n.bsdf.inputs["Normal"])
    n.bsdf.inputs["Roughness"].default_value = 0.92
    n.bsdf.inputs["Specular IOR Level"].default_value = 0.2
    return m


def _ground_mesh(col):
    """Sixteen tiles, so Unreal can stream them and Blender can hide them."""
    h, mat = H["ground"], ground_material()
    f = np.clip(H["forest"] * 1.5 - 0.35, 0, 1)
    rock = np.clip(smooth(0.42, 0.95, H["slope"]) + smooth(30, 14, H["driver"]) * 0.7, 0, 1)
    soil = np.clip(np.maximum(H["field"] * 0.9, smooth(2.6, 0.0, H["trail"])), 0, 1)
    soil = np.maximum(soil, smooth(5, 0, H["droad"]) * 0.35)
    px, py = (X + 2500) / 5000 * 1200 + 40, (2500 - Y) / 5000 * 1020 + 35
    beach = smooth(26, 4, H["dlake"]) * np.where((py < 400) & (px > 270), 1.0, 0.35)
    beach = np.where(H["dlake"] < 0, 0.8, beach)
    mask = np.stack([f, rock, soil, beach], -1)
    tiles = 4
    k = (N - 1) // tiles + 1
    for a in range(tiles):
        for b in range(tiles):
            sl = (slice(a * k, min((a + 1) * k + 1, N)), slice(b * k, min((b + 1) * k + 1, N)))
            me = _grid_mesh(f"Ground_{a}{b}", X[sl], Y[sl], h[sl])
            at = me.color_attributes.new("mask", "FLOAT_COLOR", "POINT")
            at.data.foreach_set("color", mask[sl].reshape(-1).astype(np.float32))
            me.materials.append(mat)
            col.objects.link(bpy.data.objects.new(me.name, me))


def _beyond(col):
    """Mountains outside the playable square, so the horizon is never empty."""
    m, fresh = _new_mat("far_mountains")
    if fresh:
        n = Nodes(m)
        geo = n.new("ShaderNodeNewGeometry")
        pos = geo.outputs["Position"]
        s1, s2 = n.new("ShaderNodeSeparateXYZ"), n.new("ShaderNodeSeparateXYZ")
        n.link(geo.outputs["Normal"], s1.inputs[0])
        n.link(pos, s2.inputs[0])
        speck = n.noise(pos, 0.035, 8)
        trees = n.mix(rgb("1f2f1c"), rgb("4a5f33"), n.math("MULTIPLY", n.math("SUBTRACT", speck, 0.25), 2.0, True))
        stone = n.mix(rgb("5b5955"), rgb("8f8a80"), n.noise(pos, 0.02, 8))
        steep = n.math("MULTIPLY", n.math("SUBTRACT", 0.80, n.math("ADD", s1.outputs[2], n.math("MULTIPLY", n.math("SUBTRACT", speck, 0.5), 0.3))), 7, True)
        high = n.math("MULTIPLY", n.math("SUBTRACT", n.math("ADD", s2.outputs[2], n.math("MULTIPLY", speck, 160)), 520), 0.008, True)
        c = n.mix(trees, stone, n.math("MAXIMUM", steep, high))
        snow = n.math("MULTIPLY", n.math("SUBTRACT", n.math("ADD", s2.outputs[2], n.math("MULTIPLY", speck, 220)), 760), 0.02, True)
        c = n.mix(c, rgb("e9edf2"), n.math("MULTIPLY", snow, n.math("MULTIPLY", s1.outputs[2], 1.1, True)))
        n.link(c, n.bsdf.inputs["Base Color"])
        n.link(n.bump(speck, 0.7, 7.0), n.bsdf.inputs["Normal"])
        n.bsdf.inputs["Roughness"].default_value = 1.0
        n.bsdf.inputs["Specular IOR Level"].default_value = 0.1
    ax = np.concatenate([np.arange(-9000, -2500, 65), np.arange(-2500, 2500, 62.5), np.arange(2500, 9001, 65)])
    x, y = np.meshgrid(ax, ax, indexing="ij")
    z = mountains(x, y)
    ins = (np.abs(x) <= L.HALF) & (np.abs(y) <= L.HALF)
    z = z + rim(x, y)
    z = np.where(ins, sample(H["ground"], x, y) - 14 * ((np.abs(x) < L.HALF - 1) & (np.abs(y) < L.HALF - 1)), z)
    cx, cy = (x[:-1, :-1] + x[1:, 1:]) / 2, (y[:-1, :-1] + y[1:, 1:]) / 2
    keep = ~((np.abs(cx) < L.HALF - 65) & (np.abs(cy) < L.HALF - 65))
    me = _grid_mesh("Far_Mountains", x, y, z, keep)
    me.materials.append(m)
    col.objects.link(bpy.data.objects.new("Far_Mountains", me))


def water_material():
    m, fresh = _new_mat("water")
    if fresh:
        n = Nodes(m)
        pos = n.new("ShaderNodeNewGeometry").outputs["Position"]
        n.link(n.mix(rgb("123a42"), rgb("1f5a5c"), n.noise(pos, 0.012, 4)), n.bsdf.inputs["Base Color"])
        n.bsdf.inputs["Roughness"].default_value = 0.06
        n.bsdf.inputs["IOR"].default_value = 1.33
        n.link(n.bump(n.math("ADD", n.noise(pos, 0.7, 4), n.math("MULTIPLY", n.noise(pos, 0.12, 3), 2.0)), 0.22, 0.35), n.bsdf.inputs["Normal"])
    return m


def rapids_material():
    m, fresh = _new_mat("river_water")
    if fresh:
        n = Nodes(m)
        uv = n.new("ShaderNodeTexCoord").outputs["UV"]
        mp = n.new("ShaderNodeMapping")
        n.link(uv, mp.inputs[0])
        mp.inputs["Scale"].default_value = (0.35, 0.05, 1)
        streak = n.noise(mp.outputs[0], 1.6, 7)
        foam = n.math("MULTIPLY", n.math("SUBTRACT", streak, 0.56), 6.0, True)
        n.link(n.mix(n.mix(rgb("16474e"), rgb("2c7074"), streak), rgb("dfeceb"), n.math("MULTIPLY", foam, 0.75)), n.bsdf.inputs["Base Color"])
        n.link(n.math("ADD", n.math("MULTIPLY", foam, 0.5), 0.07), n.bsdf.inputs["Roughness"])
        n.link(n.bump(streak, 0.5, 0.4), n.bsdf.inputs["Normal"])
    return m


def _water(col, level):
    from mathutils.geometry import tessellate_polygon
    from mathutils import Vector
    out = [(x, y) for x, y in LAKE_POLY]
    cx, cy = sum(p[0] for p in out) / len(out), sum(p[1] for p in out) / len(out)
    ring = []
    for i, p in enumerate(out):               # push the edge out under the bank
        a, b = out[i - 1], out[(i + 1) % len(out)]
        nx, ny = b[1] - a[1], a[0] - b[0]
        ln = math.hypot(nx, ny) or 1
        s = 1 if nx * (p[0] - cx) + ny * (p[1] - cy) > 0 else -1
        ring.append(Vector((p[0] + s * nx / ln * 5, p[1] + s * ny / ln * 5, H["lake_level"])))
    tris = tessellate_polygon([ring])
    me = bpy.data.meshes.new("Lake")
    me.from_pydata(ring, [], [t if (ring[t[1]] - ring[t[0]]).cross(ring[t[2]] - ring[t[0]]).z > 0 else t[::-1] for t in tris])
    me.materials.append(water_material())
    col.objects.link(bpy.data.objects.new("Lake", me))
    ribbon("River", RIVER_PATH, [-25, -12, 0, 12, 25], lambda i, x, y: float(level[i]), rapids_material(), col)


def ribbon(name, path, offs, height, mat, col, keep=None, closed=False):
    """Strip that follows a path. height(i, x, y) gives z. UV: x across, y along, both in metres."""
    n = len(path)
    vs, uv, acc = [], [], 0.0
    for i, p in enumerate(path):
        a, b = path[max(0, i - 1)], path[min(n - 1, i + 1)]
        tx, ty = b[0] - a[0], b[1] - a[1]
        ln = math.hypot(tx, ty) or 1
        nx, ny = ty / ln, -tx / ln
        if i:
            acc += math.dist(path[i - 1], p)
        u, was = offs[0], None
        for o in offs:                                                      # u is measured over the surface, so kerbs and slopes do not smear the picture
            x, y = p[0] + nx * o, p[1] + ny * o
            v = (x, y, height(i, x, y))
            u += math.dist(v, was) if was else 0
            was = v
            vs.append(v)
            uv.append((u, acc))
    k = len(offs)
    fs = []
    for i in range(n - 1):
        for j in range(k - 1):
            q = (i * k + j, i * k + j + 1, (i + 1) * k + j + 1, (i + 1) * k + j)
            c = [sum(vs[t][a] for t in q) / 4 for a in (0, 1)]
            if keep is None or keep(c[0], c[1]):
                fs.append(q)
    if not fs:
        return None
    me = bpy.data.meshes.new(name)
    me.from_pydata(vs, [], fs)
    lay = me.uv_layers.new(name="UVMap")
    lay.uv.foreach_set("vector", np.array([uv[i] for f in fs for i in f], dtype=np.float32).ravel())
    me.materials.append(mat)
    me.shade_smooth()
    ob = bpy.data.objects.new(name, me)
    col.objects.link(ob)
    return ob


def road_material(name, width, centre, edge):
    """Asphalt with painted lines, worn wheel tracks and patches."""
    m, fresh = _new_mat(name)
    if fresh:
        f = texture_files("asphalt_02")
        n = Nodes(m)
        uv = n.new("ShaderNodeTexCoord").outputs["UV"]
        pos = n.new("ShaderNodeNewGeometry").outputs["Position"]
        s = n.new("ShaderNodeSeparateXYZ")
        n.link(uv, s.inputs[0])
        ax = n.math("ABSOLUTE", s.outputs[0])
        col = n.tint(f["diff"], pos, 3.0, "55544f", 0.85)
        col = n.mix(col, n.mix((0.62, 0.62, 0.62, 1), (1.2, 1.18, 1.12, 1), n.noise(pos, 0.12, 5)), 0.85, "MULTIPLY")
        wear = n.math("MULTIPLY", n.math("SUBTRACT", n.noise(pos, 1.1, 5), 0.33), 3.2, True)
        line = lambda at, w: n.math("LESS_THAN", n.math("ABSOLUTE", n.math("SUBTRACT", ax, at)), w)
        if centre == "double":
            col = n.mix(col, rgb("c9a13b"), n.math("MULTIPLY", line(0.16, 0.06), wear))
        elif centre == "dash":
            dash = n.math("LESS_THAN", n.math("FRACT", n.math("DIVIDE", s.outputs[1], 9.0)), 0.36)
            col = n.mix(col, rgb("d6cfae"), n.math("MULTIPLY", n.math("MULTIPLY", line(0.0, 0.07), dash), wear))
        if edge:
            col = n.mix(col, rgb("d9d6cb"), n.math("MULTIPLY", line(width / 2 - 0.55, 0.06), wear))
        n.link(col, n.bsdf.inputs["Base Color"])
        n.link(n.normal_map(n.tex(f["nor"], pos, 3.0, True), 0.6), n.bsdf.inputs["Normal"])
        n.bsdf.inputs["Roughness"].default_value = 0.85
    return m


def near_other_road(name):
    segs = []
    for k, (kind, path) in ROAD_PATHS.items():
        if k != name and kind != "trail":
            segs.append((np.array(path), L.WIDTH[kind] / 2))
    def test(x, y):
        return any((np.min(np.hypot(p[:, 0] - x, p[:, 1] - y)) < w + 1.6) for p, w in segs)
    return test


def _roads(col):
    deck = H["deck"]
    conc = textured("concrete", "concrete_floor_worn_001", 3.0)
    kerb = textured("pavement", "concrete_floor_02", 2.2, "a9a49a", 0.35)
    mats = {"highway": road_material("road_highway", 13.0, "double", True), "street": road_material("road_street", 10.0, "dash", False),
            "lane": road_material("road_lane", 7.5, None, False), "farm": textured("gravel_road", "rocky_trail", 2.4, "8d7a5d", 0.35),
            "trail": None}
    lift = {"highway": 0.24, "street": 0.20, "lane": 0.16, "farm": 0.12}
    steel = flat("steel_grey", "8b9094", 0.45, 0.7)
    for k, (name, (kind, path)) in enumerate(ROAD_PATHS.items()):
        if kind == "trail":
            continue
        w = L.WIDTH[kind] / 2
        up = lift[kind] + 0.002 * (k % 15)
        ribbon("Road_" + name, path, [-w, -w * 0.5, 0, w * 0.5, w], lambda i, x, y: float(sample(deck, x, y)) + up, mats[kind], col)
        # pavements only where people live and shop
        if kind in ("street", "lane") and not name.startswith(("Works", "Garage", "Supply")):
            hit = near_other_road(name)
            ok = lambda x, y: not hit(x, y) and float(sample(H["ground"], x, y)) > float(sample(deck, x, y)) - 0.5
            for s in (-1, 1):
                a, b = s * w, s * (w + 2.0)
                off = [a, a + s * .02, a + s * .035, a + s * .07, a + s * .17, a + s * .185, a + s * .20, b, b]          # a rounded kerb stone, a joint, then the slabs
                z = [0.0, 0.26, 0.30, 0.32, 0.325, 0.312, 0.325, 0.34, -0.3]
                if s < 0:
                    off, z = off[::-1], z[::-1]
                kk = {"n": 0}
                def zz(i, x, y, kk=kk, z=z):
                    v = float(sample(deck, x, y)) + z[kk["n"] % 9]
                    kk["n"] += 1
                    return v
                ribbon(f"Pavement_{name}_{'R' if s > 0 else 'L'}", path, off, zz, kerb, col, ok)
        # bridges appear wherever the ground has dropped away under the road
        gap = [float(sample(deck, *p)) - float(sample(H["ground"], *p)) for p in path]
        run = [i for i, g in enumerate(gap) if g > 1.0]
        if run:
            i0, i1 = max(run[0] - 2, 0), min(run[-1] + 2, len(path) - 1)
            part = path[i0:i1 + 1]
            b = Mesh()
            for s in (-1, 1):
                prev = None
                for i, p in enumerate(part):
                    q0, q1 = part[max(0, i - 1)], part[min(len(part) - 1, i + 1)]
                    ln = math.dist(q0, q1) or 1
                    nx, ny = (q1[1] - q0[1]) / ln * s, -(q1[0] - q0[0]) / ln * s
                    e = (p[0] + nx * (w + 0.45), p[1] + ny * (w + 0.45), float(sample(deck, *p)) + up)
                    if prev:
                        lo = lambda q, d: (q[0], q[1], q[2] + d)
                        b.beam(lo(prev, -0.55), lo(e, -0.55), 0.9, conc, 1.5)
                        b.beam(lo(prev, 0.62), lo(e, 0.62), 0.09, steel, 0.12)
                        b.beam(lo(prev, 1.0), lo(e, 1.0), 0.12, steel)
                    b.box(e[0] - 0.07, e[1] - 0.07, e[2], e[0] + 0.07, e[1] + 0.07, e[2] + 1.05, steel)
                    prev = e
            for i in range(len(part)):
                p, g = part[i], gap[i0 + i]
                if g > 3 and i % 4 == 0:
                    q0, q1 = part[max(0, i - 1)], part[min(len(part) - 1, i + 1)]
                    b.push((p[0], p[1], 0), math.atan2(q1[1] - q0[1], q1[0] - q0[0]))
                    z = float(sample(deck, *p)) + up
                    b.box(-0.7, -w - 0.6, z - 2.2, 0.7, w + 0.6, z - 0.9, conc)
                    for yy in (-w * 0.6, w * 0.6):
                        b.cyl(0, yy, z - g - 3, z - 2.2, 0.75, conc, n=12)
                    b.pop()
            # underside
            ribbon("Bridge_Deck_" + name, part, [-w - 0.4, w + 0.4], lambda i, x, y: float(sample(deck, x, y)) + up - 0.9, conc, col)
            b.finish("Bridge_" + name, col)
    # railway
    ballast = textured("ballast", "gravel_embedded_concrete", 2.0, "6d665e", 0.5)
    ribbon("Rail_Ballast", RAIL_PATH, [-4.6, -3.0, 3.0, 4.6], lambda i, x, y: float(sample(deck, x, y)) + (0.42 if math.dist((x, y), RAIL_PATH[i]) < 3.5 else 0.0), ballast, col)
    rail, wood = flat("rail_steel", "6b5648", 0.4, 0.8), textured("sleeper_wood", "weathered_brown_planks", 1.8, "4a3a2c", 0.4)
    b = Mesh()
    fine = L.spline([L.W(*p) for p in L.RAIL], 1.5)
    for tr in (-1.6, 1.6):
        for i, (p, q) in enumerate(zip(fine, fine[1:])):
            ln = math.dist(p, q)
            dx, dy = (q[0] - p[0]) / ln, (q[1] - p[1]) / ln
            c = (p[0] + dy * tr, p[1] - dx * tr)
            z = float(sample(deck, *p)) + 0.42
            if i % 2 == 0:
                b.push((c[0], c[1], z), math.atan2(dy, dx))
                b.box(-0.12, -1.25, 0.0, 0.12, 1.25, 0.14, wood, "b")
                b.pop()
            if i % 6 == 0 and i + 6 < len(fine):
                r = fine[i + 6]
                z2 = float(sample(deck, *r)) + 0.42
                for g in (-0.72, 0.72):
                    b.beam((c[0] + dy * g, c[1] - dx * g, z + 0.22), (r[0] + dy * (tr + g), r[1] - dx * (tr + g), z2 + 0.22), 0.07, rail, 0.16)
    b.finish("Rail_Tracks", col)


STATE = os.path.join(ROOT, "assets", "state.npz")


def save_state(**extra):
    """The height grids live in Python only, so every Blender run reads them back from here."""
    np.savez(STATE, **{"H_" + k: v for k, v in H.items()}, **extra)


def load_state():
    with np.load(STATE) as z:
        H.update({k[2:]: (z[k] if z[k].ndim else float(z[k])) for k in z.files if k.startswith("H_")})
        return {k: z[k] for k in z.files if not k.startswith("H_")}
