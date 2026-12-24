"""Shared tools for building Pinehollow: mesh builder, materials, noise and scattering."""
import functools
import inspect
import json
import math
import os
import random
import urllib.request

import bpy
import numpy as np
from mathutils import Matrix, Vector

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TEX_DIR = os.path.join(ROOT, "assets", "textures")


# ---------------------------------------------------------------- collections
def collection(name, parent=None, clear=False, hidden=False):
    col = bpy.data.collections.get(name)
    if col is None:
        col = bpy.data.collections.new(name)
        (parent or bpy.context.scene.collection).children.link(col)
    if clear:
        obs = list(col.objects)
        data = {ob.data for ob in obs if ob.type == "MESH"}
        bpy.data.batch_remove(obs)                                 # one by one takes minutes with 50,000 objects
        bpy.data.batch_remove([d for d in data if d.users == 0])
    if hidden:
        def walk(lc):
            if lc.collection == col:
                lc.exclude = True
            for c in lc.children:
                walk(c)
        walk(bpy.context.view_layer.layer_collection)
    return col


# ------------------------------------------------------------------ materials
def _fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "game-asset-script"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def texture_files(asset, res="1k"):
    """Download a CC0 Poly Haven texture set once, then reuse it from disk."""
    os.makedirs(TEX_DIR, exist_ok=True)
    out, info = {}, None
    for key, names in (("diff", ("Diffuse", "diff", "col_1", "Color")), ("nor", ("nor_gl",)), ("rough", ("Rough",))):
        path = os.path.join(TEX_DIR, f"{asset}_{key}_{res}.jpg")
        if not os.path.exists(path):
            info = info or json.loads(_fetch(f"https://api.polyhaven.com/files/{asset}"))
            src = next((info[n] for n in names if n in info), None)
            if src is None:
                continue
            data = _fetch(src[res]["jpg"]["url"])
            with open(path, "wb") as f:
                f.write(data)
        out[key] = path
    return out


def _image(path, data):
    im = bpy.data.images.load(path, check_existing=True)
    if data:
        im.colorspace_settings.name = "Non-Color"
    return im


_MEANS = {}


def _mean(path):
    """Average linear colour of an image."""
    if path not in _MEANS:
        im = _image(path, False)
        px = np.empty(len(im.pixels), dtype=np.float32)
        im.pixels.foreach_get(px)
        c = px.reshape(-1, im.channels)[::37, :3]
        _MEANS[path] = tuple(np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4).mean(0))
    return _MEANS[path]


class Nodes:
    """Small helper so node code stays readable. Looks nodes up by type, never by name."""

    def __init__(self, mat):
        mat.use_nodes = True
        self.nt = mat.node_tree
        self.bsdf = next(n for n in self.nt.nodes if n.type == "BSDF_PRINCIPLED")

    def new(self, kind, **props):
        n = self.nt.nodes.new(kind)
        for k, v in props.items():
            setattr(n, k, v)
        return n

    def link(self, a, b):
        self.nt.links.new(a, b)

    def value(self, sock, v):
        if hasattr(v, "is_output"):
            self.link(v, sock)
        else:
            sock.default_value = v

    def mix(self, a, b, fac, mode="MIX"):
        n = self.new("ShaderNodeMix", data_type="RGBA", blend_type=mode)
        self.value(n.inputs[0], fac)
        self.value(n.inputs[6], a)
        self.value(n.inputs[7], b)
        return n.outputs[2]

    def math(self, op, a, b=0.0, clamp=False):
        n = self.new("ShaderNodeMath", operation=op, use_clamp=clamp)
        self.value(n.inputs[0], a)
        self.value(n.inputs[1], b)
        return n.outputs[0]

    def noise(self, vec, scale, detail=3.0):
        n = self.new("ShaderNodeTexNoise")
        self.link(vec, n.inputs["Vector"])
        n.inputs["Scale"].default_value = scale
        n.inputs["Detail"].default_value = detail
        return n.outputs[0]

    def tex(self, path, vec, size, data=False):
        m = self.new("ShaderNodeMapping")
        self.link(vec, m.inputs["Vector"])
        m.inputs["Scale"].default_value = (1 / size,) * 3
        t = self.new("ShaderNodeTexImage", image=_image(path, data))
        self.link(m.outputs[0], t.inputs[0])
        return t.outputs[0]

    def tint(self, path, vec, size, colour, amount=1.0):
        """Texture pushed towards a colour by multiplying, so all of its detail survives."""
        want, mean = rgb(colour), _mean(path)
        k = tuple(1 + (want[i] / max(mean[i], 0.01) - 1) * amount for i in range(3)) + (1.0,)
        return self.mix(self.tex(path, vec, size), k, 1.0, "MULTIPLY")

    def normal_map(self, col, strength):
        n = self.new("ShaderNodeNormalMap")
        n.inputs["Strength"].default_value = strength
        self.link(col, n.inputs["Color"])
        return n.outputs[0]

    def bump(self, height, strength, dist=0.02):
        n = self.new("ShaderNodeBump")
        n.inputs["Strength"].default_value = strength
        n.inputs["Distance"].default_value = dist
        self.link(height, n.inputs["Height"])
        return n.outputs[0]


