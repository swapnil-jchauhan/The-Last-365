"""Farm animals, pets and wildlife: body, skeleton and their own movements, all worked out from a table of measurements.

    blender -b --factory-startup -P tools/blender/animals.py [-- cow,dog]
Writes assets/export/animals/SK_<kind>.fbx (all clips inside) and animals.json (how fast each walks and runs).
Everything faces +X. Lengths are metres; the file is written in centimetres like the cars.
"""
import json
import math
import os
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector, noise

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from core import ROOT  # noqa: E402

OUT = os.path.join(ROOT, "assets", "export", "animals")
hexa = lambda h: np.array([((int(h[i:i + 2], 16) / 255) ** 2.2) for i in (0, 2, 4)])
n3 = lambda p, s, k=0: noise.noise(Vector((p[0] * s + k, p[1] * s + 7.1 * k, p[2] * s)))

# h spine height, l hip to shoulder, body half widths (rump, belly, chest), half heights, neck = forward, up, thickness at both ends, head = length, thickness, snout thickness, drop of the snout,
# leg = thickness top, middle, foot; walk = seconds per cycle, run = seconds per cycle and gait, coat = base, second, dark; extras by name
SPECIES = dict(
    cow=dict(h=1.17, l=1.15, w=(.26, .36, .27), t=(.27, .37, .33), neck=(.42, .16, .25, .17), head=(.46, .145, .105, .24), leg=(.135, .062, .062), tail=.85, ears=(.17, .07), horns=(.16, "e8dcc0"), walk=1.25, run=.62, gait="gallop", coat=("ece6da", "17130f", "c99a86"), look="patches", hoof="2a241f", udder=True, tris=7000),
    horse=dict(h=1.36, l=1.12, w=(.25, .29, .24), t=(.27, .31, .33), neck=(.50, .62, .24, .135), head=(.56, .125, .075, .36), leg=(.135, .055, .058), tail=.75, ears=(.13, .035), walk=1.1, run=.5, gait="gallop", coat=("6b3a1f", "0f0b09", "0f0b09"), look="points", hoof="1c1815", mane=True, tris=8000),
    sheep=dict(h=.66, l=.66, w=(.23, .29, .24), t=(.23, .27, .25), neck=(.20, .17, .16, .10), head=(.25, .075, .048, .13), leg=(.075, .030, .030), tail=.14, ears=(.11, .035), walk=.85, run=.42, gait="gallop", coat=("ddd3bf", "2a211b", "2a211b"), look="wool", hoof="1a1512", tris=7000),
    goat=dict(h=.66, l=.62, w=(.14, .20, .15), t=(.17, .22, .20), neck=(.20, .28, .12, .075), head=(.26, .070, .045, .14), leg=(.070, .028, .028), tail=.14, ears=(.13, .035), horns=(.24, "6e6353"), beard=True, walk=.8, run=.4, gait="gallop", coat=("cfc3ae", "6a4a33", "3a2a20"), look="blotch", hoof="231d19", tris=6000),
    pig=dict(h=.56, l=.80, w=(.23, .29, .24), t=(.24, .28, .26), neck=(.20, .02, .22, .17), head=(.34, .145, .070, .13), leg=(.095, .045, .040), tail=.20, ears=(.15, .08), walk=.8, run=.42, gait="gallop", coat=("d9a596", "c98a7c", "8a5a4e"), look="mud", hoof="4a3a32", tris=6000),
    dog=dict(h=.56, l=.50, w=(.095, .115, .115), t=(.11, .115, .15), neck=(.17, .20, .105, .080), head=(.25, .080, .038, .05), leg=(.060, .026, .032), tail=.36, tailup=.35, ears=(.10, .045), up=True, walk=.72, run=.36, gait="gallop", coat=("8a6238", "1d1713", "d8c3a0"), look="saddle", hoof="2a211b", tris=6000),
    cat=dict(h=.245, l=.24, w=(.045, .058, .048), t=(.055, .060, .058), neck=(.058, .070, .046, .040), head=(.070, .046, .029, .016), leg=(.027, .013, .016), tail=.27, tailup=.75, ears=(.048, .030), up=True, walk=.62, run=.32, gait="gallop", coat=("7d6a55", "2b231c", "e6dccb"), look="tabby", hoof="d8cbb6", tris=5000),
    deer=dict(h=.98, l=.84, w=(.15, .19, .16), t=(.19, .20, .21), neck=(.26, .50, .15, .085), head=(.30, .080, .042, .14), leg=(.095, .030, .030), tail=.17, ears=(.17, .05), up=True, antlers=.40, walk=.95, run=.46, gait="gallop", coat=("8f6238", "e9dcc6", "3c2a1c"), look="belly", hoof="15110e", tris=7000),
    wolf=dict(h=.74, l=.68, w=(.125, .15, .165), t=(.145, .15, .205), neck=(.23, .20, .16, .125), head=(.33, .105, .046, .06), leg=(.078, .034, .044), tail=.46, tailup=-.35, ears=(.11, .05), up=True, walk=.8, run=.38, gait="gallop", coat=("77706a", "2a2726", "cfc5b6"), look="saddle", hoof="1c1917", tris=7000),
    bear=dict(h=.98, l=1.02, w=(.31, .37, .33), t=(.34, .37, .39), neck=(.36, .03, .29, .22), head=(.44, .175, .080, .09), leg=(.185, .105, .115), tail=.10, ears=(.10, .075), up=True, walk=1.1, run=.52, gait="gallop", coat=("3f2a1b", "20150e", "8a6a48"), look="grizzle", hoof="171210", tris=8000),
    rabbit=dict(h=.13, l=.15, w=(.055, .058, .042), t=(.068, .062, .050), neck=(.035, .055, .036, .030), head=(.080, .035, .021, .018), leg=(.030, .012, .013), tail=.035, ears=(.105, .022), up=True, walk=.55, run=.36, gait="hop", coat=("8a7256", "5a4836", "e8ddcb"), look="belly", hoof="c9b69a", tris=3500),
    frog=dict(h=.040, l=.055, w=(.022, .032, .030), t=(.016, .021, .020), neck=(.016, .006, .026, .024), head=(.026, .024, .015, .004), leg=(.013, .0065, .008), tail=0, ears=None, walk=.7, run=.5, gait="hop", coat=("5a6a34", "2f3a1c", "cfcba4"), look="belly", hoof="6a8a3c", tris=2500),
    chicken=dict(bird=True, h=.255, l=.15, w=(.060, .085, .070), t=(.070, .088, .080), neck=(.060, .135, .050, .030), head=(.050, .028, .016, .004), leg=(.040, .011, .008), tail=.17, tailup=.9, comb=True, beak=(.032, "d8a63a"), walk=.55, run=.30, gait="bird", coat=("9a4a22", "2a1a14", "d08a3c"), look="hen", hoof="d0a040", tris=4000),
    duck=dict(bird=True, h=.185, l=.20, w=(.060, .095, .080), t=(.055, .080, .075), neck=(.060, .150, .042, .032), head=(.060, .035, .020, .006), leg=(.036, .012, .010), tail=.10, tailup=.25, beak=(.060, "c9a12e"), walk=.55, run=.32, gait="bird", coat=("8f8578", "1f3a26", "4a2f22"), look="mallard", hoof="d2802a", tris=4000),
)


