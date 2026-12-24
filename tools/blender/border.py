"""What blocks each way out of Pinehollow. Never an invisible wall: rock, wrecks, water and one tunnel.

Story states are separate collections, so the game can switch them:
Border_Always, Border_Day118 (west highway slide), Border_Before365, Border_After365.
"""
import math

import bpy
import numpy as np

import layout as L
import terrain as T
from arch import Arch
from core import collection, fbm, place, smooth
from props import PAINTS, mats, repaint

GAPS = {}          # name -> (toe x, toe y, heading), written by build() and read by the check


def edge_point(path, end, back):
    """Point `back` metres before a path reaches the border, and the outward heading there."""
    p = path[::-1] if end else path               # p[0] is now on the border
    acc = 0.0
    for a, b in zip(p, p[1:]):
        acc += math.dist(a, b)
        if acc >= back:
            return b, math.atan2(a[1] - b[1], a[0] - b[0])
    raise ValueError("path too short")


def mound(name, col, toe, rot, length, high, seed, half=44, rock=0.6, lean=6.0, deck=False, run=15.0):
    """A slide that starts at `toe` and fills the cutting outwards. Returns height(u, v)."""
    base = T.H["deck"] if deck else T.H["ground"]
    c, s = math.cos(rot), math.sin(rot)
    ax_u, ax_v = np.arange(-6, length + 0.1, 1.5), np.arange(-half, half + 0.1, 1.5)
    u, v = np.meshgrid(ax_u, ax_v, indexing="ij")

    def rise(u, v):
        u, v = np.asarray(u, float), np.asarray(v, float)
        toe_line = 3.5 * fbm(v / 14, v * 0 + seed, 3, seed)
        m = high * smooth(0, run, u - toe_line) + lean * smooth(-8, half, v) * smooth(0, 14, u)
        m = m + (1.6 * fbm(u / 6, v / 6, 4, seed + 1) + 0.5 * fbm(u / 1.9, v / 1.9, 2, seed + 2)) * smooth(-3, 6, u - toe_line)
        return (m - 0.35 * smooth(2, -4, u - toe_line)) * smooth(half, half - 12, np.abs(v))

    def at(u, v):
        x, y = toe[0] + np.asarray(u) * c - np.asarray(v) * s, toe[1] + np.asarray(u) * s + np.asarray(v) * c
        return x, y, T.sample(base, x, y) + rise(u, v)
    x, y, z = at(u, v)
    me = T._grid_mesh(name, x, y, z)
    k = np.clip(rock + 0.5 * fbm(u / 7, v / 7, 3, seed + 3), 0, 1)
    mask = np.stack([k * 0, k, 1 - k * 0.5, k * 0], -1)
    me.color_attributes.new("mask", "FLOAT_COLOR", "POINT").data.foreach_set("color", mask.reshape(-1).astype(np.float32))
    me.materials.append(T.ground_material())
    col.objects.link(bpy.data.objects.new(name, me))
    return at


def debris(col, at, rnd, length, half, rocks=70, logs=8, biggest=4.5):
    R, D, P = (sorted(bpy.data.collections["Kit_" + k].objects, key=lambda o: o.name) for k in ("Rocks", "Deadwood", "TreesNear"))
    for i in range(rocks):
        u, v = rnd.uniform(-9, length * 0.7) if i % 3 else rnd.uniform(-9, 9), rnd.uniform(-half * 0.8, half * 0.8)
        k = min(biggest, 0.35 + rnd.gammavariate(1.5, 0.75))
        x, y, z = (float(q) for q in at(u, v))
        o = place(rnd.choice(R), (x, y, z - k * 0.22), rnd.uniform(0, 6.28), col, k)
        o.rotation_euler[0], o.rotation_euler[1] = rnd.uniform(-0.6, 0.6), rnd.uniform(-0.6, 0.6)
    for i in range(logs):
        u, v = rnd.uniform(-2, 22), rnd.uniform(-half * 0.6, half * 0.6)
        x, y, z = (float(q) for q in at(u, v))
        if i % 3 == 0:                                                   # a whole pine, torn out and lying down the slope
            o = place(P[i % 2], (x, y, z + 0.9), 0, col, rnd.uniform(0.7, 1.0))
            o.rotation_euler = (math.radians(rnd.uniform(78, 100)), 0, rnd.uniform(0, 6.28))
        else:
            o = place(rnd.choice(D[2:]), (x, y, z + 0.1), rnd.uniform(0, 6.28), col, rnd.uniform(1.2, 2.4))
            o.rotation_euler[0] = rnd.uniform(-0.5, 0.5)