def _new_mat(name):
    old = bpy.data.materials.get(name)
    if old:
        return old, False
    return bpy.data.materials.new(name), True


def rgb(h):
    """Hex colour to linear RGBA."""
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c) + (1.0,)


def recipe(make):
    """Writes the call that made a material onto it, so Unreal can build the same one (see export.py)."""
    sig = inspect.signature(make)

    @functools.wraps(make)
    def wrapped(*a, **k):
        m = make(*a, **k)
        call = sig.bind(*a, **k)
        call.apply_defaults()
        m["ue"] = json.dumps(dict(call.arguments, make=make.__name__))
        return m
    return wrapped


@recipe
def flat(name, colour, rough=0.6, metal=0.0, emit=0.0, wear=0.12):
    """Painted surface with soft large-scale wear so it never reads as one flat colour."""
    m, fresh = _new_mat(name)
    if fresh:
        n = Nodes(m)
        geo = n.new("ShaderNodeTexCoord")
        c = rgb(colour)
        dark = tuple(x * (1 - wear * 2.2) for x in c[:3]) + (1.0,)
        n.link(n.mix(dark, c, n.math("MULTIPLY", n.noise(geo.outputs["Object"], 0.9, 6), 1.7, True)), n.bsdf.inputs["Base Color"])
        n.bsdf.inputs["Roughness"].default_value = rough
        n.bsdf.inputs["Metallic"].default_value = metal
        if emit:
            n.bsdf.inputs["Emission Color"].default_value = c
            n.bsdf.inputs["Emission Strength"].default_value = emit
        m.diffuse_color = c
    return m


@recipe
def textured(name, asset, size, tint=None, tint_amount=0.6, normal=0.8, rough_mul=1.0, metal=0.0, random_tint=0.0):
    m, fresh = _new_mat(name)
    if fresh:
        f = texture_files(asset)
        n = Nodes(m)
        uv = n.new("ShaderNodeTexCoord").outputs["UV"]
        col = n.tint(f["diff"], uv, size, tint, min(1.0, tint_amount + 0.3)) if tint else n.tex(f["diff"], uv, size)
        obj = n.new("ShaderNodeTexCoord").outputs["Object"]
        col = n.mix(col, n.mix((0.55, 0.55, 0.55, 1), (1.1, 1.1, 1.1, 1), n.noise(obj, 0.25, 5)), 0.55, "MULTIPLY")
        if random_tint:
            rnd = n.new("ShaderNodeObjectInfo").outputs["Random"]
            hs = n.new("ShaderNodeHueSaturation")
            n.link(col, hs.inputs["Color"])
            n.link(n.math("ADD", n.math("MULTIPLY", rnd, random_tint), 1 - random_tint / 2), hs.inputs["Value"])
            col = hs.outputs[0]
        n.link(col, n.bsdf.inputs["Base Color"])
        if "nor" in f:
            n.link(n.normal_map(n.tex(f["nor"], uv, size, True), normal), n.bsdf.inputs["Normal"])
        if "rough" in f:
            n.link(n.math("MULTIPLY", n.tex(f["rough"], uv, size, True), rough_mul, True), n.bsdf.inputs["Roughness"])
        n.bsdf.inputs["Metallic"].default_value = metal
        m.diffuse_color = rgb(tint) if tint else (0.4, 0.38, 0.34, 1)
    return m


@recipe
def painted(name, colour, kind="siding", rough=0.6, normal=1.0, size=2.56, metal=0.0):
    """Our own tiling surfaces (siding, shingles, metal sheet) from gen_textures.py, tinted to any colour."""
    m, fresh = _new_mat(name)
    if fresh:
        n = Nodes(m)
        uv = n.new("ShaderNodeTexCoord").outputs["UV"]
        base = os.path.join(TEX_DIR, "gen_" + kind)
        obj = n.new("ShaderNodeTexCoord").outputs["Object"]
        col = n.tint(base + "_diff.png", uv, size, colour)
        col = n.mix(col, n.mix((0.66, 0.64, 0.60, 1), (1.08, 1.08, 1.08, 1), n.math("MULTIPLY", n.noise(obj, 0.55, 6), 1.6, True)), 0.75, "MULTIPLY")
        n.link(col, n.bsdf.inputs["Base Color"])
        n.link(n.normal_map(n.tex(base + "_nor.png", uv, size, True), normal), n.bsdf.inputs["Normal"])
        n.bsdf.inputs["Roughness"].default_value = rough
        n.bsdf.inputs["Metallic"].default_value = metal
        m.diffuse_color = rgb(colour)
    return m


