"""Writes the finished map for Unreal: meshes, where each one stands, material recipes, heights and ground masks.

Everything lands in assets/export (not in git; it is generated). tools/unreal/build_map.py reads it.
Unreal is left-handed and in centimetres: positions become (x, -y, z) * 100 and turns are mirrored to match.
"""
import json
import math
import os
import re

import bpy
import numpy as np
from mathutils import Euler, Matrix, Quaternion, Vector

import cars
import layout as L
import terrain as T
from core import ROOT, TEX_DIR, _mean, rgb, smooth, texture_files

OUT = os.path.join(ROOT, "assets", "export")
SKIP = ("Parade", "View_", "Ground_", "Far_Mountains", "Haze")
FLIP = Matrix.Diagonal((1, -1, 1)).to_3x3()
Z_RANGE = 512.0                                  # Unreal's 16-bit heights at scale 100 cover 512 m


def safe(name):
    return re.sub(r"[^A-Za-z0-9_]", "_", name)


def unreal(m):
    """Blender world matrix -> [x y z cm, quaternion x y z w, scale x y z]."""
    loc, scale = m.to_translation(), [m.col[i].to_3d().length for i in range(3)]
    r = m.to_3x3()
    if r.determinant() < 0:
        scale[0] = -scale[0]
    r = Matrix([[r[i][j] / scale[j] for j in range(3)] for i in range(3)])
    q = (FLIP @ r @ FLIP).to_quaternion()
    return [loc.x * 100, -loc.y * 100, loc.z * 100, q.x, q.y, q.z, q.w, *scale]


def tint(path, colour, amount):
    """The multiplier core.Nodes.tint puts on a texture."""
    want, mean = rgb(colour), _mean(path)
    return [1 + (want[i] / max(mean[i], 0.004 if amount >= .9 else .01) - 1) * amount for i in range(3)]


def material(m):
    """A recipe with ready numbers, or just the name for the hand-made ones (road, water, window ...)."""
    if "ue" not in m:
        img = [n.image for n in m.node_tree.nodes if n.type == "TEX_IMAGE" and n.image] if m.node_tree else []
        if m.library is None and any("models" in bpy.path.abspath(i.filepath) for i in img):
            files = [os.path.normpath(bpy.path.abspath(i.filepath)) for i in img]
            pick = lambda *keys: next((f for f in files if any(k in os.path.basename(f).lower() for k in keys)), None)
            return dict(kind="scan", diff=pick("diff", "col"), nor=pick("nor"), rough=pick("arm", "rough"), arm=bool(pick("arm")))
        return dict(kind="custom")
    r = json.loads(m["ue"])
    k = r.pop("make")
    r.pop("name")
    if k == "flat":
        return dict(kind=k, colour=rgb(r["colour"])[:3], rough=r["rough"], metal=r["metal"], emit=r["emit"])
    if k == "textured":
        f = texture_files(r["asset"])
        return dict(kind="surface", **f, scale=1 / r["size"], tint=tint(f["diff"], r["tint"], min(1.0, r["tint_amount"] + .3)) if r["tint"] else [1, 1, 1],
                    normal=r["normal"], rough_mul=r["rough_mul"], metal=r["metal"])
    if k == "painted":
        base = os.path.join(TEX_DIR, "gen_" + r["kind"])
        return dict(kind="surface", diff=base + "_diff.png", nor=base + "_nor.png", scale=1 / r["size"], tint=tint(base + "_diff.png", r["colour"], 1.0),
                    normal=r["normal"], flat_rough=r["rough"], metal=r["metal"])
    if k == "cards":
        p = os.path.join(TEX_DIR, r["image"])
        return dict(kind=k, diff=p, tint=tint(p, r["colour"], r["amount"]), hue=r["hue"], val=r["val"], through=r["translucent"], cut=r["cut_at"])
    if k == "foliage":
        return dict(kind=k, dark=rgb(r["dark"])[:3], light=rgb(r["light"])[:3], hue=r["hue"], val=r["val"], through=r["translucent"])
    return dict(kind=k, **r)