def tunnel(M, col, before, after, toe, rot):
    """Concrete portal with a lined bore; the hill above it is a mound."""
    b = Arch(M, 3)
    C, K = M["conc"], M["dark"]
    z = float(T.sample(T.H["deck"], *toe)) + 0.1
    r, wall, deep, hw = 5.4, 1.6, 34.0, 26.0
    n = 16
    arc = [(-r - 1.4, 0.0), (-r - 1.4, 2.2)] + [(-(r + 1.4) * math.cos(math.pi * i / n), 2.2 + r * math.sin(math.pi * i / n)) for i in range(1, n)] + [(r + 1.4, 2.2), (r + 1.4, 0.0)]
    top = lambda x: 12.2 - 0.0 * x
    P = lambda x, zz, d: (d, -x, zz)                                      # local: +X runs into the hill
    for (x0, z0), (x1, z1) in zip(arc, arc[1:]):                           # wall above the arch
        if abs(x1 - x0) > 1e-3:
            b.poly([P(x0, z0, 0), P(x1, z1, 0), P(x1, top(x1), 0), P(x0, top(x0), 0)][::-1], C)
        b.poly([P(x0, z0, 0), P(x0, z0, deep), P(x1, z1, deep), P(x1, z1, 0)][::-1], C)
        b.poly([P(x0 * 1.00, z0, -0.45), P(x1, z1, -0.45), P(x1 * 1.09, z1 + (0.55 if z1 > 0 else 0), -0.45), P(x0 * 1.09, z0 + (0.55 if z0 > 0 else 0), -0.45)][::-1], M["stone"])
        b.poly([P(x0 * 1.09, z0 + (0.55 if z0 > 0 else 0), -0.45), P(x1 * 1.09, z1 + (0.55 if z1 > 0 else 0), -0.45), P(x1 * 1.09, z1 + (0.55 if z1 > 0 else 0), 0), P(x0 * 1.09, z0 + (0.55 if z0 > 0 else 0), 0)][::-1], M["stone"])
        b.poly([P(x0, z0, -0.45), P(x0, z0, 0), P(x1, z1, 0), P(x1, z1, -0.45)][::-1], M["stone"])
    for s in (-1, 1):
        b.poly([P(s * (r + 1.4), -2, 0), P(s * hw, -2, 0), P(s * hw, 12.2, 0), P(s * (r + 1.4), 12.2, 0)][::1 if s < 0 else -1][::-1], C)
        b.box(-6.5, s * 13 - 0.6, -2, 0.2, s * 13 + 0.6, 7.5, C)            # wing walls
        for k in range(6):                                                # lamps along the crown
            b.cbox(3 + k * 5.5, s * 2.2, 6.95, 1.1, 0.3, 0.14, M["lamp"])
    b.box(-0.6, -hw, 12.2, 1.2, hw, 13.0, C)
    b.box(-0.2, -7.5, 9.1, -0.02, 7.5, 10.5, M["green"])
    b.poly([P(-r - 1.4, 0, deep), P(r + 1.4, 0, deep), P(r + 1.4, 8, deep), P(-r - 1.4, 8, deep)][::-1], K)
    o = b.finish("Tunnel_Portal", col)
    o.location, o.rotation_euler = (*toe, z), (0, 0, rot)
    from core import sign
    q = (toe[0] - math.cos(rot) * 0.26, toe[1] - math.sin(rot) * 0.26, z + 9.8)
    sign("SPRUCE GAP TUNNEL", 0.95, M["white"], col, q, rot - math.pi / 2, 0.03, "Tunnel_Name")
    import random
    rnd = random.Random(8)
    c, s = math.cos(rot), math.sin(rot)
    R = sorted(bpy.data.collections["Kit_Rocks"].objects, key=lambda o: o.name)
    for i in range(95):                                                   # Day 365: the roof has come down
        u, v = rnd.uniform(-4, 9) if i % 4 else rnd.uniform(-9, 2), rnd.uniform(-6.6, 6.6)
        h = max(0, 7.6 * smooth(-7, 3, u) * rnd.random() ** 0.6)
        o = place(rnd.choice(R), (toe[0] + u * c - v * s, toe[1] + u * s + v * c, z + h - 0.3), rnd.uniform(0, 6.28), after, rnd.uniform(0.8, 2.6))
        o.rotation_euler[0] = rnd.uniform(-1, 1)
    g = Arch(M)                                                           # before: a freight gate, shut and guarded
    for k in range(27):
        g.box(-1.0, -6.5 + k * 0.5, 0.1, -0.94, -6.44 + k * 0.5, 4.6, M["steel"])
    for zz in (0.3, 2.3, 4.5):
        g.box(-1.05, -6.7, zz, -0.9, 6.7, zz + 0.12, M["steel"])
    g.box(-1.12, -1.6, 2.6, -1.06, 1.6, 3.6, M["red"])
    o = g.finish("Tunnel_Gate", before)
    o.location, o.rotation_euler = (*toe, z), (0, 0, rot)
    sign("FREIGHT ONLY", 0.36, M["white"], before, (toe[0] - c * 1.15, toe[1] - s * 1.15, z + 3.1), rot - math.pi / 2, 0.01, "Tunnel_Freight")


