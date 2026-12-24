"""Building kit: walls with real openings, roofs with eaves and gutters, porches, chimneys and fittings."""
import math

import bpy
from mathutils import Vector

from core import FACING, Mesh, flat, glass, painted, siding, textured


def roles():
    """Placeholder materials. Every house shares its mesh and swaps these per object (see dress)."""
    return dict(
        wall=siding("H_wall", "8fa3ad"), wall2=siding("H_wall2", "8fa3ad"), trim=flat("H_trim", "e6e0d2", 0.55, wear=0.10), roof=painted("H_roof", "3d4046", "shingle", 0.9),
        door=flat("H_door", "7a2e26", 0.45), stone=textured("H_stone", "stacked_stone_wall", 1.6, "8d877c", 0.4), wood=textured("H_wood", "weathered_brown_planks", 1.6, "8a6a48", 0.5),
        glass=window_glass("H_glass", 0), lit=window_glass("H_lit", 1), shopglass=window_glass("H_shop", 1), metal=flat("H_metal", "4c5054", 0.45, 0.7), brick=painted("H_brick", "6e4438", "brick", 0.9),
        gutter=flat("H_gutter", "d9d6cc", 0.4, 0.2), conc=textured("concrete", "concrete_floor_worn_001", 3.0), dark=flat("dark_void", "0c0d0e", 0.9))


def window_glass(name, lit):
    """Glass over a hint of a room: curtain edges, a darker middle, and a lamp somewhere behind some of them."""
    m = bpy.data.materials.get(name)
    if m:
        return m
    from core import Nodes, rgb
    m = bpy.data.materials.new(name)
    n = Nodes(m)
    sep = n.new("ShaderNodeSeparateXYZ")
    n.link(n.new("ShaderNodeTexCoord").outputs["UV"], sep.inputs[0])        # 0..1 across each window
    u = n.math("ABSOLUTE", n.math("SUBTRACT", sep.outputs[0], 0.5))
    fold = n.math("MULTIPLY", n.math("SINE", n.math("MULTIPLY", sep.outputs[0], 95.0)), 0.5)
    curtain = n.math("GREATER_THAN", n.math("ADD", u, n.math("MULTIPLY", sep.outputs[1], 0.07)), 0.36)
    cloth = n.mix(rgb("8d8573"), rgb("c9c0aa"), n.math("ADD", fold, 0.5))
    n.link(n.mix(rgb("11171b"), n.mix((0, 0, 0, 1), cloth, 0.55), curtain), n.bsdf.inputs["Base Color"])
    n.bsdf.inputs["Roughness"].default_value = 0.07
    n.bsdf.inputs["Specular IOR Level"].default_value = 0.9
    if lit:
        glow = n.mix(rgb("ff9d3c"), rgb("a85a22"), n.math("ADD", sep.outputs[1], 0.0))
        n.link(n.mix(glow, n.mix(rgb("8a4d20"), rgb("e09a50"), n.math("ADD", fold, 0.5)), curtain), n.bsdf.inputs["Emission Color"])
        n.bsdf.inputs["Emission Strength"].default_value = 0.75
    m.diffuse_color = rgb("ffb866" if lit else "26323a")
    return m


