"""Builds Pinehollow in Unreal from assets/export (written by tools/blender/export.py).

Runs inside Unreal's command-line editor. Steps, chosen with the STEPS environment variable, in this order:
mats, meshes, land, place, light. Every step can be run again on its own and replaces only what it made.
"""
import array
import hashlib
import json
import os
import struct
import sys
import time

import unreal

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import mats as Mt  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(HERE))
OUT = os.path.join(ROOT, "assets", "export")
GAME = "/Game/Pinehollow"
MAP, MESH, FOL = GAME + "/Maps/Pinehollow", GAME + "/Meshes", GAME + "/Foliage"
A = unreal.EditorAssetLibrary
TOOLS = unreal.AssetToolsHelpers.get_asset_tools()
unreal.load_module("StaticMeshEditor")                            # not loaded by itself in the command-line editor
SM = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
LEVEL = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
ACTORS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
DATA = json.load(open(os.path.join(OUT, "map.json"), encoding="utf-8"))
safe = lambda s: "".join(c if c.isalnum() or c == "_" else "_" for c in s)
T0 = time.time()


def say(*a):
    unreal.log("MAP %5.0fs %s" % (time.time() - T0, " ".join(map(str, a))))


def need(folder):
    if not A.does_directory_exist(folder):
        A.make_directory(folder)


# ------------------------------------------------------------------ materials
def step_mats():
    for f in (Mt.TEX, Mt.MAT, Mt.MAT + "/Instances"):
        need(f)
    for nm in ("noise", "ripples", "mask", "grass"):
        Mt.texture(os.path.join(OUT, nm + ".png"), True)
    tex = os.path.join(ROOT, "assets", "textures")
    Mt.texture(os.path.join(tex, "car_plates.png"))
    for key in ("leafy_grass", "forrest_ground_03", "rock_face_03", "brown_mud_dry", "coast_sand_01"):
        for part in ("diff", "nor"):
            f = next((os.path.join(tex, n) for n in sorted(os.listdir(tex)) if n.startswith(key + "_" + part)), None)
            if f:
                Mt.texture(f)
            elif part == "diff" or key in ("leafy_grass", "forrest_ground_03", "rock_face_03"):
                raise RuntimeError(f"missing ground picture {key}_{part}")
    made = Mt.masters()
    Mt.finish_ground(made, grass_types())
    say("masters", len(made))
    a = dict(diff=os.path.join(tex, "asphalt_02_diff_1k.jpg"), nor=os.path.join(tex, "asphalt_02_nor_gl_1k.jpg"), tint=[.95, .93, .88])
    a = {k: (v if k == "tint" else next(os.path.join(tex, n) for n in os.listdir(tex) if n.startswith("asphalt_02_" + k))) for k, v in a.items()}
    mi = Mt.instances(DATA["materials"], made, a)
    Mt.instance("Far", made["far"])
    say("instances", len(mi))


def grass_types():
    """Wild grass and mown lawn that Unreal grows round the player. The models come in with the meshes step, which fills these."""
    out = {}
    for nm in ("Wild", "Lawn"):
        p = f"{GAME}/Land/GT_{nm}"
        need(GAME + "/Land")
        out[nm] = A.load_asset(p) if A.does_asset_exist(p) else TOOLS.create_asset("GT_" + nm, GAME + "/Land", unreal.LandscapeGrassType, unreal.LandscapeGrassTypeFactory())
    return out