def joints(s):
    """Every joint of the standing animal, {name: point}."""
    h, l = s["h"], s["l"]
    J = dict(hip=Vector((-l / 2, 0, h)), mid=Vector((0, 0, h - s["t"][1] * .10)), sho=Vector((l / 2, 0, h - .02 * h)))
    nx, nz = s["neck"][:2]
    J["n1"] = J["sho"] + Vector((nx * .5, 0, nz * .42))
    J["n2"] = J["sho"] + Vector((nx, 0, nz))
    J["nose"] = J["n2"] + Vector((s["head"][0], 0, -s["head"][3]))
    up = s.get("tailup", -1.6)
    a = Vector((-math.cos(up), 0, math.sin(up))) if up > -1.5 else Vector((-.18, 0, -.98))
    root = J["hip"] + Vector((-s["w"][0] * .75, 0, s["t"][0] * .35))
    curl = Vector((-.10, 0, -.30 if s["kind"] == "dog" else .28 if s["kind"] == "cat" else 0)) if not s.get("bird") else Vector()
    J["t0"], J["t1"], J["t2"] = root, root + (a + curl * -.6).normalized() * s["tail"] * .45, root + a * s["tail"] * .92 + curl * s["tail"] * .8
    for side, q in (("l", 1), ("r", -1)):
        if s.get("bird"):
            y = q * s["w"][1] * .55
            J["b1" + side] = Vector((-.02 * l, y, h * .82)); J["b2" + side] = Vector((.22 * l, y, h * .60)); J["b3" + side] = Vector((-.16 * l, y, h * .33)); J["b4" + side] = Vector((.06 * l, y, h * .035))
            J["w1" + side] = Vector((l * .42, q * s["w"][2] * .95, h * 1.12)); J["w2" + side] = Vector((-l * .62, q * s["w"][0] * 1.15, h * 1.02))
            continue
        y = q * s["w"][2] * .62
        J["f1" + side] = Vector((l * .47, y, h * .76)); J["f2" + side] = Vector((l * .50, y, h * .43)); J["f3" + side] = Vector((l * .47, y, h * .115)); J["f4" + side] = Vector((l * .47 + h * .055, y, h * .03))
        y = q * s["w"][0] * .66
        J["b1" + side] = Vector((-l * .46, y, h * .84)); J["b2" + side] = Vector((-l * .36, y, h * .54)); J["b3" + side] = Vector((-l * .46 - h * .13, y, h * .30)); J["b4" + side] = Vector((-l * .46 - h * .02, y, h * .03))
        if s["gait"] == "hop":                                          # folded hind legs, ready to spring
            y *= 1.25
            J["b1" + side] = Vector((-l * .46, y, h * .80)); J["b2" + side] = Vector((-l * .02, y * 1.35, h * .62)); J["b3" + side] = Vector((-l * .66, y * 1.35, h * .16)); J["b4" + side] = Vector((-l * .10, y * 1.35, h * .05))
    return J


def bones(s):
    B = [("body", "hip", "mid", None), ("chest", "mid", "sho", "body"), ("neck1", "sho", "n1", "chest"), ("neck2", "n1", "n2", "neck1"), ("head", "n2", "nose", "neck2")]
    if s["tail"]:
        B += [("tail1", "t0", "t1", "body"), ("tail2", "t1", "t2", "tail1")]
    for q in "lr":
        if s.get("bird"):
            B += [(f"wing_{q}", "w1" + q, "w2" + q, "chest")]
        else:
            B += [(f"f_up_{q}", "f1" + q, "f2" + q, "chest"), (f"f_lo_{q}", "f2" + q, "f3" + q, f"f_up_{q}"), (f"f_ft_{q}", "f3" + q, "f4" + q, f"f_lo_{q}")]
        B += [(f"b_up_{q}", "b1" + q, "b2" + q, "body"), (f"b_lo_{q}", "b2" + q, "b3" + q, f"b_up_{q}"), (f"b_ft_{q}", "b3" + q, "b4" + q, f"b_lo_{q}")]
    return B


# ---------------------------------------------------------------- flesh
def tube(bm, pts, seg=12):
    """Rings of (point, half width, half height) along a line, closed at both ends."""
    rings = []
    for i, (p, w, t) in enumerate(pts):
        a, b = Vector(pts[max(0, i - 1)][0]), Vector(pts[min(len(pts) - 1, i + 1)][0])
        d = (b - a).normalized()
        side = Vector((0, 1, 0)) if abs(d.y) < .8 else Vector((1, 0, 0))
        up = d.cross(side).normalized()
        side = up.cross(d).normalized()
        rings.append([bm.verts.new(Vector(p) + side * w * math.cos(k * 2 * math.pi / seg) + up * t * math.sin(k * 2 * math.pi / seg)) for k in range(seg)])
    for a, b in zip(rings, rings[1:]):
        for k in range(seg):
            bm.faces.new((a[k], a[(k + 1) % seg], b[(k + 1) % seg], b[k]))
    bm.faces.new(rings[0][::-1]); bm.faces.new(rings[-1])