class Arch(Mesh):
    def __init__(self, M, seed=0):
        super().__init__(seed)
        self.M = M

    # ------------------------------------------------------------- walls
    def facade(self, side, plane, u0, u1, z0, z1, holes=(), mat=None, thick=0.16):
        """A wall with openings cut through it. A hole is a dict made by win(), door() or gap()."""
        W, mat = self.wall(side, plane), mat or self.M["wall"]
        us = sorted({u0, u1, *[c for h in holes for c in (max(u0, h["u"] - h["w"] / 2), min(u1, h["u"] + h["w"] / 2))]})
        zs = sorted({z0, z1, *[c for h in holes for c in (max(z0, h["z"]), min(z1, h["z"] + h["h"]))]})
        for a, b in zip(us, us[1:]):
            for c, d in zip(zs, zs[1:]):
                m, k = (a + b) / 2, (c + d) / 2
                if not any(abs(m - h["u"]) < h["w"] / 2 and h["z"] < k < h["z"] + h["h"] for h in holes):
                    self.poly([W(a, c), W(b, c), W(b, d), W(a, d)], mat)
        for h in holes:
            getattr(self, "_" + h["kind"])(W, h, thick)

    def _reveal(self, W, h, t, mat):
        a, b, c, d = h["u"] - h["w"] / 2, h["u"] + h["w"] / 2, h["z"], h["z"] + h["h"]
        self.poly([W(a, c), W(a, d), W(a, d, -t), W(a, c, -t)][::-1], mat)
        self.poly([W(b, c), W(b, d), W(b, d, -t), W(b, c, -t)], mat)
        self.poly([W(a, d), W(b, d), W(b, d, -t), W(a, d, -t)][::-1], mat)
        self.poly([W(a, c), W(b, c), W(b, c, -t), W(a, c, -t)], mat)

    def _casing(self, W, h, t=0.11, out=0.035, head=True, sill=True):
        T = self.M["trim"]
        a, b, c, d = h["u"] - h["w"] / 2, h["u"] + h["w"] / 2, h["z"], h["z"] + h["h"]
        self.wbox(W, a - t, c, a, d, 0, out, T, "n")
        self.wbox(W, b, c, b + t, d, 0, out, T, "n")
        self.wbox(W, a - t, d, b + t, d + t * 1.15, 0, out, T, "n")
        if head:
            self.wbox(W, a - t - 0.04, d + t * 1.15, b + t + 0.04, d + t * 1.15 + 0.045, 0, out + 0.05, T, "n")
        if sill:
            self.wbox(W, a - t - 0.03, c - 0.055, b + t + 0.03, c, -0.05, out + 0.06, T, "n")
            self.wbox(W, a - t, c - 0.15, b + t, c - 0.055, 0, out * 0.8, T, "n")

    def _win(self, W, h, t):
        M, T = self.M, self.M["trim"]
        self._reveal(W, h, t, T)
        self._casing(W, h)
        a, b, c, d = h["u"] - h["w"] / 2, h["u"] + h["w"] / 2, h["z"], h["z"] + h["h"]
        n = h["n"]                                               # sashes side by side
        w = (b - a) / n
        for i in range(n):
            x0, x1 = a + i * w, a + (i + 1) * w
            pane = M["clear"] if h.get("clear") else M["lit"] if h["lit"] else M["glass"]
            self.poly([W(x0, c, -t + 0.03), W(x1, c, -t + 0.03), W(x1, d, -t + 0.03), W(x0, d, -t + 0.03)], pane, [(0, 0), (1, 0), (1, 1), (0, 1)])
            mid = (c + d) / 2
            f = 0.055
            for lo, hi, dd in ((c, mid + 0.02, -t + 0.075), (mid - 0.02, d, -t + 0.105)) if h["hung"] else ((c, d, -t + 0.09),):
                self.wbox(W, x0, lo, x0 + f, hi, -t + 0.03, dd, T, "n"); self.wbox(W, x1 - f, lo, x1, hi, -t + 0.03, dd, T, "n")
                self.wbox(W, x0 + f, lo, x1 - f, lo + f, -t + 0.03, dd, T, "n"); self.wbox(W, x0 + f, hi - f * 0.8, x1 - f, hi, -t + 0.03, dd, T, "n")
                bx, bz = h["bars"]
                for k in range(bx):
                    x = x0 + f + (x1 - x0 - 2 * f) * (k + 1) / (bx + 1)
                    self.wbox(W, x - 0.011, lo, x + 0.011, hi, -t + 0.03, dd - 0.015, T, "n")
                for k in range(bz):
                    y = lo + f + (hi - lo - 2 * f) * (k + 1) / (bz + 1)
                    self.wbox(W, x0, y - 0.011, x1, y + 0.011, -t + 0.03, dd - 0.015, T, "n")
        if h["shut"]:
            for s in (-1, 1):
                e = h["u"] + s * (h["w"] / 2 + 0.11 + 0.21)
                self.wbox(W, e - 0.19, c - 0.02, e + 0.19, d + 0.02, 0.005, 0.04, M["door"], "n")
                for q in range(9):                                # louvres
                    z = c + 0.10 + (d - c - 0.2) * q / 9
                    p = [W(e - 0.14, z, 0.062), W(e + 0.14, z, 0.062), W(e + 0.14, z + (d - c - 0.2) / 10, 0.042), W(e - 0.14, z + (d - c - 0.2) / 10, 0.042)]
                    self.poly(p, M["door"])

    def _door(self, W, h, t):
        M, T = self.M, self.M["trim"]
        self._reveal(W, h, t, T)
        self._casing(W, h, 0.13, 0.04, True, False)
        a, b, c, d = h["u"] - h["w"] / 2, h["u"] + h["w"] / 2, h["z"], h["z"] + h["h"]
        w, hh = b - a, d - c
        if h.get("open"):                                        # the leaf stands open inside: you can walk in
            from interiors import leaf
            x, y, _ = W(a + 0.02, c, -t - 0.02)
            p, q = W(0, 0, 0), W(0, 0, -1)
            leaf(self, x, y, c + 0.01, w - 0.05, hh - 0.04, math.atan2(q[1] - p[1], q[0] - p[0]) + h["open"], M["door"], M["clear"] if h["glazed"] else None)
            self.wbox(W, a - 0.05, c - 0.05, b + 0.05, c + 0.004, -t, 0.07, M["wood"], "n")
            self.wbox(W, b + 0.24, c + 1.72, b + 0.36, c + 1.96, 0, 0.12, M["metal"], "n")
            self.wbox(W, b + 0.255, c + 1.75, b + 0.345, c + 1.91, 0.11, 0.135, M["lit"], "n")
            return
        self.poly([W(a, c, -t + 0.02), W(b, c, -t + 0.02), W(b, d, -t + 0.02), W(a, d, -t + 0.02)], M["door"])
        lv = [(0.10, 0.44), (0.52, 0.92)]
        n = 2 if w < 1.2 else 4
        for i in range(n):
            x0, x1 = a + w * (i + 0.16) / n, a + w * (i + 0.84) / n
            for k, (l0, l1) in enumerate(lv):
                pane = k == 1 and h["glazed"]
                self.wbox(W, x0 - 0.03, c + hh * l0 - 0.03, x1 + 0.03, c + hh * l1 + 0.03, -t + 0.02, -t + 0.045, M["door"], "n")
                if pane:
                    p = [W(x0, c + hh * l0, -t + 0.047), W(x1, c + hh * l0, -t + 0.047), W(x1, c + hh * l1, -t + 0.047), W(x0, c + hh * l1, -t + 0.047)]
                    self.poly(p, M["glass"], [(0.3, 0), (0.7, 0), (0.7, 1), (0.3, 1)])
                else:
                    self.wbox(W, x0 + 0.03, c + hh * l0 + 0.03, x1 - 0.03, c + hh * l1 - 0.03, -t + 0.02, -t + 0.06, M["door"], "n")
        self.wbox(W, b - 0.13, c + hh * 0.45, b - 0.09, c + hh * 0.49, -t + 0.02, -t + 0.10, M["metal"], "n")
        self.wbox(W, a - 0.05, c - 0.05, b + 0.05, c, -t, 0.07, M["wood"], "n")
        self.wbox(W, b + 0.24, c + 1.72, b + 0.36, c + 1.96, 0, 0.12, M["metal"], "n")          # porch lamp
        self.wbox(W, b + 0.255, c + 1.75, b + 0.345, c + 1.91, 0.11, 0.135, M["lit"], "n")

    def _garage(self, W, h, t):
        M = self.M
        self._reveal(W, h, t, M["trim"])
        self._casing(W, h, 0.14, 0.04, True, False)
        a, b, c, d = h["u"] - h["w"] / 2, h["u"] + h["w"] / 2, h["z"], h["z"] + h["h"]
        rows, cols = 4, max(3, int((b - a) / 0.7))
        for r in range(rows):
            z0, z1 = c + (d - c) * r / rows, c + (d - c) * (r + 1) / rows
            self.wbox(W, a, z0 + 0.012, b, z1 - 0.006, -t, -t + 0.05, M["wall2"], "n")
            for k in range(cols):
                x0, x1 = a + (b - a) * (k + 0.13) / cols, a + (b - a) * (k + 0.87) / cols
                if r == rows - 1:
                    self.poly([W(x0, z0 + 0.12, -t + 0.053), W(x1, z0 + 0.12, -t + 0.053), W(x1, z1 - 0.12, -t + 0.053), W(x0, z1 - 0.12, -t + 0.053)], M["glass"], [(0.3, 0.2), (0.7, 0.2), (0.7, 0.8), (0.3, 0.8)])
                else:
                    self.wbox(W, x0, z0 + 0.10, x1, z1 - 0.10, -t + 0.04, -t + 0.066, M["wall2"], "n")

    def _gap(self, W, h, t):
        self._reveal(W, h, t, h.get("mat") or self.M["trim"])

    def _shop(self, W, h, t):
        """Big shop window with a bulkhead below and a thin metal frame."""
        M = self.M
        self._reveal(W, h, t, M["metal"])
        a, b, c, d = h["u"] - h["w"] / 2, h["u"] + h["w"] / 2, h["z"], h["z"] + h["h"]
        self.poly([W(a, c, -t + 0.02), W(b, c, -t + 0.02), W(b, d, -t + 0.02), W(a, d, -t + 0.02)], M["clear" if h.get("clear") else "shopglass"], [(a / 3, 0), (b / 3, 0), (b / 3, 1), (a / 3, 1)])
        n = max(1, round((b - a) / 1.5))
        for i in range(n + 1):
            x = a + (b - a) * i / n
            self.wbox(W, x - 0.03, c, x + 0.03, d, -t + 0.02, -t + 0.09, M["metal"], "n")
        for z in (c + 0.03, d - 0.55, d - 0.03):
            self.wbox(W, a, z - 0.03, b, z + 0.03, -t + 0.02, -t + 0.09, M["metal"], "n")

    # ------------------------------------------------------------- bodies
    def body(self, x0, y0, x1, y1, z0, z1, holes=None, mat=None, corners=True, base=0.0, skirt=True, skip=""):
        """Four walls. holes: {'S': [...], 'N': [...]}; u runs left to right as you face the wall from outside,
        measured from the middle of the building's own origin."""
        holes, M = holes or {}, self.M
        P = {"S": (-y0, x0, x1), "N": (y1, -x1, -x0), "E": (x1, y0, y1), "W": (-x0, -y1, -y0)}
        for s, (plane, u0, u1) in P.items():
            if s in skip:
                continue
            self.facade(s, plane, u0, u1, z0, z1, holes.get(s, ()), mat)
            W = self.wall(s, plane)
            if corners:
                for a, b in ((u0 - 0.035, u0 + 0.11), (u1 - 0.11, u1 + 0.035)):
                    self.wbox(W, a, z0, b, z1, 0, 0.035, M["trim"], "n")
            if skirt:
                doors = [(h["u"] - h["w"] / 2 - 0.13, h["u"] + h["w"] / 2 + 0.13) for h in holes.get(s, ()) if h["z"] - z0 < 0.1]
                a = u0 - 0.035
                for d0, d1 in sorted(doors) + [(u1 + 0.035, None)]:
                    if d0 - a > 0.05:
                        self.wbox(W, a, z0 - 0.06, d0, z0 + 0.16, 0, 0.03, M["trim"], "n")
                    a = d1
            if base:
                self.wbox(W, u0 - 0.06, z0 - base, u1 + 0.06, z0 - 0.02, -0.2, 0.06, M["stone"], "n")

    def eaves(self, x0, x1, y, z, s, drop=2.6, spouts=True):
        """Gutter along an eave that runs in x, with a downpipe at each end. s is -1 at the front, 1 at the back."""
        G = self.M["gutter"]
        a, b = sorted((y + s * 0.02, y + s * 0.14))
        self.box(x0, a, z - 0.02, x1, b, z + 0.10, G)
        if spouts:
            for x in (x0 + 0.12, x1 - 0.12):
                self.box(x - 0.035, a + 0.02, z - 0.35, x + 0.035, b - 0.02, z, G)

    def pipe(self, x, y, z0, z1):
        self.box(x - 0.04, y - 0.03, z0, x + 0.04, y + 0.03, z1, self.M["gutter"])

    # ------------------------------------------------------------- roofs
    def gable(self, x0, y0, x1, y1, z, pitch, over=0.5, axis="x", wall=None, vent=True, mat=None, gutters=True):
        M = self.M
        top = self.gable_roof(x0, y0, x1, y1, z, pitch, mat or M["roof"], M["trim"], wall or M["wall"], over, 0.13, axis)
        half = ((y1 - y0) if axis == "x" else (x1 - x0)) / 2
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        L_ = ((x1 - x0) if axis == "x" else (y1 - y0)) / 2
        self.push((cx, cy, 0), 0 if axis == "x" else math.pi / 2)
        if gutters:
            for s in (-1, 1):
                self.eaves(-L_ - over, L_ + over, s * (half + over), z - over * pitch + 0.02, s, spouts=False)
                for x in (-L_ - 0.02, L_ + 0.02):
                    self.beam((x, s * (half + over + 0.06), z - over * pitch), (x, s * (half + 0.05), z - over * pitch - 0.35), 0.06, M["gutter"])
        for e in (-1, 1):                                          # bargeboards and a vent in each gable
            for s in (-1, 1):
                self.beam((e * (L_ + over + 0.02), s * (half + over), z - over * pitch + 0.02), (e * (L_ + over + 0.02), 0, top + 0.02), 0.05, M["trim"], 0.24)
            if vent and half > 1.8:
                W = self.wall("E" if e > 0 else "W", L_)
                v = z + half * pitch * 0.52
                self.wbox(W, -0.30, v, 0.30, v + 0.62, 0, 0.05, M["trim"], "n")
                for q in range(6):
                    self.wbox(W, -0.24, v + 0.06 + q * 0.085, 0.24, v + 0.10 + q * 0.085, 0.04, 0.075, M["gutter"], "n")
        self.pop()
        return top

    def hip(self, x0, y0, x1, y1, z, pitch, over=0.5, mat=None):
        M = self.M
        top = self.hip_roof(x0, y0, x1, y1, z, pitch, mat or M["roof"], M["trim"], over, 0.14)
        for s, y in ((-1, y0 - over), (1, y1 + over)):
            self.eaves(x0 - over, x1 + over, y, z + 0.02, s, spouts=False)
        w, d = x1 - x0 + 2 * over, y1 - y0 + 2 * over
        cx, cy, k = (x0 + x1) / 2, (y0 + y1) / 2, min(w, d) / 2
        for sx in (-1, 1):
            for sy in (-1, 1):
                self.beam((cx + sx * w / 2, cy + sy * d / 2, z + 0.15), (cx + sx * (w / 2 - k), cy + sy * (d / 2 - k), top + 0.02), 0.20, mat or M["roof"], 0.05)
        if abs(w - d) > 0.2:
            a, b = ((cx - w / 2 + k, cy), (cx + w / 2 - k, cy)) if w > d else ((cx, cy - d / 2 + k), (cx, cy + d / 2 - k))
            self.beam((*a, top + 0.02), (*b, top + 0.02), 0.22, mat or M["roof"], 0.06)
        return top

    def shed(self, x0, y0, x1, y1, z0, z1, over=0.3, mat=None, thick=0.12):
        """Lean-to roof, low at the front (y0) and high at the back (y1)."""
        M, k = self.M, (z1 - z0) / (y1 - y0)
        a, b, c, d = x0 - over, x1 + over, y0 - over, y1
        lo, hi = z0 - over * k, z1
        L_ = math.hypot(d - c, hi - lo)
        self.poly([(a, c, lo + thick), (b, c, lo + thick), (b, d, hi + thick), (a, d, hi + thick)], mat or M["roof"], [(a, 0), (b, 0), (b, L_), (a, L_)])
        self.poly([(a, c, lo), (a, d, hi), (b, d, hi), (b, c, lo)], M["trim"])
        self.poly([(a, c, lo), (b, c, lo), (b, c, lo + thick), (a, c, lo + thick)], M["trim"])
        self.poly([(a, c, lo), (a, c, lo + thick), (a, d, hi + thick), (a, d, hi)], M["trim"])
        self.poly([(b, c, lo), (b, d, hi), (b, d, hi + thick), (b, c, lo + thick)], M["trim"])
        self.eaves(a, b, c, lo + 0.02, -1, spouts=False)

    def chimney(self, x, y, z0, z1, w=0.75, d=0.6):
        M = self.M
        self.cbox(x, y, z0, w, d, z1 - z0, M["brick"], "b")
        self.cbox(x, y, z1, w + 0.14, d + 0.14, 0.10, M["conc"])
        self.cbox(x, y, z1 - 0.28, w + 0.08, d + 0.08, 0.09, M["brick"])
        for s in ((-0.17, 0.17) if w > 0.7 else (0,)):
            self.cyl(x + s, y, z1 + 0.1, z1 + 0.42, 0.10, M["brick"], 0.085, 10, False)
            self.cyl(x + s, y, z1 + 0.1, z1 + 0.36, 0.07, M["dark"], 0.07, 8)
        self.cbox(x, y, z0, w + 0.24, d + 0.24, 0.05, M["metal"])

    def dormer(self, x, y, z, w=1.7, h=1.35, depth=2.4, pitch=0.75, lit=False):
        """Front-facing dormer whose window wall stands at y."""
        self.push((x, y, 0))
        self.facade("S", 0, -w / 2, w / 2, z, z + h, [win(0, z + 0.22, w - 0.75, h - 0.36, lit=lit)])
        for s, plane in (("E", w / 2), ("W", w / 2)):
            W = self.wall(s, plane)
            a, b = (0, depth) if s == "E" else (-depth, 0)
            self.poly([W(a, z), W(b, z), W(b, z + h), W(a, z + h)], self.M["wall"])
        self.gable_roof(-w / 2, 0, w / 2, depth, z + h, pitch, self.M["roof"], self.M["trim"], self.M["wall"], 0.24, 0.10, "y")
        self.pop()

    # ------------------------------------------------------------- porches
    def post(self, x, y, z0, z1, w=0.15, fancy=True):
        T = self.M["trim"]
        self.cbox(x, y, z0, w, w, z1 - z0, T)
        if fancy:
            self.cbox(x, y, z0, w + 0.10, w + 0.10, 0.22, T); self.cbox(x, y, z1 - 0.16, w + 0.09, w + 0.09, 0.16, T)
            self.cbox(x, y, z0 + 0.92, w + 0.05, w + 0.05, 0.06, T)

    def rail(self, a, b, z, mat=None, h=0.92, gap=0.13):
        T = mat or self.M["trim"]
        a, b = Vector((*a, z)), Vector((*b, z))
        L_ = (b - a).length
        up = Vector((0, 0, 1))
        self.beam(a + up * h, b + up * h, 0.09, T, 0.05); self.beam(a + up * 0.12, b + up * 0.12, 0.05, T, 0.07)
        n = max(1, int(L_ / gap))
        for i in range(n):
            p = a.lerp(b, (i + 0.5) / n)
            self.cbox(p.x, p.y, z + 0.15, 0.032, 0.032, h - 0.17, T, "tb")

    def deck(self, x0, y0, x1, y1, z, ground=0.0, lattice=True):
        M = self.M
        self.box(x0, y0, z - 0.06, x1, y1, z, M["wood"])
        self.box(x0 + 0.04, y0 + 0.04, z - 0.28, x1 - 0.04, y1 - 0.02, z - 0.06, M["trim"], "t")
        if lattice and z - ground > 0.4:
            self.box(x0 + 0.10, y0 + 0.10, ground - 0.2, x1 - 0.10, y1, z - 0.28, M["dark"], "tb")
            for s, plane, u0, u1 in (("S", -y0 - 0.09, x0 + 0.1, x1 - 0.1), ("E", x1 - 0.09, y0 + 0.1, y1), ("W", -x0 - 0.09, -y1, -y0 - 0.1)):
                W, u = self.wall(s, plane), u0
                while u < u1:
                    self.wbox(W, u, ground - 0.2, min(u + 0.045, u1), z - 0.28, 0, 0.02, M["trim"], "n")
                    u += 0.13

    def steps(self, x, y, z, w=1.6, ground=0.0, rails=True):
        """Wooden steps down from a deck edge at y, towards the front."""
        M, n = self.M, max(1, round((z - ground) / 0.18))
        r = (z - ground) / n
        for i in range(n):
            zz, yy = z - r * (i + 1), y - 0.28 * (i + 1)
            if i < n - 1 or n == 1:
                self.box(x - w / 2, yy, zz - 0.05, x + w / 2, yy + 0.31, zz, M["wood"])
            self.box(x - w / 2 + 0.03, yy + 0.27, zz - 0.05, x + w / 2 - 0.03, yy + 0.29, zz + r - 0.05, M["trim"])
        for s in (-1, 1):
            self.beam((x + s * w / 2, y, z - 0.18), (x + s * w / 2, y - 0.28 * n, ground - 0.02), 0.05, M["trim"], 0.26)
            if rails and n > 2:
                self.cbox(x + s * w / 2, y - 0.28 * (n - 0.6), ground, 0.10, 0.10, 0.98, M["trim"])
                self.beam((x + s * w / 2, y, z + 0.90), (x + s * w / 2, y - 0.28 * (n - 0.6), ground + 0.94), 0.07, M["trim"], 0.05)

    def porch(self, x0, x1, depth, z, h, y=0.0, posts=2, roof="shed", rails=True, door=0.0, ground=0.0, rise=0.75, stepw=1.7):
        """Covered porch against a front wall standing at y."""
        M, f = self.M, y - depth
        self.deck(x0, f, x1, y, z, ground)
        xs = [x0 + 0.14 + (x1 - x0 - 0.28) * i / (posts - 1) for i in range(posts)]
        for x in xs:
            self.post(x, f + 0.14, z, z + h - 0.22)
        self.box(x0, f + 0.05, z + h - 0.22, x1, f + 0.23, z + h, M["trim"])
        for x in (x0 + 0.09, x1 - 0.09):
            self.box(x - 0.08, f + 0.23, z + h - 0.20, x + 0.08, y, z + h, M["trim"])
        self.poly([(x0, f, z + h - 0.01), (x0, y, z + h - 0.01), (x1, y, z + h - 0.01), (x1, f, z + h - 0.01)], M["trim"])
        if rails:
            for a, b in zip(xs, xs[1:]):
                if not (a - 0.2 < door < b + 0.2) or posts == 2 and abs(door - (a + b) / 2) > 9:
                    self.rail((a, f + 0.14), (b, f + 0.14), z)
                elif b - a > stepw + 0.6:
                    for p, q in ((a, door - stepw / 2), (door + stepw / 2, b)):
                        if q - p > 0.35:
                            self.rail((p, f + 0.14), (q, f + 0.14), z)
                            self.cbox(q if p == a else p, f + 0.14, z, 0.10, 0.10, 1.0, M["trim"])
            for x in (xs[0], xs[-1]):
                self.rail((x, f + 0.14), (x, y - 0.05), z)
        self.steps(door, f, z, stepw, ground)
        if roof == "gable":
            self.gable(x0, f, x1, y + 1.6, z + h, rise, 0.28, "y", vent=False, gutters=False)
        elif roof == "shed":
            self.shed(x0, f, x1, y, z + h, z + h + rise, 0.28)
        elif roof == "hip":
            self.hip_roof(x0, f, x1, y + 0.6, z + h, rise, M["roof"], M["trim"], 0.28, 0.1)

    # ------------------------------------------------------------- fittings that make it lived in
    def fittings(self, x0, y0, x1, y1, z, roof_z=None, seed=0):
        """Electric meter with its service mast, an air conditioner, a tap and roof vents."""
        M = self.M
        W = self.wall("E", x1)
        u = y1 - 1.3
        self.wbox(W, u - 0.16, z + 1.2, u + 0.16, z + 1.65, 0, 0.13, M["metal"], "n")
        self.cyl(x1 + 0.17, u, z + 1.36, z + 1.5, 0.0, M["glass"], 0.0) if False else None
        self.tube((x1 + 0.07, u, z + 1.65), (x1 + 0.07, u, (roof_z or z + 3) + 0.3), 0.025, M["metal"], 6)
        self.push((x1 + 0.75, y0 + 2.2, 0))
        self.box(-0.45, -0.45, 0, 0.45, 0.45, 0.10, M["conc"])
        self.box(-0.36, -0.36, 0.10, 0.36, 0.36, 0.86, M["gutter"])
        for k in range(8):
            self.box(-0.375, -0.37, 0.17 + k * 0.08, 0.375, 0.375, 0.20 + k * 0.08, M["metal"])
        self.cyl(0, 0, 0.86, 0.89, 0.28, M["dark"], n=16)
        self.pop()