def fill_grass():
    rows = dict(Wild=(("GP0_wild", 52.0, 5200), ("GP1_tall", 13.0, 6000), ("GP2_flowers", 3.0, 3400)), Lawn=(("GP3_lawn", 56.0, 3000),))      # patches on every 10 x 10 m; one covers 1.5 x 1.5 m
    for nm, t in grass_types().items():
        vs = []
        for mesh, per, far in rows[nm]:
            m = A.load_asset(f"{MESH}/{mesh}")
            v = unreal.GrassVariety()
            for k, x in dict(grass_mesh=m, use_grid=True, placement_jitter=1.0, random_rotation=True, align_to_surface=True, use_landscape_lightmap=False, receives_decals=False, cast_dynamic_shadow=False, cast_contact_shadow=False,
                             align_to_triangle_normals=False).items():
                try:
                    v.set_editor_property(k, x)
                except Exception as e:                             # names move between engine versions; a missing nicety must not stop the build
                    say("grass option skipped", k, str(e)[:80])
            for k, x in (("grass_density", per), ("start_cull_distance", int(far * .75)), ("end_cull_distance", far)):
                f = v.get_editor_property(k)
                f.set_editor_property("default", x)
                v.set_editor_property(k, f)
            s = v.get_editor_property("scale_x")
            s.set_editor_property("min", .85)
            s.set_editor_property("max", 1.3)
            v.set_editor_property("scale_x", s)
            vs.append(v)
        t.set_editor_property("grass_varieties", vs)
        t.set_editor_property("enable_density_scaling", True)
        A.save_loaded_asset(t)


def mat(name):
    p = f"{Mt.MAT}/Instances/MI_{safe(name)}"
    return unreal.load_asset(p) if A.does_asset_exist(p) else unreal.load_asset(f"{Mt.MAT}/M_Flat")


# ------------------------------------------------------------------ meshes
def mesh_stamp(path, info, detail):
    data = open(path, "rb").read()
    # shortcut: Blender may randomize FBX IDs across processes, causing extra imports; upgrade to stable export IDs when available.
    # Blender's binary FBX timestamp changes on every export; retain every other byte.
    try:
        assert data[:23] == b"Kaydara FBX Binary  \x00\x1a\x00"
        version = struct.unpack_from("<I", data, 23)[0]
        fmt = "<QQQB" if version >= 7500 else "<IIIB"
        size = struct.calcsize(fmt)

        def node(pos):
            end, count, length, n = struct.unpack_from(fmt, data, pos)
            assert pos + size + n <= end <= len(data)
            return end, data[pos + size:pos + size + n], pos + size + n + length

        end, name, child = node(27)
        assert name == b"FBXHeaderExtension"
        while child < end:
            stop, name, _ = node(child)
            if name == b"CreationTimeStamp":
                data = data[:child] + data[stop:]
                break
            child = stop
    except (AssertionError, ValueError, struct.error):
        pass  # Unknown FBX: hashing the whole file can only trigger extra imports.
    return hashlib.sha256(data + json.dumps([info, detail], sort_keys=True).encode()).hexdigest()


def kind_of(name, info):
    """How a mesh is treated: which detail levels, collision and view distance it gets."""
    mats = " ".join(info["slots"]).lower()
    size = max(b - a for a, b in zip(info["lo"], info["hi"]))
    leafy = any(DATA["materials"].get(s, {}).get("kind") in ("cards", "foliage") for s in info["slots"])
    if leafy:
        return "tree" if info["hi"][2] > 3.2 else "plant"
    if size > 60:
        return "ground"                                    # roads, pavements, rails, cliffs
    if size > 7 and info["tris"] > 1500:
        return "building"
    return "prop"