def siding(name, colour, vertical=False):
    return painted(name, colour, "batten" if vertical else "siding")


@recipe
def cards(name, image, colour, hue=0.05, val=0.4, translucent=0.35, amount=0.9, cut_at=0.4):
    """Leaf cards: a picture with cut-out alpha, darker inside the crown (colour attribute 'shade')."""
    m, fresh = _new_mat(name)
    if fresh:
        n = Nodes(m)
        path = os.path.join(TEX_DIR, image)
        uv = n.new("ShaderNodeTexCoord").outputs["UV"]
        t = n.new("ShaderNodeTexImage", image=_image(path, False))
        n.link(uv, t.inputs[0])
        want, mean = rgb(colour), _mean(path)
        k = tuple(1 + (want[i] / max(mean[i], 0.004) - 1) * amount for i in range(3)) + (1.0,)
        col = n.mix(t.outputs[0], k, 1.0, "MULTIPLY")
        col = n.mix(col, n.new("ShaderNodeAttribute", attribute_name="shade").outputs["Color"], 1.0, "MULTIPLY")
        rnd = n.new("ShaderNodeObjectInfo").outputs["Random"]
        hs = n.new("ShaderNodeHueSaturation")
        n.link(col, hs.inputs["Color"])
        n.link(n.math("ADD", n.math("MULTIPLY", rnd, hue), 0.5 - hue / 2), hs.inputs["Hue"])
        n.link(n.math("ADD", n.math("MULTIPLY", n.math("FRACT", n.math("MULTIPLY", rnd, 7.13)), val), 1 - val / 2), hs.inputs["Value"])
        n.link(hs.outputs[0], n.bsdf.inputs["Base Color"])
        n.bsdf.inputs["Roughness"].default_value = 0.8
        n.bsdf.inputs["Specular IOR Level"].default_value = 0.08
        tr, mx = n.new("ShaderNodeBsdfTranslucent"), n.new("ShaderNodeMixShader")
        n.link(hs.outputs[0], tr.inputs[0])
        mx.inputs[0].default_value = translucent
        n.link(n.bsdf.outputs[0], mx.inputs[1])
        n.link(tr.outputs[0], mx.inputs[2])
        hole, cut = n.new("ShaderNodeBsdfTransparent"), n.new("ShaderNodeMixShader")
        n.link(n.math("GREATER_THAN", t.outputs[1], cut_at), cut.inputs[0])
        n.link(hole.outputs[0], cut.inputs[1])
        n.link(mx.outputs[0], cut.inputs[2])
        n.link(cut.outputs[0], next(x for x in n.nt.nodes if x.type == "OUTPUT_MATERIAL").inputs[0])
        m.diffuse_color = rgb(colour)
    return m


@recipe
def foliage(name, dark, light, hue=0.05, val=0.45, translucent=0.25):
    """Leaves: darker inside, lighter at the tips (UV x), and every plant a little different."""
    m, fresh = _new_mat(name)
    if fresh:
        n = Nodes(m)
        sep = n.new("ShaderNodeSeparateXYZ")
        n.link(n.new("ShaderNodeTexCoord").outputs["UV"], sep.inputs[0])
        col = n.mix(rgb(dark), rgb(light), sep.outputs[0])
        rnd = n.new("ShaderNodeObjectInfo").outputs["Random"]
        hs = n.new("ShaderNodeHueSaturation")
        n.link(col, hs.inputs["Color"])
        n.link(n.math("ADD", n.math("MULTIPLY", rnd, hue), 0.5 - hue / 2), hs.inputs["Hue"])
        n.link(n.math("ADD", n.math("MULTIPLY", n.math("FRACT", n.math("MULTIPLY", rnd, 7.13)), val), 1 - val / 2), hs.inputs["Value"])
        n.link(hs.outputs[0], n.bsdf.inputs["Base Color"])
        n.bsdf.inputs["Roughness"].default_value = 0.75
        n.bsdf.inputs["Specular IOR Level"].default_value = 0.2
        if translucent:
            tr = n.new("ShaderNodeBsdfTranslucent")
            n.link(hs.outputs[0], tr.inputs[0])
            mx = n.new("ShaderNodeMixShader")
            mx.inputs[0].default_value = translucent
            out = next(x for x in n.nt.nodes if x.type == "OUTPUT_MATERIAL")
            n.link(n.bsdf.outputs[0], mx.inputs[1])
            n.link(tr.outputs[0], mx.inputs[2])
            n.link(mx.outputs[0], out.inputs[0])
        m.diffuse_color = rgb(light)
    return m