def merge_paint(me, own):
    """Joins the plain-colour materials of a mesh into one that reads its colour from the corners: far fewer draws.

    own: materials some copy of this mesh repaints, so they stay apart. Returns (mesh to export, indexes of the kept materials).
    Colour is stored as a square root, for dark shades; alpha holds roughness in its lower half, and metal adds a half.
    """
    names = [m.name if m else "concrete" for m in me.materials]
    rec = [material(m) if m else dict(kind="custom") for m in me.materials]
    plain = [i for i, r in enumerate(rec) if r["kind"] == "flat" and not r["emit"] and names[i] not in own]
    parts = [i for i, m in enumerate(names) if m in cars.DETAIL]
    room = [i for i in plain if me.name.startswith("IN_") or names[i].startswith("in_")]      # indoor things get lamp light instead of sky light
    if len(plain) + len(parts) < 2 or me.color_attributes:
        return me, list(range(len(names)))
    me = me.copy()
    n = len(me.polygons)
    idx, count = np.empty(n, np.int32), np.empty(n, np.int32)
    me.polygons.foreach_get("material_index", idx)
    me.polygons.foreach_get("loop_total", count)
    look = np.ones((len(names), 4), np.float32)
    for i in plain:
        r = rec[i]
        look[i] = [*(max(0.0, min(1.0, c)) ** .5 for c in r["colour"]), min(.98, r["rough"]) / 2 + (.5 if r["metal"] > .5 else 0)]
    for i in parts:                                                    # lamps, grille, plates, mirrors: one material, told apart by this number
        look[i] = [((cars.DETAIL.index(names[i]) + .5) / 8)] * 3 + [1]
    keep = [i for i in range(len(names)) if i not in plain and i not in parts and i not in room]
    plain = [i for i in plain if i not in room]
    extra = [n for n, have in (("flat_vc", plain), ("flat_in", room), ("car_detail", parts)) if have]
    to = np.array([keep.index(i) if i in keep else len(keep) + extra.index("car_detail" if i in parts else "flat_in" if i in room else "flat_vc") for i in range(len(names))], np.int32)
    me.color_attributes.new("paint", "BYTE_COLOR", "CORNER").data.foreach_set("color", np.repeat(look[idx], count, 0).reshape(-1))
    slots = [me.materials[i] for i in keep] + [bpy.data.materials.get(n) or bpy.data.materials.new(n) for n in extra]
    me.materials.clear()
    for m in slots:
        me.materials.append(m)
    me.polygons.foreach_set("material_index", to[idx])
    return me, keep


def solid(me, both=None):
    """Unreal draws only the front of a face. Turns round those that show their back, and doubles thin sheets that can be seen from both sides (sails, hulls)."""
    from mathutils.bvhtree import BVHTree
    import bmesh
    clear = [bool(m) and "glass" in m.name for m in me.materials]
    co = [v.co.copy() for v in me.vertices]
    tree = BVHTree.FromPolygons(co, [p.vertices[:] for p in me.polygons if not (clear and clear[p.material_index])], epsilon=0)
    far = max((max(c[i] for c in co) - min(c[i] for c in co) for i in range(3))) * 2
    rays = [Vector((math.cos(a) * math.sin(t), math.sin(a) * math.sin(t), math.cos(t))) for t in (.3, .8, 1.25) for a in (0.4, 1.97, 3.54, 5.11)]
    turn, twin = [], []
    for p in me.polygons:
        if clear and clear[p.material_index]:
            continue
        q = p.normal.to_track_quat("Z", "Y")
        see = [sum(tree.ray_cast(p.center + s * p.normal * .004, q @ Vector((d.x, d.y, s * d.z)), far)[0] is None for d in rays) for s in (1, -1)]
        if see[1] >= 3 and see[0] <= 1:
            turn.append(p.index)
        elif see[1] >= (5 if both is None else both) and see[0] >= 2:
            twin.append(p.index)
    if not turn and not twin:
        return me
    me = me.copy()
    bm = bmesh.new(); bm.from_mesh(me); bm.faces.ensure_lookup_table()
    f = bm.faces
    again = bmesh.ops.duplicate(bm, geom=[f[i] for i in twin])["geom"] if twin else []
    bm.faces.ensure_lookup_table()
    bmesh.ops.reverse_faces(bm, faces=[bm.faces[i] for i in turn] + [g for g in again if isinstance(g, bmesh.types.BMFace)])
    bm.to_mesh(me); bm.free()
    print("solid", me.name, "turned", len(turn), "doubled", len(twin))
    return me


