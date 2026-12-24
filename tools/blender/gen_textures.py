"""Our own tiling surfaces and leaf cards. Everything is saved as an image, so Unreal gets the same look."""
import math
import os
import random

import bpy
import numpy as np

from core import TEX_DIR, rgb

N = 1024


def _save(name, a, data=False):
    a = np.clip(a, 0, 1).astype(np.float32)
    if a.shape[-1] == 3:
        a = np.concatenate([a, np.ones(a.shape[:2] + (1,), np.float32)], -1)
    old = bpy.data.images.get(name)
    if old:
        bpy.data.images.remove(old)
    im = bpy.data.images.new(name, a.shape[1], a.shape[0], alpha=True)
    im.alpha_mode = "STRAIGHT"
    if data:
        im.colorspace_settings.name = "Non-Color"
    im.pixels.foreach_set(a.ravel())
    im.filepath_raw, im.file_format = os.path.join(TEX_DIR, name + ".png"), "PNG"
    im.save()
    bpy.data.images.remove(im)


def _tile_noise(sx, sy, seed, octaves=5):
    """Seamless noise: random waves that all fit the tile a whole number of times."""
    rs = np.random.RandomState(seed)
    F = np.fft.rfft2(rs.normal(size=(N, N)))
    fy, fx = np.fft.fftfreq(N)[:, None] * N, np.fft.rfftfreq(N)[None] * N
    r = np.sqrt((fx / sx) ** 2 + (fy / sy) ** 2)
    out = np.fft.irfft2(F / (1 + r) ** 1.6, s=(N, N))
    return (out - out.mean()) / out.std()