@recipe
def lens(name, colour):
    """Lamps, grilles, plates and mirrors. Unreal draws them with real depth (M_Detail); Blender only shows their colour."""
    m, fresh = _new_mat(name)
    if fresh:
        n = Nodes(m)
        n.bsdf.inputs["Base Color"].default_value = m.diffuse_color = rgb(colour)
        n.bsdf.inputs["Roughness"].default_value = 0.1
    return m


@recipe
def glass(name="glass", lit=False):
    m, fresh = _new_mat(name)
    if fresh:
        n = Nodes(m)
        n.bsdf.inputs["Base Color"].default_value = rgb("ffcf8a") if lit else rgb("26323a")
        n.bsdf.inputs["Roughness"].default_value = 0.08
        n.bsdf.inputs["Specular IOR Level"].default_value = 0.8
        if not lit:
            n.bsdf.inputs["Alpha"].default_value = 0.45
            m.surface_render_method = "BLENDED"
        if lit:
            n.bsdf.inputs["Emission Color"].default_value = rgb("ffb866")
            n.bsdf.inputs["Emission Strength"].default_value = 2.2
        m.diffuse_color = n.bsdf.inputs["Base Color"].default_value
    return m


# --------------------------------------------------------------- mesh builder
FACING = {"S": (0, -1), "N": (0, 1), "E": (1, 0), "W": (-1, 0)}