def win(u, z, w, h, n=1, bars=(1, 0), hung=True, shut=False, lit=False):
    return dict(kind="win", u=u, z=z, w=w, h=h, n=n, bars=bars, hung=hung, shut=shut, lit=lit)


def door(u, z, w=0.95, h=2.1, glazed=True, open=0):
    """open: how far past straight-in the leaf has swung (radians); 0 is a closed door."""
    return dict(kind="door", u=u, z=z, w=w, h=h, glazed=glazed, open=open)


def garage(u, z, w=2.7, h=2.2):
    return dict(kind="garage", u=u, z=z, w=w, h=h)


def shop(u, z, w, h, lit=True):
    return dict(kind="shop", u=u, z=z, w=w, h=h, lit=lit)


def gap(u, z, w, h, mat=None):
    return dict(kind="gap", u=u, z=z, w=w, h=h, mat=mat)


# ----------------------------------------------------------------- colours per house
WALLS = ["8fa3ad", "b9c2b0", "d8cfb8", "6f8577", "8c3f36", "c9b48a", "5d7486", "e3ddcf", "8a7a68", "b7a7a0", "7d8f63", "cfa77a", "4f5f6b", "d9c7a7", "9a5b45", "a6b8c2"]
ROOFS = ["3d4046", "4a3b33", "5a4a3f", "33393f", "6a4a3c", "474f4a"]
DOORS = ["7a2e26", "274a5c", "3f5a3a", "8a5a2c", "2b2f36", "a8792c", "5b3550", "35606a"]
TRIMS = ["e8e3d6", "f0ece2", "ddd5c2", "cfd3d2"]


def palette(wall, roof, door_, trim, brick=False, metal_roof=False, wall2=None):
    """Role -> material. Colours are shared between houses, so 200 houses need only a few dozen materials."""
    return {
        "H_wall": painted("brickwall_" + wall, wall, "brick", 0.9) if brick else siding("wall_" + wall, wall),
        "H_wall2": siding("wall_" + (wall2 or trim), wall2 or trim),
        "H_trim": flat("trim_" + trim, trim, 0.55, wear=0.10),
        "H_roof": painted("metalroof_" + roof, roof, "metal", 0.45, metal=0.35) if metal_roof else painted("roof_" + roof, roof, "shingle", 0.9),
        "H_door": flat("door_" + door_, door_, 0.42),
    }


def dress(ob, pal):
    """Same mesh, other paint: materials are set on the object, not the mesh."""
    for slot in ob.material_slots:
        m = slot.material
        if m and m.name in pal:
            slot.link = "OBJECT"
            slot.material = pal[m.name]
    return ob