def step_meshes():
    need(MESH)
    unreal.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")
    ui = unreal.FbxImportUI()
    for k, v in dict(import_mesh=True, import_as_skeletal=False, import_materials=False, import_textures=False, import_animations=False,
                     mesh_type_to_import=unreal.FBXImportType.FBXIT_STATIC_MESH, automated_import_should_detect_type=False).items():
        ui.set_editor_property(k, v)
    d = ui.static_mesh_import_data
    for k, v in dict(combine_meshes=True, auto_generate_collision=False, generate_lightmap_u_vs=False, remove_degenerates=True, build_nanite=False,
                     normal_import_method=unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS, vertex_color_import_option=unreal.VertexColorImportOption.REPLACE).items():
        d.set_editor_property(k, v)
    stamp_file = os.path.join(OUT, "imported.json")
    stamp = json.load(open(stamp_file)) if os.path.exists(stamp_file) else {}
    all_ = {**DATA["meshes"], **DATA.get("far", {})}
    todo = []
    for nm, i in all_.items():
        f = os.path.join(OUT, "meshes", i["file"] + ".fbx")
        h = mesh_stamp(f, i, "detail 2" if "boulder" in nm or kind_of(nm, i) == "building" else "")
        if stamp.get(nm) == h and A.does_asset_exist(f"{MESH}/{i['file']}"):
            continue
        t = unreal.AssetImportTask()
        for k, v in dict(filename=f, destination_path=MESH, destination_name=i["file"], automated=True, replace_existing=True, save=False, options=ui).items():
            t.set_editor_property(k, v)
        todo.append((nm, h, t))
    say("importing", len(todo), "of", len(all_))
    for k in range(0, len(todo), 20):
        part = todo[k:k + 20]
        TOOLS.import_asset_tasks([t for _, _, t in part])
        for nm, h, _ in part:
            finish_mesh(nm, all_[nm])
            stamp[nm] = h
        json.dump(stamp, open(stamp_file, "w"))
        say("meshes", min(k + 20, len(todo)))
    for nm in all_:                                                # hand-made far versions beat automatic thinning for anything made of leaves
        if nm + "_far" in all_:
            far_version(nm)
    fill_grass()
    unreal.SystemLibrary.collect_garbage()


def finish_mesh(nm, info):
    m = A.load_asset(f"{MESH}/{info['file']}")
    assert m, "import failed: " + nm
    b = m.get_bounding_box()
    want = [(info["hi"][i] - info["lo"][i]) * 100 for i in range(3)]
    got = [b.max.x - b.min.x, b.max.y - b.min.y, b.max.z - b.min.z]
    slack = .2 if kind_of(nm, info) == "ground" else .01               # pavements carry a few loose corner points that Unreal drops
    assert all(abs(w - g) < max(2, w * slack) for w, g in zip(want, got)), f"wrong size {nm}: {got} wanted {want}"
    slots = {safe(s): s for s in info["slots"]}
    for i, s in enumerate(m.static_materials):
        key = safe(str(s.material_slot_name))
        m.set_material(i, mat(slots.get(key, key)) if not nm.startswith("Far_") else unreal.load_asset(f"{Mt.MAT}/Instances/MI_Far"))
    kind, tris = kind_of(nm, info), info["tris"]
    if kind == "ground":                                               # textures run in world metres here: short numbers turn to stripes far from the middle
        E3 = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
        o = E3.get_lod_build_settings(m, 0)
        o.set_editor_property("use_full_precision_u_vs", True)
        E3.set_lod_build_settings(m, 0, o)
    levels = {"tree": [(1, 1), (.2, .25)], "plant": [(1, 1), (.4, .20), (.15, .06)], "building": [(1, 1), (.40, .40), (.12, .15), (.03, .05)],
              "prop": [(1, 1), (.35, .20), (.08, .06)], "ground": [(1, 1)]}[kind]
    if tris > 9000 and kind == "prop":                                 # cars and big boulders
        levels = [(1, 1), (.45, .16), (.12, .07), (.02, .03)]
    if "boulder" in nm:                                                # scanned stone: its normal map carries the detail
        levels = [(.28, 1), (.10, .30), (.03, .10), (.01, .03)]
    if tris < 120 or nm.startswith("GP"):
        levels = levels[:1]
    if not nm.startswith("Far_"):
        o = unreal.StaticMeshReductionOptions()
        o.set_editor_property("auto_compute_lod_screen_size", False)
        rows = []
        for pct, scr in levels:
            r = unreal.StaticMeshReductionSettings()
            r.set_editor_property("percent_triangles", pct)
            r.set_editor_property("screen_size", scr)
            rows.append(r)
        o.set_editor_property("reduction_settings", rows)
        SM.set_lods(m, o)
        if len(rows) > 1 and any(s in ("flat_vc", "flat_in", "car_detail") for s in info["slots"]):      # colours live in the corners: thinning must not smear them
            E = SM or unreal.get_default_object(unreal.StaticMeshEditorSubsystem)
            for k in range(1, len(rows)):
                r = E.get_lod_reduction_settings(m, k)
                r.set_editor_property("vertex_color_importance", unreal.MeshFeatureImportance.HIGHEST)
                E.set_lod_reduction_settings(m, k, r)
    body = m.get_editor_property("body_setup")
    if body and kind != "plant":
        if kind == "tree":
            trunk(body, info)
        else:
            body.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
    A.save_loaded_asset(m, False)