class Mesh:
    """Collects boxes, roofs, beams and so on into one mesh. UVs are in metres."""

    def __init__(self, seed=0):
        self.v, self.f, self.m, self.uv, self.mats = [], [], [], [], []
        self.rnd = random.Random(seed)
        self.stack = [Matrix.Identity(4)]

    # transforms
    def push(self, loc=(0, 0, 0), rot=0.0, scale=1.0):
        self.stack.append(self.stack[-1] @ Matrix.Translation(loc) @ Matrix.Rotation(rot, 4, "Z") @ Matrix.Scale(scale, 4))

    def pop(self):
        self.stack.pop()

    def slot(self, mat):
        if mat not in self.mats:
            self.mats.append(mat)
        return self.mats.index(mat)

    def poly(self, pts, mat, uv=None):
        M = self.stack[-1]
        p = [M @ Vector(q) for q in pts]
        i = len(self.v)
        self.v.extend(p)
        self.f.append(tuple(range(i, i + len(p))))
        self.m.append(self.slot(mat))
        if uv is None:
            loc = [Vector(q) for q in pts]
            nr = (loc[1] - loc[0]).cross(loc[2] - loc[1])
            a = (abs(nr.x), abs(nr.y), abs(nr.z))
            if a[2] > 0.95 * nr.length:
                uv = [(q.x, q.y) for q in loc]
            elif a[0] > a[1]:
                s = 1 / max(math.sqrt(max(1e-6, 1 - (a[2] / max(nr.length, 1e-9)) ** 2)), 0.2)
                uv = [(q.y, q.z * s) for q in loc]
            else:
                s = 1 / max(math.sqrt(max(1e-6, 1 - (a[2] / max(nr.length, 1e-9)) ** 2)), 0.2)
                uv = [(q.x, q.z * s) for q in loc]
        self.uv.extend(uv)

    def hexa(self, c, mat, skip=""):
        """Box from 8 corners: 0-3 bottom (counter-clockwise from above), 4-7 top."""
        faces = {"b": (3, 2, 1, 0), "t": (4, 5, 6, 7), "s": (0, 1, 5, 4), "e": (1, 2, 6, 5), "n": (2, 3, 7, 6), "w": (3, 0, 4, 7)}
        for k, ix in faces.items():
            if k not in skip:
                self.poly([c[i] for i in ix], mat)

    def box(self, x0, y0, z0, x1, y1, z1, mat, skip=""):
        self.hexa([(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0), (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)], mat, skip)

    def cbox(self, x, y, z, w, d, h, mat, skip=""):
        self.box(x - w / 2, y - d / 2, z, x + w / 2, y + d / 2, z + h, mat, skip)

    def beam(self, a, b, w, mat, h=None):
        a, b = Vector(a), Vector(b)
        d = b - a
        if d.length < 1e-5:
            return
        d.normalize()
        side = d.cross(Vector((0, 0, 1)))
        side = side.normalized() if side.length > 1e-3 else Vector((1, 0, 0))
        up = side.cross(d).normalized()
        s, u = side * w / 2, up * (h or w) / 2
        c = [a - s - u, a + s - u, b + s - u, b - s - u, a - s + u, a + s + u, b + s + u, b - s + u]
        self.hexa(c, mat)

    def cyl(self, x, y, z0, z1, r0, mat, r1=None, n=10, cap=True):
        r1 = r0 if r1 is None else r1
        a = [2 * math.pi * i / n for i in range(n + 1)]
        for i in range(n):
            p = [(x + r0 * math.cos(a[i]), y + r0 * math.sin(a[i]), z0), (x + r0 * math.cos(a[i + 1]), y + r0 * math.sin(a[i + 1]), z0),
                 (x + r1 * math.cos(a[i + 1]), y + r1 * math.sin(a[i + 1]), z1), (x + r1 * math.cos(a[i]), y + r1 * math.sin(a[i]), z1)]
            L = 2 * math.pi * max(r0, r1) / n
            uv = [(i * L, z0), ((i + 1) * L, z0), ((i + 1) * L, z1), (i * L, z1)]
            if r1 < 1e-4:
                self.poly(p[:3], mat, uv[:3])
            else:
                self.poly(p, mat, uv)
        if cap and r1 > 1e-4:
            self.poly([(x + r1 * math.cos(t), y + r1 * math.sin(t), z1) for t in a[:-1]], mat)

    def tube(self, a, b, r, mat, n=6):
        """Round bar between two points."""
        a, b = Vector(a), Vector(b)
        d = (b - a).normalized()
        s = d.cross(Vector((0, 0, 1)))
        s = s.normalized() if s.length > 1e-3 else Vector((1, 0, 0))
        u = s.cross(d)
        ring = [(s * math.cos(t) + u * math.sin(t)) * r for t in [2 * math.pi * i / n for i in range(n)]]
        for i in range(n):
            j = (i + 1) % n
            self.poly([a + ring[j], a + ring[i], b + ring[i], b + ring[j]], mat)

    # walls: u runs along the wall, z is up, d is out of the wall
    def wall(self, side, plane):
        nx, ny = FACING[side]
        n = Vector((nx, ny, 0))
        u = Vector((0, 0, 1)).cross(n)
        return lambda uu, z, d=0.0: tuple(u * uu + n * (plane + d) + Vector((0, 0, z)))

    def wbox(self, W, u0, z0, u1, z1, d0, d1, mat, skip=""):
        c = [W(u0, z0, d1), W(u1, z0, d1), W(u1, z0, d0), W(u0, z0, d0), W(u0, z1, d1), W(u1, z1, d1), W(u1, z1, d0), W(u0, z1, d0)]
        self.hexa(c, mat, skip)

    def window(self, W, u, z, w, h, trim, pane, bars=(1, 1), shutters=None, sill=True, t=0.09):
        self.wbox(W, u - w / 2, z, u + w / 2, z + h, 0.0, 0.025, pane, "n")
        for a, b, c, d in ((u - w / 2 - t, z - t, u - w / 2, z + h + t), (u + w / 2, z - t, u + w / 2 + t, z + h + t),
                           (u - w / 2, z + h, u + w / 2, z + h + t), (u - w / 2, z - t, u + w / 2, z)):
            self.wbox(W, a, b, c, d, 0, 0.07, trim, "n")
        for i in range(bars[0]):
            x = u - w / 2 + w * (i + 1) / (bars[0] + 1)
            self.wbox(W, x - 0.02, z, x + 0.02, z + h, 0.02, 0.05, trim, "n")
        for i in range(bars[1]):
            y = z + h * (i + 1) / (bars[1] + 1)
            self.wbox(W, u - w / 2, y - 0.02, u + w / 2, y + 0.02, 0.02, 0.055, trim, "n")
        if sill:
            self.wbox(W, u - w / 2 - t - 0.04, z - t - 0.05, u + w / 2 + t + 0.04, z - t, 0, 0.14, trim, "n")
            self.wbox(W, u - w / 2 - t - 0.03, z + h + t, u + w / 2 + t + 0.03, z + h + t + 0.06, 0, 0.12, trim, "n")
        if shutters:
            for s in (-1, 1):
                c = u + s * (w / 2 + t + 0.22)
                self.wbox(W, c - 0.18, z - 0.05, c + 0.18, z + h + 0.05, 0, 0.05, shutters, "n")

    def door(self, W, u, z, w, h, trim, leaf, pane=None, metal=None):
        self.wbox(W, u - w / 2, z, u + w / 2, z + h, 0, 0.04, leaf, "n")
        for s in (-1, 1):
            c = u + s * (w / 2 + 0.07)
            self.wbox(W, c - 0.07, z, c + 0.07, z + h + 0.14, 0, 0.09, trim, "n")
        self.wbox(W, u - w / 2, z + h, u + w / 2, z + h + 0.14, 0, 0.09, trim, "n")
        if pane:
            self.wbox(W, u - w * 0.3, z + h * 0.52, u + w * 0.3, z + h * 0.9, 0.03, 0.055, pane, "n")
        else:
            self.wbox(W, u - w * 0.32, z + h * 0.52, u + w * 0.32, z + h * 0.92, 0.03, 0.06, leaf, "n")
        self.wbox(W, u - w * 0.32, z + h * 0.1, u + w * 0.32, z + h * 0.44, 0.03, 0.06, leaf, "n")
        if metal:
            self.wbox(W, u + w * 0.38, z + h * 0.46, u + w * 0.44, z + h * 0.5, 0.04, 0.11, metal, "n")

    def gable_roof(self, x0, y0, x1, y1, z, pitch, mat, trim, wall=None, over=0.45, thick=0.16, axis="x"):
        """Gable roof with overhang, fascia and end walls. The ridge runs along `axis`."""
        if axis == "y":
            cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
            self.push((cx, cy, 0), math.pi / 2)
            hw, hd = (y1 - y0) / 2, (x1 - x0) / 2
            r = self.gable_roof(-hw, -hd, hw, hd, z, pitch, mat, trim, wall, over, thick)
            self.pop()
            return r
        ym, half = (y0 + y1) / 2, (y1 - y0) / 2
        rise = half * pitch
        ze, yo = z - over * pitch, over
        a, b = x0 - over, x1 + over
        for s in (-1, 1):
            e, r = ym + s * (half + yo), ym
            lo, hi = [(a, e, ze), (b, e, ze)], [(b, r, z + rise), (a, r, z + rise)]
            up = lambda p: (p[0], p[1], p[2] + thick)
            top = [up(q) for q in lo + hi]
            under = (lo + hi)[::-1]
            if s > 0:
                top, under = top[::-1], under[::-1]
            L = math.hypot(half + yo, rise + over * pitch)
            uvt = [(a, 0), (b, 0), (b, L), (a, L)]
            self.poly(top, mat, uvt if s < 0 else uvt[::-1])
            self.poly(under, trim)
            q = [lo[0], lo[1], up(lo[1]), up(lo[0])]
            self.poly(q if s < 0 else q[::-1], trim)
            for x, flip in ((a, s > 0), (b, s < 0)):
                g = [(x, r, z + rise), (x, e, ze), (x, e, ze + thick), (x, r, z + rise + thick)]
                self.poly(g[::-1] if flip else g, trim)
        self.box(a, ym - 0.12, z + rise + thick - 0.05, b, ym + 0.12, z + rise + thick + 0.05, trim)
        if wall:
            self.poly([(x0, y1, z), (x0, y0, z), (x0, ym, z + rise)], wall)
            self.poly([(x1, y0, z), (x1, y1, z), (x1, ym, z + rise)], wall)
        return z + rise

    def hip_roof(self, x0, y0, x1, y1, z, pitch, mat, trim, over=0.5, thick=0.14):
        x0, y0, x1, y1 = x0 - over, y0 - over, x1 + over, y1 + over
        z -= 0.02
        self.box(x0, y0, z, x1, y1, z + thick, trim, "t")
        z += thick
        w, d = x1 - x0, y1 - y0
        h = min(w, d) / 2 * pitch
        if w >= d:
            r0, r1 = (x0 + d / 2, (y0 + y1) / 2, z + h), (x1 - d / 2, (y0 + y1) / 2, z + h)
        else:
            r0, r1 = ((x0 + x1) / 2, y0 + w / 2, z + h), ((x0 + x1) / 2, y1 - w / 2, z + h)
        a, b, c, e = (x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)
        if w >= d:
            for q in ([a, b, r1, r0], [b, c, r1], [c, e, r0, r1], [e, a, r0]):
                self.poly(q, mat)
        else:
            for q in ([a, b, r0], [b, c, r1, r0], [c, e, r1], [e, a, r0, r1]):
                self.poly(q, mat)
        return z + h

    def flat_roof(self, x0, y0, x1, y1, z, parapet, wall, top, t=0.25, cap=None):
        self.poly([(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)], top)
        for a in ((x0, y0, x1, y0 + t), (x0, y1 - t, x1, y1), (x0, y0 + t, x0 + t, y1 - t), (x1 - t, y0 + t, x1, y1 - t)):
            self.box(a[0], a[1], z, a[2], a[3], z + parapet, wall, "b")
            if cap:
                self.box(a[0] - 0.05, a[1] - 0.05, z + parapet, a[2] + 0.05, a[3] + 0.05, z + parapet + 0.08, cap)

    def finish(self, name, col=None, normals=None, smooth=False, shade=None):
        me = bpy.data.meshes.new(name)
        me.from_pydata([tuple(p) for p in self.v], [], self.f)
        for m in self.mats:
            me.materials.append(m)
        me.polygons.foreach_set("material_index", self.m)
        layer = me.uv_layers.new(name="UVMap")
        layer.uv.foreach_set("vector", np.array(self.uv, dtype=np.float32).ravel())
        if shade:
            v = np.array([shade(p) for p in self.v], dtype=np.float32)
            at = me.color_attributes.new("shade", "FLOAT_COLOR", "POINT")
            at.data.foreach_set("color", np.stack([v, v, v, np.ones_like(v)], -1).ravel())
        if normals:
            me.shade_smooth()
            me.normals_split_custom_set_from_vertices([normals(p) for p in self.v])
        elif smooth:
            me.shade_smooth()
        me.update()
        ob = bpy.data.objects.new(name, me)
        if col:
            col.objects.link(ob)
        return ob