def _normal(h, px):
    """Height in metres to an OpenGL normal map; px is metres per pixel."""
    gx, gy = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) / (2 * px), (np.roll(h, -1, 0) - np.roll(h, 1, 0)) / (2 * px)
    n = np.stack([-gx, -gy, np.ones_like(h)], -1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    return n * 0.5 + 0.5


def _grey(v):
    return np.repeat(np.clip(v, 0, 1)[..., None], 3, -1)


def surfaces():
    os.makedirs(TEX_DIR, exist_ok=True)
    m = 2.56 / N
    y, x = np.mgrid[0:N, 0:N] / N
    rs = np.random.RandomState(4)
    # weatherboard: 16 boards of 16 cm, each lapping over the one below
    f = (y * 16) % 1
    b = (y * 16).astype(int) % 16
    joint = np.minimum.reduce([np.abs(((x - o) + 0.5) % 1 - 0.5) for o in (0, 0.5)][:1])
    off = rs.rand(16)[b]
    joint = np.abs(((x - off) + 0.5) % 1 - 0.5)
    grain, blot = _tile_noise(6, 150, 1), _tile_noise(5, 5, 2)
    h = 0.016 * (1 - f) + 0.0006 * grain - 0.004 * (joint < 0.0016)
    tone = 0.80 + rs.uniform(-0.05, 0.05, 16)[b] + 0.022 * grain + 0.03 * blot
    tone *= np.where(f > 0.93, 0.50 + 0.5 * (1 - f) / 0.07, 1) * np.where(joint < 0.0016, 0.55, 1)
    _save("gen_siding_diff", _grey(tone)); _save("gen_siding_nor", _normal(h, m), True)
    # board and batten: 8 boards of 32 cm with a 5 cm strip over each joint
    g = (x * 8) % 1
    bat = np.minimum(g, 1 - g) < 0.08
    grain = _tile_noise(150, 6, 3)
    tone = 0.80 + rs.uniform(-0.05, 0.05, 8)[(x * 8).astype(int) % 8] + 0.025 * grain + 0.03 * blot
    tone *= np.where((np.minimum(g, 1 - g) >= 0.08) & (np.minimum(g, 1 - g) < 0.10), 0.62, 1)
    _save("gen_batten_diff", _grey(tone)); _save("gen_batten_nor", _normal(0.022 * bat + 0.0006 * grain, m), True)
    # asphalt shingles: 16 courses of 16 cm, tabs 32 cm
    c = (y * 16).astype(int) % 16
    u = (x * 8 + (c % 2) * 0.5 + rs.uniform(-0.06, 0.06, 16)[c]) % 8
    t = u.astype(int) % 8
    fu, fy_ = u % 1, (y * 16) % 1
    grit = rs.normal(size=(N, N))
    v = rs.uniform(0.76, 0.98, (16, 8))[c, t] + 0.05 * grit + 0.05 * blot
    gap = (np.minimum(fu, 1 - fu) < 0.018)
    v *= np.where(gap, 0.4, 1) * np.where(fy_ > 0.90, 0.55 + 4.5 * (1 - fy_), 1)
    h = 0.013 * (1 - fy_) + 0.003 * rs.rand(16, 8)[c, t] - 0.006 * gap + 0.0005 * grit
    _save("gen_shingle_diff", _grey(v * 0.85)); _save("gen_shingle_nor", _normal(h, m), True)
    # corrugated sheet: 32 ribs, sheets 85 cm wide, rust runs
    w = np.sin(x * 32 * 2 * np.pi)
    seam = np.abs(((x * 3) % 1) - 0.5) > 0.493
    rust = np.clip(_tile_noise(30, 2.5, 7) - 1.1, 0, 1.4)[..., None]
    base = _grey(0.78 + 0.03 * w + 0.03 * blot) * np.where(seam, 0.55, 1)[..., None]
    _save("gen_metal_diff", base * (1 - rust * 0.6) + np.array([0.42, 0.22, 0.11]) * rust * 0.6)
    _save("gen_metal_nor", _normal(0.007 * w + 0.004 * seam, m), True)
    # brick: 32 courses of 8 cm, bricks 21.3 cm
    c = (y * 32).astype(int) % 32
    u = (x * 12 + (c % 2) * 0.5) % 12
    t, fu, fy_ = u.astype(int) % 12, u % 1, (y * 32) % 1
    mort = (np.minimum(fu, 1 - fu) < 0.024) | (np.minimum(fy_, 1 - fy_) < 0.065)
    k = rs.uniform(0.62, 1.05, (32, 12))[c, t]
    warm = rs.uniform(-0.05, 0.06, (32, 12))[c, t]
    br = np.stack([0.80 * k + warm, 0.80 * k, 0.80 * k - warm], -1) + (0.03 * grit + 0.03 * blot)[..., None]
    _save("gen_brick_diff", np.where(mort[..., None], 0.86 + 0.03 * grit[..., None], br))
    _save("gen_brick_nor", _normal(-0.008 * mort + 0.0012 * blot + 0.0006 * grit + 0.003 * k, m), True)


# ------------------------------------------------------------------ leaf cards
class _Card:
    """Draws thousands of small leaves into one mesh, then photographs it from above."""

    def __init__(self):
        self.v, self.f, self.c = [], [], []

    def leaf(self, x, y, a, ln, wd, z, col, shape):
        ca, sa = math.cos(a), math.sin(a)
        i = len(self.v)
        for u, w in shape:
            self.v.append((x + ca * u * ln - sa * w * wd, y + sa * u * ln + ca * w * wd, z))
            self.c.append(col)
        self.f.append(tuple(range(i, i + len(shape))))

    def photo(self, name):
        sc = bpy.data.scenes.new("Card")
        me = bpy.data.meshes.new("card")
        me.from_pydata(self.v, [], self.f)
        at = me.color_attributes.new("c", "FLOAT_COLOR", "POINT")
        at.data.foreach_set("color", np.array([tuple(c) + (1.0,) for c in self.c], np.float32).ravel())
        mt = bpy.data.materials.new("card")
        mt.use_nodes = True
        nt = mt.node_tree
        nt.nodes.clear()
        o, e, a = nt.nodes.new("ShaderNodeOutputMaterial"), nt.nodes.new("ShaderNodeEmission"), nt.nodes.new("ShaderNodeAttribute")
        a.attribute_name = "c"
        nt.links.new(a.outputs["Color"], e.inputs[0])
        nt.links.new(e.outputs[0], o.inputs[0])
        me.materials.append(mt)
        ob = bpy.data.objects.new("card", me)
        sc.collection.objects.link(ob)
        cd = bpy.data.cameras.new("card")
        cd.type, cd.ortho_scale = "ORTHO", 1.0
        cam = bpy.data.objects.new("cardcam", cd)
        cam.location = (0.0, 0.5, 5)
        sc.collection.objects.link(cam)
        sc.camera = cam
        sc.render.engine = "BLENDER_EEVEE"
        sc.eevee.taa_render_samples = 16
        sc.render.film_transparent = True
        sc.view_settings.view_transform = "Standard"
        sc.render.resolution_x = sc.render.resolution_y = N
        sc.render.image_settings.file_format, sc.render.image_settings.color_mode = "PNG", "RGBA"
        path = sc.render.filepath = os.path.join(TEX_DIR, name + ".png")
        bpy.ops.render.render(write_still=True, scene=sc.name)
        im = bpy.data.images.load(path)
        px = np.empty(N * N * 4, np.float32)
        im.pixels.foreach_get(px)
        bpy.data.images.remove(im)
        px = px.reshape(N, N, 4)
        full = px[..., 3] > 0.6
        rgb_, known = np.where(full[..., None], px[..., :3], 0), full.copy()
        for step in [1] * 12 + [4] * 12 + [16] * 40:        # bleed colour outwards so edges never turn black
            for ax, d in ((0, step), (0, -step), (1, step), (1, -step)):
                k2, c2 = np.roll(known, d, ax), np.roll(rgb_, d, ax)
                new = k2 & ~known
                rgb_[new] = c2[new]
                known |= new
        cover = px[..., 3].mean()
        _save(name, np.concatenate([rgb_, px[..., 3:]], -1))
        for d, r in ((sc, bpy.data.scenes), (ob, bpy.data.objects), (cam, bpy.data.objects), (me, bpy.data.meshes), (mt, bpy.data.materials)):
            r.remove(d)
        print(name, "cover", round(float(cover), 2))


NEEDLE = [(0, -0.5), (0.7, -0.4), (1, 0), (0.7, 0.4), (0, 0.5)]
OVAL = [(0, 0), (0.18, -0.34), (0.45, -0.5), (0.75, -0.32), (1, 0), (0.75, 0.32), (0.45, 0.5), (0.18, 0.34)]
_L = [(0, 0), (0.10, -0.10), (0.17, -0.30), (0.26, -0.33), (0.32, -0.19), (0.38, -0.42), (0.47, -0.50), (0.54, -0.44), (0.55, -0.24), (0.64, -0.40), (0.74, -0.38), (0.77, -0.20), (0.87, -0.22), (0.95, -0.12), (1, 0)]
LOBED = _L + [(u, -w) for u, w in _L[-2:0:-1]]
RIB = [(0, -0.5), (1, -0.1), (1, 0.1), (0, 0.5)]


def _lerp(a, b, t):
    return tuple(x + (y - x) * t for x, y in zip(rgb(a)[:3], rgb(b)[:3]))


def conifer(name, seed):
    R, c = random.Random(seed), _Card()
    bark = _lerp("4a3826", "5c4630", 0.5)

    def twig(x, y, a, ln, z, w):
        c.leaf(x, y, a, ln, w, z, bark, RIB)
        s = 0.0
        while s < ln:
            for sd in (-1, 1):
                t = s / ln
                k = R.uniform(0.75, 1.1) * (1 - 0.35 * t)
                c.leaf(x + math.cos(a) * s, y + math.sin(a) * s, a + sd * R.uniform(0.45, 0.95), 0.021 * k, 0.0026, z + R.uniform(-0.01, 0.02),
                       _lerp("22361c", "6d8c4a", min(1, 0.15 + 0.75 * t * R.uniform(0.5, 1.2))), NEEDLE)
            s += 0.0036
        c.leaf(x + math.cos(a) * ln, y + math.sin(a) * ln, a, 0.020, 0.0028, z + 0.02, _lerp("6d8c4a", "9ab565", R.random()), NEEDLE)

    twig(0, 0.0, math.pi / 2, 0.96, 0.03, 0.016)
    y, sd = 0.03, 1
    while y < 0.93:
        ln = 0.44 * (1 - y) ** 0.62 * min(1, 0.55 + y * 2.2) * R.uniform(0.82, 1.08)
        a = math.pi / 2 - sd * R.uniform(0.86, 1.05)
        z = R.uniform(0, 0.02)
        twig(0, y, a, ln, z, 0.008)
        s, q = 0.10, sd
        while s < ln * 0.82:
            twig(math.cos(a) * s, y + math.sin(a) * s, a + q * R.uniform(0.6, 0.85), (ln - s) * R.uniform(0.40, 0.62), z - 0.01, 0.005)
            s, q = s + R.uniform(0.022, 0.034), -q
        y, sd = y + R.uniform(0.017, 0.027), -sd
    c.photo(name)


def sprig(name, seed, shape, dark, light, size=0.13, count=5, aspect=0.62, bloom=0):
    R, c = random.Random(seed), _Card()
    bark = _lerp("4c3b28", "6b563c", 0.5)

    def grow(x, y, a, ln, depth, z):
        c.leaf(x, y, a, ln, 0.012 if depth else 0.02, z, bark, RIB)
        n = max(3, int(ln / 0.042))
        for i in range(n):
            t = (i + 0.6) / n
            px, py = x + math.cos(a) * ln * t, y + math.sin(a) * ln * t
            sd = 1 if i % 2 else -1
            b = a + sd * R.uniform(0.5, 1.2)
            s = size * R.uniform(0.7, 1.15)
            zz = z + R.uniform(0.0, 0.08)
            col = _lerp(dark, light, R.random() ** 1.3)
            c.leaf(px, py, b, s, s * aspect, zz, col, shape)
            c.leaf(px, py, b, s * 0.93, s * 0.035, zz + 0.001, tuple(min(1, k * 1.5 + 0.015) for k in col), RIB)
            half = [(u, w) for u, w in shape if w <= 0]                     # one half slightly darker: the fold of the leaf
            c.leaf(px, py, b, s, s * aspect, zz + 0.0005, tuple(k * 0.80 for k in col), half)
        s = size
        col = _lerp(dark, light, R.random())
        c.leaf(x + math.cos(a) * ln, y + math.sin(a) * ln, a, s, s * aspect, z + 0.05, col, shape)

    grow(0, 0.02, math.pi / 2, 0.78, 0, 0)
    for i in range(count * 2):
        y = 0.10 + 0.62 * i / (count * 2)
        sd = 1 if i % 2 else -1
        grow(0, y, math.pi / 2 - sd * R.uniform(0.6, 1.05), 0.34 * R.uniform(0.75, 1.1) * (1 - 0.45 * y), 1, R.uniform(-0.05, 0.03))
    for _ in range(bloom):                                           # five-petal flowers sitting on top of the leaves
        y, w = R.uniform(0.12, 0.92), R.uniform(0.022, 0.034)
        x, z = R.uniform(-1, 1) * 0.36 * math.sin(math.pi * min(1, y + 0.12)) ** 0.7, R.uniform(0.2, 0.4)
        turn, col = R.random() * 6.28, _lerp("e39aae", "fdf0f0", R.random() ** 0.6)
        for k in range(5):
            c.leaf(x, y, turn + k * 1.2566, w, w * 0.92, z + k * 1e-4, tuple(q * R.uniform(0.9, 1.0) for q in col), OVAL)
        c.leaf(x - w * 0.15, y, 0, w * 0.3, w * 0.3, z + 0.001, _lerp("c98f2e", "e8c65a", R.random()), OVAL)
    c.photo(name)


def fern(name, seed):
    R, c = random.Random(seed), _Card()
    c.leaf(0, 0, math.pi / 2, 0.98, 0.012, 0, _lerp("5d6b35", "7a8445", 0.5), RIB)
    y = 0.08
    while y < 0.97:
        ln = 0.40 * math.sin(math.pi * min(1, 0.12 + y * 0.92)) ** 0.8
        for sd in (-1, 1):
            a = math.pi / 2 - sd * (1.25 - 0.35 * y)
            s = 0.02
            while s < ln:
                for q in (-1, 1):
                    k = 0.055 * (1 - s / (ln * 1.12))
                    c.leaf(sd * 0 + math.cos(a) * s, y + math.sin(a) * s, a + q * 1.05, k, k * 0.36, R.uniform(0, 0.02), _lerp("2f4a1e", "7f9c46", R.random()), OVAL)
                s += 0.0165
        y += 0.040
    c.photo(name)


def leaf_cards():
    conifer("card_conifer", 1)
    sprig("card_oak", 2, LOBED, "2c4418", "7f9a45", 0.118, 8, 0.74)
    sprig("card_leaf", 3, OVAL, "33501d", "8dab4c", 0.092, 8, 0.6)
    fern("card_fern", 4)
    sprig("card_blossom", 5, OVAL, "4a6b2c", "a3bd62", 0.06, 8, 0.6, bloom=230)
