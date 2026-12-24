"""Brings the animals into Unreal: body, skeleton, clips, limp-fall physics. Runs in the commandlet, after tools/blender/animals.py and build_map.py mats."""
import json
import os
import sys

import unreal

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(os.path.dirname(os.path.dirname(HERE)), "assets", "export", "animals")
DIR, MAT, PEOPLE, GEAR = "/Game/Pinehollow/Animals", "/Game/Pinehollow/Materials", "/Game/Pinehollow/People", "/Game/Pinehollow/Gear"
A = unreal.EditorAssetLibrary
TOOLS = unreal.AssetToolsHelpers.get_asset_tools()
SK = unreal.get_editor_subsystem(unreal.SkeletalMeshEditorSubsystem) or unreal.get_default_object(unreal.SkeletalMeshEditorSubsystem)


def say(*a):
    unreal.log("MAP " + " ".join(map(str, a)))


def put(o, **kw):
    for k, v in kw.items():
        o.set_editor_property(k, v)
    return o


def instance(name, **scalars):
    p = f"{DIR}/{name}"
    m = A.load_asset(p) if A.does_asset_exist(p) else TOOLS.create_asset(name, DIR, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    unreal.MaterialEditingLibrary.set_material_instance_parent(m, A.load_asset(MAT + "/M_Animal"))
    for k, v in scalars.items():
        unreal.MaterialEditingLibrary.set_material_instance_scalar_parameter_value(m, k, v)
    A.save_loaded_asset(m)
    return m


def animals():
    unreal.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")
    info = json.load(open(os.path.join(OUT, "animals.json")))
    eye = instance("MI_eye", Rough=.06, Spec=.9)
    for kind, i in info.items():
        fur = instance("MI_" + kind, Fine=max(1.0, .7 / i["h"]))
        ui = put(unreal.FbxImportUI(), import_mesh=True, import_as_skeletal=True, import_materials=False, import_textures=False, import_animations=True, create_physics_asset=False,
                 mesh_type_to_import=unreal.FBXImportType.FBXIT_SKELETAL_MESH, automated_import_should_detect_type=False)
        put(ui.skeletal_mesh_import_data, normal_import_method=unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS, vertex_color_import_option=unreal.VertexColorImportOption.REPLACE)
        put(ui.anim_sequence_import_data, animation_length=unreal.FBXAnimationLengthImportType.FBXALIT_EXPORTED_TIME)
        folder = f"{DIR}/{kind}"
        if A.does_directory_exist(folder):
            A.delete_directory(folder)
        t = put(unreal.AssetImportTask(), filename=os.path.join(OUT, f"SK_{kind}.fbx"), destination_path=folder, destination_name="SK_" + kind, automated=True, replace_existing=True, save=False, options=ui)
        TOOLS.import_asset_tasks([t])
        body = A.load_asset(f"{folder}/SK_{kind}")
        body.set_editor_property("materials", [put(s, material_interface=eye if "eye" in str(s.material_slot_name) else fur) for s in body.materials])
        got = {}
        for p in A.list_assets(folder, False):
            a = A.load_asset(p)
            if isinstance(a, unreal.AnimSequence):
                clip = next(c for c in i["clips"] if str(a.get_name()).endswith(c))
                A.rename_asset(p.split(".")[0], f"{folder}/A_{clip}")
                got[clip] = round(a.get_editor_property("sequence_length"), 2)
        SK.regenerate_lod(body, 3, True, False)
        ph = SK.create_physics_asset(body, True, 0)
        A.save_directory(folder, False, True)
        b = body.get_bounds()
        say(kind, got, "limp" if ph else "NO PHYSICS", "size", [round(v) for v in (b.box_extent.x * 2, b.box_extent.y * 2, b.box_extent.z * 2)], [SK.get_num_verts(body, k) for k in range(SK.get_lod_count(body))])


def limp():
    """A physics body for everybody, so they can go limp."""
    for p in A.list_assets(PEOPLE, False):
        a = A.load_asset(p)
        if isinstance(a, unreal.SkeletalMesh) and not a.physics_asset:
            say(a.get_name(), bool(SK.create_physics_asset(a, True, 0)))
            A.save_loaded_asset(a, False)
    A.save_directory(PEOPLE, True, True)


def rifle():
    ui = put(unreal.FbxImportUI(), import_mesh=True, import_as_skeletal=False, import_materials=False, import_textures=False, import_animations=False, mesh_type_to_import=unreal.FBXImportType.FBXIT_STATIC_MESH, automated_import_should_detect_type=False)
    put(ui.static_mesh_import_data, combine_meshes=True, auto_generate_collision=False, normal_import_method=unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS)
    unreal.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")
    t = put(unreal.AssetImportTask(), filename=os.path.join(os.path.dirname(OUT), "SM_Rifle.fbx"), destination_path=GEAR, destination_name="SM_Rifle", automated=True, replace_existing=True, save=False, options=ui)
    TOOLS.import_asset_tasks([t])
    m = A.load_asset(GEAR + "/SM_Rifle")
    looks = dict(gun_wood=((.095, .036, .014), .42, 0.0), gun_steel=((.020, .021, .024), .34, .9), gun_rubber=((.012, .011, .010), .85, 0.0), gun_glass=((.010, .018, .035), .05, 0.0))
    for k, s in enumerate(m.static_materials):
        nm = str(s.material_slot_name)
        p = f"{GEAR}/MI_{nm}"
        i = A.load_asset(p) if A.does_asset_exist(p) else TOOLS.create_asset("MI_" + nm, GEAR, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
        E = unreal.MaterialEditingLibrary
        E.set_material_instance_parent(i, A.load_asset(MAT + "/M_Flat"))
        c, rough, metal = looks[nm]
        E.set_material_instance_vector_parameter_value(i, "Colour", unreal.LinearColor(*c, 1)); E.set_material_instance_scalar_parameter_value(i, "Rough", rough); E.set_material_instance_scalar_parameter_value(i, "Metal", metal)
        A.save_loaded_asset(i)
        m.set_material(k, i)
    A.save_loaded_asset(m, False)
    say("rifle", m.get_num_triangles(0) if hasattr(m, "get_num_triangles") else "")


for part in os.environ.get("PARTS", "animals,limp,rifle").split(","):
    globals()[part]()
    say("OK", part)
say("DONE animals")