def sign(text, size, mat, col, loc, rot=0.0, depth=0.04, name=None):
    """Raised lettering, converted to mesh so it exports like everything else."""
    cu = bpy.data.curves.new("tmp_text", "FONT")
    cu.body, cu.size, cu.extrude, cu.align_x, cu.align_y = text, size, depth, "CENTER", "CENTER"
    cu.resolution_u = 2
    tmp = bpy.data.objects.new("tmp_text", cu)
    side = bpy.data.scenes.get("Signs") or bpy.data.scenes.new("Signs")     # in the full map every sign would refresh 100,000 objects
    side.collection.objects.link(tmp)
    with bpy.context.temp_override(scene=side, view_layer=side.view_layers[0]):
        dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(tmp.evaluated_get(dg), depsgraph=dg)
    bpy.data.objects.remove(tmp)
    bpy.data.curves.remove(cu)
    me.materials.clear()
    me.materials.append(mat)
    ob = bpy.data.objects.new(name or f"Sign_{text.title().replace(' ', '')}", me)
    ob.location, ob.rotation_euler = loc, (math.pi / 2, 0, rot)
    col.objects.link(ob)
    return ob


# ---------------------------------------------------------------------- noise
def perlin(x, y, seed=0):
    rs = np.random.RandomState(seed)
    ang = rs.rand(256, 256) * 2 * np.pi
    xi, yi = np.floor(x).astype(int), np.floor(y).astype(int)
    xf, yf = x - xi, y - yi
    u, v = xf * xf * xf * (xf * (xf * 6 - 15) + 10), yf * yf * yf * (yf * (yf * 6 - 15) + 10)

    def g(ix, iy, dx, dy):
        a = ang[ix & 255, iy & 255]
        return np.cos(a) * dx + np.sin(a) * dy
    a = g(xi, yi, xf, yf) * (1 - u) + g(xi + 1, yi, xf - 1, yf) * u
    b = g(xi, yi + 1, xf, yf - 1) * (1 - u) + g(xi + 1, yi + 1, xf - 1, yf - 1) * u
    return (a * (1 - v) + b * v) * 1.5