def flesh(s, J):
    bm = bmesh.new()
    w, t = s["w"], s["t"]
    x = lambda v, dx, dz: Vector(v) + Vector((dx, 0, dz))
    bird = s.get("bird")
    tube(bm, [(x(J["hip"], -w[0] * 1.0, t[0] * .05), w[0] * .30, t[0] * .30), (x(J["hip"], -w[0] * .75, 0), w[0] * .74, t[0] * .74), (x(J["hip"], -.0, 0), w[0], t[0]), (J["hip"].lerp(J["mid"], .55), (w[0] + w[1]) / 2, (t[0] + t[1]) / 2),
              (x(J["mid"], 0, -t[1] * .10), w[1], t[1]), (J["mid"].lerp(J["sho"], .5), (w[1] + w[2]) / 2 * 1.02, (t[1] + t[2]) / 2), (x(J["sho"], 0, -t[2] * .10), w[2], t[2]), (x(J["sho"], w[2] * .62, -t[2] * .10), w[2] * .70, t[2] * .72),
              (x(J["sho"], w[2] * .98, -t[2] * .06), w[2] * .28, t[2] * .32)], 20)
    a, b = s["neck"][2:]
    tube(bm, [(x(J["sho"], -a * .5, -a * .10), a * .62, a * 1.0), (x(J["sho"], a * .25, 0), a * .66, a * 1.0), (J["n1"], (a + b) / 2 * .74, (a + b) / 2 * .98), (J["n2"], b * .80, b * .92), (J["n2"].lerp(J["nose"], .12), b * .5, b * .5)], 16)
    ln, hr, sr, _ = s["head"]
    d = (J["nose"] - J["n2"]).normalized()
    wide = .86 if s["gait"] != "hop" else 1.1
    tube(bm, [(J["n2"] - d * hr * .75, hr * .42, hr * .5), (J["n2"] - d * hr * .2, hr * .86 * wide, hr * .92), (J["n2"] + d * ln * .22, hr * wide, hr), (J["n2"] + d * ln * .42, hr * .80 * wide, hr * .82), (J["n2"].lerp(J["nose"], .62), (hr * .35 + sr * .75), (hr * .36 + sr * .72)),
              (J["n2"].lerp(J["nose"], .86), sr, sr * 1.02), (J["nose"], sr * .82, sr * .80), (J["nose"] + d * sr * .35, sr * .35, sr * .35)], 14)
    top, mid, foot = s["leg"]
    for q in "lr":
        if not bird:
            f1, f2, f3, f4 = (J[f"f{i}{q}"] for i in (1, 2, 3, 4))
            tube(bm, [(f1 + Vector((-.02 * s["h"], 0, top * .9)), top * .55, top * .95), (f1, top * .72, top * 1.05), (f1.lerp(f2, .5), top * .52, top * .70), (f1.lerp(f2, .88), mid * .92, mid * 1.12), (f2, mid * 1.02, mid * 1.12), (f2.lerp(f3, .3), mid * .72, mid * .78),
                      (f2.lerp(f3, .8), mid * .66, mid * .72), (f3, foot * .88, foot * .95), (f4 + Vector((-foot * .25, 0, foot * .1)), foot * .95, foot * 1.05), (f4 + Vector((0, 0, -s["h"] * .028)), foot * 1.02, foot * 1.15)], 10)
        b1, b2, b3, b4 = (J[f"b{i}{q}"] for i in (1, 2, 3, 4))
        toe = 1.7 if s["gait"] == "hop" else 1.0
        tube(bm, [(b1 + Vector((0, 0, top * .8)), top * .55, top * 1.1), (b1, top * .86, top * 1.45), (b1.lerp(b2, .5), top * .80, top * 1.25), (b2, top * .58, top * .84), (b2.lerp(b3, .5), mid * 1.02, mid * 1.30), (b3, mid * .74, mid * .98),
                  (b3.lerp(b4, .5), mid * .66, mid * .74), (b3.lerp(b4, .9), foot * .88, foot * .95), (b4 + Vector((0, 0, -s["h"] * .028)), foot * 1.02 * toe, foot * 1.15)], 10)
    if s["tail"] and not (s.get("mane") or bird):
        thick = dict(cow=.022, sheep=.045, goat=.03, pig=.014, dog=.032, cat=.012, deer=.04, wolf=.055, bear=.05, rabbit=.022)[s["kind"]]
        tube(bm, [(J["t0"] + (J["t0"] - J["t1"]) * .2, thick, thick), (J["t0"], thick, thick), (J["t1"], thick * (.95 if s["kind"] in ("cow", "cat") else 1.25), thick * (.95 if s["kind"] in ("cow", "cat") else 1.25)), (J["t2"], thick * (1.6 if s["kind"] == "cow" else .5), thick * (1.6 if s["kind"] == "cow" else .5))], 8)
    if s.get("udder"):
        tube(bm, [(x(J["hip"], .10, -t[0] * .9), .13, .13), (x(J["hip"], .22, -t[0] * 1.28), .12, .12), (x(J["hip"], .34, -t[0] * 1.05), .08, .08)], 10)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new("SK_" + s["kind"])
    bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new("SK_" + s["kind"], me)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    for kind, kw in (("REMESH", dict(mode="VOXEL", voxel_size=max(s["leg"][1] * .36, s["h"] * .0085), use_smooth_shade=True)), ("SMOOTH", dict(factor=.5, iterations=5))):
        m = ob.modifiers.new(kind, kind)
        for k, v in kw.items():
            setattr(m, k, v)
        bpy.ops.object.modifier_apply(modifier=m.name)
    if s["look"] == "wool":                                            # locks of wool everywhere but the face and the legs
        for v in ob.data.vertices:
            if v.co.z > s["h"] * .52 and v.co.x < J["n2"].x - .02:
                v.co += v.normal * (.030 + .026 * abs(n3(v.co, 17)) + .014 * n3(v.co, 38, 3))
    n = sum(len(p.vertices) - 2 for p in ob.data.polygons)
    if n > s["tris"]:
        m = ob.modifiers.new("d", "DECIMATE"); m.ratio = s["tris"] / n
        bpy.ops.object.modifier_apply(modifier="d")
    return ob