def cars_on(path, end, start, stop, col, rnd, gap=7.5, lanes=(-3.2, 3.2), wreck=0.15):
    """A queue of abandoned cars, nose to tail towards the border."""
    V = bpy.data.collections["Kit_Vehicles"].objects
    kinds = ["V_sedan"] * 5 + ["V_suv"] * 4 + ["V_pickup"] * 3 + ["V_van"] * 2 + ["V_boxtruck"]
    n = 0
    for ln in lanes:
        d = start + rnd.uniform(0, 4)
        while d < stop:
            p, a = edge_point(path, end, d)
            jam = rnd.random() < wreck
            off, turn = ln + rnd.uniform(-0.4, 0.4) + (rnd.uniform(-3, 3) if jam else 0), rnd.uniform(-0.06, 0.06) + (rnd.uniform(-1.2, 1.2) if jam else 0)
            x, y = p[0] - math.sin(a) * off, p[1] + math.cos(a) * off
            o = place(V[rnd.choice(kinds)], (x, y, float(T.sample(T.H["deck"], x, y)) + 0.24), a + turn, col)
            repaint(o, rnd.choice(PAINTS))
            d += gap + rnd.uniform(-0.8, 5) + (4 if "truck" in o.name else 0)
            n += 1
    return n


def build():
    import random
    rnd = random.Random(365)
    M = mats()
    K = collection("Border")
    al, d118, b4, af = (collection("Border_" + k, K, clear=True) for k in ("Always", "Day118", "Before365", "After365"))
    P = lambda n: T.ROAD_PATHS[n][1]
    V, Pr = bpy.data.collections["Kit_Vehicles"].objects, bpy.data.collections["Kit_Props"].objects
    # --- three slides
    for name, end, col, seed in (("North_Road", 0, al, 11), ("Lake_Road", 0, al, 23), ("Highway_West", 0, d118, 37)):
        toe, rot = edge_point(P(name), end, 74)
        at = mound("Slide_" + name, col, toe, rot, 80, 17, seed)
        debris(col, at, rnd, 80, 40)
        GAPS[name] = (toe, rot)
        c, s = math.cos(rot), math.sin(rot)
        for k in (-1, 0, 1):
            q = (toe[0] - c * 16 - s * k * 3.0, toe[1] - s * 16 + c * k * 3.0)
            place(Pr["P_barrier"], (*q, float(T.sample(T.H["deck"], *q)) + 0.22), rot - math.pi / 2, col)
    # --- east highway: the tunnel
    toe, rot = edge_point(P("Highway_East"), 1, 70)
    fwd = (toe[0] + math.cos(rot) * 0.4, toe[1] + math.sin(rot) * 0.4)
    at = mound("Tunnel_Hill", al, fwd, rot, 78, 19, 51, rock=0.35, deck=True, run=16.0)
    hill = bpy.data.objects["Tunnel_Hill"].data                            # open the hill where the bore runs
    import bmesh
    bm = bmesh.new(); bm.from_mesh(hill)
    c, s = math.cos(rot), math.sin(rot)
    dead = []
    zt = float(T.sample(T.H["deck"], *toe))
    for f in bm.faces:
        q = f.calc_center_median()
        u, v = (q.x - toe[0]) * c + (q.y - toe[1]) * s, -(q.x - toe[0]) * s + (q.y - toe[1]) * c
        if u < 1.0 and abs(v) < 26 or (abs(v) < 7.4 and u < 34 and q.z < zt + 8.6):
            dead.append(f)
    bmesh.ops.delete(bm, geom=dead, context="FACES")
    bm.to_mesh(hill); bm.free()
    tunnel(M, al, b4, af, toe, rot)
    GAPS["Highway_East"] = (toe, rot)
    print("east jam", cars_on(P("Highway_East"), 1, 84, 330, af, rnd, 8.5))
    # --- south highway: freight queue first, then the army
    toe, rot = edge_point(P("Highway_South"), 1, 62)
    c, s = math.cos(rot), math.sin(rot)
    put = lambda o, u, v, turn, col, dz=0.22: place(o, (toe[0] + u * c - v * s, toe[1] + u * s + v * c, float(T.sample(T.H["deck"], toe[0] + u * c - v * s, toe[1] + u * s + v * c)) + dz), rot + turn, col)
    for k in range(-9, 10):
        put(Pr["P_jersey"], 0 + 0.4 * (k % 2), k * 3.05, math.pi / 2, af)
        put(Pr["P_jersey"], 9 + 0.4 * (k % 2), k * 3.05, math.pi / 2, af)
        put(Pr["P_chainlink"], 11, k * 3.0, math.pi / 2, af)
    b = Arch(M, 4)                                                        # shipping containers, two high, right across the cutting
    for lv in (0, 1):
        for k in range(6):
            y = -33 + k * 12.4 + lv * 3
            m = (M["blue"], M["rust"], M["green"])[(k + lv) % 3]
            b.push((16 + rnd.uniform(-0.3, 0.3), y, lv * 2.62), math.pi / 2 + rnd.uniform(-0.04, 0.04))
            b.box(-6.05, -1.22, 0, 6.05, 1.22, 2.6, m)
            for i in range(40):
                for sd in (-1, 1):
                    b.cbox(-5.9 + i * 0.302, sd * 1.24, 0.12, 0.13, 0.06, 2.3, m)
            b.pop()
    o = b.finish("Army_Containers", af)
    o.location, o.rotation_euler = (*toe, float(T.sample(T.H["deck"], *toe)) - 0.1), (0, 0, rot)
    for u, v, t, k in ((-7, -4, 0.7, "V_boxtruck"), (-9, 5, 2.6, "V_boxtruck"), (4.5, 0, 1.57, "V_semi")):
        repaint(put(V[k], u, v, t, af), "4b5038", "4b5038")
    for v in (-10, 10):
        put(Pr["P_roadlamp"], -3, v, 0, af)
    print("south jam", cars_on(P("Highway_South"), 1, 86, 1150, af, rnd, 7.6, wreck=0.12))
    bar = Arch(M)
    bar.box(-0.2, -7.4, 0, 0.2, -7.0, 1.2, M["white"])
    for i in range(14):
        bar.box(-0.05, -7.0 + i, 1.0, 0.05, -6.0 + i, 1.14, M["red"] if i % 2 else M["white"])
    bar.body(-1.4, 8.2, 1.4, 11.2, 0.1, 2.7, {"W": []}, mat=M["wall2"])
    bar.box(-1.8, 7.8, 2.7, 1.8, 11.6, 2.9, M["trim"])
    o = bar.finish("Freight_Barrier", b4)
    o.location, o.rotation_euler = (*toe, float(T.sample(T.H["deck"], *toe)) + 0.2), (0, 0, rot)
    for i in range(5):
        repaint(put(V["V_semi" if i % 2 else "V_tanker"], -12 - i * 19, 3.2, 0, b4), PAINTS[i * 2])
    GAPS["Highway_South"] = (toe, rot)
    # --- the railway: a derailed freight train across the cutting
    toe, rot = edge_point(T.RAIL_PATH, 1, 70)
    c, s = math.cos(rot), math.sin(rot)
    at = mound("Rail_Spill", al, (toe[0] + c * 16, toe[1] + s * 16), rot, 56, 13, 71, half=36, rock=0.3)
    debris(al, at, rnd, 40, 30, 40, 4, 3.0)
    for i, (k, u, v, t, roll, pitch, dz) in enumerate((("boxcar", 4, -9, 1.25, 0.0, 0.0, 0), ("hopper", 9, 5, 1.95, 1.35, 0, 1.5), ("tankcar", 0, 11, 0.5, 0.35, 0, 0.3), ("boxcar", 15, -2, 0.9, 0.2, -0.32, 3.4), ("hopper", 12, -17, 2.3, -1.4, 0, 1.6),
                                                       ("tankcar", 20, 12, 1.35, 1.5, 0.12, 4.4), ("boxcar", -12, -1.6, 0.05, 0.10, 0, 0.2), ("hopper", -27, -1.6, 0.0, 0, 0, 0.42), ("tankcar", -42.5, -1.6, 0.0, 0, 0, 0.42))):
        o = put(V["V_" + k], u, v, t, al, dz)
        o.rotation_euler[0], o.rotation_euler[1] = roll, pitch
        repaint(o, ("5e3a2a", "3b4247", "6f2f28", "41583f")[i % 4])
    GAPS["Rail"] = (toe, rot)
    # --- the river: a boulder gorge upstream, a log jam and falls downstream
    from core import Nodes  # noqa: F401
    for name, end, hi, seed in (("River_North", 0, 13, 81), ("River_South", 1, 8.5, 91)):
        toe, rot = edge_point(T.RIVER_PATH, end, 66)
        at = mound("Gorge_" + name, al, toe, rot, 70, hi, seed, half=46, rock=0.95, lean=4, run=9.0)
        debris(al, at, rnd, 50, 34, 90, 3 if end else 6, 5.5)
        uu, vv = np.meshgrid(np.arange(-3, 60, 1.0), np.linspace(-7, 7, 9), indexing="ij")
        x, y, z = at(uu, vv)
        z = np.maximum(z, z.mean(1, keepdims=True)) + 0.35 - 0.02 * vv ** 2
        me = T._grid_mesh("Falls_" + name, x, y, z)
        me.uv_layers[0].uv.foreach_set("vector", np.stack([vv, uu * 1.5], -1).reshape(-1, 2)[[l.vertex_index for l in me.loops]].astype(np.float32).ravel())
        me.materials.append(T.rapids_material())
        al.objects.link(bpy.data.objects.new("Falls_" + name, me))
        GAPS[name] = (toe, rot)
        if end:
            lg = Arch(M, 9)
            lg.tube((-4.5, 0, 0), (4.5, 0, 0), 0.30, M["pole"], 9)
            src = lg.finish("LogJam_Log", al)
            lvl = float(T.H["river_level"][-1])
            c, s = math.cos(rot), math.sin(rot)
            for i in range(170):
                u, v = rnd.uniform(-13, 7), rnd.uniform(-27, 27)
                x, y = toe[0] + u * c - v * s, toe[1] + u * s + v * c
                o = place(src, (x, y, lvl + rnd.uniform(-0.3, 1.2) + 3.4 * smooth(-13, 0, u) * rnd.random()), rnd.uniform(0, 3.14), al, rnd.uniform(0.6, 1.25))
                o.rotation_euler[1] = rnd.uniform(-0.45, 0.45)
    print("CHECK", check())


def check():
    """Each slide must have a face steeper than 46 degrees for at least 4 metres of climb, at every point across it."""
    bad = []
    for ob in bpy.data.objects:
        if ob.name.startswith(("Slide_", "Gorge_", "Rail_Spill")):
            me = ob.data
            co = np.empty(len(me.vertices) * 3, np.float32)
            me.vertices.foreach_get("co", co)
            co = co.reshape(-1, 3)
            nv = int(np.argmax(np.abs(np.diff(np.hypot(*np.diff(co[:200, :2], axis=0).T))) > 5)) + 2 if len(co) > 200 else 0
            grid = co.reshape(-1, nv, 3)
            dz = np.diff(grid[:, :, 2], axis=0)
            steep = np.where(dz / 1.5 > 1.035, dz, 0).sum(0)
            mid = steep[nv // 4: -nv // 4]
            bad.append((ob.name, round(float(mid.min()), 1)))
    return bad