def fbm(x, y, octaves=5, seed=0, ridged=False):
    out, amp, tot = np.zeros_like(x, dtype=float), 1.0, 0.0
    for o in range(octaves):
        n = perlin(x * 2 ** o + o * 17.3, y * 2 ** o - o * 9.1, seed + o)
        out += amp * ((1 - np.abs(n)) ** 2 * 2 - 1 if ridged else n)
        tot += amp
        amp *= 0.5
    return out / tot


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


# ------------------------------------------------------------------ scattering
def scatter(name, sources, pts, rot, scale, idx, col, tilt=None):
    """Instance the objects of `sources` (a collection) on points, using geometry nodes."""
    n = len(pts)
    old = bpy.data.objects.get(name)
    if old:
        me_old = old.data
        bpy.data.objects.remove(old)
        bpy.data.meshes.remove(me_old)
    if n == 0:
        return None
    me = bpy.data.meshes.new(name)
    me.vertices.add(n)
    me.vertices.foreach_set("co", np.asarray(pts, dtype=np.float32).ravel())
    r = np.zeros((n, 3), dtype=np.float32)
    r[:, 2] = rot
    if tilt is not None:
        r[:, :2] = tilt
    me.attributes.new("rot", "FLOAT_VECTOR", "POINT").data.foreach_set("vector", r.ravel())
    me.attributes.new("size", "FLOAT", "POINT").data.foreach_set("value", np.asarray(scale, dtype=np.float32))
    me.attributes.new("pick", "INT", "POINT").data.foreach_set("value", np.asarray(idx, dtype=np.int32))
    ob = bpy.data.objects.new(name, me)
    col.objects.link(ob)
    gname = "Scatter_" + sources.name
    ng = bpy.data.node_groups.get(gname)
    if ng is None:
        ng = bpy.data.node_groups.new(gname, "GeometryNodeTree")
        ng.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
        ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
        N = ng.nodes
        gi, go = N.new("NodeGroupInput"), N.new("NodeGroupOutput")
        ci = N.new("GeometryNodeCollectionInfo")
        ci.inputs["Collection"].default_value = sources
        ci.inputs["Separate Children"].default_value = True
        ci.inputs["Reset Children"].default_value = True
        iop = N.new("GeometryNodeInstanceOnPoints")
        iop.inputs["Pick Instance"].default_value = True
        ng.links.new(gi.outputs[0], iop.inputs["Points"])
        ng.links.new(ci.outputs[0], iop.inputs["Instance"])
        for attr, kind, sock in (("pick", "INT", "Instance Index"), ("rot", "FLOAT_VECTOR", "Rotation"), ("size", "FLOAT", "Scale")):
            a = N.new("GeometryNodeInputNamedAttribute")
            a.data_type = kind
            a.inputs["Name"].default_value = attr
            ng.links.new(next(o for o in a.outputs if o.enabled and o.name == "Attribute"), iop.inputs[sock])
        ng.links.new(iop.outputs[0], go.inputs[0])
    mod = ob.modifiers.new("Scatter", "NODES")
    mod.node_group = ng
    return ob