def trimmings(s, J):
    """Hard and thin pieces that ride on one bone: eyes, ears, horns, hooves, beak, comb, feathers. [(bone, mesh function, colour)]"""
    ln, hr, sr, _ = s["head"]
    d = (J["nose"] - J["n2"]).normalized()
    up = Vector((-d.z, 0, d.x))
    out = []
    at = lambda f, side, lift: J["n2"] + d * ln * f + Vector((0, side, 0)) + up * lift
    ball = lambda p, r: lambda bm: bmesh.ops.create_uvsphere(bm, u_segments=10, v_segments=7, radius=r, matrix=Matrix.Translation(p))
    path = lambda pts, seg=8: lambda bm: tube(bm, pts, seg)
    hop = s["gait"] == "hop"
    for q in (1, -1):
        e = hr * (.17 if not hop else .26 if s["kind"] == "rabbit" else .20) * (1.35 if s["kind"] == "cat" else 1) if not s.get("bird") else hr * .22
        out.append(("head", ball(at(.33 if not hop else .30, q * hr * (.70 if not hop else .82), hr * (.40 if s["kind"] != "frog" else .85)), e * 1.05), "eye"))
        if s.get("ears"):
            a, b = s["ears"]
            r = at(.02, q * hr * .55, hr * .72)
            tip = r + (up * a - d * a * .15 + Vector((0, q * a * .28, 0)) if s.get("up") else Vector((0, q * a * .92, 0)) - d * a * .15 - up * a * .30)
            out.append(("head", path([(r.lerp(tip, -.12), b * .5, b * .22), (r.lerp(tip, .35), b, b * .20), (r.lerp(tip, .75), b * .62, b * .14), (tip, b * .12, b * .06)]), "second" if s["look"] in ("points", "wool", "patches") else "coat"))
        if s.get("horns"):
            a, c = s["horns"]
            r = at(.0, q * hr * .42, hr * .80)
            if s["kind"] == "goat":
                P = [r, r + up * a * .5 - d * a * .15, r + up * a * .8 - d * a * .6 + Vector((0, q * .04, 0)), r + up * a * .6 - d * a * 1.05 + Vector((0, q * .07, 0))]
            else:
                P = [r, r + Vector((0, q * a * .55, 0)) + up * a * .12, r + Vector((0, q * a * .9, 0)) + up * a * .5, r + Vector((0, q * a * .82, 0)) + up * a * .95]
            out.append(("head", path([(p, .024 * (1 - i * .28), .024 * (1 - i * .28)) for i, p in enumerate(P)]), c))
        if s.get("antlers"):
            a = s["antlers"]
            r = at(.02, q * hr * .4, hr * .8)
            beam = [r, r + up * a * .4 - d * a * .25 + Vector((0, q * a * .22, 0)), r + up * a * .8 - d * a * .10 + Vector((0, q * a * .48, 0)), r + up * a * 1.05 + d * a * .08 + Vector((0, q * a * .42, 0))]
            out.append(("head", path([(p, .015 * (1 - i * .24), .015 * (1 - i * .24)) for i, p in enumerate(beam)], 6), "8a7354"))
            for i, f in ((0, .35), (1, .3), (2, .28)):
                b = beam[i].lerp(beam[i + 1], .75)
                out.append(("head", path([(b, .010, .010), (b + up * a * f * .7 + d * a * f * .55, .003, .003)], 6), "8a7354"))
    if s.get("beard"):
        r = at(.62, 0, -hr * .75)
        out.append(("head", path([(r, .022, .03), (r - Vector((.01, 0, .07)), .016, .022), (r - Vector((.0, 0, .14)), .003, .004)]), "coat"))
    if s.get("beak"):
        a, c = s["beak"]
        n = J["nose"]
        flat = 1.5 if s["kind"] == "duck" else .75
        out.append(("head", path([(n - d * a * .3, sr * .8, sr * .75), (n + d * a * .35, sr * .72 * flat, sr * .42), (n + d * a, sr * (.75 if flat > 1 else .10), sr * .14)]), c))
    if s.get("comb"):
        for i in range(4):
            r = at(-.10 + i * .20, 0, hr * .85)
            out.append(("head", path([(r - up * .006, .003, .009), (r + up * (.018 - abs(i - 1.4) * .003), .002, .004)], 6), "a81712"))
        r = at(.62, 0, -hr * .85)
        out.append(("head", path([(r, .004, .007), (r - Vector((0, 0, .026)), .005, .006)], 6), "a81712"))
    if s.get("bird"):
        for q in "lr":
            k = 1 if q == "l" else -1
            a, b = J["w1" + q], J["w2" + q]
            out.append((f"wing_{q}", path([(a + Vector((s["l"] * .16, -k * .012, -.02)), .006, s["t"][1] * .30), (a.lerp(b, .25) + Vector((0, k * .010, -.02)), .012, s["t"][1] * .62), (a.lerp(b, .65), .011, s["t"][1] * .52), (b, .005, s["t"][1] * .16)], 10), "second" if s["kind"] == "chicken" else "third"))
            for i in (-1, 0, 1):                                       # toes
                p = J["b4" + q]
                out.append((f"b_ft_{q}", path([(p + Vector((-.004, 0, 0)), .005, .005), (p + Vector((.034, i * .017, -.006)), .003 if s["kind"] != "duck" else .008, .003)], 6), s["hoof"]))
        for i in range(-3, 4):                                         # tail feathers
            a, b = J["t0"], J["t2"]
            z = Vector((0, i * .011 * s["tail"] / .17, 0))
            out.append(("tail1", path([(a + z * .5, .010, .018), (a.lerp(b, .6) + z * 1.4 + Vector((0, 0, .012 - abs(i) * .006)), .008, .022), (b + z * 1.9 - Vector((abs(i) * .008, 0, abs(i) * .012)), .003, .006)], 6), "second"))
    if s.get("mane"):
        for i in range(22):
            f = i / 21
            p = J["sho"].lerp(J["n1"], f * 2) if f < .5 else J["n1"].lerp(J["n2"], f * 2 - 1)
            r = (s["neck"][2] * (1 - f) + s["neck"][3] * f) * .92
            n = Vector((-.62, 0, .78))
            out.append(("neck1" if f < .5 else "neck2", path([(p + n * r * .9, .022, .06), (p + n * (r + .05) + Vector((-.02, .05, 0)), .020, .065), (p + n * (r - .02) + Vector((-.03, .115, -.10)), .012, .055), (p + n * (r - .10) + Vector((-.03, .125, -.20)), .004, .02)]), "second"))
        out.append(("head", path([(at(-.05, 0, hr * .9), .03, .03), (at(.16, 0, hr * 1.12), .035, .02), (at(.34, 0, hr * 1.02), .012, .008)]), "second"))
        a, b, c = J["t0"], J["t1"], J["t2"]
        out.append(("tail1", path([(a, .035, .035), (a.lerp(b, .5) + Vector((-.05, 0, 0)), .05, .05), (b, .062, .06), (b.lerp(c, .3), .065, .06)]), "second"))
        out.append(("tail2", path([(b.lerp(c, -.2), .06, .055), (b.lerp(c, .4), .068, .06), (b.lerp(c, .8), .045, .04), (c + Vector((0, 0, -.06)), .008, .008)]), "second"))
    return out