def far_version(nm):
    m, f = (A.load_asset(f"{MESH}/{safe(n)}") for n in (nm, nm + "_far"))
    tree = nm.startswith("T")
    sizes = [1.0, .30, .085] if tree else [1.0, .10]
    SM.remove_lods(m)
    for k in range(1, len(sizes)):
        SM.set_lod_from_static_mesh(m, k, f, min(k - 1, f.get_num_lods() - 1), True)
    SM.set_lod_screen_sizes(m, sizes)
    say(nm, "far version", [m.get_num_triangles(k) for k in range(m.get_num_lods())], list(SM.get_lod_screen_sizes(m)))
    A.save_loaded_asset(m, False)


def trunk(body, info):
    """A post the size of the trunk, so you bump into trees and not into their leaves."""
    h = min(info["hi"][2], 8) * 100
    r = max(12.0, min(38.0, info["hi"][2] * 1.6))
    e = unreal.KSphylElem()
    e.set_editor_property("center", unreal.Vector(0, 0, h / 2))
    e.set_editor_property("radius", r)
    e.set_editor_property("length", h - 2 * r)
    g = body.get_editor_property("agg_geom")
    g.set_editor_property("sphyl_elems", [e])
    body.set_editor_property("agg_geom", g)
    body.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_DEFAULT)


# ------------------------------------------------------------------ level
def open_level():
    if A.does_asset_exist(MAP):
        LEVEL.load_level(MAP)
    else:
        need(GAME + "/Maps")
        LEVEL.new_level(MAP, False)
    return unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()


def wipe(tag):
    old = [a for a in ACTORS.get_all_level_actors() if tag in [str(t) for t in a.tags]]
    for a in old:
        a.destroy_actor()
    return len(old)


def spawn(cls_or_asset, loc=(0, 0, 0), tag="map", label=None, folder=None, rot=None):
    mesh = None if isinstance(cls_or_asset, type) else cls_or_asset
    a = ACTORS.spawn_actor_from_class(unreal.StaticMeshActor if mesh else cls_or_asset, unreal.Vector(*loc), rot or unreal.Rotator(0, 0, 0))
    if mesh:                                                       # placing straight from the asset needs a viewport, which this editor has not got
        a.static_mesh_component.set_static_mesh(mesh)
    a.tags = [tag]
    if label:
        a.set_actor_label(label)
    if folder:
        a.set_folder_path(folder)
    return a