def scan(asset, name, col, tris=2500, size=None):
    """A CC0 Poly Haven scan, reduced to `tris` triangles, standing on the origin. `size` rescales its longest side."""
    folder = os.path.join(ROOT, "assets", "models", asset)
    main_file = os.path.join(folder, asset + "_1k.gltf")
    if not os.path.exists(main_file):
        g = json.loads(_fetch(f"https://api.polyhaven.com/files/{asset}"))["gltf"]["1k"]["gltf"]
        for rel, item in list(g["include"].items()) + [(os.path.basename(main_file), g)]:
            path = os.path.normpath(os.path.join(folder, rel))
            assert path.startswith(folder), rel
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "wb") as f:
                f.write(_fetch(item["url"]))
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=main_file)
    new = [o for o in bpy.data.objects if o not in before]
    parts = [o for o in new if o.type == "MESH"]
    empties = [o for o in new if o.type != "MESH"]        # joining frees the other meshes, so never touch those again
    bpy.ops.object.select_all(action="DESELECT")
    for o in parts:
        o.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    if len(parts) > 1:
        bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active
    n = sum(len(p.vertices) - 2 for p in ob.data.polygons)
    if n > tris:
        ob.modifiers.new("d", "DECIMATE").ratio = tris / n
        bpy.ops.object.modifier_apply(modifier="d")
    ob.data.transform(ob.matrix_world)
    ob.parent = None
    ob.matrix_world = Matrix.Identity(4)
    v = np.empty(len(ob.data.vertices) * 3, np.float32)
    ob.data.vertices.foreach_get("co", v)
    v = v.reshape(-1, 3)
    lo, hi = v.min(0), v.max(0)
    k = size / float((hi - lo).max()) if size else 1.0
    c = Vector(((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, lo[2]))
    ob.data.transform(Matrix.Scale(k, 4) @ Matrix.Translation(-c))
    ob.name = ob.data.name = name
    for c_ in list(ob.users_collection):
        c_.objects.unlink(ob)
    col.objects.link(ob)
    for o in empties:
        bpy.data.objects.remove(o)
    return ob


def place(src, loc, rot=0.0, col=None, scale=1.0, name=None):
    """Linked copy: shares the mesh, so a thousand houses cost the memory of a few."""
    ob = bpy.data.objects.new(name or src.name, src.data)
    ob.location, ob.rotation_euler, ob.scale = loc, (0, 0, rot), (scale,) * 3
    col.objects.link(ob)
    return ob