def paint(s, p, J, nz):
    """Coat colour of one point."""
    base, second, third = (hexa(c) for c in s["coat"])
    h, look = s["h"], s["look"]
    z, x = p[2] / h, p[0]
    mix = lambda a, b, f: a + (b - a) * min(1, max(0, f))
    head = x > J["n2"].x - s["head"][1] * .4 and p[2] > min(J["nose"].z, J["n2"].z) - s["head"][1] * 1.6
    snout = max(0.0, (x - J["n2"].x) / (J["nose"].x - J["n2"].x)) if head else 0
    c = base * (.92 + .16 * n3(p, 9 / h))
    if look == "patches":
        c = mix(c, second, (n3(p, 2.1 / h, 5) + .06) * 14)
        c = mix(c, third, (snout - .86) * 9)
        c = mix(c, third, (.62 - z) * 12 if -.42 < x < -.1 and abs(p[1]) < .14 else 0)
    elif look == "points":
        c = mix(c, second, (.36 - z) * 7); c = mix(c, second * 1.6, (snout - .72) * 4)
        c = mix(c, hexa("e8e2d8"), (1.0 - abs(p[1]) / .028) * 3 if head and .1 < snout < .62 and nz.dot(Vector((.35, 0, .94))) > .6 else 0)
    elif look == "wool":
        c = mix(base * (.80 + .30 * abs(n3(p, 26))), second, (.50 - z) * 14 if z < .55 else 0)
        c = mix(c, second, 1 if head else 0)
    elif look == "blotch":
        c = mix(c, second, (n3(p, 2.6 / h, 9) - .02) * 9); c = mix(c, third, (.30 - z) * 5)
    elif look == "mud":
        c = mix(c, second, (n3(p, 4 / h, 2)) * 2); c = mix(c, hexa("5a4434"), (.42 - z) * 3.4 * (.7 + n3(p, 7 / h, 4))); c = mix(c, third, (snout - .92) * 8)
    elif look == "saddle":
        back = nz.z * .6 + (z - .92) * 3
        c = mix(c, second, back * 2.0 + n3(p, 6 / h) * .5 if not head else (snout - .45) * 2.4)
        c = mix(c, third, (-nz.z - .35) * 2.2); c = mix(c, third, (.33 - z) * 3)
    elif look == "tabby":
        c = mix(c, second, (math.sin(x * 62 / (h / .245) + 2.4 * n3(p, 9 / h)) - .25) * 1.6 if nz.z > -.45 else 0)
        c = mix(c, third, (-nz.z - .45) * 3); c = mix(c, third, (snout - .6) * 3)
    elif look == "belly":
        c = mix(c, second, (-nz.z - .30) * 2.8); c = mix(c, third if s["kind"] != "frog" else second, (snout - .85) * 6)
        if s["kind"] == "frog":
            c = mix(mix(base * (.9 + .3 * n3(p, 90)), second, (n3(p, 130, 3) - .12) * 9), third, (-nz.z - .2) * 3)
    elif look == "grizzle":
        c = mix(c, second, (.45 - z) * 2.4); c = mix(c, third, (nz.z - .55 + n3(p, 8)) * .8); c = mix(c, third, (snout - .55) * 2.6)
    elif look == "hen":
        c = mix(c, third, (x - J["sho"].x) * 9 + n3(p, 40) * .5); c = mix(c, second, (J["hip"].x - x) * 9)
        c = mix(c, hexa(s["hoof"]), (.42 - z) * 14); c = mix(c, hexa("a81712"), (snout - .25) * 4)
    elif look == "mallard":
        c = mix(c, third, (J["sho"].x - .03 - x) * -14); c = mix(c, hexa("efe9dc"), 1 - abs((p[2] - J["n1"].z) / .010) if x > J["sho"].x else 0)
        c = mix(c, second, (p[2] - J["n1"].z) * 60 if x > J["sho"].x - .02 else 0); c = mix(c, hexa(s["hoof"]), (.40 - z) * 14)
    if not s.get("bird") and s["kind"] not in ("cat", "frog", "rabbit", "dog", "wolf", "bear"):
        c = mix(c, hexa(s["hoof"]), (.060 - z) * 60)
    if s["kind"] == "cat":
        c = mix(c, hexa("8a5048"), (snout - .97) * 20)
    elif look not in ("hen", "mallard") and snout > .93 and s["kind"] not in ("frog", "pig"):
        c = mix(c, hexa("1a1311"), (snout - .95) * 18)
    return np.clip(c, 0, 1)


