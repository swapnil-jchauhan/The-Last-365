"""The steps build.py can run, in order. Each one starts from the saved scene."""
import math
import os

import bpy

import light
import layout as L
import nature
import terrain as T
from core import ROOT, collection


def _load():
    extra = T.load_state()
    for k in ("OCC", "OCC_YARD", "HARD"):
        if k in extra:
            getattr(nature, k)[:] = extra[k]


def _save():
    T.save_state(OCC=nature.OCC, OCC_YARD=nature.OCC_YARD, HARD=nature.HARD)


def land():
    if "Landscape" not in bpy.data.collections:
        bpy.ops.wm.read_factory_settings(use_empty=True)
    for nm in ("ground", "far_mountains"):                    # so an edited recipe is used; the border stage must follow
        if nm in bpy.data.materials:
            bpy.data.materials.remove(bpy.data.materials[nm])
    T.build(collection("Landscape", clear=True))
    light.setup()
    _save()


def kit():
    _load()
    nature.build_kit()


def grow():
    _load()
    print(nature.grow(collection("Nature", clear=True)))


def shots(folder, *names):
    """Review pictures. Detail follows the camera, the way it will in the game."""
    import views
    _load()
    light.setup()
    col = collection("Nature")
    for nm in names:
        v = views.VIEWS[nm]
        (x, y), (tx, ty) = L.W(*v["at"]), L.W(*v["to"])
        pos, aim = (x, y, T.ground(x, y) + v.get("h", 1.7)), (tx, ty, T.ground(tx, ty) + v.get("th", 1.7))
        if "Forest_TreesFar" in bpy.data.objects:
            nature.lod(pos, col)
            if v.get("h", 1.7) < 8:
                nature.view_grass(pos, aim, col)
        light.shot(os.path.join(folder, nm + ".jpg"), pos, aim, v.get("lens", 26), v.get("res", (880, 495)))
        print("shot", nm)
    return False


def houses():
    _load()
    import houses as Hs
    print(Hs.build_kit())


def props():
    _load()
    import props as P
    P.build_kit()


def lineup(folder, kit_name, gap=7.0, per=6, back=9.0, high=2.2, lens=24):
    """Everything in one kit collection, standing in rows, for a close look."""
    from core import place, textured
    _load()
    for c in bpy.context.scene.collection.children:
        c.hide_render = c.name != "Kit"
    col = collection("Parade", clear=True)
    light.setup(haze=0)
    me = bpy.data.meshes.new("lawn")
    me.from_pydata([(-400, -400, 0), (400, -400, 0), (400, 400, 0), (-400, 400, 0)], [], [(0, 1, 2, 3)])
    me.uv_layers.new(name="UVMap").uv.foreach_set("vector", [-400, -400, 400, -400, 400, 400, -400, 400])
    me.materials.append(textured("concrete", "concrete_floor_worn_001", 3.0))
    col.objects.link(bpy.data.objects.new("lawn", me))
    gap, per, back, high, lens = float(gap), int(per), float(back), float(high), float(lens)
    src = sorted(bpy.data.collections["Kit_" + kit_name].objects, key=lambda o: o.name)
    for i, s in enumerate(src):
        place(s, (i % per * gap, -(i // per) * 60, 0), -0.6 if kit_name == "Vehicles" else 0.35, col)
    for r in range((len(src) + per - 1) // per):
        m = (per - 1) * gap / 2
        light.shot(os.path.join(folder, f"l_{kit_name}{r}.jpg"), (m, -r * 60 - back, high), (m, -r * 60, high * 0.55), lens, (1500, 420))
    print("LINEUP", [s.name for s in src])
    return False


def parade(folder):
    """All house designs side by side on a plain lawn, painted, for a close look."""
    import arch
    from core import place
    _load()
    for c in bpy.context.scene.collection.children:
        c.hide_render = c.name != "Kit"
    col = collection("Parade", clear=True)
    src = sorted(bpy.data.collections["Kit_Houses"].objects, key=lambda o: o.name)
    light.setup(haze=0)
    me = bpy.data.meshes.new("lawn")
    me.from_pydata([(-400, -400, 0), (400, -400, 0), (400, 400, 0), (-400, 400, 0)], [], [(0, 1, 2, 3)])
    me.uv_layers.new(name="UVMap").uv.foreach_set("vector", [-400, -400, 400, -400, 400, 400, -400, 400])
    from core import textured
    me.materials.append(textured("lawn_test", "leafy_grass", 2.1, "56702f"))
    col.objects.link(bpy.data.objects.new("lawn", me))
    for i, s in enumerate(src):
        ob = place(s, (i % 5 * 24, -(i // 5) * 60, 0), 0.0, col)
        arch.dress(ob, arch.palette(arch.WALLS[i], arch.ROOFS[i % 6], arch.DOORS[i % 8], arch.TRIMS[i % 4]))
    for k in range(len(src)):
        x, y = k % 5 * 24, -(k // 5) * 60
        light.shot(os.path.join(folder, f"p{k:02d}.jpg"), (x - 9.5, y - 17.5, 2.6), (x, y, 2.9), 27, (640, 400))
    return False


def border():
    _load()
    import border as Bd
    Bd.build()


def fresh():
    """Forget what stands where. Run before placing everything again: border, power, farms, homes, places, grow."""
    _load()
    nature.reset()
    _save()


def places():
    """Downtown, school, hospital, industry, lake and the rest. Saves where every door is, for the routines."""
    _load()
    import places as Pl
    _placed("places", Pl.build(), [])
    _save()


def power():
    _load()
    import power as Pw
    Pw.build()
    _save()


def _placed(kind, homes, garden):
    """Homes and garden trees, kept between runs: the forest and the daily routines read them."""
    import json
    path = os.path.join(ROOT, "assets", "placed.json")
    d = json.load(open(path, encoding="utf-8")) if os.path.exists(path) else {}
    d[kind] = dict(homes=homes, garden=garden)
    json.dump(d, open(path, "w", encoding="utf-8"))
    print(kind, len(homes), "homes,", len(garden), "garden trees")


def farms():
    _load()
    import homes as Hm
    print(Hm.farms())
    _placed("farms", Hm.HOUSES, Hm.GARDEN)
    _save()


def homes():
    _load()
    import homes as Hm
    Hm.neighbourhoods()
    _placed("homes", Hm.HOUSES, Hm.GARDEN)
    _save()


def export(*only):
    _load()
    import export as Ex
    Ex.run(only)
    return False