def step_land():
    open_level()
    wipe("land")
    for a in ACTORS.get_all_level_actors():
        if isinstance(a, unreal.LandscapeProxy):
            a.destroy_actor()
    L = DATA["land"]
    s = L["spacing"] * 100
    xml = os.path.join(OUT, "land.udatasmith")
    with open(xml, "w", encoding="utf-8") as f:
        f.write(f'''<DatasmithUnrealScene>
	<Version>0.24</Version>
	<Host>Pinehollow</Host>
	<Landscape name="Ground" label="Ground">
		<Transform tx="0" ty="0" tz="{L['mid'] * 100:.4f}" sx="{s:.6f}" sy="{s:.6f}" sz="100" qx="0" qy="0" qz="0" qw="1"/>
		<Heightmap value="{os.path.join(OUT, 'height.r16').replace(chr(92), '/')}"/>
	</Landscape>
</DatasmithUnrealScene>
''')
    sc = unreal.DatasmithSceneElement.construct_datasmith_scene_from_file(xml)
    assert sc, "Datasmith could not read the land"
    r = sc.import_scene(GAME + "/Land")
    say("land import", r.import_succeed)
    lands = [a for a in ACTORS.get_all_level_actors() if isinstance(a, unreal.LandscapeProxy)]
    assert len(lands) == 1, lands
    g = lands[0]
    g.set_editor_property("landscape_material", unreal.load_asset(f"{Mt.MAT}/M_Ground"))
    g.tags = ["land"]
    o, e = g.get_actor_bounds(False)
    say("land bounds", o, e)
    assert abs(e.x - 250000) < 600 and abs(e.y - 250000) < 600, "the land has the wrong size"
    for nm, i in DATA.get("far", {}).items():
        a = spawn(A.load_asset(f"{MESH}/{i['file']}"), tag="land", label=nm)
        a.static_mesh_component.set_collision_profile_name("NoCollision")
        a.static_mesh_component.set_cast_shadow(False)
    LEVEL.save_current_level()


VIEW = {"tree": (90000, 140000), "plant": (4500, 8000), "prop": (14000, 26000), "building": (0, 0), "ground": (0, 0)}


STORY = ("Border_Before365", "Border_Day118", "Border_After365")


def step_place():
    world = open_level()
    say("removed", wipe("map"))
    for a in ACTORS.get_all_level_actors():
        if isinstance(a, unreal.InstancedFoliageActor):
            a.destroy_actor()
    need(FOL)
    rows = array.array("f")                                            # ten numbers each: place, turn (x y z w), size
    rows.frombytes(open(os.path.join(OUT, "places.f32"), "rb").read())
    V, Q, X = unreal.Vector, unreal.Quat, unreal.Transform
    meshes = {**DATA["meshes"]}
    n_single = n_many = 0
    used = set()
    for it in sorted(DATA["items"], key=lambda i: -i["n"]):
        info = meshes[it["mesh"]]
        mesh = A.load_asset(f"{MESH}/{info['file']}")
        kind = kind_of(it["mesh"], info)
        size = max(b - a for a, b in zip(info["lo"], info["hi"]))
        part = [rows[k * 10:k * 10 + 10] for k in range(it["start"], it["start"] + it["n"])]
        over = {s: m for s, m in zip(info["slots"], it["mats"]) if s != m}
        slot = {safe(str(s.material_slot_name)): k for k, s in enumerate(mesh.static_materials)}
        near, far = VIEW[kind]
        if "bush" in it["mesh"]:
            near, far = 13000, 21000
        if kind == "prop":
            near, far = min(26000, size * 5000), min(40000, size * 7500)
            if it["mesh"].startswith("IN_"):                           # furniture: only from the pavement outside or closer
                near, far = 2600, 3400
        story = it["set"] in STORY                                    # things that come or go as the year passes stay separate actors
        if it["n"] < 6 or kind == "ground" or story:
            for k, r in enumerate(part):
                a = spawn(mesh, tuple(r[:3]), label=(it["names"] + [it["mesh"]] * it["n"])[k], folder=it["set"])
                a.set_actor_transform(X(V(*r[:3]), Q(*r[3:7]).rotator(), V(*r[7:10])), False, False)
                c = a.static_mesh_component
                for s, m in over.items():
                    if safe(s) in slot:
                        c.set_material(slot[safe(s)], mat(m))
                if far:
                    c.set_cull_distance(far)
                if any("water" in str(m) for m in it["mats"]):         # nothing stands on water: only the swimmer's own probe finds its surface
                    a.tags = ["map", "Water"]
                    c.set_editor_property("use_default_collision", False)  # else the mesh's own BlockAll comes back on load
                    c.set_collision_response_to_all_channels(unreal.CollisionResponseType.ECR_IGNORE)
                    c.set_cast_shadow(False)
                if story:
                    a.tags = ["map", it["set"]]
                    if it["set"] != "Border_Before365":
                        a.set_actor_hidden_in_game(True)
                        a.set_actor_enable_collision(False)
                n_single += 1
            continue
        nm = "FT_" + info["file"][:60] + ("_" + format(abs(hash_(over)) % 0xffffff, "06x") if over else "")
        used.add(nm)
        ft = A.load_asset(f"{FOL}/{nm}") if A.does_asset_exist(f"{FOL}/{nm}") else TOOLS.create_asset(nm, FOL, unreal.FoliageType_InstancedStaticMesh, unreal.FoliageType_InstancedStaticMeshFactory())
        ft.set_editor_property("mesh", mesh)
        if over:
            ft.set_editor_property("override_materials", [mat(over.get(s_, s_)) for s_ in ([next((q for q in info["slots"] if safe(q) == safe(str(s.material_slot_name))), "concrete") for s in mesh.static_materials])])
        ci = ft.get_editor_property("cull_distance")
        ci.set_editor_property("min", int(near))
        ci.set_editor_property("max", int(far))
        ft.set_editor_property("cull_distance", ci)
        ft.set_editor_property("mobility", unreal.ComponentMobility.STATIC)
        ft.set_editor_property("enable_density_scaling", kind == "plant")
        ft.set_editor_property("cast_shadow", kind != "plant" or info["hi"][2] > .5)
        ft.set_editor_property("affect_distance_field_lighting", False)
        b = ft.get_editor_property("body_instance")
        b.set_editor_property("collision_profile_name", "NoCollision" if kind == "plant" else "BlockAll")
        ft.set_editor_property("body_instance", b)
        A.save_loaded_asset(ft, False)
        unreal.InstancedFoliageActor.add_instances(world, ft, [X(V(*r[:3]), Q(*r[3:7]).rotator(), V(*r[7:10])) for r in part])
        n_many += it["n"]
    for p in A.list_assets(FOL, False):
        if p.split(".")[-1] not in used:
            A.delete_asset(p)
    say("placed", n_single, "single and", n_many, "repeated")
    LEVEL.save_current_level()