def body(kind):
    s = dict(SPECIES[kind], kind=kind)
    J, BN = joints(s), bones(s)
    ob = flesh(s, J)
    arm = bpy.data.armatures.new("Armature")
    rig = bpy.data.objects.new("Armature", arm)
    bpy.context.scene.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    r = arm.edit_bones.new("root"); r.head, r.tail = (0, 0, 0), (0, s["h"] * .3, 0); r.use_deform = False
    for n, a, b, par in BN:
        e = arm.edit_bones.new(n)
        e.head, e.tail, e.roll = J[a], J[b], 0
        e.parent = arm.edit_bones[par or "root"]
        if n.startswith("wing"):
            e.use_deform = False
    bpy.ops.object.mode_set(mode="OBJECT")
    for o in bpy.data.objects:
        o.select_set(o in (rig, ob))
    big = Matrix.Scale(10 / s["h"], 4)                                  # the heat solver dislikes tiny meshes
    ob.data.transform(big); arm.transform(big)
    bpy.ops.object.parent_set(type="ARMATURE_AUTO")
    ob.data.transform(big.inverted()); arm.transform(big.inverted())
    loose = [v.index for v in ob.data.vertices if not v.groups]
    if loose:                                                          # nearest bone for whatever the solver left out
        segs = [(n, J[a], J[b]) for n, a, b, _ in BN if not n.startswith("wing")]
        for i in loose:
            c = ob.data.vertices[i].co
            near = min(segs, key=lambda g: (c - (g[1] + (g[2] - g[1]) * min(1, max(0, (c - g[1]).dot(g[2] - g[1]) / max(1e-9, (g[2] - g[1]).length_squared))))).length)
            ob.vertex_groups[near[0]].add([i], 1.0, "REPLACE")
    for b in arm.bones:
        b.use_deform = b.name != "root"
    me = ob.data
    fur, eye = (bpy.data.materials.get(n) or bpy.data.materials.new(n) for n in ("fur", "eye"))
    me.materials.append(fur); me.materials.append(eye)
    col = [paint(s, v.co, J, v.normal) for v in me.vertices]
    bm = bmesh.new(); bm.from_mesh(me)
    dl = bm.verts.layers.deform.verify()
    names = {g.name: g.index for g in ob.vertex_groups}
    for bone, fn, c in trimmings(s, J):
        if bone not in names:
            names[bone] = ob.vertex_groups.new(name=bone).index
        b2 = bmesh.new(); fn(b2); bmesh.ops.recalc_face_normals(b2, faces=b2.faces)
        tmp = bpy.data.meshes.new("t"); b2.to_mesh(tmp); b2.free()
        n0, f0 = len(bm.verts), len(bm.faces)
        bm.from_mesh(tmp); bpy.data.meshes.remove(tmp)
        bm.verts.ensure_lookup_table(); bm.faces.ensure_lookup_table()
        rgb = hexa({"coat": s["coat"][0], "second": s["coat"][1], "third": s["coat"][2], "eye": "0a0706"}.get(c, c))
        for v in bm.verts[n0:]:
            v[dl].clear(); v[dl][names[bone]] = 1.0
            col.append(rgb * (.92 + .16 * n3(v.co, 60)))
        for f in bm.faces[f0:]:
            f.material_index, f.smooth = int(c == "eye"), True
    bm.to_mesh(me); bm.free()
    a = me.color_attributes.new("Color", "BYTE_COLOR", "CORNER")
    vi = np.empty(len(me.loops), np.int32); me.loops.foreach_get("vertex_index", vi)
    a.data.foreach_set("color", np.c_[np.array(col)[vi], np.ones(len(vi))].astype(np.float32).ravel())
    me.color_attributes.render_color_index = 0
    me.color_attributes.active_color_index = 0
    for p in me.polygons:
        p.use_smooth = True
    uv = me.uv_layers.new(name="UVMap")
    co = np.array([v.co[:] for v in me.vertices])[vi]
    uv.data.foreach_set("uv", np.c_[co[:, 0] + co[:, 1], co[:, 2]].astype(np.float32).ravel())
    return s, J, BN, ob, rig


# ---------------------------------------------------------------- movement
UNIT = 1 if os.environ.get("LOOK") else 100                          # LOOK=1 keeps metres, to draw them in Blender
S1 = lambda c: math.sin(2 * math.pi * c)
ease = lambda t: t * t * (3 - 2 * t)
Y = Vector((0, 1, 0))


def reach(a, c, l1, l2, front):
    """Where the joint between two bones goes so that they join a to c in the leg's own plane."""
    v = c - a
    d = max(1e-6, min(v.length, (l1 + l2) * .9995))
    v = v.normalized()
    c = a + v * d
    x = (l1 * l1 - l2 * l2 + d * d) / (2 * d)
    side = v.cross(Y).normalized()
    if (side.x > 0) != front:
        side = -side
    return a + v * x + side * math.sqrt(max(0, l1 * l1 - x * x)), c


class Mover:
    def __init__(self, s, J, BN, rig):
        self.s, self.J, self.BN, self.rig = s, J, BN, rig
        self.rest = {b.name: b.matrix_local.copy() for b in rig.data.bones}
        self.kin = {b.name: b.parent.name if b.parent else None for b in rig.data.bones}
        h, l = s["h"], s["l"]
        self.legs = [q + e for e in (("b",) if s.get("bird") else ("f", "b")) for q in ("",)]

    def solve(self, P):
        """P: dz, dx, pitch (nose up, degrees), roll, yaw, chest, neck, head (added pitch), look (yaw), tail (pitch, yaw), wing (degrees), feet {(leg, side): (dx, dz, tip)} or directions {(leg, side): (up, lo, ft) angles}."""
        J, s = self.J, self.s
        rad = math.radians
        rot = lambda pitch, yaw=0, roll=0: Quaternion((0, 0, 1), rad(yaw)) @ Quaternion((0, 1, 0), rad(-pitch)) @ Quaternion((1, 0, 0), rad(roll))
        Q, H = {}, {}
        hip = J["hip"] + Vector((P.get("dx", 0), 0, P.get("dz", 0)))
        q = rot(P.get("pitch", 0), P.get("yaw", 0), P.get("roll", 0))
        Q["body"], H["body"] = q, hip
        on = lambda bone, at, p: H[bone] + Q[bone] @ (J[p] - J[at])
        q2 = rot(P.get("pitch", 0) + P.get("chest", 0), P.get("yaw", 0) + P.get("bend", 0), P.get("roll", 0) * .6)
        Q["chest"], H["chest"] = q2, on("body", "hip", "mid")
        nk, look = P.get("pitch", 0) * P.get("follow", 1) + P.get("chest", 0) * .5 + P.get("neck", 0), P.get("look", 0)
        Q["neck1"], H["neck1"] = rot(nk * .85, look * .35), on("chest", "mid", "sho")
        Q["neck2"], H["neck2"] = rot(nk, look * .7), on("neck1", "sho", "n1")
        Q["head"], H["head"] = rot(P.get("head", 0), look, P.get("tilt", 0)), on("neck2", "n1", "n2")
        self.nose = on("head", "n2", "nose")
        if s["tail"]:
            tp, ty = P.get("tail", (0, 0))
            Q["tail1"], H["tail1"] = rot(P.get("pitch", 0) - tp, ty), on("body", "hip", "t0")
            Q["tail2"], H["tail2"] = rot(P.get("pitch", 0) - tp * 1.5, ty * 1.9), on("tail1", "t0", "t1")
        for side in "lr":
            if s.get("bird"):
                k = 1 if side == "l" else -1
                w = P.get("wing", 0)
                Q["wing_" + side], H["wing_" + side] = q2 @ Quaternion((1, 0, 0), rad(k * w)) @ Quaternion((0, 0, 1), rad(-k * w * .8)), on("chest", "mid", "w1" + side)
            for e in (("b",) if s.get("bird") else ("f", "b")):
                a, b, c, d = (J[f"{e}{i}{side}"] for i in (1, 2, 3, 4))
                top = on("chest", "mid", f"{e}1{side}") if e == "f" else on("body", "hip", f"{e}1{side}")
                if (e, side) in P.get("dirs", {}):
                    out = []
                    for (u, v), ang in zip(((a, b), (b, c), (c, d)), P["dirs"][(e, side)]):   # degrees: 0 forward, -90 down
                        r = v - u
                        out.append(Quaternion((0, 1, 0), -(rad(ang) - math.atan2(r.z, r.x))))
                else:
                    dx, dz, tip = P.get("feet", {}).get((e, side), (0, 0, 0))
                    ft = Quaternion((0, 1, 0), rad(tip))
                    toe = Vector((d.x + dx, top.y, d.z + dz))
                    ank = toe - ft @ (d - c)
                    knee, ank = reach(top, ank, (b - a).length, (c - b).length, front=e == "f" and s["gait"] != "hop" or e == "b")
                    out = [(b - a).rotation_difference(knee - top), (c - b).rotation_difference(ank - knee), ft]
                for n, r, at in zip(("up", "lo", "ft"), out, (a, b, c)):
                    Q[f"{e}_{n}_{side}"] = r
        # into the local terms Blender keys
        W, basis = {"root": self.rest["root"]}, {}
        for n in [b[0] for b in self.BN]:
            par = self.kin[n]
            base = W[par] @ self.rest[par].inverted() @ self.rest[n]
            want = (Q[n] @ self.rest[n].to_quaternion()).to_matrix().to_4x4()
            want.translation = H["body"] if n == "body" else base.translation
            W[n] = want
            basis[n] = base.inverted() @ want
        return basis

    def clip(self, name, frames, fn, step=1):
        act = bpy.data.actions.new(name)
        ad = self.rig.animation_data or self.rig.animation_data_create()
        ad.action = act
        last = {}
        for i in range(0, frames + 1, step):
            for n, m in self.solve(fn((i % frames) / frames)).items():
                pb = self.rig.pose.bones[n]
                q = m.to_quaternion()
                if n in last and last[n].dot(q) < 0:
                    q.negate()
                last[n] = q
                pb.rotation_mode, pb.rotation_quaternion = "QUATERNION", q
                pb.keyframe_insert("rotation_quaternion", frame=i)
                if n == "body":
                    pb.location = m.translation * UNIT
                    pb.keyframe_insert("location", frame=i)
        ad.action = None
        t = ad.nla_tracks.new(); t.name = name
        t.strips.new(name, 0, act).name = name


