"""Cars you can drive: a body on a five-bone skeleton and one loose wheel each, for Unreal's vehicle physics.

    blender -b --factory-startup -P tools/blender/drive.py
Bone names are the ones Epic's sports car uses, so its animation blueprint turns our wheels too.
"""
import json
import os
import sys

import bpy
from mathutils import Matrix

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cars  # noqa: E402
import export as Ex  # noqa: E402
import props  # noqa: E402
from arch import Arch  # noqa: E402

CARS = dict(family=(cars.FAMILY, lambda b: cars.suv(b, True, False), "rim_dark"), sedan=(cars.SEDAN, lambda b: cars.sedan(b, False, False), "rim"), suv=(cars.SUV, lambda b: cars.suv(b, False, False), "rim"),
            pickup=(cars.PICKUP, lambda b: cars.pickup(b, False, False), "rim"), utility=(dict(cars.PICKUP, wheel=3), lambda b: cars.pickup(b, True, False), "rim"),
            police=(dict(cars.SEDAN, wheel=3), lambda b: cars.sedan(b, True, False), "rim_dark"))
KW = dict(use_selection=True, mesh_smooth_type="FACE", use_mesh_modifiers=False, add_leaf_bones=False, bake_anim=False, colors_type="LINEAR", axis_forward="-Z", axis_up="Y", apply_scale_options="FBX_SCALE_NONE", path_mode="STRIP", use_triangles=True)


def main():
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    out = os.path.join(Ex.OUT, "drive")
    os.makedirs(out, exist_ok=True)
    M, col, info, used = props.mats(), bpy.context.scene.collection, {}, set()
    for nm, (spec, make, rim) in CARS.items():
        b = Arch(M)
        make(b)
        body = b.finish("SKM_" + nm, col)
        props.smooth_by_angle(body)
        body.data = Ex.merge_paint(Ex.solid(body.data, 12), {"V_paint", "V_paint2"})[0]      # lamps, plates and plain parts each in one draw
        r, tw = spec["r"], spec.get("tw", .23)
        y = spec["w"] - tw / 2 - .015
        hubs = {f"Phys_Wheel_{e}{s}": (a, q * y, r) for e, a in zip("FB", spec["axles"]) for s, q in (("L", 1), ("R", -1))}
        arm = bpy.data.armatures.new("Armature")
        rig = bpy.data.objects.new("Armature", arm)
        col.objects.link(rig)
        bpy.context.view_layer.objects.active = rig
        bpy.ops.object.mode_set(mode="EDIT")
        root = arm.edit_bones.new(ROOT_BONE)
        root.head, root.tail = (0, 0, 0), (0, .3, 0)
        for k, p in hubs.items():
            e = arm.edit_bones.new(k)
            e.head, e.tail, e.parent = p, (p[0], p[1] + .3, p[2]), root
        bpy.ops.object.mode_set(mode="OBJECT")
        g = body.vertex_groups.new(name=ROOT_BONE)
        g.add(range(len(body.data.vertices)), 1.0, "REPLACE")
        body.parent = rig
        body.modifiers.new("Armature", "ARMATURE").object = rig
        for o in bpy.data.objects:
            o.select_set(o in (rig, body))
        big = Matrix.Scale(100, 4)                                      # in centimetres, or Unreal gives the root bone a scale of 100 and the wheels with it
        body.data.transform(big)
        arm.transform(big)
        bpy.context.scene.unit_settings.scale_length = .01
        bpy.ops.export_scene.fbx(filepath=os.path.join(out, f"SKM_{nm}.fbx"), object_types={"MESH", "ARMATURE"}, primary_bone_axis="Y", secondary_bone_axis="X", **KW)
        bpy.context.scene.unit_settings.scale_length = 1
        body.data.transform(big.inverted())
        bpy.context.view_layer.update()
        bpy.data.objects.remove(rig)
        w = Arch(M)                                                     # outer face towards +Y: the left wheel, turned round for the right
        cars.wheel(w, 0, 0, r, tw, 1, spec.get("wheel", 0), M[rim])
        wo = w.finish("SM_Wheel_" + nm, col)
        for v in wo.data.vertices:
            v.co.z -= r                                                 # turns about its own middle
        props.smooth_by_angle(wo)
        wo.data = Ex.merge_paint(Ex.solid(wo.data), set())[0]
        for o in bpy.data.objects:
            o.select_set(o is wo)
        bpy.ops.export_scene.fbx(filepath=os.path.join(out, f"SM_Wheel_{nm}.fbx"), object_types={"MESH"}, **KW)
        d = body.dimensions
        info[nm] = dict(r=r, tw=tw, hubs=hubs, size=list(d), lamp=spec["lamp"], w=spec["w"], xf=spec["xf"], xr=spec["xr"], tris=sum(len(p.vertices) - 2 for p in body.data.polygons),
                        slots=[m.name for m in body.data.materials], wheel_slots=[m.name for m in wo.data.materials])
        used |= set(info[nm]["slots"] + info[nm]["wheel_slots"])
        bpy.data.objects.remove(body)
        bpy.data.objects.remove(wo)
        print("DRIVE", nm, info[nm]["tris"], [round(v, 2) for v in d])
    json.dump(dict(cars=info, materials={m: dict(kind="paint") if m == "flat_vc" else dict(kind="detail") if m == "car_detail" else Ex.material(bpy.data.materials[m]) for m in sorted(used)}), open(os.path.join(out, "cars.json"), "w"))


ROOT_BONE = "Root"
main()