SOLID = ("P_rowboat", "P_sailboat", "P_motorboat", "P_flagpole", "P_mailbox", "P_tent", "V_", "B_civic", "B_library", "IN_plant", "Tunnel_Portal", "Farm_Ground")


def meshes(names, own=None):
    """One FBX per mesh, standing on its own origin."""
    os.makedirs(os.path.join(OUT, "meshes"), exist_ok=True)
    home, tmp = bpy.context.window.scene, bpy.data.scenes.new("ExportTmp")       # an empty scene: the full map makes every step slow
    bpy.context.window.scene = tmp
    info, ob = {}, None
    for nm in names:
        me, keep = merge_paint(solid(bpy.data.meshes[nm]) if nm.startswith(SOLID) else bpy.data.meshes[nm], own.get(nm, set())) if own is not None else (bpy.data.meshes[nm], None)
        if ob is None:
            ob = bpy.data.objects.new("x", me)
            tmp.collection.objects.link(ob)
            ob.select_set(True)
            tmp.view_layers[0].objects.active = ob
        ob.data, ob.name = me, safe(nm)
        bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, "meshes", safe(nm) + ".fbx"), use_selection=True, object_types={"MESH"}, mesh_smooth_type="FACE",
                                 use_mesh_modifiers=False, use_custom_props=False, add_leaf_bones=False, bake_anim=False, colors_type="LINEAR",
                                 axis_forward="-Z", axis_up="Y", apply_scale_options="FBX_SCALE_NONE", path_mode="STRIP", use_triangles=True)
        co = np.empty(len(me.vertices) * 3, np.float32)
        me.vertices.foreach_get("co", co)
        co = co.reshape(-1, 3)
        info[nm] = dict(file=safe(nm), tris=int(sum(len(p.vertices) - 2 for p in me.polygons)), lo=co.min(0).tolist(), hi=co.max(0).tolist(),
                        slots=[s.name if s else "concrete" for s in me.materials], keep=keep)
    bpy.context.window.scene = home
    bpy.data.objects.remove(ob)
    bpy.data.scenes.remove(tmp)
    return info


def placements():
    """{(mesh, materials): rows}. Rows hold Unreal transforms."""
    groups, tags = {}, {}
    layer = bpy.context.view_layer
    layer.update()
    kit = {o.name for c in bpy.data.collections if c.name == "Kit" or c.name.startswith("Kit_") for o in c.objects}
    for col, ob in [(c.name, o) for c in bpy.data.collections if not c.name.startswith(SKIP) for o in c.objects]:
        if ob.type != "MESH" or ob.name in kit or ob.name.startswith(SKIP) or ob.name.startswith("Forest_"):
            continue
        mod = next((m for m in ob.modifiers if m.type == "NODES"), None)
        if mod:                                                          # a scatter from core.scatter
            src = next(n for n in mod.node_group.nodes if n.type == "COLLECTION_INFO").inputs["Collection"].default_value
            kids = sorted(src.objects, key=lambda o: o.name)
            me, n = ob.data, len(ob.data.vertices)
            co, rot, size, pick = (np.empty(n * k, t) for k, t in ((3, np.float32), (3, np.float32), (1, np.float32), (1, np.int32)))
            me.vertices.foreach_get("co", co)
            me.attributes["rot"].data.foreach_get("vector", rot)
            me.attributes["size"].data.foreach_get("value", size)
            me.attributes["pick"].data.foreach_get("value", pick)
            add_points(groups, kids, co.reshape(-1, 3), rot.reshape(-1, 3), size, pick % len(kids), ob.name)
            continue
        mats = tuple(s.material.name if s.material else "concrete" for s in ob.material_slots)
        key = (ob.data.name, mats, col)
        groups.setdefault(key, []).append(unreal(ob.matrix_world))
        tags.setdefault(key, []).append(ob.name)
    trees = np.load(os.path.join(ROOT, "assets", "trees.npz"))["trees"]
    near = sorted(bpy.data.collections["Kit_TreesNear"].objects, key=lambda o: o.name)
    add_points(groups, near, trees[:, :3], np.pad(trees[:, 3:4], ((0, 0), (2, 0))), trees[:, 4], trees[:, 5].astype(int), "Forest")
    return groups, tags