def moves(s, J, BN, rig):
    M = Mover(s, J, BN, rig)
    h, l, bird, hop = s["h"], s["l"], s.get("bird"), s["gait"] == "hop"
    legs = [("b", q) for q in "lr"] if bird else [(e, q) for e in "fb" for q in "lr"]
    speeds = {}

    def step(ph, stride, duty, lift, tip):
        ph %= 1.0
        if ph < duty:
            return (stride * (.5 - ph / duty), 0.0, 14 * max(0, ph / duty - .7) / .3)
        t = (ph - duty) / (1 - duty)
        return (stride * (ease(t) - .5), lift * math.sin(math.pi * t) ** 1.2, tip * math.sin(math.pi * min(1, t * 1.25)) + 14 * (1 - min(1, t * 3)))

    # ---- walk: four beats, one foot after the other; birds stride and hold the head still
    T, stride = s["walk"], h * (.62 if not bird else .55)
    beat = {("b", "l"): 0, ("f", "l"): .25, ("b", "r"): .5, ("f", "r"): .75}
    def walk(k):
        P = dict(dz=h * .012 * S1(2 * k + .1) - h * .012, roll=2.2 * S1(k + .1), bend=3 * S1(k), neck=3 * S1(2 * k + .2), head=2 * S1(2 * k), tail=(6, 12 * S1(k)))
        P["feet"] = {g: step(k + beat[g], stride, .64, h * .10, 34) for g in legs}
        if bird:
            P.update(roll=5 * S1(k), neck=11 * S1(2 * k), dz=-h * .03 + h * .02 * S1(2 * k), tail=(0, 5 * S1(k)))
        return P
    def leap(k, big):                                                  # rabbit, frog: both hind legs push, then a flight
        fly = max(0.0, math.sin(math.pi * min(1, max(0, (k - .18) / .62))))
        out = max(0.0, math.sin(math.pi * min(1, max(0, (k - .05) / .55))))
        st = h * (1.7 if not big else 3.2)
        return dict(dz=h * (.35 + .55 * big) * fly, pitch=16 * S1(k + .02) * (1 + .5 * big), neck=0, follow=.4, feet={("b", q): (-st * .55 * out + h * .25 * S1(k + .55) * .4, h * (.30 + .5 * big) * fly, 62 * out) for q in "lr"} | {("f", q): (st * .16 * S1(k - .1), h * (.42 + .5 * big) * fly, 30 * fly) for q in "lr"}, tail=(0, 0))
    if hop:
        M.clip("walk", 18, lambda k: leap(k, 0)); speeds["walk"] = h * 1.7 / .6
        M.clip("run", 13, lambda k: leap(k, 1)); speeds["run"] = h * 3.2 * 2.2 / (13 / 30)
    else:
        n = round(T * 30)
        M.clip("walk", n, walk); speeds["walk"] = stride / (.64 * n / 30)
        # ---- run: birds sprint with half open wings, the rest gallop with the back bending
        n = max(8, round(s["run"] * 30))
        if bird:
            st = h * 1.0
            M.clip("run", n, lambda k: dict(dz=h * .03 * S1(2 * k), pitch=-9, roll=7 * S1(k), neck=-16 + 6 * S1(2 * k), wing=38 + 26 * S1(2 * k), tail=(8, 0), feet={("b", q): step(k + o, st, .42, h * .24, 60) for q, o in (("l", 0), ("r", .5))}))
            speeds["run"] = st / (.42 * n / 30)
        else:
            st, duty = h * 1.28, .30
            gal = {("b", "l"): 0, ("b", "r"): .10, ("f", "l"): .46, ("f", "r"): .58}
            flex = {"cat": 26, "dog": 22, "wolf": 20, "bear": 12, "cow": 5, "horse": 5, "pig": 5}.get(s["kind"], 9)
            M.clip("run", n, lambda k: dict(dz=h * (.05 * S1(k + .28) - .035), pitch=6.5 * S1(k + .52), chest=flex * S1(k + .30), neck=9 * S1(k + .02) - 7, head=4 * S1(k) - 2, tail=(-38 if s["kind"] != "deer" else -80, 6 * S1(k)),
                                            feet={g: step(k + gal[g], st, duty, h * .26, 74) for g in legs}))
            speeds["run"] = st / (duty * n / 30)
    # ---- standing, looking about
    breathe = lambda k: h * .005 * S1(3 * k)
    M.clip("idle", 150, lambda k: dict(dz=breathe(k), chest=.6 * S1(3 * k), look=24 * S1(k) * ease(abs(S1(k))) + 3 * S1(3 * k), neck=2.5 * S1(2 * k), head=3 * S1(2 * k + .2), tail=(3 * S1(2 * k), 22 * S1(3 * k) if s["kind"] not in ("dog", "horse", "cow") else 30 * S1(6 * k))), 5)
    # ---- head to the ground: grazing, sniffing, pecking. The neck angle that takes the nose there is searched for.
    down = -40.0 if not bird else -55.0
    lo, hi = -150.0, 10.0
    for _ in range(22):
        mid = (lo + hi) / 2
        M.solve(dict(neck=mid, head=down, pitch=-4 if not bird else -14, dz=-h * .02))
        lo, hi = (mid, hi) if M.nose.z < h * .03 else (lo, mid)
    neck = hi
    if bird:
        def feed(k):
            a = max(0.0, S1(3 * k)) ** .6 if k < .67 else 0.0
            return dict(pitch=-14 * a, neck=neck * a, head=down * a, dz=-h * .02 * a, look=20 * S1(k) * (1 - a), tail=(0, 0))
        M.clip("eat", 100, feed, 2)
    else:
        M.clip("eat", 120, lambda k: dict(pitch=-4, dz=-h * .02, neck=neck + 2.5 * S1(4 * k), head=down + 5 * S1(8 * k), look=13 * S1(k), tail=(0, 24 * S1(2 * k))), 4)
    # ---- lying down asleep, legs folded under
    floor = -(h - s["t"][1] * 1.06) if not hop else -h * .32
    if bird:
        M.clip("sleep", 90, lambda k: dict(dz=-(h - s["t"][1] * 1.0) + h * .010 * S1(k), neck=-34, head=-6, look=70, tail=(0, 0), dirs={("b", q): (-20, 175, 5) for q in "lr"}), 6)
    elif hop:
        M.clip("sleep", 90, lambda k: dict(dz=floor + h * .02 * S1(k), neck=-14, head=-6), 6)
    else:
        M.clip("sleep", 90, lambda k: dict(dz=floor + h * .010 * S1(k), pitch=-1, roll=6, neck=-38 if s["neck"][1] > .1 * h else -10, head=-6, look=38, tail=(-20 if s["tail"] < .5 else 10, 50),
                                          dirs={("f", "l"): (-8, 178, 176), ("f", "r"): (-10, 178, 176), ("b", "l"): (-12, 192, 2), ("b", "r"): (-14, 192, 2)}), 6)
    # ---- sitting up: dogs, cats, wolves, bears
    if s["kind"] in ("dog", "cat", "wolf", "bear"):
        low = h * .30
        front = sum((J[a + "l"] - J[b + "l"]).length for a, b in (("f1", "f2"), ("f2", "f3"))) + J["f3l"].z
        tilt = math.degrees(math.asin(max(-.95, min(.95, (front * .98 + (h - J["f1l"].z) * .8 - low) / l))))
        def sit(k):
            P = dict(dz=low - h, pitch=tilt, neck=-tilt * .35 + 2 * S1(k), follow=.35, head=2 * S1(2 * k), look=26 * S1(k), tail=(-tilt - 10, 26 * S1(4 * k)), dirs={("b", q): (12, 215, -4) for q in "lr"})
            M.solve(P)
            P["feet"] = {("f", q): (-l * (1 - math.cos(math.radians(tilt))) + .06 * h, 0, 0) for q in "lr"}
            return P
        M.clip("sit", 120, sit, 4)
    # ---- a predator's bite, a farm animal's kick of the head
    if s["kind"] in ("wolf", "bear", "dog"):
        M.clip("bite", 24, lambda k: dict(dx=l * .22 * max(0, S1(k)), pitch=10 * S1(k), neck=20 * S1(k + .1), head=-24 * S1(k + .08), look=14 * S1(2 * k), tail=(-20, 0), feet={("f", q): (l * .20 * max(0, S1(k)), h * .10 * max(0, S1(k + (0 if q == "l" else -.1))), 0) for q in "lr"}))
    return speeds