def hash_(d):
    import hashlib
    return int(hashlib.md5(json.dumps(sorted(d.items())).encode()).hexdigest()[:8], 16)


def step_light():
    """Sun, sky, clouds, fog and the camera look. Late summer afternoon."""
    open_level()
    wipe("light")
    S = lambda c, **k: [c.set_editor_property(a, b) for a, b in k.items()]
    sun = spawn(unreal.DirectionalLight, (0, 0, 60000), "light", "Sun", "Light", unreal.Rotator(0, -38, 52))
    c = sun.light_component
    c.set_mobility(unreal.ComponentMobility.MOVABLE)
    S(c, intensity=7.5, light_color=unreal.Color(255, 236, 208), atmosphere_sun_light=True, dynamic_shadow_distance_movable_light=14000.0, dynamic_shadow_cascades=3,
      cascade_distribution_exponent=2.6, light_source_angle=1.1, volumetric_scattering_intensity=1.4, use_temperature=False, enable_light_shaft_bloom=True, bloom_scale=.16, bloom_threshold=.35, bloom_max_brightness=6.0,
      bloom_tint=unreal.Color(255, 226, 180), enable_light_shaft_occlusion=True, occlusion_mask_darkness=.35, occlusion_depth_range=60000.0)
    spawn(unreal.SkyAtmosphere, (0, 0, 0), "light", "Sky", "Light")
    sky = spawn(unreal.SkyLight, (0, 0, 20000), "light", "SkyLight", "Light")
    k = sky.light_component
    k.set_mobility(unreal.ComponentMobility.MOVABLE)
    S(k, real_time_capture=True, intensity=1.25, lower_hemisphere_is_black=False)
    fog = spawn(unreal.ExponentialHeightFog, (0, 0, DATA["land"]["lake"] * 100), "light", "Fog", "Light")
    S(fog.component, fog_density=.006, fog_height_falloff=.05, start_distance=2500.0, enable_volumetric_fog=True, volumetric_fog_distance=9000.0, volumetric_fog_scattering_distribution=.45)
    rows = array.array("f")
    rows.frombytes(open(os.path.join(OUT, "places.f32"), "rb").read())
    n = 0
    for it in DATA["items"]:                                           # a real pool of light under every street lamp; the clock switches them
        for k in range(it["start"], it["start"] + it["n"]) if it["mesh"].split(".")[0] == "P_lamp" else ():
            q = spawn(unreal.PointLight, (rows[k * 10], rows[k * 10 + 1], rows[k * 10 + 2] + 470), "light", f"StreetLight_{n}", "Light/Street")
            q.tags = ["light", "StreetLight"]
            q.light_component.set_mobility(unreal.ComponentMobility.MOVABLE)
            S(q.light_component, intensity_units=unreal.LightUnits.CANDELAS, intensity=95.0, attenuation_radius=1500.0, light_color=unreal.Color(255, 196, 128), cast_shadows=False,
              max_draw_distance=8500.0, max_distance_fade_range=2000.0, specular_scale=.6, volumetric_scattering_intensity=0.0)
            q.set_actor_hidden_in_game(True)
            n += 1
    say("street lights", n)
    dome = spawn(A.load_asset("/Engine/BasicShapes/Sphere"), (0, 0, 0), "light", "SkyDome", "Light")
    dome.set_actor_scale3d(unreal.Vector(60000, 60000, 60000))
    dc = dome.static_mesh_component
    dc.set_material(0, unreal.load_asset(f"{Mt.MAT}/M_Sky"))
    dc.set_cast_shadow(False)
    dc.set_collision_profile_name("NoCollision")
    pp = spawn(unreal.PostProcessVolume, (0, 0, 0), "light", "Look", "Light")
    pp.set_editor_property("unbound", True)
    st = pp.settings
    for a, b in dict(auto_exposure_min_brightness=.28, auto_exposure_max_brightness=2.4, auto_exposure_bias=.25, bloom_intensity=.55, vignette_intensity=.32, film_grain_intensity=.0,
                     ambient_occlusion_intensity=.75, ambient_occlusion_radius=90.0, motion_blur_amount=.25, white_temp=6250.0, scene_fringe_intensity=0.0).items():
        st.set_editor_property("override_" + a, True)
        st.set_editor_property(a, b)
    st.set_editor_property("override_color_saturation", True)
    st.set_editor_property("color_saturation", unreal.Vector4(.92, .92, .92, 1))
    st.set_editor_property("override_color_contrast", True)
    st.set_editor_property("color_contrast", unreal.Vector4(1.08, 1.08, 1.08, 1))
    pp.set_editor_property("settings", st)
    wet = spawn(unreal.PostProcessVolume, (0, 0, 0), "light", "Under", "Light")     # the view below the surface; the player's own blueprint fades it in
    wet.tags = ["light", "Under"]
    wet.set_editor_property("unbound", True)
    wet.set_editor_property("priority", 5.0)
    wet.set_editor_property("blend_weight", 0.0)
    st = wet.settings
    b = unreal.WeightedBlendables()
    b.set_editor_property("array", [unreal.WeightedBlendable(1.0, unreal.load_asset(f"{Mt.MAT}/M_Under"))])
    st.set_editor_property("weighted_blendables", b)
    wet.set_editor_property("settings", st)
    LEVEL.save_current_level()


if __name__ == "__main__":
    for step in os.environ.get("STEPS", "mats,meshes,land,place,light").split(","):
        say("STEP", step)
        globals()["step_" + step]()
        say("OK", step)
    say("DONE")