def add_points(groups, kids, co, rot, size, pick, tag):
    # Rz * Ry * Rx, then mirrored in Y: turns about X and Z change sign
    hx, hy, hz = -rot[:, 0] / 2, rot[:, 1] / 2, -rot[:, 2] / 2
    cx, sx, cy, sy, cz, sz = np.cos(hx), np.sin(hx), np.cos(hy), np.sin(hy), np.cos(hz), np.sin(hz)
    q = np.stack([sx * cy * cz - cx * sy * sz, cx * sy * cz + sx * cy * sz, cx * cy * sz - sx * sy * cz, cx * cy * cz + sx * sy * sz], -1)
    rows = np.column_stack([co[:, 0] * 100, -co[:, 1] * 100, co[:, 2] * 100, q, size, size, size])
    for i, k in enumerate(kids):
        m = pick == i
        if m.any():
            groups.setdefault((k.data.name, tuple(s.name for s in k.data.materials), tag), []).extend(rows[m].tolist())


def land():
    """16-bit heights for the Landscape and an RGBA mask: forest, rock, soil, sand. Row 0 is north."""
    H, n = T.H, T.FINE_N
    ax = np.linspace(-L.HALF, L.HALF, n)
    X, Y = np.meshgrid(ax, ax, indexing="ij")
    up = {k: T.cubic(H[k], n) for k in ("droad", "drail", "driver", "dlake", "trail", "slope", "forest", "field")}
    if "fine" not in H:
        T.fine()
    h = H["fine"].astype(float)
    lo, hi = float(h.min()), float(h.max())
    mid = (lo + hi) / 2
    assert hi - lo < Z_RANGE - 4, (lo, hi)
    raw = np.clip(np.round((h - mid) * 128 + 32768), 0, 65535).astype("<u2")
    img = raw.T[::-1]                                                    # rows run north to south, columns west to east
    img.tofile(os.path.join(OUT, "height.r16"))

    f = np.clip(up["forest"] * 1.5 - .35, 0, 1)
    rock = np.clip(smooth(.42, .95, up["slope"]) + smooth(30, 14, up["driver"]) * .7, 0, 1)
    soil = np.clip(np.maximum(up["field"] * .9, smooth(2.6, 0, up["trail"])), 0, 1)
    soil = np.maximum(soil, smooth(5, 0, up["droad"]) * .35)
    px, py = (X + 2500) / 5000 * 1200 + 40, (2500 - Y) / 5000 * 1020 + 35
    sand = smooth(26, 4, up["dlake"]) * np.where((py < 400) & (px > 270), 1.0, .35)
    sand = np.where(up["dlake"] < 0, .8, sand)
    save_png("mask", np.stack([f, rock, soil, sand], -1))
    # where grass may grow: nothing under roads, floors, water, crops or cliffs. G is mown lawn.
    import nature
    k = np.clip(((ax + L.HALF)).astype(int), 0, 4999)
    c = np.clip(((ax + L.HALF) / nature.CELL).astype(int), 0, nature.OCC_N - 1)
    ok = (up["droad"] > 2.0) & (up["dlake"] > 4) & (up["driver"] > 28) & (up["trail"] > .4) & (up["field"] < .05) & (up["slope"] < .9) & (up["drail"] > 5) & ~nature.HARD[np.ix_(k, k)]
    lawn = nature.OCC_YARD[np.ix_(c, c)]
    crop = np.zeros_like(X)                                            # B: what grows in a field, so it keeps its colour from far away. 1 wheat, .5 corn
    for f_, x0, y0, x1, y1 in L.FIELDS:
        if f_ != "orchard":
            (xa, ya), (xb, yb) = L.W(x0, y1), L.W(x1, y0)
            crop[(X > xa + 2) & (X < xb - 2) & (Y > ya + 2) & (Y < yb - 2) & (up["droad"] > 3)] = 1.0 if f_ == "wheat" else .5
    save_png("grass", np.stack([ok & ~lawn, ok & lawn, crop, np.ones_like(h)], -1).astype(float))
    return dict(size=n, spacing=2 * L.HALF / (n - 1), mid=mid, lo=lo, hi=hi, lake=H["lake_level"])