def main(kinds):
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, "animals.json")
    info = json.load(open(path)) if os.path.exists(path) else {}
    for kind in kinds:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.context.scene.render.fps = 30
        s, J, BN, ob, rig = body(kind)
        speeds = moves(s, J, BN, rig)
        lowest = min((v.co.z for v in ob.data.vertices))
        if os.environ.get("LOOK"):
            continue
        big = Matrix.Scale(100, 4)
        ob.data.transform(big); rig.data.transform(big)
        bpy.context.scene.unit_settings.scale_length = .01
        for o in bpy.data.objects:
            o.select_set(o in (rig, ob))
        bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, f"SK_{kind}.fbx"), use_selection=True, object_types={"MESH", "ARMATURE"}, mesh_smooth_type="FACE", use_mesh_modifiers=False, add_leaf_bones=False, colors_type="LINEAR",
                                 axis_forward="-Z", axis_up="Y", primary_bone_axis="Y", secondary_bone_axis="X", apply_scale_options="FBX_SCALE_NONE", path_mode="STRIP", use_triangles=True,
                                 bake_anim=True, bake_anim_use_all_bones=True, bake_anim_use_nla_strips=True, bake_anim_use_all_actions=False, bake_anim_force_startend_keying=True, bake_anim_simplify_factor=0)
        info[kind] = dict(speeds, h=s["h"], l=s["l"], clips=[a.name for a in bpy.data.actions], tris=sum(len(p.vertices) - 2 for p in ob.data.polygons), low=lowest)
        print("ANIMAL", kind, info[kind])
    json.dump(info, open(path, "w"), indent=1)


if __name__ == "__main__":
    extra = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    main(extra[0].split(",") if extra else list(SPECIES))