def save_png(name, a):
    img = bpy.data.images.new(name, a.shape[0], a.shape[1], alpha=True)
    img.colorspace_settings.name = "Non-Color"
    img.alpha_mode = "CHANNEL_PACKED"
    img.pixels.foreach_set(np.clip(a, 0, 1).transpose(1, 0, 2).astype(np.float32).ravel())     # Blender's first row is the bottom: south
    img.filepath_raw, img.file_format = os.path.join(OUT, name + ".png"), "PNG"
    img.save()
    bpy.data.images.remove(img)


def noise_tiles(n=512):
    """Two tiling pictures: four sizes of soft noise in RGBA, and water ripples as a normal map."""
    rs = np.random.RandomState(9)
    f = np.hypot(*np.meshgrid(np.fft.fftfreq(n) * n, np.fft.fftfreq(n) * n, indexing="ij"))

    def band(lo, hi, fall):
        k = np.where((f >= lo) & (f <= hi), 1 / np.maximum(f, 1) ** fall, 0)
        a = np.real(np.fft.ifft2(np.fft.fft2(rs.standard_normal((n, n))) * k))
        return a / a.std()
    save_png("noise", np.stack([band(2, 40, 1.6), band(6, 90, 1.4), band(16, 200, 1.1), band(3, 200, 1.0)], -1) * .17 + .5)
    h = band(4, 60, 1.5)
    gx, gy = np.roll(h, -1, 0) - np.roll(h, 1, 0), np.roll(h, -1, 1) - np.roll(h, 1, 1)
    v = np.stack([-gx * 1.6, gy * 1.6, np.ones_like(h)], -1)
    v = v / np.linalg.norm(v, axis=-1, keepdims=True) * .5 + .5
    save_png("ripples", np.concatenate([v, np.ones((n, n, 1))], -1))


def run(only=()):
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, "map.json")
    data = json.load(open(path, encoding="utf-8")) if only and os.path.exists(path) else {}
    want = lambda k: not only or k in only
    if want("noise"):
        noise_tiles()
    if want("land"):
        data["land"] = land()
        far = T.H and bpy.data.objects.get("Far_Mountains")
        data["far"] = meshes([far.data.name]) if far else {}
    if want("map"):
        groups, tags = placements()
        rows, items = [], []
        for (mesh, mats, col), r in groups.items():
            items.append(dict(mesh=mesh, mats=list(mats), set=col, start=len(rows), n=len(r), names=tags.get((mesh, mats, col), [])[:400]))
            rows.extend(r)
        np.array(rows, dtype="<f4").tofile(os.path.join(OUT, "places.f32"))
        own = {}
        for i in items:
            own.setdefault(i["mesh"], set()).update(s.name for s, m in zip(bpy.data.meshes[i["mesh"]].materials, i["mats"]) if s and s.name != m)
        data["items"] = items
        data["meshes"] = meshes(sorted({i["mesh"] for i in items} | {o.data.name for c in ("Kit_TreesFar", "Kit_GrassPatch") for o in bpy.data.collections[c].objects}), own)
        for i in items:
            v = data["meshes"][i["mesh"]]
            if v["keep"] is not None and len(v["keep"]) < len(i["mats"]):
                i["mats"] = [i["mats"][k] for k in v["keep"]] + v["slots"][len(v["keep"]):]
        used = {m for i in items for m in i["mats"]} | {m for v in data["meshes"].values() for m in v["slots"]}
        data["materials"] = {m: dict(kind="paint") if m in ("flat_vc", "flat_in") else dict(kind="detail") if m == "car_detail" else material(bpy.data.materials[m]) for m in sorted(used)}
        print("EXPORT", len(items), "groups", len(rows), "things", len(data["meshes"]), "meshes", sum(v["tris"] for v in data["meshes"].values()), "triangles", len(used), "materials")
        print("hand-made materials:", [k for k, v in data["materials"].items() if v["kind"] == "custom"])
        print("biggest:", sorted(((v["tris"], k) for k, v in data["meshes"].items()), reverse=True)[:12])
    json.dump(data, open(path, "w", encoding="utf-8"), default=float)
