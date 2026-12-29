"""Makes Pinehollow playable: driveable cars, Will, the clock, the townspeople and their days.

Run in the real editor (UnrealEditor-Cmd ... -ExecutePythonScript=this file; the commandlet cannot see Blueprint variables) after build_map.py and build_people.py. Steps (STEPS=a,b): cars, will, clock, people, animals, control, level.
There is no C++ compiler on the project PC, so the game logic is Blueprint, written here as text with Epic's own tools.
"""
import re, json
import collections
import hashlib
import math
import os
import random
import sys
import time
import traceback

import unreal

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
unreal.load_module("StaticMeshEditor")
from editor_toolset.toolsets.blueprint import BlueprintTools as B, ContainerType  # noqa: E402

from editor_toolset.toolsets import blueprint as Tb  # noqa: E402


ROOT = os.path.dirname(os.path.dirname(HERE))


class Names:
    """Epic's tool lists every node there is again for each graph (half a minute each); one list per Blueprint is enough, renewed only when a name is missing."""
    lists, by = {}, {}

    @staticmethod
    def key(graph):                                                    # waiting nodes exist only in the event graph
        return graph.get_outer().get_path_name() + ("" if graph.get_name() == "EventGraph" else ":f")

    @classmethod
    def renew(cls, graph):
        bp = cls.key(graph)
        got = collections.defaultdict(list)
        for n in Tb._BlueprintCache.list_nodes(graph):
            got["|".join(n.split("|")[:-1])].append(n)
        cls.lists[bp], cls.by[bp] = got, {n.lower(): n for ns in got.values() for n in ns}
        unreal.log(f"MAP   {time.time() - BEGAN:4.0f}s listed nodes of {bp.split('/')[-1]}")

    @classmethod
    def get(cls, graph):
        if cls.key(graph) not in cls.lists:
            cls.renew(graph)
        return cls.lists[cls.key(graph)]

    @classmethod
    def right(cls, graph, name):
        bp, low = cls.key(graph), name.lower()
        cls.get(graph)
        if low not in cls.by[bp]:
            if (bp, low) not in cls.missing:
                cls.missing.add((bp, low))
                if low.startswith(("callfunction|", "variables|default|", "class|bp", "utilities|casting|castto")):
                    cls.renew(graph)
                if low not in cls.by[bp]:
                    unreal.log_error(f"MAP no node called {name}")
        return cls.by[bp].get(low, name)

    missing = set()


BEGAN = time.time()
Tb._BlueprintCache.get = classmethod(lambda c, g: Names.get(g))
Tb._BlueprintCache.canonicalize = classmethod(lambda c, g, n: Names.right(g, n))
PATHS = os.path.join(ROOT, "Intermediate", "node_paths.json")          # node name -> the function behind it, learnt the first time a node is made
paths = json.load(open(PATHS)) if os.path.exists(PATHS) else {}
# Both SynthComponent and AudioComponent expose this exact node name.
paths["Audio|Components|Audio|SetVolumeMultiplier"] = "/Script/Engine.AudioComponent:SetVolumeMultiplier"
slow = Tb.BlueprintTools.create_node
WRITTEN = os.path.join(ROOT, "Intermediate", "written.json")             # which text each graph holds; delete the file to write everything again
written = json.load(open(WRITTEN)) if os.path.exists(WRITTEN) else {}
spent = collections.Counter()


def quick(graph, name, pos, declaring_class=None):
    """Finding a node by its name makes Unreal walk through all 41,000; go straight to it where we can."""
    name = Names.right(graph, name)
    ed = unreal.BlueprintGraphEditor.get_graph_editor(graph)
    node, last = None, name.split("|")[-1]
    m = re.fullmatch(r"Variables\|Default\|(Get|Set)(\w+)", name)
    if m and m[2] in {str(v) for v in unreal.BlueprintEditorLibrary.list_member_variable_names(graph.get_outer(), False)}:
        node = (ed.add_get_member_variable_node if m[1] == "Get" else ed.add_set_member_variable_node)(m[2])
    elif name == "Utilities|FlowControl|Branch":
        node = ed.add_branch_node()
    elif name in paths and declaring_class is None:
        node = ed.add_call_function_node(paths[name])
    elif name.lower() not in Names.by[Names.key(graph)] and not name.startswith(("AddEvent", "Default|")):
        raise AssertionError(f"there is no node {name}")
    if node:
        spent["quick"] += 1
        node.set_node_pos(pos)
        return node
    t = time.time()
    node = slow(graph, name, pos, declaring_class)
    spent[name] += time.time() - t
    if type(node) is unreal.K2Node_CallFunction:
        try:
            r = node.get_editor_property("function_reference")
            c, n = r.get_editor_property("member_parent"), str(r.get_editor_property("member_name"))
            if c and "/Script/" in c.get_path_name():
                paths[name] = f"{c.get_path_name()}:{n}"
                json.dump(paths, open(PATHS, "w"), indent=0)
        except Exception as e:
            spent[f"no path: {e}"[:150]] += 1
    return node
OUT = os.path.join(ROOT, "assets", "export")
GAME = "/Game/Pinehollow"
CARS, PEOPLE, LOGIC, MAT, BEAST = GAME + "/Cars", GAME + "/People", GAME + "/Logic", GAME + "/Materials", GAME + "/Animals"
A = unreal.EditorAssetLibrary
TOOLS = unreal.AssetToolsHelpers.get_asset_tools()
SUB = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
SL = unreal.SubobjectDataBlueprintFunctionLibrary
SM = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
SK = unreal.get_editor_subsystem(unreal.SkeletalMeshEditorSubsystem)
HOUR = 1 / 56.25                                       # one real second in game hours: a day lasts 22.5 minutes, of which 15 are waking hours


def say(*a):
    unreal.log(f"MAP {time.time() - BEGAN:4.0f}s " + " ".join(map(str, a)))


def need(*folders):
    for f in folders:
        if not A.does_directory_exist(f):
            A.make_directory(f)


def put(o, **kw):
    for k, v in kw.items():
        o.set_editor_property(k, v)
    return o


def mat(name):
    p = f"{MAT}/Instances/MI_" + "".join(c if c.isalnum() else "_" for c in name)
    return unreal.load_asset(p if A.does_asset_exist(p) else f"{MAT}/M_Flat")


def parts(bp):
    """{component name: template object} of a Blueprint."""
    out = {}
    for h in SUB.k2_gather_subobject_data_for_blueprint(bp):
        d = SUB.k2_find_subobject_data_from_handle(h)
        o = SL.get_object_for_blueprint(d, bp)
        if o:
            out[str(SL.get_variable_name(d))] = o
    return out


def copy(src, dst):
    """A fresh copy of an Epic Blueprint, so theirs stays as it is."""
    if A.does_asset_exist(dst):
        return A.load_asset(dst)
    return A.duplicate_asset(src, dst)


def blueprint(folder, name, parent):
    p = f"{folder}/{name}"
    return A.load_asset(p) if A.does_asset_exist(p) else B.create(folder, name, parent)


def cdo(bp):
    return unreal.get_default_object(bp.generated_class())


def finish(bp):
    try:
        B.compile_blueprint(bp)
    except Exception as e:
        unreal.log_error(f"MAP {bp.get_name()} does not compile: {str(e)[:900]}")
    A.save_loaded_asset(bp, False)


def nest(code):
    """(if a .. (elif b ..) (elif c ..) (else ..)) reads well, but Epic's tool wants each branch inside the one before it."""
    toks = re.findall(r'"[^"]*"|[()]|[^\s()"]+', re.sub(r"(?<=[^\s(])\((?=[^()\s]*\))([^()\s]*)\)", "\u27e8\\1\u27e9", code))
    stack = [[]]
    for t in toks:
        if t == "(":
            stack.append([])
        elif t == ")":
            x = stack.pop()
            if x and x[0] in ("if", "elif"):
                k = next((i for i, y in enumerate(x) if isinstance(y, list) and y and y[0] in ("elif", "else")), None)
                if k is not None and k < len(x) - 1:
                    rest = x[k + 1:]
                    assert all(isinstance(y, list) and y[0] in ("elif", "else") for y in rest), f"something follows a branch: {rest}"
                    deep = x[k]
                    for y in rest:
                        deep.append(y)
                        deep = y
                    x = x[:k + 1]
            stack[-1].append(x)
        else:
            stack[-1].append(t)
    ends = lambda x: isinstance(x, list) and x and x[0] != "for" and (any(isinstance(y, list) and y and y[0] == ":then" for y in x) or any(ends(y) for y in (x[2:] if x[0] in ("if", "elif") else x[-1:] if x[0] in ("bind", "else") else [])))

    def follow(x):                                                     # Epic's writer loses every step that comes after a cast
        for i, y in enumerate(x if isinstance(x, list) else []):
            assert not (ends(y) and any(isinstance(z, list) and z and z[0] not in (":CastFailed", "else", "elif") for z in x[i + 1:])), f"steps after a cast: {str(y)[:90]}"
            follow(y)
    for f in stack[0]:
        follow(f[2:])
    flat = lambda x: "(" + " ".join(map(flat, x)) + ")" if isinstance(x, list) else x
    assert len(stack) == 1, "brackets do not match"
    return "\n".join(map(flat, stack[0])).replace("\u27e8", "(").replace("\u27e9", ")")


def write(bp, code, graph="EventGraph"):
    """Beware: a bound value is worked out again at every use, so never use one after changing what it was read from."""
    g, T = B.get_graph(bp, graph), B
    key, mark = f"{bp.get_name()} {graph}", hashlib.md5(code.encode()).hexdigest()
    if written.get(key) == mark and len(B.find_nodes(g, "")) > 1:      # the same text is already in there
        return
    old = [n for n in B.find_nodes(g, "") if type(n) not in (unreal.K2Node_FunctionEntry, unreal.K2Node_FunctionResult)]
    if old:                                                            # Epic's writer leaves the old nodes in, unused
        unreal.BlueprintGraphEditor.get_graph_editor(g).remove_nodes(old)
    try:
        Tb.blueprint_dsl.Transpiler(g, quick, T.connect_pins, T._get_node_info, T.set_pin_value, lambda q: T.find_nodes(q), delete_node_fn=T.delete_node, find_node_types_fn=lambda q: T.find_node_types(g, q)).transpile(nest(code))
    except Exception as e:
        unreal.log_error(f"MAP {bp.get_name()} {graph} was not written: {str(e)[:700]}")
        mark = None
    written[key] = mark
    say("  wrote", bp.get_name(), graph, len(B.find_nodes(g, "")))


def var(bp, name, kind, array=False, cls=None):
    if name in [str(getattr(v, "name", v)) for v in B.list_variables(bp)]:
        return
    c = ContainerType.ARRAY if array else None
    B.add_object_variable(bp, name, cls, container_type=c) if cls else B.add_variable(bp, name, kind, container_type=c)


def bring(path, folder, name, ui):
    t = put(unreal.AssetImportTask(), filename=path, destination_path=folder, destination_name=name, automated=True, replace_existing=True, save=False, options=ui)
    TOOLS.import_asset_tasks([t])
    a = A.load_asset(f"{folder}/{name}")
    assert a, "could not import " + name
    return a


# ------------------------------------------------------------------ cars
# mass kg, torque, top revs, suspension travel cm, spring, roll bar, grip, driven wheels, height of the weight above the axles cm: tall and heavy ones lean, low ones stay flat
FEEL = dict(family=(1780, 265, 5600, 14, 170, .035, 2.4, "FRONT_WHEEL_DRIVE", 25), sedan=(1420, 225, 6000, 11, 165, .06, 2.6, "FRONT_WHEEL_DRIVE", 17), suv=(2100, 330, 5400, 17, 180, .025, 2.3, "ALL_WHEEL_DRIVE", 33),
            pickup=(2150, 345, 5000, 17, 195, .025, 2.2, "REAR_WHEEL_DRIVE", 30), utility=(3200, 470, 4400, 16, 290, .03, 2.1, "REAR_WHEEL_DRIVE", 42), police=(1700, 400, 6400, 10, 215, .12, 2.9, "ALL_WHEEL_DRIVE", 12))


def step_cars():
    need(CARS)
    unreal.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")
    data = json.load(open(os.path.join(OUT, "drive", "cars.json")))
    src = "/Game/VehicleTemplate/Blueprints/SportsCar/"
    skel = A.load_asset("/Game/Vehicles/SportsCar/SKM_SportsCar").skeleton
    phys = A.load_asset("/Game/Vehicles/SportsCar/SKM_SportsCar").physics_asset
    for nm, c in data["cars"].items():
        if nm not in os.environ.get("CARS", nm).split(","):
            continue
        mass, torque, revs, travel, spring, bar, grip, drive, high = FEEL[nm]
        for f in ("SKM_", "SM_Wheel_"):                                 # Unreal merges a new skeletal mesh into the old one and keeps the old materials
            old = os.path.join(ROOT, "Content", "Pinehollow", "Cars", f + nm + ".uasset")
            if os.path.exists(old):
                os.remove(old)
        ui = put(unreal.FbxImportUI(), import_mesh=True, import_as_skeletal=True, import_materials=False, import_textures=False, import_animations=False, create_physics_asset=False, skeleton=skel,
                 mesh_type_to_import=unreal.FBXImportType.FBXIT_SKELETAL_MESH, automated_import_should_detect_type=False)
        put(ui.skeletal_mesh_import_data, normal_import_method=unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS, vertex_color_import_option=unreal.VertexColorImportOption.REPLACE)
        body = bring(os.path.join(OUT, "drive", f"SKM_{nm}.fbx"), CARS, "SKM_" + nm, ui)
        slots = list(body.materials)
        for i, s in enumerate(slots):
            m = mat(str(s.material_slot_name))
            if "detail" in str(s.material_slot_name):                  # every car its own number plate
                p = f"{CARS}/MI_detail_{nm}"
                k = A.load_asset(p) if A.does_asset_exist(p) else TOOLS.create_asset("MI_detail_" + nm, CARS, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
                unreal.MaterialEditingLibrary.set_material_instance_parent(k, m)
                unreal.MaterialEditingLibrary.set_material_instance_scalar_parameter_value(k, "Plate", (list(data["cars"]).index(nm) * 3 + 1.5) / 16)
                A.save_loaded_asset(k, False)
                m = k
            slots[i] = put(s, material_interface=m)
        body.set_editor_property("materials", slots)
        body.set_editor_property("physics_asset", phys)
        SK.regenerate_lod(body, 1, True, False)                        # few cars are ever drivable, and thinning tears their panels
        A.save_loaded_asset(body, False)
        ui = put(unreal.FbxImportUI(), import_mesh=True, import_as_skeletal=False, import_materials=False, import_textures=False, import_animations=False,
                 mesh_type_to_import=unreal.FBXImportType.FBXIT_STATIC_MESH, automated_import_should_detect_type=False)
        put(ui.static_mesh_import_data, combine_meshes=True, auto_generate_collision=False, vertex_color_import_option=unreal.VertexColorImportOption.REPLACE, normal_import_method=unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS)
        wheel = bring(os.path.join(OUT, "drive", f"SM_Wheel_{nm}.fbx"), CARS, "SM_Wheel_" + nm, ui)
        for i, s in enumerate(wheel.static_materials):
            wheel.set_material(i, mat(str(s.material_slot_name)))
        A.save_loaded_asset(wheel, False)
        kinds = {}
        for end in ("Front", "Rear"):
            w = copy(src + "SportsCar_Wheels" + end, f"{CARS}/W_{nm}_{end}")
            front = end == "Front"
            put(cdo(w), wheel_radius=c["r"] * 100, wheel_width=c["tw"] * 100, friction_force_multiplier=grip, max_steer_angle=36.0 if front else 0.0, suspension_max_raise=travel * .8, suspension_max_drop=float(travel),
                suspension_damping_ratio=.33, spring_rate=float(spring), spring_preload=40.0, rollbar_scaling=bar, max_brake_torque=(3600.0 if front else 2100.0) * mass / 1500, max_hand_brake_torque=4500.0,
                affected_by_engine=drive == "ALL_WHEEL_DRIVE" or front == (drive == "FRONT_WHEEL_DRIVE"))
            finish(w)
            kinds[end[0]] = w.generated_class()
        bp = copy(src + "BP_VehicleAdvSportsCar", f"{CARS}/BP_{nm}")
        d = cdo(bp)
        put(d.mesh, skeletal_mesh_asset=body, visible=True, hidden_in_game=False)          # Epic hides this one and shows loose parts instead
        mv = d.get_editor_property("vehicle_movement_component")
        put(mv, mass=float(mass), chassis_width=c["size"][1] * 85, chassis_height=c["size"][2] * 90, drag_coefficient=.36, downforce_coefficient=.1, enable_center_of_mass_override=True,
            center_of_mass_override=unreal.Vector(12, 0, c["r"] * 100 + high))
        e = mv.get_editor_property("engine_setup")
        mv.set_editor_property("engine_setup", put(e, max_torque=float(torque), max_rpm=float(revs), engine_brake_effect=.12, engine_rev_up_moi=6.0))
        t = mv.get_editor_property("transmission_setup")
        mv.set_editor_property("transmission_setup", put(t, change_up_rpm=revs * .78, change_down_rpm=revs * .34, final_ratio=3.3, gear_change_time=.3))
        q = mv.get_editor_property("differential_setup")
        mv.set_editor_property("differential_setup", put(q, differential_type=getattr(unreal.VehicleDifferential, drive)))
        rows = []
        for b in c["hubs"]:
            s = unreal.ChaosWheelSetup()
            rows.append(put(s, wheel_class=kinds["F" if b[-2] == "F" else "R"], bone_name=b))
        mv.set_editor_property("wheel_setups", rows)
        P = parts(bp)
        for k in ("Chasis_Main", "Chasis_Glass"):
            put(P[k], static_mesh=None, visible=False)
        for k in ("FL", "FR", "BL", "BR"):
            w = P[f"{k}_Wheel_0"]
            put(w, static_mesh=wheel, override_materials=[])
            put(w, relative_scale3d=unreal.Vector(1, 1, 1), relative_rotation=unreal.Rotator(roll=0, pitch=0, yaw=180.0 if k[1] == "R" else 0.0))
        for k, s in (("Headlight_L", -1), ("Headlight_R", 1)):
            h = P[k]
            put(h, relative_location=unreal.Vector(c["xf"] * 100 + 4, s * c["w"] * 66, c["lamp"] * 100), relative_rotation=unreal.Rotator(roll=0, pitch=-4, yaw=s * 1.5), visible=False,
                intensity=9000.0, attenuation_radius=5200.0, outer_cone_angle=34.0, inner_cone_angle=12.0, light_color=unreal.Color(r=255, g=240, b=214, a=255), cast_shadows=False)
        arm = P["BackSpringArm"]
        put(arm, target_arm_length=560.0 + 60 * (c["size"][0] - 4.4), socket_offset=unreal.Vector(0, 0, 120), enable_camera_lag=True, camera_lag_speed=9.0, enable_camera_rotation_lag=True, camera_rotation_lag_speed=6.0,
            camera_lag_max_distance=140.0)
        finish(bp)
        say("car", nm, "tris", [SK.get_num_verts(body, i) for i in range(SK.get_lod_count(body))], "mass", mass)


# ------------------------------------------------------------------ Will and everybody else's bodies
FILE = dict(idle="idle_neutral_02", walk="walk_neutral", run="run_slow_01", sit="sit_chair_breathe_01", talk="gestic_talk_neutral_01", work="work_mid", dance="dancing_neutral")


def step_will():
    need(LOGIC)
    for p in A.list_assets(PEOPLE, False):
        a = A.load_asset(p)
        if isinstance(a, unreal.SkeletalMesh) and SK.get_lod_count(a) < 4:
            SK.regenerate_lod(a, 4, True, False)
            A.save_loaded_asset(a, False)
    # One animation blueprint for every body: a single slot, so any clip can fade into any other.
    # (A blend space would be the usual way, but Unreal only works one out inside its own editor window.)
    p = f"{PEOPLE}/ABP_Body"
    if not A.does_asset_exist(p):
        f = put(unreal.AnimBlueprintFactory(), target_skeleton=A.load_asset(f"{PEOPLE}/SK_Delivery_Male_01").skeleton, parent_class=unreal.AnimInstance.static_class())
        TOOLS.create_asset("ABP_Body", PEOPLE, unreal.AnimBlueprint, f)
    ab = A.load_asset(p)
    g = next(g for g in B.list_graphs(ab) if g.get_name() == "AnimGraph")
    if len(B.find_nodes(g, "")) < 2:
        root = B.find_nodes(g, "")[0]
        slot = B.create_node(g, "Animation|Montage|Slot'DefaultSlot'", unreal.IntPoint(-320, 0))
        ends = [next(p.pin_id for p in side) for side in (B.get_node_infos([slot])[0].output_pins, B.get_node_infos([root])[0].input_pins)]
        B.connect_pins(*ends)
    finish(ab)


# ------------------------------------------------------------------ the clock moves the sun
def step_clock():
    need(LOGIC)
    bp = blueprint(LOGIC, "BP_Clock", unreal.Actor.static_class())
    folder = GAME + "/Audio"
    need(folder)
    for name in ("Forest", "Rain"):
        path = folder + "/" + name
        if not A.does_asset_exist(path):
            task = put(unreal.AssetImportTask(), filename=os.path.join(ROOT, "assets", "audio", name + ".wav"),
                       destination_path=folder, automated=True, save=True)
            TOOLS.import_asset_tasks([task])
        wave = A.load_asset(path)
        assert isinstance(wave, unreal.SoundWave) and wave.duration > 40, path
        put(wave, looping=True, virtualization_mode=unreal.VirtualizationMode.PLAY_WHEN_SILENT)
        A.save_loaded_asset(wave, True)
        if name not in parts(bp):
            root = SUB.k2_gather_subobject_data_for_blueprint(bp)[0]
            handle, _ = SUB.add_new_subobject(unreal.AddNewSubobjectParams(parent_handle=root, new_class=unreal.AudioComponent, blueprint_context=bp))
            SUB.rename_subobject(handle, name)
            B.compile_blueprint(bp)
        put(parts(bp)[name], sound=wave, auto_activate=True, allow_spatialization=False, volume_multiplier=0.01)
    var(bp, "Hour", "float")
    var(bp, "Pace", "float")
    var(bp, "Night", "float")
    var(bp, "Sun", None, cls=unreal.DirectionalLight.static_class())
    var(bp, "Day", "int")
    B.compile_blueprint(bp)
    have = [g.get_name() for g in B.list_graphs(bp)]
    if "SwapSet" not in have:
        g = B.add_function_graph(bp, "SwapSet")
        B.add_function_param(g, "Tag", "name", True)
        B.add_function_param(g, "On", "bool", True)
    if "ShowDay" not in have:
        B.add_function_graph(bp, "ShowDay")
    if "SkipTo" not in have:                                           # the story jumps between its key days with this
        g = B.add_function_graph(bp, "SkipTo")
        B.add_function_param(g, "NewDay", "int", True)
        B.add_function_param(g, "NewHour", "float", True)
    B.compile_blueprint(bp)
    write(bp, '''
(fn SwapSet (Tag On)
  (for a (Actor|GetAllActorswithTag Tag)
    (Rendering|SetActorHiddenInGame a (not On))
    (Collision|SetActorEnableCollision a On)))
''', "SwapSet")
    write(bp, '''
(fn ShowDay ()
  (bind d (Variables|Default|GetDay))
  (CallFunction|SwapSet :Tag "Border_Before365" :On (< d 365))
  (CallFunction|SwapSet :Tag "Border_Day118" :On (>= d 118))
  (CallFunction|SwapSet :Tag "Border_After365" :On (>= d 365)))
''', "ShowDay")
    write(bp, '''
(fn SkipTo (NewDay NewHour)
  (Variables|Default|SetDay NewDay)
  (Variables|Default|SetHour NewHour)
  (CallFunction|ShowDay))
''', "SkipTo")
    write(bp, '''
(event EventBeginPlay
  (Variables|Default|SetSun (Actor|GetActorOfClass "/Script/Engine.DirectionalLight"))
  (CallFunction|ShowDay))

(event EventTick (DeltaSeconds)
  (bind raw (+ (Variables|Default|GetHour) (* DeltaSeconds (Variables|Default|GetPace))))
  (bind h (select (>= raw 24.0) (- raw 24.0) raw))
  (if (>= raw 24.0)
    (Variables|Default|SetDay (+ (Variables|Default|GetDay) 1))
    (CallFunction|ShowDay))
  (Variables|Default|SetHour h)
  (bind high (* 57.0 (Math|Trig|Sin(Degrees) (* (- h 6.0) 15.0))))
  (bind dark (Math|Float|Clamp(Float) (/ (- 3.0 high) 9.0) 0.0 1.0))
  (if (!= (> dark 0.35) (> (Variables|Default|GetNight) 0.35))
    (CallFunction|SwapSet :Tag "StreetLight" :On (> dark 0.35)))
  (Variables|Default|SetNight dark)
  (bind moon (< high -5.0))
  (bind day (Math|Float|Clamp(Float) (/ (+ high 2.5) 8.0) 0.0 1.0))
  (bind moonlight (* 0.6 (Math|Float|Clamp(Float) (/ (- -5.0 high) 8.0) 0.0 1.0)))
  (bind phase (+ (* 30.0 h) (* 137.0 (Variables|Default|GetDay))))
  (bind rain (Math|Float|Clamp(Float) (* 4.0 (- (Math|Trig|Sin(Degrees) phase) 0.72)) 0.0 1.0))
  (Audio|Components|Audio|SetVolumeMultiplier (Variables|Default|GetForest) (* (- 0.48 (* 0.4 dark)) (- 1.0 (* 0.78 rain))))
  (Audio|Components|Audio|SetVolumeMultiplier (Variables|Default|GetRain) (* 0.58 rain))
  (bind lamp (Class|Light|GetLightComponent (Variables|Default|GetSun)))
  (Transformation|SetWorldRotation lamp (Math|Rotator|MakeRotator 0.0 (select moon -38.0 (- 0.0 (Math|Float|Clamp(Float) high 0.6 90.0))) (+ 90.0 (* h 15.0))))
  (Rendering|Components|Light|SetIntensity lamp (select moon moonlight (* (* 7.5 day) (- 1.0 (* 0.66 rain)))))
  (Rendering|Components|Light|SetLightColor lamp (select moon (Math|Color|MakeColor 0.55 0.70 1.0 1.0) (Math|Color|MakeColor 1.0 (+ 0.72 (* 0.21 day)) (+ 0.50 (* 0.32 day)) 1.0)))
  (Rendering|Material|SetScalarParameterValue "/Game/Pinehollow/Materials/MPC_World.MPC_World" "Night" dark))
''')
    finish(bp)
    put(cdo(bp), hour=9.0, pace=HOUR, day=1)
    A.save_loaded_asset(bp, False)


# ------------------------------------------------------------------ people: a pool of bodies that takes over whoever is near
WHO = {"Earl Pruitt": "Male_Adult_02", "Dottie Klaassen": "Business_Female_03", "Marlene Hadley": "Business_Female_03", "Gus Hadley": "Male_Adult_01", "Benny Ruiz": "Male_Adult_10", "Mr. Halvorsen": "Male_Adult_03",
       "Rosa Imbrie": "Female_Adult_05", "Rev. Constance Bligh": "Business_Female_01", "Cilla Boone": "Medical_Female_02", "Nate Coyle": "Construction_Male_06", "Hal Tanner": "Male_Adult_05",
       "Jeanie Amberson": "Business_Female_02", "Roy Amberson": "Security_Male_01", "Fern Castillo": "Security_Female_01", "Teddy Okun": "Male_Adult_20"}
WOMEN = set("Ada Clara Edith Grace Iris Kay Mabel Opal Ruth Tess Una Wanda Bea Dora Faye Hope Jill Lena Nora Pearl Sue Vera Yvonne Alma Cora Quinn".split())
MEN_B = ["Male_Adult_05", "Male_Adult_07", "Male_Adult_08", "Male_Adult_12", "Male_Adult_13", "Male_Adult_14", "Male_Adult_16", "Male_Adult_20", "Gardener_Male_01"]
OLD_M = ["Male_Adult_01", "Male_Adult_02", "Male_Adult_03", "Male_Adult_05"]
WOMEN_B = [f"Female_Adult_{n}" for n in ("01", "02", "04", "05", "08", "10", "11", "12")]
POOL, REACH = 26, 9000.0


def function(bp, name, **params):
    """An empty function with its inputs, made once; write() fills it."""
    if name not in [g.get_name() for g in B.list_graphs(bp)]:
        g = B.add_function_graph(bp, name)
        for k, t in params.items():
            B.add_function_param(g, k, t, True)


# Walking on real ground, shared by people and animals: round obstacles, up and down slopes, never up a wall.
STEP = '''
(fn Step (Goal Pace Dt Turn)
  (bind at (Transformation|GetActorLocation self))
  (bind now (Utilities|Time|GetGameTimeinSeconds))
  (bind way (Math|Vector|Normalize (* (- Goal at) (Math|Vector|MakeVector 1.0 1.0 0.0))))
  (bind d (Math|Vector|RotateVectorAroundAxis way (select (< now (Variables|Default|GetVeerTill)) (Variables|Default|GetVeer) 0.0) (Math|Vector|MakeVector 0.0 0.0 1.0)))
  (bind up (Math|Vector|MakeVector 0.0 0.0 %(knee)s))
  (bind (wall blocked) (Collision|LineTraceByChannel (+ at up) (+ (+ at up) (* d (+ %(ahead)s (* Pace 0.25))))))
  (if blocked
    (Variables|Default|SetVeer (+ (Variables|Default|GetVeer) (select (< (Math|Random|RandomFloatinRange 0.0 1.0) 0.85) 47.0 160.0)))
    (Variables|Default|SetVeerTill (+ now 1.1))
    (else
      (bind next (+ at (* d (* Pace Dt))))
      (bind (floor stands) (Collision|LineTraceByChannel (+ next (Math|Vector|MakeVector 0.0 0.0 95.0)) (- next (Math|Vector|MakeVector 0.0 0.0 260.0))))
      (bind (b i t gap place) (Collision|BreakHitResult floor))
      (if stands
        (Transformation|SetActorLocationAndRotation self place
          (Math|Interpolation|RInterpTo (Transformation|GetActorRotation) (Math|Rotator|MakeRotator 0.0 0.0 (+ Turn (Math|Trig|Atan2(Degrees) (.y d) (.x d)))) Dt 7.0) false true)))))
'''


def step_people():
    need(LOGIC)
    data = json.load(open(os.path.join(OUT, "people.json"), encoding="utf-8"))
    P = blueprint(LOGIC, "BP_Person", unreal.SkeletalMeshActor.static_class())
    clock = A.load_asset(LOGIC + "/BP_Clock").generated_class()
    for n, k in (("From", "Vector"), ("To", "Vector"), ("HA", "float"), ("HB", "float"), ("Face", "float"), ("Act", "int"), ("Who", "int"), ("Woman", "bool"), ("Turned", "bool"), ("Fresh", "bool"), ("PersonName", "string"),
                 ("Want", "int"), ("Mode", "int"), ("Fear", "float"), ("Danger", "Vector"), ("Goal", "Vector"), ("Until", "float"), ("Veer", "float"), ("VeerTill", "float"), ("Nudged", "float"), ("Dead", "bool"), ("Fast", "float")):
        var(P, n, k)
    var(P, "Clock", None, cls=clock)
    for n in ("Idle", "Walk", "Run", "Sit", "Work", "Talk", "Dance", "Flee", "Cower", "Rise"):
        var(P, n + "M", None, cls=unreal.AnimSequenceBase.static_class())
        var(P, n + "F", None, cls=unreal.AnimSequenceBase.static_class())
    for n in ("StandM", "StandF", "ZWalk", "ZIdle"):
        var(P, n, None, array=True, cls=unreal.AnimSequenceBase.static_class())
    for n in ("ZRun", "ZSit"):
        var(P, n, None, cls=unreal.AnimSequenceBase.static_class())
    B.compile_blueprint(P)
    function(P, "Pose")
    function(P, "Step", Goal="Vector", Pace="float", Dt="float", Turn="float")
    function(P, "Mood", M="int", A="int", Secs="float")
    function(P, "Scare", Src="Vector", Amount="float")
    function(P, "Knock", Push="Vector", Kill="bool")
    function(P, "Rise")
    function(P, "Clear")
    function(P, "Routine", Dt="float")
    B.compile_blueprint(P)
    write(P, '''
(fn Pose ()
  (bind w (Variables|Default|GetWoman))
  (bind a (Variables|Default|GetAct))
  (bind n (Math|Integer|Max(Integer) 0 (Variables|Default|GetWho)))
  (bind stand (select w (Utilities|Array|Get(acopy) (Variables|Default|GetStandF) (Math|Integer|%(Integer) (+ n a) 4)) (Utilities|Array|Get(acopy) (Variables|Default|GetStandM) (Math|Integer|%(Integer) (+ n a) 4))))
  (bind sick (select (== a 3) (Variables|Default|GetZSit) (select (== a 2) (Utilities|Array|Get(acopy) (Variables|Default|GetZWalk) (Math|Integer|%(Integer) n 3))
             (select (or (== a 7) (== a 10)) (Variables|Default|GetZRun) (Utilities|Array|Get(acopy) (Variables|Default|GetZIdle) (Math|Integer|%(Integer) n 2))))))
  (bind well (select (== a 3) (select w (Variables|Default|GetSitF) (Variables|Default|GetSitM))
             (select (== a 5) (select w (Variables|Default|GetTalkF) (Variables|Default|GetTalkM))
             (select (== a 6) (select w (Variables|Default|GetDanceF) (Variables|Default|GetDanceM))
             (select (== a 2) (select w (Variables|Default|GetWalkF) (Variables|Default|GetWalkM))
             (select (== a 7) (select w (Variables|Default|GetRunF) (Variables|Default|GetRunM))
             (select (== a 8) (select w (Variables|Default|GetCowerF) (Variables|Default|GetCowerM))
             (select (== a 9) (select w (Variables|Default|GetRiseF) (Variables|Default|GetRiseM))
             (select (== a 10) (select w (Variables|Default|GetFleeF) (Variables|Default|GetFleeM))
             stand)))))))))
  (Animation|Montage|PlaySlotAnimationasDynamicMontage (Components|SkeletalMesh|GetAnimInstance (Variables|SkeletalMeshActor|GetSkeletalMeshComponent)) (select (Variables|Default|GetTurned) sick well) "DefaultSlot" (select (Variables|Default|GetFresh) 0.0 0.35) 0.35 (Math|Random|RandomFloatinRange 0.92 1.06) 100000 -1.0 (Math|Random|RandomFloatinRange 0.0 2.0))
  (Variables|Default|SetFresh false))
''', "Pose")
    # The brain. Mode: 0 the day's routine, 1 runs away, 2 cowers, 3 limp on the ground, 4 gets up, 5 walks back to the routine, 6 stops and stares, 7 (turned) hunts.
    # Fear is filled by whatever happens around a person, never by the calendar; people differ in how much they stand.
    write(P, STEP % dict(knee="70.0", ahead="60.0"), "Step")
    write(P, '''
(fn Mood (M A Secs)
  (Variables|Default|SetMode M)
  (Variables|Default|SetUntil (+ (Utilities|Time|GetGameTimeinSeconds) Secs))
  (if (!= A (Variables|Default|GetAct))
    (Variables|Default|SetAct A)
    (CallFunction|Pose)))
''', "Mood")
    write(P, '''
(fn Scare (Src Amount)
  (bind m (Variables|Default|GetMode))
  (bind who (Variables|Default|GetWho))
  (if (and (not (Variables|Default|GetTurned)) (and (!= m 3) (!= m 4)))
    (Variables|Default|SetDanger Src)
    (Variables|Default|SetFear (Math|Float|Min(Float) 3.0 (+ (Variables|Default|GetFear) (* Amount (+ 0.65 (* 0.13 (Math|Integer|%(Integer) who 6)))))))
    (if (> (Variables|Default|GetFear) 1.0)
      (if (or (== m 1) (== m 2))
        (Variables|Default|SetUntil (Math|Float|Max(Float) (Variables|Default|GetUntil) (+ (Utilities|Time|GetGameTimeinSeconds) 4.0)))
        (else
          (if (== (Math|Integer|%(Integer) who 5) 0)
            (CallFunction|Mood :M 2 :A 8 :Secs 9.0)
            (else (CallFunction|Mood :M 1 :A 10 :Secs (Math|Random|RandomFloatinRange 7.0 13.0))))))
      (else
        (if (and (> (Variables|Default|GetFear) 0.3) (== m 0))
          (CallFunction|Mood :M 6 :A 1 :Secs 2.5))))))
''', "Scare")
    write(P, '''
(fn Knock (Push Kill)
  (bind b (Variables|SkeletalMeshActor|GetSkeletalMeshComponent))
  (Variables|Default|SetDead (or Kill (Variables|Default|GetDead)))
  (Variables|Default|SetMode 3)
  (Variables|Default|SetUntil (+ (Utilities|Time|GetGameTimeinSeconds) (Math|Random|RandomFloatinRange 4.5 8.0)))
  (Collision|SetCollisionProfileName b "Ragdoll")
  (Physics|SetSimulatePhysics b true)
  (Physics|SetAllPhysicsLinearVelocity b Push false))
''', "Knock")
    write(P, '''
(fn Rise ()
  (bind b (Variables|SkeletalMeshActor|GetSkeletalMeshComponent))
  (bind lie (Transformation|GetSocketLocation b "Bip01-Pelvis"))
  (bind (floor stands) (Collision|LineTraceByChannel (+ lie (Math|Vector|MakeVector 0.0 0.0 60.0)) (- lie (Math|Vector|MakeVector 0.0 0.0 400.0))))
  (bind (x i t gap place) (Collision|BreakHitResult floor))
  (Physics|SetSimulatePhysics b false)
  (Collision|SetCollisionProfileName b "NoCollision")
  (Transformation|SetActorLocationAndRotation self (select stands place lie) (Math|Rotator|MakeRotator 0.0 0.0 (.yaw (Transformation|GetActorRotation))) false true)
  (Variables|Default|SetFear 1.2)
  (Variables|Default|SetFresh true)
  (CallFunction|Mood :M 4 :A 9 :Secs 2.3))
''', "Rise")
    write(P, '''
(fn Clear ()
  (bind b (Variables|SkeletalMeshActor|GetSkeletalMeshComponent))
  (Physics|SetSimulatePhysics b false)
  (Collision|SetCollisionProfileName b "NoCollision")
  (Variables|Default|SetMode 0)
  (Variables|Default|SetFear 0.0)
  (Variables|Default|SetDead false))
''', "Clear")
    write(P, '''
(fn Routine (Dt)
  (bind span (- (Variables|Default|GetHB) (Variables|Default|GetHA)))
  (bind f (Math|Float|Clamp(Float) (/ (- (Class|BPClock|GetHour (Variables|Default|GetClock)) (Variables|Default|GetHA)) (select (> span 0.0001) span 1.0)) 0.0 1.0))
  (bind post (Math|Vector|Lerp(Vector) (Variables|Default|GetFrom) (Variables|Default|GetTo) f))
  (bind m (Variables|Default|GetMode))
  (if (== m 0)
    (Transformation|SetActorLocationAndRotation self post (Math|Interpolation|RInterpTo (Transformation|GetActorRotation) (Math|Rotator|MakeRotator 0.0 0.0 (Variables|Default|GetFace)) Dt 5.0) false true)
    (else
      (bind far (Math|Vector|Distance2D(Vector) post (Transformation|GetActorLocation self)))
      (if (or (< far 70.0) (> far 9000.0))
        (CallFunction|Mood :M 0 :A (Variables|Default|GetWant) :Secs 0.0)
        (else (CallFunction|Step :Goal post :Pace 150.0 :Dt Dt :Turn -90.0))))))
''', "Routine")
    write(P, '''
(event EventTick (DeltaSeconds)
  (if (>= (Variables|Default|GetWho) 0)
    (bind m (Variables|Default|GetMode))
    (bind late (> (Utilities|Time|GetGameTimeinSeconds) (Variables|Default|GetUntil)))
    (bind at (Transformation|GetActorLocation self))
    (Variables|Default|SetFear (Math|Float|Max(Float) 0.0 (- (Variables|Default|GetFear) (* DeltaSeconds 0.10))))
    (if (or (== m 0) (== m 5))
      (CallFunction|Routine :Dt DeltaSeconds)
      (elif (== m 1)
        (CallFunction|Step :Goal (+ at (- at (Variables|Default|GetDanger))) :Pace (+ 400.0 (* 14.0 (Math|Integer|%(Integer) (Variables|Default|GetWho) 7))) :Dt DeltaSeconds :Turn -90.0)
        (if late (CallFunction|Mood :M 5 :A 2 :Secs 0.0)))
      (elif (== m 7)
        (CallFunction|Step :Goal (Variables|Default|GetGoal) :Pace (* (Variables|Default|GetFast) (select (== (Variables|Default|GetAct) 10) 330.0 95.0)) :Dt DeltaSeconds :Turn -90.0))
      (elif (== m 3)
        (if (and late (not (Variables|Default|GetDead))) (CallFunction|Rise)))
      (elif (== m 4)
        (if late
          (if (Variables|Default|GetTurned) (CallFunction|Mood :M 5 :A 2 :Secs 0.0)
            (else (CallFunction|Mood :M 1 :A 10 :Secs 6.0)))))
      (else
        (bind g (- (Variables|Default|GetDanger) at))
        (Transformation|SetActorRotation self (Math|Interpolation|RInterpTo (Transformation|GetActorRotation) (Math|Rotator|MakeRotator 0.0 0.0 (- (Math|Trig|Atan2(Degrees) (.y g) (.x g)) 90.0)) DeltaSeconds 6.0) true)
        (if late (CallFunction|Mood :M 5 :A 2 :Secs 0.0))))))
''')
    finish(P)
    d = cdo(P)
    c = d.skeletal_mesh_component
    put(c, animation_mode=unreal.AnimationMode.ANIMATION_BLUEPRINT, anim_class=A.load_asset(PEOPLE + "/ABP_Body").generated_class(), visibility_based_anim_tick_option=unreal.VisibilityBasedAnimTickOption.ONLY_TICK_POSE_WHEN_RENDERED, enable_update_rate_optimizations=True,
        cast_dynamic_shadow=True)
    for n, k in (("Idle", "idle"), ("Walk", "walk"), ("Run", "run"), ("Sit", "sit"), ("Work", "work"), ("Talk", "talk"), ("Dance", "dance")):
        for s in "MF":
            d.set_editor_property(n + s, A.load_asset(f"{PEOPLE}/A_{s.lower()}_{FILE[k]}"))
    for s in "MF":
        for n, k in (("Flee", "run_fast_01"), ("Cower", "cower"), ("Rise", "crouch_out")):
            d.set_editor_property(n + s, A.load_asset(f"{PEOPLE}/A_{s.lower()}_{k}"))
        d.set_editor_property("Stand" + s, [A.load_asset(f"{PEOPLE}/A_{s.lower()}_{k}") for k in ("idle_look_around_01", "idle_waiting_01", "gestic_thoughtful_01", "idle_touch_face_01")])
    for n, k in (("ZWalk", ("z_walk_1", "z_walk_2", "z_walk_3")), ("ZIdle", ("z_idle_1", "z_idle_2"))):
        d.set_editor_property(n, [A.load_asset(f"{PEOPLE}/A_{c}") for c in k])
    put(d, ZRun=A.load_asset(PEOPLE + "/A_z_run"), ZSit=A.load_asset(PEOPLE + "/A_z_sit"))
    put(d, Who=-1, Fast=1.0)
    A.save_loaded_asset(P, False)

    M = blueprint(LOGIC, "BP_People", unreal.Actor.static_class())
    for n, k in (("KP", "Vector"), ("KH", "Vector"), ("PS", "int"), ("PE", "int"), ("PB", "int"), ("PCur", "int"), ("PSlot", "int"), ("Names", "string"), ("Fem", "bool"), ("Spared", "bool"), ("Gone", "bool")):
        var(M, n, k, array=True)
    for n, k in (("Next", "int"), ("Eye", "Vector"), ("Reach", "float"), ("Made", "int"), ("PoolSize", "int"),
                 ("Foe", "Vector"), ("FoeV", "Vector"), ("InCar", "bool"), ("Quiet", "bool"), ("Aiming", "bool"), ("AimAt", "Vector"), ("CarFwd", "Vector"), ("HalfL", "float"), ("HalfW", "float"), ("Bite", "float"), ("Fast", "float"), ("Awake", "bool")):
        var(M, n, k)
    var(M, "Bodies", None, array=True, cls=unreal.SkeletalMesh.static_class())
    var(M, "BodiesT", None, array=True, cls=unreal.SkeletalMesh.static_class())
    var(M, "Pool", None, array=True, cls=P.generated_class())
    var(M, "Clock", None, cls=clock)
    B.compile_blueprint(M)
    put(cdo(M), KP=[], KH=[])                                          # every compile copies these, so they go in last
    function(M, "Push", I="int", Cur="int", Nxt="int")
    function(M, "Check", I="int")
    function(M, "Alarm", Src="Vector", Amount="float", Radius="float")
    function(M, "Feel", S="int", Dt="float")
    function(M, "Shot", A="Vector", F="Vector", Far="float")
    B.compile_blueprint(M)
    write(M, '''
(fn Push (I Cur Nxt)
  (bind p (Utilities|Array|Get(acopy) (Variables|Default|GetPool) (Utilities|Array|Get(acopy) (Variables|Default|GetPSlot) I)))
  (bind k (Utilities|Array|Get(acopy) (Variables|Default|GetKH) Cur))
  (bind n (Utilities|Array|Get(acopy) (Variables|Default|GetKH) Nxt))
  (bind act (Math|Float|Truncate (.z k)))
  (Class|BPPerson|SetFrom :self p :From (Utilities|Array|Get(acopy) (Variables|Default|GetKP) Cur))
  (Class|BPPerson|SetTo :self p :To (Utilities|Array|Get(acopy) (Variables|Default|GetKP) Nxt))
  (Class|BPPerson|SetHA :self p :HA (.x k))
  (Class|BPPerson|SetHB :self p :HB (.x n))
  (Class|BPPerson|SetFace :self p :Face (.y k))
  (Class|BPPerson|SetWant :self p :Want act)
  (if (and (== (Class|BPPerson|GetMode p) 0) (!= act (Class|BPPerson|GetAct p)))
    (Class|BPPerson|SetAct :self p :Act act)
    (Class|BPPerson|Pose p)))
''', "Push")
    write(M, '''
(fn Check (I)
  (bind hour (Class|BPClock|GetHour (Variables|Default|GetClock)))
  (bind first (Utilities|Array|Get(acopy) (Variables|Default|GetPS) I))
  (bind end (Utilities|Array|Get(acopy) (Variables|Default|GetPE) I))
  (bind was (Utilities|Array|Get(acopy) (Variables|Default|GetPCur) I))
  (if (< hour (.x (Utilities|Array|Get(acopy) (Variables|Default|GetKH) was)))
    (Utilities|Array|SetArrayElem (Variables|Default|GetPCur) I first))
  (while (and (< (+ (Utilities|Array|Get(acopy) (Variables|Default|GetPCur) I) 1) end)
              (<= (.x (Utilities|Array|Get(acopy) (Variables|Default|GetKH) (+ (Utilities|Array|Get(acopy) (Variables|Default|GetPCur) I) 1))) hour))
    (Utilities|Array|SetArrayElem (Variables|Default|GetPCur) I (+ (Utilities|Array|Get(acopy) (Variables|Default|GetPCur) I) 1)))
  (bind cur (Utilities|Array|Get(acopy) (Variables|Default|GetPCur) I))
  (bind nxt (select (< (+ cur 1) end) (+ cur 1) cur))
  (bind away (Math|Vector|Distance2D(Vector) (Utilities|Array|Get(acopy) (Variables|Default|GetKP) cur) (Variables|Default|GetEye)))
  (bind seen (and (> (.z (Utilities|Array|Get(acopy) (Variables|Default|GetKH) cur)) 0.5) (not (Utilities|Array|Get(acopy) (Variables|Default|GetGone) I))))
  (bind slot (Utilities|Array|Get(acopy) (Variables|Default|GetPSlot) I))
  (bind day (Class|BPClock|GetDay (Variables|Default|GetClock)))
  (bind sick (and (or (> day 365) (and (== day 365) (>= hour (+ 5.0 (* 0.8 (Math|Integer|%(Integer) I 16)))))) (not (Utilities|Array|Get(acopy) (Variables|Default|GetSpared) I))))
  (if (< slot 0)
    (if (and seen (< away (Variables|Default|GetReach)))
      (for s (range (Variables|Default|GetMade))
        (bind p (Utilities|Array|Get(acopy) (Variables|Default|GetPool) s))
        (if (and (< (Class|BPPerson|GetWho p) 0) (< (Utilities|Array|Get(acopy) (Variables|Default|GetPSlot) I) 0))
          (Utilities|Array|SetArrayElem (Variables|Default|GetPSlot) I s)
          (Class|BPPerson|SetWho :self p :Who I)
          (Class|BPPerson|SetFast :self p :Fast (Variables|Default|GetFast))
          (bind b (Utilities|Array|Get(acopy) (Variables|Default|GetPB) I))
          (Class|BPPerson|SetWoman :self p :Woman (Utilities|Array|Get(acopy) (Variables|Default|GetFem) b))
          (Class|BPPerson|SetPersonName :self p :PersonName (Utilities|Array|Get(acopy) (Variables|Default|GetNames) I))
          (Components|SkeletalMesh|SetSkeletalMeshAsset (Class|SkeletalMeshActor|GetSkeletalMeshComponent p) (select sick (Utilities|Array|Get(acopy) (Variables|Default|GetBodiesT) b) (Utilities|Array|Get(acopy) (Variables|Default|GetBodies) b)))
          (Class|BPPerson|SetTurned :self p :Turned sick)
          (Class|BPPerson|SetFresh :self p :Fresh true)
          (Class|BPPerson|SetAct :self p :Act -1)
          (CallFunction|Push :I I :Cur cur :Nxt nxt)
          (Rendering|SetActorHiddenInGame p false)
          (Actor|Tick|SetActorTickEnabled p true))))
    (else
      (bind q (Utilities|Array|Get(acopy) (Variables|Default|GetPool) slot))
      (bind astray (!= (Class|BPPerson|GetMode q) 0))
      (bind real (Math|Vector|Distance2D(Vector) (Transformation|GetActorLocation q) (Variables|Default|GetEye)))
      (if (or (and astray (< real (Variables|Default|GetReach))) (and (not astray) (and (and seen (== sick (Class|BPPerson|GetTurned q))) (< away (* 1.15 (Variables|Default|GetReach))))))
        (if (!= (.x (Utilities|Array|Get(acopy) (Variables|Default|GetKH) cur)) (Class|BPPerson|GetHA q))
          (CallFunction|Push :I I :Cur cur :Nxt nxt))
        (else
          (if (Class|BPPerson|GetDead q) (Utilities|Array|SetArrayElem (Variables|Default|GetGone) I true))
          (Class|BPPerson|Clear q)
          (Class|BPPerson|SetWho :self q :Who -1)
          (Rendering|SetActorHiddenInGame q true)
          (Actor|Tick|SetActorTickEnabled q false)
          (Utilities|Array|SetArrayElem (Variables|Default|GetPSlot) I -1))))))
''', "Check")
    write(M, '''
(fn Alarm (Src Amount Radius)
  (for s (range (Variables|Default|GetMade))
    (bind p (Utilities|Array|Get(acopy) (Variables|Default|GetPool) s))
    (bind d (Math|Vector|Distance(Vector) Src (Transformation|GetActorLocation p)))
    (if (and (>= (Class|BPPerson|GetWho p) 0) (< d Radius))
      (Class|BPPerson|Scare :self p :Src Src :Amount (* Amount (- 1.0 (* 0.7 (/ d Radius))))))))
''', "Alarm")
    # what one person makes of the player: a car coming at them, being shoved, a rifle in the face
    write(M, '''
(fn Feel (S Dt)
  (bind p (Utilities|Array|Get(acopy) (Variables|Default|GetPool) S))
  (bind at (Transformation|GetActorLocation p))
  (bind gap (- at (Variables|Default|GetFoe)))
  (bind d (Math|Vector|VectorLengthXY gap))
  (bind v (Variables|Default|GetFoeV))
  (bind sp (Math|Vector|VectorLength v))
  (bind m (Class|BPPerson|GetMode p))
  (if (and (>= (Class|BPPerson|GetWho p) 0) (and (< d 4500.0) (!= m 3)))
    (if (Variables|Default|GetInCar)
      (bind along (Math|Float|Absolute(Float) (Math|Vector|DotProduct gap (Variables|Default|GetCarFwd))))
      (bind aside (Math|Vector|VectorLengthXY (- gap (* (Variables|Default|GetCarFwd) (Math|Vector|DotProduct gap (Variables|Default|GetCarFwd))))))
      (if (and (> sp 180.0) (and (< along (+ (Variables|Default|GetHalfL) 45.0)) (< aside (+ (Variables|Default|GetHalfW) 32.0))))
        (Class|BPPerson|Knock :self p :Push (+ (* v 0.95) (Math|Vector|MakeVector 0.0 0.0 (* sp 0.28))) :Kill (> sp 1500.0))
        (CallFunction|Alarm :Src at :Amount 1.6 :Radius 3000.0)
        (elif (and (> sp 750.0) (< d (* sp 0.75)))
          (Class|BPPerson|Scare :self p :Src (Variables|Default|GetFoe) :Amount (* Dt (/ sp 1100.0)))))
      (else
        (if (and (< d 60.0) (< (Math|Float|Absolute(Float) (- (.z gap) -96.0)) 120.0))
          (if (> sp 330.0)
            (Class|BPPerson|Knock :self p :Push (+ (* v 0.9) (Math|Vector|MakeVector 0.0 0.0 90.0)) :Kill false)
            (CallFunction|Alarm :Src at :Amount 0.55 :Radius 1100.0)
            (elif (and (> sp 45.0) (> (- (Utilities|Time|GetGameTimeinSeconds) (Class|BPPerson|GetNudged p)) 0.7))
              (Class|BPPerson|SetNudged :self p :Nudged (Utilities|Time|GetGameTimeinSeconds))
              (Class|BPPerson|Scare :self p :Src (Variables|Default|GetFoe) :Amount 0.45))))
        (if (and (Variables|Default|GetAiming) (and (< d 3500.0) (> (Math|Vector|DotProduct (Math|Vector|Normalize gap) (Variables|Default|GetAimAt)) 0.94)))
          (Class|BPPerson|Scare :self p :Src (Variables|Default|GetFoe) :Amount (* Dt 2.6)))
        (if (and (Variables|Default|GetQuiet) (and (< d 450.0) (> sp 30.0)))
          (Class|BPPerson|Scare :self p :Src (Variables|Default|GetFoe) :Amount (* Dt 0.22)))
        (if (and (Class|BPPerson|GetTurned p) (Variables|Default|GetAwake))
          (if (== m 7)
            (Class|BPPerson|SetGoal :self p :Goal (Variables|Default|GetFoe))
            (if (< d 125.0) (Variables|Default|SetBite (+ (Variables|Default|GetBite) (* Dt 11.0))))
            (if (> d 3200.0) (Class|BPPerson|Mood :self p :M 5 :A 2 :Secs 0.0))
            (elif (and (or (== m 0) (== m 5)) (< d (select (Variables|Default|GetQuiet) 420.0 1500.0)))
              (Class|BPPerson|SetGoal :self p :Goal (Variables|Default|GetFoe))
              (Class|BPPerson|Mood :self p :M 7 :A (select (< (Math|Integer|%(Integer) (Class|BPPerson|GetWho p) 5) 2) 10 2) :Secs 0.0))))))))
''', "Feel")
    write(M, '''
(fn Shot (A F Far)
  (for s (range (Variables|Default|GetMade))
    (bind p (Utilities|Array|Get(acopy) (Variables|Default|GetPool) s))
    (bind at (Transformation|GetActorLocation p))
    (bind t (Math|Vector|DotProduct (- at A) F))
    (bind q (+ A (* F t)))
    (if (and (and (>= (Class|BPPerson|GetWho p) 0) (!= (Class|BPPerson|GetMode p) 3)) (and (and (> t 0.0) (< t (+ Far 60.0))) (and (< (Math|Vector|Distance2D(Vector) q at) 34.0) (and (> (.z q) (.z at)) (< (.z q) (+ (.z at) 186.0))))))
      (Class|BPPerson|Knock :self p :Push (+ (* F 430.0) (Math|Vector|MakeVector 0.0 0.0 70.0)) :Kill true))))
''', "Shot")
    write(M, '''
(event EventBeginPlay
  (bind c (Actor|GetActorOfClass "/Game/Pinehollow/Logic/BP_Clock.BP_Clock_C"))
  (Variables|Default|SetClock c)
  (for i (range (Variables|Default|GetPoolSize))
    (bind p (Game|SpawnActorfromClass :Class "/Game/Pinehollow/Logic/BP_Person.BP_Person_C" :SpawnTransform (Math|Transform|MakeTransform) :CollisionHandlingOverride "AlwaysSpawn"))
    (Class|BPPerson|SetClock :self p :Clock (Variables|Default|GetClock))
    (Rendering|SetActorHiddenInGame p true)
    (Actor|Tick|SetActorTickEnabled p false)
    (Utilities|Array|Add (Variables|Default|GetPool) p)
    (Variables|Default|SetMade (+ (Variables|Default|GetMade) 1))))

(event EventTick (DeltaSeconds)
  (Variables|Default|SetEye (Camera|GetCameraLocation (Game|GetPlayerCameraManager 0)))
  (for s (range (Variables|Default|GetMade)) (CallFunction|Feel :S s :Dt DeltaSeconds))
  (bind k (Math|Random|RandomInteger (Math|Integer|Max(Integer) 1 (Variables|Default|GetMade))))
  (if (> (Variables|Default|GetMade) 0)
    (bind z (Utilities|Array|Get(acopy) (Variables|Default|GetPool) k))
    (if (and (Class|BPPerson|GetTurned z) (>= (Class|BPPerson|GetWho z) 0))
      (CallFunction|Alarm :Src (Transformation|GetActorLocation z) :Amount 0.6 :Radius 1500.0)))
  (for j (range 48)
    (bind n (Variables|Default|GetNext))
    (CallFunction|Check :I n)
    (Variables|Default|SetNext (select (>= (+ n 1) (Utilities|Array|Length (Variables|Default|GetPS))) 0 (+ n 1)))))
''')
    finish(M)
    bodies = sorted({*WHO.values(), *MEN_B, *OLD_M, *WOMEN_B, "Business_Female_01", "Business_Female_03"})
    kp, kh, ps, pe, pb, names = [], [], [], [], [], []
    rnd = random.Random(365)
    for p in data["people"]:
        first = p["name"].split()[0]
        b = WHO.get(p["name"]) or rnd.choice((["Business_Female_03", "Business_Female_01"] if p["age"] > 62 else WOMEN_B) if first in WOMEN else (OLD_M if p["age"] > 60 else MEN_B))
        ps.append(len(kp))
        for h, x, y, z, yaw, act in p["keys"]:
            kp.append(unreal.Vector(x * 100, -y * 100, z * 100))
            kh.append(unreal.Vector(h, -yaw + 90, act))                     # these bodies look along their own -Y... turned here once
        pe.append(len(kp))
        pb.append(bodies.index(b))
        names.append(p["name"])
    d = cdo(M)
    for k, v in dict(KP=kp, KH=kh, PS=ps, PE=pe, PB=pb, PCur=list(ps), PSlot=[-1] * len(ps), Names=names, Fem=["Female" in b for b in bodies],
                     Bodies=[A.load_asset(f"{PEOPLE}/SK_{b}") for b in bodies], BodiesT=[A.load_asset(f"{PEOPLE}/SK_{b}_T") for b in bodies],
                     Spared=[n in ("Roy Amberson", "Fern Castillo", "Teddy Okun") for n in names], Reach=REACH, PoolSize=POOL, Gone=[False] * len(ps), Fast=1.0).items():
        d.set_editor_property(k, v)
    A.save_loaded_asset(M, False)
    say("people", len(ps), "keys", len(kp), "bodies", len(bodies))


# ------------------------------------------------------------------ Will, his controls and the little text on screen
CAR = "/Game/VehicleTemplate/Blueprints/BP_VehicleAdvPawnBase.BP_VehicleAdvPawnBase_C"


# ------------------------------------------------------------------ animals: what each kind can do
#        kind      shy of people cm, half width cm, height cm, grazes, sits, hunts
BEASTS = dict(cow=(230, 85, 140, 1, 0, 0), horse=(260, 85, 160, 1, 0, 0), sheep=(420, 45, 75, 1, 0, 0), goat=(330, 42, 75, 1, 0, 0), pig=(260, 50, 75, 1, 0, 0), dog=(170, 38, 60, 0, 1, 0), cat=(520, 20, 28, 0, 1, 0), deer=(2600, 55, 130, 1, 0, 0),
              wolf=(0, 48, 80, 0, 1, 1), bear=(0, 75, 115, 0, 1, 1), rabbit=(1100, 16, 24, 1, 0, 0), frog=(260, 9, 10, 0, 0, 0), chicken=(260, 17, 38, 1, 0, 0), duck=(420, 19, 34, 0, 0, 0))
KINDS = list(BEASTS)
ACTS = ("idle", "walk", "run", "eat", "sit", "sleep", "bite")


def body_blueprint(name, folder, mesh):
    """One animation blueprint per skeleton with a single slot, so any clip can fade into any other."""
    p = f"{folder}/{name}"
    if not A.does_asset_exist(p):
        f = put(unreal.AnimBlueprintFactory(), target_skeleton=mesh.skeleton, parent_class=unreal.AnimInstance.static_class())
        TOOLS.create_asset(name, folder, unreal.AnimBlueprint, f)
    ab = A.load_asset(p)
    g = next(g for g in B.list_graphs(ab) if g.get_name() == "AnimGraph")
    if len(B.find_nodes(g, "")) < 2:
        root = B.find_nodes(g, "")[0]
        slot = B.create_node(g, "Animation|Montage|Slot'DefaultSlot'", unreal.IntPoint(-320, 0))
        ends = [next(p.pin_id for p in side) for side in (B.get_node_infos([slot])[0].output_pins, B.get_node_infos([root])[0].input_pins)]
        B.connect_pins(*ends)
    finish(ab)
    return ab


def step_animals():
    need(LOGIC)
    info = json.load(open(os.path.join(OUT, "animals", "animals.json")))
    for k in KINDS:
        body_blueprint("ABP_" + k, f"{BEAST}/{k}", A.load_asset(f"{BEAST}/{k}/SK_{k}"))
    P = blueprint(LOGIC, "BP_Animal", unreal.SkeletalMeshActor.static_class())
    var(P, "World", None, cls=A.load_asset(LOGIC + "/BP_People").generated_class())
    for n, t in (("Kind", "int"), ("HomeR", "float"), ("Safe", "bool"), ("Afloat", "bool"), ("Home", "Vector"), ("Goal", "Vector"), ("Act", "int"), ("Mode", "int"), ("Until", "float"), ("Veer", "float"), ("VeerTill", "float"), ("R", "float"), ("On", "bool")):
        var(P, n, t)
    var(P, "Clips", None, array=True, cls=unreal.AnimSequenceBase.static_class())
    for n in ("WalkV", "RunV", "Shy", "Girth", "Tall"):
        var(P, n, "float", array=True)
    for n in ("Grazes", "Sits", "Hunts"):
        var(P, n, "bool", array=True)
    for n in ("Kind", "HomeR", "Safe", "Afloat"):
        unreal.BlueprintEditorLibrary.set_blueprint_variable_instance_editable(P, n, True)
    B.compile_blueprint(P)
    function(P, "Step", Goal="Vector", Pace="float", Dt="float", Turn="float")
    function(P, "Do", A="int", Secs="float")
    function(P, "Flee", Src="Vector", Secs="float")
    function(P, "Drop", Push="Vector")
    function(P, "Think")
    function(P, "Go", Dt="float")
    B.compile_blueprint(P)
    write(P, STEP % dict(knee="42.0", ahead="70.0"), "Step")
    write(P, '''
(fn Do (A Secs)
  (Variables|Default|SetUntil (+ (Utilities|Time|GetGameTimeinSeconds) Secs))
  (if (!= A (Variables|Default|GetAct))
    (Variables|Default|SetAct A)
    (Animation|Montage|PlaySlotAnimationasDynamicMontage (Components|SkeletalMesh|GetAnimInstance (Variables|SkeletalMeshActor|GetSkeletalMeshComponent))
      (Utilities|Array|Get(acopy) (Variables|Default|GetClips) (+ (* 7 (Variables|Default|GetKind)) A)) "DefaultSlot" 0.3 0.3 (select (== A 2) 0.8 1.0) 100000 -1.0 (Math|Random|RandomFloatinRange 0.0 0.8))))
''', "Do")
    write(P, '''
(fn Flee (Src Secs)
  (bind at (Transformation|GetActorLocation self))
  (bind far (+ at (* (Math|Vector|Normalize (* (- at Src) (Math|Vector|MakeVector 1.0 1.0 0.0))) 1600.0)))
  (bind out (- far (Variables|Default|GetHome)))
  (Variables|Default|SetGoal (select (> (Math|Vector|VectorLengthXY out) (Variables|Default|GetHomeR)) (+ (Variables|Default|GetHome) (* (Math|Vector|Normalize out) (Variables|Default|GetHomeR))) far))
  (Variables|Default|SetMode 1)
  (CallFunction|Do :A 2 :Secs Secs))
''', "Flee")
    write(P, '''
(fn Drop (Push)
  (bind b (Variables|SkeletalMeshActor|GetSkeletalMeshComponent))
  (if (and (not (Variables|Default|GetSafe)) (!= (Variables|Default|GetMode) 3))
    (Variables|Default|SetMode 3)
    (Collision|SetCollisionProfileName b "Ragdoll")
    (Physics|SetSimulatePhysics b true)
    (Physics|SetAllPhysicsLinearVelocity b Push false)))
''', "Drop")
    write(P, '''
(fn Think ()
  (bind k (Variables|Default|GetKind))
  (bind h (Class|BPClock|GetHour (Class|BPPeople|GetClock (Variables|Default|GetWorld))))
  (bind r (Variables|Default|GetR))
  (Variables|Default|SetR (Math|Random|RandomFloatinRange 0.0 1.0))
  (if (and (or (> h 21.5) (< h 5.0)) (and (not (Utilities|Array|Get(acopy) (Variables|Default|GetHunts) k)) (and (< r 0.85) (not (Variables|Default|GetAfloat)))))
    (CallFunction|Do :A 5 :Secs (Math|Random|RandomFloatinRange 30.0 70.0))
    (elif (< r 0.42)
      (CallFunction|Do :A (select (Utilities|Array|Get(acopy) (Variables|Default|GetGrazes) k) 3 (select (Utilities|Array|Get(acopy) (Variables|Default|GetSits) k) 4 0)) :Secs (Math|Random|RandomFloatinRange 6.0 17.0)))
    (elif (< r 0.60)
      (CallFunction|Do :A 0 :Secs (Math|Random|RandomFloatinRange 3.0 8.0)))
    (else
      (bind z (Variables|Default|GetHomeR))
      (Variables|Default|SetGoal (+ (Variables|Default|GetHome) (Math|Vector|MakeVector (* z (Math|Random|RandomFloatinRange -0.7 0.7)) (* z (Math|Random|RandomFloatinRange -0.7 0.7)) 0.0)))
      (CallFunction|Do :A 1 :Secs (Math|Random|RandomFloatinRange 5.0 14.0)))))
''', "Think")
    write(P, '''
(fn Go (Dt)
  (bind k (Variables|Default|GetKind))
  (bind pace (select (== (Variables|Default|GetAct) 2) (* 0.8 (Utilities|Array|Get(acopy) (Variables|Default|GetRunV) k)) (Utilities|Array|Get(acopy) (Variables|Default|GetWalkV) k)))
  (if (Variables|Default|GetAfloat)
    (bind way (Math|Vector|Normalize (* (- (Variables|Default|GetGoal) (Transformation|GetActorLocation self)) (Math|Vector|MakeVector 1.0 1.0 0.0))))
    (Transformation|SetActorLocationAndRotation self (+ (Transformation|GetActorLocation self) (* way (* 30.0 Dt)))
      (Math|Interpolation|RInterpTo (Transformation|GetActorRotation) (Math|Rotator|MakeRotator 0.0 0.0 (Math|Trig|Atan2(Degrees) (.y way) (.x way))) Dt 2.0) false true)
    (else (CallFunction|Step :Goal (Variables|Default|GetGoal) :Pace pace :Dt Dt :Turn 0.0))))
''', "Go")
    # Mode: 0 at ease, 1 runs away, 3 dead, 7 hunts. Will's own dogs follow him; wolves and bears only leave their forest a little way.
    write(P, '''
(event EventBeginPlay
  (Variables|Default|SetWorld (Actor|GetActorOfClass "/Game/Pinehollow/Logic/BP_People.BP_People_C"))
  (Variables|Default|SetHome (Transformation|GetActorLocation self))
  (Variables|Default|SetAct -1)
  (Variables|Default|SetOn true)
  (Variables|Default|SetR (Math|Random|RandomFloatinRange 0.0 1.0))
  (CallFunction|Do :A 0 :Secs (Math|Random|RandomFloatinRange 0.5 6.0)))

(event EventTick (DeltaSeconds)
  (bind w (Variables|Default|GetWorld))
  (bind m (Variables|Default|GetMode))
  (bind k (Variables|Default|GetKind))
  (bind late (> (Utilities|Time|GetGameTimeinSeconds) (Variables|Default|GetUntil)))
  (bind at (Transformation|GetActorLocation self))
  (bind foe (Class|BPPeople|GetFoe w))
  (bind gap (- at foe))
  (bind d (Math|Vector|VectorLengthXY gap))
  (bind sp (Math|Vector|VectorLength (Class|BPPeople|GetFoeV w)))
  (bind girth (Utilities|Array|Get(acopy) (Variables|Default|GetGirth) k))
  (if (!= m 3)
    (bind along (Math|Float|Absolute(Float) (Math|Vector|DotProduct gap (Class|BPPeople|GetCarFwd w))))
    (bind aside (Math|Vector|VectorLengthXY (- gap (* (Class|BPPeople|GetCarFwd w) (Math|Vector|DotProduct gap (Class|BPPeople|GetCarFwd w))))))
    (if (and (Class|BPPeople|GetInCar w) (and (> sp 250.0) (and (< along (+ (Class|BPPeople|GetHalfL w) girth)) (< aside (+ (Class|BPPeople|GetHalfW w) (* 0.6 girth))))))
      (CallFunction|Drop :Push (+ (* (Class|BPPeople|GetFoeV w) 0.9) (Math|Vector|MakeVector 0.0 0.0 (* sp 0.25)))))
    (if (Variables|Default|GetSafe)
      (if (and (not (Class|BPPeople|GetInCar w)) (and (< d 4000.0) (> d (select (== (Variables|Default|GetAct) 1) 230.0 360.0))))
        (Variables|Default|SetGoal foe)
        (CallFunction|Do :A (select (> d 620.0) 2 1) :Secs 0.5)
        (CallFunction|Go :Dt DeltaSeconds)
        (else
          (if late (CallFunction|Do :A (select (== (Variables|Default|GetAct) 0) 4 0) :Secs (Math|Random|RandomFloatinRange 3.0 9.0)))))
      (elif (Utilities|Array|Get(acopy) (Variables|Default|GetHunts) k)
        (if (and (Class|BPPeople|GetAwake w) (and (< d (select (== m 7) 4200.0 (select (Class|BPPeople|GetQuiet w) 800.0 2300.0))) (< (Math|Vector|Distance2D(Vector) foe (Variables|Default|GetHome)) (* 1.4 (Variables|Default|GetHomeR)))))
          (Variables|Default|SetMode 7)
          (Variables|Default|SetGoal foe)
          (if (< d (+ 95.0 girth))
            (CallFunction|Do :A 6 :Secs 0.4)
            (Class|BPPeople|SetBite :self w :Bite (+ (Class|BPPeople|GetBite w) (* DeltaSeconds (* 0.28 girth))))
            (Transformation|SetActorRotation self (Math|Rotator|MakeRotator 0.0 0.0 (Math|Trig|Atan2(Degrees) (- 0.0 (.y gap)) (- 0.0 (.x gap)))) true)
            (else
              (CallFunction|Do :A 2 :Secs 0.4)
              (CallFunction|Go :Dt DeltaSeconds)))
          (else
            (Variables|Default|SetMode 0)
            (if late (CallFunction|Think))
            (if (== (Variables|Default|GetAct) 1) (CallFunction|Go :Dt DeltaSeconds)))))
      (else
        (if (and (!= m 1) (and (> sp 40.0) (< d (* (Utilities|Array|Get(acopy) (Variables|Default|GetShy) k) (select (Class|BPPeople|GetQuiet w) 0.35 (select (> sp 300.0) 1.7 1.0))))))
          (CallFunction|Flee :Src foe :Secs (Math|Random|RandomFloatinRange 3.0 6.0)))
        (if late
          (Variables|Default|SetMode 0)
          (CallFunction|Think))
        (if (or (== (Variables|Default|GetAct) 1) (== (Variables|Default|GetAct) 2))
          (if (< (Math|Vector|Distance2D(Vector) at (Variables|Default|GetGoal)) 80.0)
            (Variables|Default|SetMode 0)
            (CallFunction|Do :A 0 :Secs 1.5)
            (else (CallFunction|Go :Dt DeltaSeconds))))))))
''')
    finish(P)
    d = cdo(P)
    clip = lambda k, a: A.load_asset(f"{BEAST}/{k}/A_{a}") if a in info[k]["clips"] else A.load_asset(f"{BEAST}/{k}/A_idle")
    d.set_editor_property("Clips", [clip(k, a) for k in KINDS for a in ACTS])
    d.set_editor_property("WalkV", [info[k]["walk"] * 100 for k in KINDS]); d.set_editor_property("RunV", [info[k]["run"] * 100 for k in KINDS])
    for i, n in enumerate(("Shy", "Girth", "Tall")):
        d.set_editor_property(n, [float(BEASTS[k][i]) for k in KINDS])
    for i, n in enumerate(("Grazes", "Sits", "Hunts")):
        d.set_editor_property(n, [bool(BEASTS[k][3 + i]) for k in KINDS])
    put(d.skeletal_mesh_component, visibility_based_anim_tick_option=unreal.VisibilityBasedAnimTickOption.ONLY_TICK_POSE_WHEN_RENDERED, enable_update_rate_optimizations=True)
    d.skeletal_mesh_component.set_collision_profile_name("NoCollision")
    put(d.skeletal_mesh_component, ld_max_draw_distance=11000.0)
    A.save_loaded_asset(P, False)

    M = blueprint(LOGIC, "BP_Animals", unreal.Actor.static_class())
    var(M, "All", None, array=True, cls=P.generated_class())
    var(M, "K", "int")
    B.compile_blueprint(M)
    function(M, "Shot", A="Vector", F="Vector", Far="float")
    function(M, "Alarm", Src="Vector", Radius="float")
    B.compile_blueprint(M)
    write(M, '''
(fn Shot (A F Far)
  (for x (Variables|Default|GetAll)
    (bind c (+ (Transformation|GetActorLocation x) (Math|Vector|MakeVector 0.0 0.0 (* 0.55 (Utilities|Array|Get(acopy) (Class|BPAnimal|GetTall x) (Class|BPAnimal|GetKind x))))))
    (bind t (Math|Vector|DotProduct (- c A) F))
    (if (and (and (> t 0.0) (< t (+ Far 60.0))) (< (Math|Vector|Distance(Vector) (+ A (* F t)) c) (+ 6.0 (* 0.75 (Utilities|Array|Get(acopy) (Class|BPAnimal|GetGirth x) (Class|BPAnimal|GetKind x))))))
      (Class|BPAnimal|Drop :self x :Push (* F 260.0)))))
''', "Shot")
    write(M, '''
(fn Alarm (Src Radius)
  (for x (Variables|Default|GetAll)
    (if (and (< (Math|Vector|Distance(Vector) (Transformation|GetActorLocation x) Src) Radius) (and (!= (Class|BPAnimal|GetMode x) 3) (and (not (Class|BPAnimal|GetSafe x)) (!= (Class|BPAnimal|GetMode x) 7))))
      (Class|BPAnimal|Flee :self x :Src Src :Secs (Math|Random|RandomFloatinRange 5.0 9.0)))))
''', "Alarm")
    write(M, '''
(event EventBeginPlay
  (Variables|Default|SetAll (Actor|GetAllActorsOfClass "/Game/Pinehollow/Logic/BP_Animal.BP_Animal_C")))

(event EventTick (DeltaSeconds)
  (bind n (Utilities|Array|Length (Variables|Default|GetAll)))
  (bind eye (Camera|GetCameraLocation (Game|GetPlayerCameraManager 0)))
  (if (> n 0)
    (for j (range 8)
      (Variables|Default|SetK (Math|Integer|%(Integer) (+ (Variables|Default|GetK) 1) n))
      (bind x (Utilities|Array|Get(acopy) (Variables|Default|GetAll) (Variables|Default|GetK)))
      (bind near (< (Math|Vector|Distance(Vector) (Transformation|GetActorLocation x) eye) 11000.0))
      (if (!= near (Class|BPAnimal|GetOn x))
        (Class|BPAnimal|SetOn :self x :On near)
        (Actor|Tick|SetActorTickEnabled x near)
        (Rendering|SetActorHiddenInGame x (not near))))))
''')
    finish(M)


def tune_look():
    # Stick input is a rate. Mouse input already measures displacement per frame.
    for name, x, y in (("IA_Look", 66, 46), ("IA_MouseLook", .8, .72)):
        action = unreal.load_asset("/Game/Input/Actions/" + name)
        mods = list(action.get_editor_property("modifiers"))
        if name == "IA_Look" and not any(isinstance(m, unreal.InputModifierScaleByDeltaTime) for m in mods):
            mods.append(unreal.InputModifierScaleByDeltaTime(outer=action))
        scalar = next((m for m in mods if isinstance(m, unreal.InputModifierScalar)), None)
        if scalar is None:
            scalar = unreal.InputModifierScalar(outer=action)
            mods.append(scalar)
        scalar.set_editor_property("scalar", unreal.Vector(x, y, 1))
        action.set_editor_property("modifiers", mods)
        assert unreal.EditorAssetLibrary.save_loaded_asset(action, False)


def step_control():
    tune_look()
    need(LOGIC)
    # driving keys without the bonnet camera: cars are third person only
    imc = copy("/Game/VehicleTemplate/Input/IMC_Vehicle_Default", LOGIC + "/IMC_Drive")
    for p in A.list_assets("/Game/VehicleTemplate/Input", True):
        if "ToggleCamera" in p:
            imc.unmap_all_keys_from_action(A.load_asset(p))
    A.save_loaded_asset(imc, False)

    W = copy("/Game/ThirdPerson/Blueprints/BP_ThirdPersonCharacter", LOGIC + "/BP_Will")
    for n, t in (("Speed", "float"), ("Gait", "int"), ("Swimming", "bool"), ("Aiming", "bool"), ("Held", "bool"), ("Riding", "bool"), ("Limp", "bool"), ("Wet", "bool"), ("Level", "float"), ("Floor", "float"), ("Dive", "float"),
                 ("Pulse", "float"), ("Health", "float"), ("Harm", "float"), ("Wake", "float"), ("HurtAt", "float"), ("Next", "float"), ("Flash", "float"), ("Drop", "float"), ("Air", "float"), ("Sight", "float"), ("Bed", "Vector"), ("Under", "bool")):
        var(W, n, t)
    var(W, "Clips", None, array=True, cls=unreal.AnimSequenceBase.static_class())
    var(W, "Natural", "float", array=True)
    var(W, "Pools", None, array=True, cls=unreal.PrimitiveComponent.static_class())
    var(W, "Murk", None, cls=unreal.PostProcessVolume.static_class())
    var(W, "People", None, cls=A.load_asset(LOGIC + "/BP_People").generated_class())
    var(W, "Herd", None, cls=A.load_asset(LOGIC + "/BP_Animals").generated_class())
    if "Gun" not in parts(W):
        root = SUB.k2_gather_subobject_data_for_blueprint(W)[0]
        for cls, nm in ((unreal.StaticMeshComponent, "Gun"), (unreal.PointLightComponent, "Muzzle")):
            h, _ = SUB.add_new_subobject(unreal.AddNewSubobjectParams(parent_handle=root, new_class=cls, blueprint_context=W))
            SUB.rename_subobject(h, nm)
    B.compile_blueprint(W)
    for n, kw in dict(Sling={}, Water=dict(Dt="float"), Keys=dict(Dt="float"), Animate=dict(Dt="float"), Fire={}, Hurt=dict(Amount="float"), Recover={}).items():
        function(W, n, **kw)
    B.compile_blueprint(W)
    for n in ("Held", "Dive", "Aiming"):
        unreal.BlueprintEditorLibrary.set_blueprint_variable_instance_editable(W, n, True)
    hold = json.load(open(os.path.join(OUT, "rifle.json")))
    spot = {k: "(Transformation|SetRelativeLocationAndRotation (Variables|Default|GetGun) (Math|Vector|MakeVector %f %f %f) (Math|Rotator|MakeRotator %f %f %f) false true)" % (*hold[k]["at"], *hold[k]["rot"]) for k in hold}
    write(W, '''
(fn Sling ()
  (Transformation|AttachComponentToComponent (Variables|Default|GetGun) (Variables|Character|GetMesh) (select (Variables|Default|GetAiming) "%s" "%s") "KeepRelative" "KeepRelative" "KeepRelative" false)
  (if (Variables|Default|GetAiming)
    %s
    (else %s))
  (Variables|Pawn|SetUseControllerRotationYaw (Variables|Default|GetAiming))
  (Class|CharacterMovementComponent|SetOrientRotationtoMovement :self (Variables|Character|GetCharacterMovement) :bOrientRotationToMovement (not (Variables|Default|GetAiming))))
''' % (hold["m_aim"]["bone"], hold["m_crouch_still"]["bone"], spot["m_aim"], spot["m_crouch_still"]), "Sling")
    # Swimming begins only where real water stands over Will's chest, and ends as soon as he can stand again.
    write(W, '''
(fn Water (Dt)
  (bind at (Transformation|GetActorLocation self))
  (bind m (Variables|Character|GetCharacterMovement))
  (Variables|Default|SetWet false)
  (for c (Variables|Default|GetPools)
    (bind (p n b o ok) (Collision|LineTraceComponent c (+ at (Math|Vector|MakeVector 0.0 0.0 4200.0)) (- at (Math|Vector|MakeVector 0.0 0.0 400.0)) true false false))
    (if ok
      (Variables|Default|SetWet true)
      (Variables|Default|SetLevel (.z p))))
  (if (Variables|Default|GetWet)
    (bind (h stands) (Collision|LineTraceByChannel (Math|Vector|MakeVector (.x at) (.y at) (Variables|Default|GetLevel)) (Math|Vector|MakeVector (.x at) (.y at) (- (Variables|Default|GetLevel) 4000.0))))
    (bind (bb i t gap place) (Collision|BreakHitResult h))
    (Variables|Default|SetFloor (select stands (.z place) (- (Variables|Default|GetLevel) 4000.0))))
  (bind deep (- (Variables|Default|GetLevel) (Variables|Default|GetFloor)))
  (if (Variables|Default|GetSwimming)
    (if (or (not (Variables|Default|GetWet)) (< deep 138.0))
      (Variables|Default|SetSwimming false)
      (Pawn|Components|CharacterMovement|SetMovementMode m "MOVE_Falling"))
    (elif (and (Variables|Default|GetWet) (and (> deep 158.0) (< (.z at) (- (Variables|Default|GetLevel) 40.0))))
      (Character|UnCrouch self)
      (Variables|Default|SetAiming false)
      (CallFunction|Sling)
      (Variables|Default|SetDive 0.0)
      (Variables|Default|SetPulse 2.2)
      (Variables|Default|SetSwimming true)
      (Pawn|Components|CharacterMovement|SetMovementMode m "MOVE_Flying")))
  (if (Variables|Default|GetSwimming)
    (bind goal (Math|Float|Max(Float) (+ (Variables|Default|GetFloor) 100.0) (+ (+ (Variables|Default|GetLevel) (select (> (Variables|Default|GetSpeed) 30.0) -36.0 -62.0)) (Variables|Default|GetDive))))
    (Transformation|SetActorLocation self (Math|Vector|MakeVector (.x at) (.y at) (Math|Interpolation|FInterpTo (.z at) goal Dt 3.0)) true false))
  (bind wading (and (Variables|Default|GetWet) (< (- (.z at) 96.0) (Variables|Default|GetLevel))))
  (Variables|Default|SetPulse (Math|Interpolation|FInterpTo (Variables|Default|GetPulse) (select (and wading (> (Variables|Default|GetDive) -80.0)) (Math|Float|Clamp(Float) (/ (Variables|Default|GetSpeed) 170.0) 0.16 1.1) 0.0) Dt 2.2))
  (Rendering|Material|SetVectorParameterValue "/Game/Pinehollow/Materials/MPC_World.MPC_World" "Ripple" (Math|Color|MakeColor (.x at) (.y at) (Variables|Default|GetLevel) (Variables|Default|GetPulse)))
  (Variables|Default|SetUnder (and (Variables|Default|GetWet) (< (.z (Camera|GetCameraLocation (Game|GetPlayerCameraManager 0))) (- (Variables|Default|GetLevel) 3.0))))
  (Class|PostProcessVolume|SetBlendWeight :self (Variables|Default|GetMurk) :BlendWeight (select (Variables|Default|GetUnder) 1.0 0.0)))
''', "Water")
    write(W, '''
(fn Keys (Dt)
  (bind pc (Game|GetPlayerController 0))
  (bind m (Variables|Character|GetCharacterMovement))
  (bind fast (or (Game|Player|IsInputKeyDown pc "LeftShift") (Game|Player|IsInputKeyDown pc "Gamepad_LeftThumbstick")))
  (bind low (or (Game|Player|IsInputKeyDown pc "C") (or (Game|Player|IsInputKeyDown pc "LeftControl") (Game|Player|IsInputKeyDown pc "Gamepad_FaceButton_Right"))))
  (if (Variables|Default|GetSwimming)
    (Class|CharacterMovementComponent|SetMaxFlySpeed :self m :MaxFlySpeed (select fast 215.0 135.0))
    (Variables|Default|SetDive (Math|Float|Clamp(Float) (+ (Variables|Default|GetDive) (* Dt (select low -150.0 (select (or (Game|Player|IsInputKeyDown pc "SpaceBar") (Game|Player|IsInputKeyDown pc "Gamepad_FaceButton_Bottom")) 190.0 0.0)))) (- (Variables|Default|GetFloor) (Variables|Default|GetLevel)) 0.0))
    (else
      (bind aim (and (not (Movement|IsFalling m)) (or (Game|Player|IsInputKeyDown pc "RightMouseButton") (Game|Player|IsInputKeyDown pc "Gamepad_LeftTrigger"))))
      (if (!= aim (Variables|Default|GetAiming))
        (Variables|Default|SetAiming (not (Variables|Default|GetAiming)))
        (CallFunction|Sling))
      (if (or (Game|Player|WasInputKeyJustPressed pc "C") (or (Game|Player|WasInputKeyJustPressed pc "LeftControl") (Game|Player|WasInputKeyJustPressed pc "Gamepad_FaceButton_Right")))
        (if (Variables|Character|GetIsCrouched) (Character|UnCrouch self) (else (Character|Crouch self))))
      (if (and (Variables|Character|GetIsCrouched) (or (Game|Player|WasInputKeyJustPressed pc "SpaceBar") (Game|Player|WasInputKeyJustPressed pc "Gamepad_FaceButton_Bottom"))) (Character|UnCrouch self))
      (Class|CharacterMovementComponent|SetMaxWalkSpeed :self m :MaxWalkSpeed (select (Variables|Default|GetAiming) 120.0 (select fast 570.0 (select (Game|Player|IsInputKeyDown pc "LeftAlt") 165.0 330.0))))
      (if (and (Variables|Default|GetAiming) (and (> (Utilities|Time|GetGameTimeinSeconds) (Variables|Default|GetNext)) (or (Game|Player|WasInputKeyJustPressed pc "LeftMouseButton") (Game|Player|WasInputKeyJustPressed pc "Gamepad_RightTrigger"))))
        (CallFunction|Fire))))
  (bind arm (Variables|Camera|GetCameraBoom))
  (Class|SpringArmComponent|SetTargetArmLength :self arm :TargetArmLength (Math|Interpolation|FInterpTo (Class|SpringArmComponent|GetTargetArmLength arm) (select (Variables|Default|GetAiming) 225.0 (select (> (Variables|Default|GetSpeed) 420.0) 350.0 300.0)) Dt 7.0))
  (Class|CameraComponent|SetFieldOfView :self (Variables|Camera|GetFollowCamera) :FieldOfView (Math|Interpolation|FInterpTo (Class|CameraComponent|GetFieldOfView (Variables|Camera|GetFollowCamera)) (+ (Variables|Default|GetSight) (select (Variables|Default|GetAiming) -10.0 (select (> (Variables|Default|GetSpeed) 420.0) 6.0 0.0))) Dt 7.0)))
''', "Keys")
    write(W, '''
(fn Fire ()
  (bind a (Camera|GetCameraLocation (Game|GetPlayerCameraManager 0)))
  (bind f (Math|Vector|GetForwardVector (Camera|GetCameraRotation (Game|GetPlayerCameraManager 0))))
  (Variables|Default|SetNext (+ (Utilities|Time|GetGameTimeinSeconds) 1.25))
  (Variables|Default|SetFlash (+ (Utilities|Time|GetGameTimeinSeconds) 0.07))
  (bind (h hit) (Collision|LineTraceByChannel a (+ a (* f 30000.0))))
  (bind (b i t gap place) (Collision|BreakHitResult h))
  (Class|BPPeople|Shot :self (Variables|Default|GetPeople) :A a :F f :Far (select hit gap 30000.0))
  (Class|BPAnimals|Shot :self (Variables|Default|GetHerd) :A a :F f :Far (select hit gap 30000.0))
  (Class|BPPeople|Alarm :self (Variables|Default|GetPeople) :Src (Transformation|GetActorLocation self) :Amount 2.4 :Radius 7500.0)
  (Class|BPAnimals|Alarm :self (Variables|Default|GetHerd) :Src (Transformation|GetActorLocation self) :Radius 9000.0)
  (Game|Player|AddPitchInput (Game|GetPlayerController 0) -0.55))
''', "Fire")
    write(W, '''
(fn Hurt (Amount)
  (Variables|Default|SetHealth (- (Variables|Default|GetHealth) (* Amount (Variables|Default|GetHarm))))
  (Variables|Default|SetHurtAt (Utilities|Time|GetGameTimeinSeconds))
  (if (and (<= (Variables|Default|GetHealth) 0.0) (not (Variables|Default|GetLimp)))
    (Variables|Default|SetLimp true)
    (Variables|Default|SetAiming false)
    (CallFunction|Sling)
    (Variables|Default|SetWake (+ (Utilities|Time|GetGameTimeinSeconds) 4.6))
    (Class|CharacterMovementComponent|SetMaxWalkSpeed :self (Variables|Character|GetCharacterMovement) :MaxWalkSpeed 0.0)
    (Collision|SetCollisionProfileName (Variables|Character|GetMesh) "Ragdoll")
    (Physics|SetSimulatePhysics (Variables|Character|GetMesh) true)
    (CameraFades|StartCameraFade (Game|GetPlayerCameraManager 0) 0.0 1.0 4.4 (Math|Color|MakeColor 0.0 0.0 0.0 1.0) false true)))
''', "Hurt")
    write(W, '''
(fn Recover ()
  (bind b (Variables|Character|GetMesh))
  (Physics|SetSimulatePhysics b false)
  (Collision|SetCollisionProfileName b "CharacterMesh")
  (Transformation|AttachComponentToComponent b (Variables|Character|GetCapsuleComponent) "None" "SnapToTarget" "SnapToTarget" "SnapToTarget" false)
  (Transformation|SetRelativeLocationAndRotation b (Math|Vector|MakeVector 0.0 0.0 -96.0) (Math|Rotator|MakeRotator 0.0 0.0 -90.0) false true)
  (Transformation|SetActorLocation self (Variables|Default|GetBed) false true)
  (Pawn|Components|CharacterMovement|SetMovementMode (Variables|Character|GetCharacterMovement) "MOVE_Falling")
  (Variables|Default|SetSwimming false)
  (Variables|Default|SetHealth 100.0)
  (Variables|Default|SetDrop 0.0)
  (Variables|Default|SetGait -1)
  (Variables|Default|SetLimp false)
  (CameraFades|StartCameraFade (Game|GetPlayerCameraManager 0) 1.0 0.0 1.6 (Math|Color|MakeColor 0.0 0.0 0.0 1.0) false false))
''', "Recover")
    # Gait: 0 stands, 1 walks, 2 runs, 3 sprints, 4 crouches, 5 sneaks, 6 in the air, 7 swims, 8 treads water, 9 aims, 10 aims walking
    write(W, '''
(fn Animate (Dt)
  (bind body (Components|SkeletalMesh|GetAnimInstance (Variables|Character|GetMesh)))
  (bind v (Variables|Default|GetSpeed))
  (bind fall (.z (Transformation|GetVelocity self)))
  (bind dropping (Movement|IsFalling (Variables|Character|GetCharacterMovement)))
  (Variables|Default|SetAir (select dropping (+ (Variables|Default|GetAir) Dt) 0.0))
  (if dropping
    (Variables|Default|SetDrop fall)
    (elif (< (Variables|Default|GetDrop) -1050.0)
      (if (not (Variables|Default|GetSwimming)) (CallFunction|Hurt :Amount (* 0.14 (- (- 0.0 (Variables|Default|GetDrop)) 900.0))))
      (Variables|Default|SetDrop 0.0)))
  (bind gait (select (Variables|Default|GetSwimming) (select (> v 25.0) 7 8)
             (select (or (> (Variables|Default|GetAir) 0.16) (and dropping (> fall 150.0))) 6
             (select (Variables|Default|GetAiming) (select (> v 18.0) 10 9)
             (select (Variables|Character|GetIsCrouched) (select (> v 18.0) 5 4)
             (select (< v 18.0) 0 (select (< v 250.0) 1 (select (< v 470.0) 2 3))))))))
  (if (!= gait (Variables|Default|GetGait))
    (Variables|Default|SetGait gait)
    (Animation|Montage|PlaySlotAnimationasDynamicMontage body (Utilities|Array|Get(acopy) (Variables|Default|GetClips) (Variables|Default|GetGait)) "DefaultSlot" 0.22 0.22 1.0 100000 -1.0 0.0))
  (bind pace (Utilities|Array|Get(acopy) (Variables|Default|GetNatural) (Variables|Default|GetGait)))
  (Animation|Montage|MontageSetPlayRate body :NewPlayRate (select (> pace 1.0) (Math|Float|Clamp(Float) (/ v (Math|Float|Max(Float) pace 1.0)) 0.6 1.6) 1.0)))
''', "Animate")
    write(W, '''
(event EventBeginPlay
  (Variables|Default|SetGait -1)
  (Variables|Default|SetBed (Transformation|GetActorLocation self))
  (Variables|Default|SetPeople (Actor|GetActorOfClass "/Game/Pinehollow/Logic/BP_People.BP_People_C"))
  (Variables|Default|SetHerd (Actor|GetActorOfClass "/Game/Pinehollow/Logic/BP_Animals.BP_Animals_C"))
  (for a (Actor|GetAllActorswithTag "Water")
    (Utilities|Array|Add (Variables|Default|GetPools) (Actor|GetComponentbyClass a "/Script/Engine.StaticMeshComponent")))
  (for z (Actor|GetAllActorswithTag "Under")
    (bind q (Utilities|Casting|CastToPostProcessVolume :Object z)
      (:then (Variables|Default|SetMurk q))
      (:CastFailed)))
  (CallFunction|Sling))

(event EventTick (DeltaSeconds)
  (Variables|Default|SetSpeed (Math|Interpolation|FInterpTo (Variables|Default|GetSpeed) (Math|Vector|VectorLengthXY (Transformation|GetVelocity self)) DeltaSeconds 12.0))
  (Rendering|SetVisibility (Variables|Default|GetMuzzle) (< (Utilities|Time|GetGameTimeinSeconds) (Variables|Default|GetFlash)))
  (if (Variables|Default|GetLimp)
    (if (> (Utilities|Time|GetGameTimeinSeconds) (Variables|Default|GetWake)) (CallFunction|Recover))
    (elif (not (Variables|Default|GetRiding))
      (if (not (Variables|Default|GetHeld)) (CallFunction|Keys :Dt DeltaSeconds))
      (CallFunction|Water :Dt DeltaSeconds)
      (CallFunction|Animate :Dt DeltaSeconds)
      (if (> (- (Utilities|Time|GetGameTimeinSeconds) (Variables|Default|GetHurtAt)) 6.0)
        (Variables|Default|SetHealth (Math|Float|Min(Float) 100.0 (+ (Variables|Default|GetHealth) (* DeltaSeconds 7.0))))))))
''')
    finish(W)
    d = cdo(W)
    clips = [A.load_asset(f"{PEOPLE}/A_m_{n}") for n in (FILE["idle"], FILE["walk"], FILE["run"], "run_fast_01", "crouch_still", "crouch_walk", "air", "swim", "tread", "aim", "aim_walk")]
    pace = [0.0, 135.0, 330.0, 560.0, 0.0, 120.0, 0.0, 150.0, 0.0, 0.0, 130.0]
    names = ["M_Relaxed_Stand_Idle_Loop","M_Relaxed_Walk_Loop_F","M_Relaxed_Run_Loop_F","M_Relaxed_Sprint_Loop_F","M_Neutral_Crouch_Idle_Loop","M_Relaxed_Crouch_Loop_F"]
    paths = ["/Game/Pinehollow/Motion/PH_" + name for name in names]
    if all(A.does_asset_exist(path) for path in paths):
        clips[:6] = [A.load_asset(path) for path in paths]
        assert all(not clip.get_editor_property("force_root_lock") for clip in clips[:6])
        pace[:6] = [0., 158.62, 360.50, 562.38, 0., 158.62]
    d.set_editor_property("Clips", clips)
    d.set_editor_property("Natural", pace)
    put(d, Health=100.0, Harm=1.0, Held=True, Sight=78.0)
    put(d.mesh, skeletal_mesh_asset=A.load_asset(PEOPLE + "/SK_Delivery_Male_01"), animation_mode=unreal.AnimationMode.ANIMATION_BLUEPRINT, anim_class=A.load_asset(PEOPLE + "/ABP_Body").generated_class(), relative_rotation=unreal.Rotator(roll=0, pitch=0, yaw=-90),
        relative_location=unreal.Vector(0, 0, -96), relative_scale3d=unreal.Vector(1, 1, 1))
    m = d.character_movement
    put(m, max_walk_speed=330.0, max_acceleration=1800.0, braking_deceleration_walking=2000.0, braking_deceleration_flying=560.0, rotation_rate=unreal.Rotator(roll=0, pitch=0, yaw=620), jump_z_velocity=430.0, air_control=.25, gravity_scale=1.15, max_walk_speed_crouched=125.0,
        max_fly_speed=135.0, can_walk_off_ledges_when_crouching=True)
    try:
        m.set_editor_property("crouched_half_height", 66.0)
    except Exception as e:
        say("crouch height", e)
    n = m.get_editor_property("nav_agent_props"); n.set_editor_property("can_crouch", True); m.set_editor_property("nav_agent_props", n)
    P = parts(W)
    put(P["CameraBoom"], target_arm_length=300.0, socket_offset=unreal.Vector(0, 42, 52), enable_camera_lag=True, camera_lag_speed=18.0, camera_lag_max_distance=35.0)
    put(P["FollowCamera"], field_of_view=78.0)
    put(P["Gun"], static_mesh=A.load_asset(GAME + "/Gear/SM_Rifle"))
    P["Gun"].set_collision_profile_name("NoCollision")
    put(P["Muzzle"], intensity=9000.0, attenuation_radius=900.0, light_color=unreal.Color(r=255, g=190, b=110, a=255), cast_shadows=False, visible=False, relative_location=unreal.Vector(90, 20, 55))
    A.save_loaded_asset(W, False)
    control(W)


SAVE = "TheLast365"
#            heading, items, and what each item says when chosen
PAGES = [None,
         ("", [("Continue", "Go back to where you left Will."), ("New Game", "One year. One town. One daughter."), ("Settings", "Graphics, frame rate, difficulty, camera."), ("Controls", "Keyboard, mouse and controller."), ("Credits", "The people whose free work is in this world."), ("Quit", "Leave Pinehollow.")]),
         ("HOW HARD WILL IT BE?", [("Easy", "The turned are slow and wounds are light. For the story and the road."), ("Medium", "As it was meant to be. They are as fast as you are careless."), ("Hard", "They are faster than you and every bite counts. Stay low, stay quiet."), ("Back", "")]),
         ("HOW SHOULD IT LOOK?", [("Low", "The fastest. For older or office PCs."), ("Medium", "Balanced. Best for this kind of laptop."), ("High", "Longer views, softer shadows, denser grass. Wants a real graphics card."), ("Epic", "Everything on. For strong PCs only."), ("Back", "")]),
         ("WHEN DOES IT BEGIN?", [("Day 1", "The first of March. The town is alive and nobody knows. A whole year ahead."), ("Day 118", "Summer. The first roads are closed and nobody says why."), ("Day 365", "The morning the town turns. You start with nothing prepared."), ("Back", "")]),
         ("SETTINGS", [("Graphics", "Changes at once. The picture behind this menu is the game itself."), ("Frame limit", "Lower keeps the PC cool and quiet."), ("Difficulty", "How fast the turned are and how deep a bite goes."), ("Field of view", "How much you see at the sides."), ("Back", "")]),
         ("CONTROLS", [("Back", "")]),
         ("CREDITS", [("Back", "")]),
         ("PAUSED", [("Resume", ""), ("Save", "Pinehollow also saves itself every minute."), ("Settings", "Graphics, frame rate, difficulty, camera."), ("Controls", "Keyboard, mouse and controller."), ("Save and go to the main menu", "")])]
CONTROLS = ["Jog / look|W A S D  and mouse|left and right stick", "Walk / sprint|hold Alt / Shift|tilt / hold L3", "Jump|Space|A", "Crouch and sneak|C  or  Ctrl|B", "Swim up / dive|Space / C|A / B", "Strike|left mouse button|RT", "Combo|time repeated strikes|repeat RT",
            "Get in or out of a car|E|Y", "Drive / hand brake|W A S D / Space|RT LT stick / A", "Graphics preset|G|D-pad up", "Pause|Esc  or  P|Menu", "Skip 3 hours / next key day|T / N|"]
CREDITS = ["THE LAST 365|Swapnil  and  CHIXSON11|", "People and their movements|Microsoft Rocketbox (MIT)|", "Ground, bark and rock photographs|Poly Haven (CC0)|", "Engine, vehicle physics|Epic Games, Unreal Engine 5|", "Town, land, cars, animals|made for this game in Blender|"]
WORDS = dict(p5_0=("Low", "Medium", "High", "Epic"), p5_1=("30", "60", "90", "120"), p5_2=("Easy", "Medium", "Hard"), p5_3=("Normal", "Wide", "Very wide"))


def control(W):
    V = blueprint(LOGIC, "BP_Save", unreal.SaveGame.static_class())
    for n, t in (("Day", "int"), ("Hour", "float"), ("Diff", "int"), ("Lens", "int"), ("Cap", "int"), ("Place", "Vector")):
        var(V, n, t)
    finish(V)
    C = copy("/Game/ThirdPerson/Blueprints/BP_ThirdPersonPlayerController", LOGIC + "/BP_Control")
    var(C, "Will", None, cls=W.generated_class())
    var(C, "Car", None, cls=unreal.load_class(None, CAR))
    var(C, "Clock", None, cls=A.load_asset(LOGIC + "/BP_Clock").generated_class())
    var(C, "Near", None, cls=unreal.load_class(None, CAR))
    var(C, "People", None, cls=A.load_asset(LOGIC + "/BP_People").generated_class())
    var(C, "Slot", None, cls=V.generated_class())
    var(C, "Cam", None, cls=unreal.CameraActor.static_class())
    for n, t in (("Lit", "bool"), ("Braking", "bool"), ("Driving", "bool"), ("Close", "bool"), ("Ready", "bool"), ("Preset", "int"), ("ShowUntil", "float"), ("Page", "int"), ("Prior", "int"), ("Sel", "int"), ("Since", "float"), ("HasSave", "bool"), ("Diff", "int"), ("Lens", "int"),
                 ("Cap", "int"), ("First", "int"), ("Starting", "float"), ("Fresh", "bool"), ("ShotT", "float"), ("Shot", "int"), ("SaveAt", "float"), ("Helped", "float"), ("Home", "Vector"), ("HomeYaw", "float")):
        var(C, n, t)
    for n in ("ShotA", "ShotB", "ShotR"):
        var(C, n, "Vector", array=True)
    B.compile_blueprint(C)
    for n, kw in dict(UseKeys={}, GetInCar={}, Leave={}, Look={}, NextPreset={}, Review={}, Lamps=dict(On="bool"), Feed={}, Turn=dict(To="int"), Choose={}, Back={}, Begin={}, Launch={}, Save={}, Film=dict(Dt="float"), Apply={}, Wake={}, Open={}).items():
        function(C, n, **kw)
    B.compile_blueprint(C)
    for n in ("Sel", "Fresh", "Preset"):                            # tests/play.py turns these knobs
        unreal.BlueprintEditorLibrary.set_blueprint_variable_instance_editable(C, n, True)
    write(C, '''
(fn UseKeys ()
  (bind s (PlayerController|LocalPlayerSubsystems|GetEnhancedInputLocalPlayerSubsystem self))
  (Input|ClearAllMappings s)
  (if (== (Variables|Default|GetPage) 0)
    (if (Variables|Default|GetDriving)
      (Input|AddMappingContext s "/Game/Pinehollow/Logic/IMC_Drive.IMC_Drive" 0)
      (Input|AddMappingContext s "/Game/VehicleTemplate/Input/IMC_Vehicle_MouseLook.IMC_Vehicle_MouseLook" 1)
      (else
        (Input|AddMappingContext s "/Game/Input/IMC_Default.IMC_Default" 0)
        (Input|AddMappingContext s "/Game/Input/IMC_MouseLook.IMC_MouseLook" 1)))))
''', "UseKeys")
    write(C, '''
(fn Lamps (On)
  (Variables|Default|SetLit On)
  (for l (Actor|GetComponentsbyClass (Variables|Default|GetCar) "/Script/Engine.SpotLightComponent")
    (Rendering|SetVisibility l On))
  (Rendering|Material|SetScalarParameterValueonMaterials (Class|WheeledVehiclePawn|GetMesh (Variables|Default|GetCar)) "Lit" (select On 1.0 0.0)))
''', "Lamps")
    write(C, '''
(fn Look ()
  (Variables|Default|SetClose false)
  (bind at (Transformation|GetActorLocation (Variables|Default|GetWill)))
  (bind (dist one) (Actor|FindNearestActor at (Actor|GetAllActorsOfClass "%s")))
  (if (< dist 520.0)
    (bind c (Utilities|Casting|CastToBP_VehicleAdvPawnBase :Object one)
      (:then
        (Variables|Default|SetNear c)
        (Variables|Default|SetClose true))
      (:CastFailed))))
''' % CAR, "Look")
    write(C, '''
(fn GetInCar ()
  (CallFunction|Look)
  (if (Variables|Default|GetClose)
    (bind w (Variables|Default|GetWill))
    (bind c (Variables|Default|GetNear))
    (Class|BPWill|SetRiding :self w :Riding true)
    (Rendering|SetActorHiddenInGame w true)
    (Collision|SetActorEnableCollision w false)
    (Transformation|AttachActorToActor w c "None" "SnapToTarget" "KeepWorld" "KeepWorld" false)
    (Variables|Default|SetCar c)
    (Variables|Default|SetDriving true)
    (Pawn|Possess self c)
    (CallFunction|UseKeys)
    (CallFunction|Lamps :On (> (Class|BPClock|GetNight (Variables|Default|GetClock)) 0.35))))
''', "GetInCar")
    write(C, '''
(fn Leave ()
  (bind w (Variables|Default|GetWill))
  (bind c (Variables|Default|GetCar))
  (bind m (Class|WheeledVehiclePawn|GetVehicleMovementComponent c))
  (if (< (Math|Float|Absolute(Float) (Game|Components|ChaosVehicleMovement|GetForwardSpeed m)) 250.0)
    (CallFunction|Lamps :On false)
    (Game|Components|ChaosVehicleMovement|SetThrottleInput m 0.0)
    (Game|Components|ChaosVehicleMovement|SetHandbrakeInput m true)
    (Transformation|DetachFromActor w "KeepWorld" "KeepWorld" "KeepWorld")
    (Transformation|SetActorLocationAndRotation w (+ (+ (Transformation|GetActorLocation c) (* (Transformation|GetActorRightVector c) -185.0)) (Math|Vector|MakeVector 0.0 0.0 125.0)) (Math|Rotator|MakeRotator 0.0 0.0 (.yaw (Transformation|GetActorRotation c))) false true)
    (Collision|SetActorEnableCollision w true)
    (Rendering|SetActorHiddenInGame w false)
    (Class|BPWill|SetRiding :self w :Riding false)
    (Variables|Default|SetDriving false)
    (Pawn|Possess self w)
    (CallFunction|UseKeys)))
''', "Leave")
    write(C, '''
(fn NextPreset ()
  (bind u (Settings|GetGameUserSettings))
  (Variables|Default|SetPreset (Math|Integer|%(Integer) (+ (Variables|Default|GetPreset) 1) 4))
  (Settings|SetOverallScalabilityLevel u (Variables|Default|GetPreset))
  (Settings|ApplyNonResolutionSettings u)
  (Settings|SaveSettings u)
  (Variables|Default|SetShowUntil (+ (Utilities|Time|GetGameTimeinSeconds) 3.0)))
''', "NextPreset")
    write(C, '''
(fn Review ()
  (bind c (Variables|Default|GetClock))
  (if (Game|Player|WasInputKeyJustPressed self "N")
    (bind d (Class|BPClock|GetDay c))
    (Class|BPClock|SetDay :self c :Day (select (< d 118) 118 (select (< d 365) 365 1)))
    (Class|BPClock|ShowDay c))
  (if (Game|Player|WasInputKeyJustPressed self "T")
    (bind h (+ (Class|BPClock|GetHour c) 3.0))
    (Class|BPClock|SetHour :self c :Hour (select (>= h 24.0) (- h 24.0) h))))
''', "Review")
    write(C, '''
(fn Apply ()
  (bind u (Settings|GetGameUserSettings))
  (bind q (Variables|Default|GetDiff))
  (bind c (Variables|Default|GetCap))
  (Settings|SetFrameRateLimit u (select (== c 0) 30.0 (select (== c 1) 60.0 (select (== c 2) 90.0 120.0))))
  (Settings|ApplyNonResolutionSettings u)
  (Settings|SaveSettings u)
  (Class|BPWill|SetHarm :self (Variables|Default|GetWill) :Harm (select (== q 0) 0.5 (select (== q 1) 1.0 1.8)))
  (Class|BPWill|SetSight :self (Variables|Default|GetWill) :Sight (+ 78.0 (* 8.0 (Variables|Default|GetLens))))
  (Class|BPPeople|SetFast :self (Variables|Default|GetPeople) :Fast (select (== q 0) 0.8 (select (== q 1) 1.0 1.25))))
''', "Apply")
    write(C, '''
(fn Turn (To)
  (bind p (Variables|Default|GetPage))
  (if (or (== p 1) (== p 8)) (Variables|Default|SetPrior p))
  (Variables|Default|SetPage To)
  (Variables|Default|SetFirst (select (and (== To 1) (not (Variables|Default|GetHasSave))) 1 0))
  (Variables|Default|SetSel (Variables|Default|GetFirst))
  (Variables|Default|SetSince (Utilities|Time|GetRealTimeSeconds))
  (Variables|MouseInterface|SetShowMouseCursor (> To 0))
  (if (> To 0) (Input|SetInputModeGameAndUI self) (else (Input|SetInputModeGameOnly self)))
  (Utilities|Time|SetGlobalTimeDilation (select (and (> To 4) (== (Variables|Default|GetPrior) 8)) 0.0001 1.0))
  (Class|BPWill|SetHeld :self (Variables|Default|GetWill) :Held (> To 0))
  (CallFunction|UseKeys))
''', "Turn")
    write(C, '''
(fn Back ()
  (bind p (Variables|Default|GetPage))
  (if (== p 8) (CallFunction|Turn :To 0)
    (elif (or (== p 5) (or (== p 6) (== p 7))) (CallFunction|Turn :To (Variables|Default|GetPrior)))
    (elif (> p 1) (CallFunction|Turn :To (- p 1)))))
''', "Back")
    write(C, '''
(fn Begin ()
  (Variables|Default|SetStarting (+ (Utilities|Time|GetRealTimeSeconds) 1.3))
  (CameraFades|StartCameraFade (Game|GetPlayerCameraManager 0) 0.0 1.0 1.1 (Math|Color|MakeColor 0.0 0.0 0.0 1.0) false true))
''', "Begin")
    write(C, '''
(fn Launch ()
  (bind w (Variables|Default|GetWill))
  (Variables|Default|SetStarting 0.0)
  (if (Variables|Default|GetFresh)
    (Transformation|SetActorLocationAndRotation w (Variables|Default|GetHome) (Math|Rotator|MakeRotator 0.0 0.0 (Variables|Default|GetHomeYaw)) false true)
    (else
      (Transformation|SetActorLocationAndRotation w (Class|BPSave|GetPlace (Variables|Default|GetSlot)) (Math|Rotator|MakeRotator 0.0 0.0 0.0) false true)
      (Class|BPClock|SkipTo :self (Variables|Default|GetClock) :NewDay (Class|BPSave|GetDay (Variables|Default|GetSlot)) :NewHour (Class|BPSave|GetHour (Variables|Default|GetSlot)))))
  (Pawn|SetControlRotation self (Math|Rotator|MakeRotator 0.0 -8.0 (.yaw (Transformation|GetActorRotation w))))
  (Game|Player|SetViewTargetwithBlend self w 0.0)
  (CameraFades|StartCameraFade (Game|GetPlayerCameraManager 0) 1.0 0.0 2.6 (Math|Color|MakeColor 0.0 0.0 0.0 1.0) false false)
  (Variables|Default|SetHelped (+ (Utilities|Time|GetRealTimeSeconds) 16.0))
  (Variables|Default|SetSaveAt (+ (Utilities|Time|GetGameTimeinSeconds) 20.0))
  (CallFunction|Apply)
  (CallFunction|Turn :To 0))
''', "Launch")
    write(C, '''
(fn Save ()
  (bind s (Variables|Default|GetSlot))
  (Class|BPSave|SetDay :self s :Day (Class|BPClock|GetDay (Variables|Default|GetClock)))
  (Class|BPSave|SetHour :self s :Hour (Class|BPClock|GetHour (Variables|Default|GetClock)))
  (Class|BPSave|SetDiff :self s :Diff (Variables|Default|GetDiff))
  (Class|BPSave|SetLens :self s :Lens (Variables|Default|GetLens))
  (Class|BPSave|SetCap :self s :Cap (Variables|Default|GetCap))
  (Class|BPSave|SetPlace :self s :Place (+ (Transformation|GetActorLocation (Variables|Default|GetWill)) (Math|Vector|MakeVector 0.0 0.0 20.0)))
  (SaveGame|SaveGametoSlot s "%s" 0)
  (Variables|Default|SetHasSave true)
  (Variables|Default|SetSaveAt (+ (Utilities|Time|GetGameTimeinSeconds) 60.0)))
''' % SAVE, "Save")
    write(C, '''
(fn Choose ()
  (bind p (Variables|Default|GetPage))
  (bind s (Variables|Default|GetSel))
  (if (== p 1)
    (if (== s 0)
      (Variables|Default|SetFresh false)
      (CallFunction|Begin)
      (elif (== s 5) (Game|QuitGame self "Quit" false))
      (else (CallFunction|Turn :To (select (== s 1) 2 (+ s 3)))))
    (elif (== p 2)
      (if (< s 3) (Variables|Default|SetDiff s) (CallFunction|Turn :To 3) (else (CallFunction|Back))))
    (elif (== p 3)
      (if (< s 4) (Variables|Default|SetPreset (- s 1)) (CallFunction|NextPreset) (CallFunction|Turn :To 4) (else (CallFunction|Back))))
    (elif (== p 4)
      (if (< s 3)
        (Class|BPClock|SkipTo :self (Variables|Default|GetClock) :NewDay (select (== s 0) 1 (select (== s 1) 118 365)) :NewHour (select (== s 2) 6.0 8.5))
        (Variables|Default|SetFresh true)
        (CallFunction|Begin)
        (else (CallFunction|Back))))
    (elif (== p 5)
      (if (== s 0) (CallFunction|NextPreset)
        (elif (== s 1) (Variables|Default|SetCap (Math|Integer|%%(Integer) (+ (Variables|Default|GetCap) 1) 4)))
        (elif (== s 2) (Variables|Default|SetDiff (Math|Integer|%%(Integer) (+ (Variables|Default|GetDiff) 1) 3)))
        (elif (== s 3) (Variables|Default|SetLens (Math|Integer|%%(Integer) (+ (Variables|Default|GetLens) 1) 3))))
      (if (== s 4) (CallFunction|Back) (else (CallFunction|Apply))))
    (elif (== p 8)
      (if (== s 0) (CallFunction|Turn :To 0)
        (elif (== s 1) (CallFunction|Save) (CallFunction|Turn :To 0) (Variables|Default|SetShowUntil (- 0.0 (Utilities|Time|GetRealTimeSeconds))))
        (elif (== s 4)
          (CallFunction|Save)
          (if (Variables|Default|GetDriving) (CallFunction|Leave))
          (Variables|Default|SetPage 1)
          (Game|Player|SetViewTargetwithBlend self (Variables|Default|GetCam) 0.0)
          (CallFunction|Turn :To 1))
        (else (CallFunction|Turn :To (+ s 3)))))
    (else (CallFunction|Back))))
'''.replace("%%", "%"), "Choose")
    # The picture behind the menu is the living town: a slow camera over places that exist, on the day and at the hour of the player's own game.
    write(C, '''
(fn Film (Dt)
  (bind n (Variables|Default|GetShot))
  (Variables|Default|SetShotT (+ (Variables|Default|GetShotT) Dt))
  (if (> (Variables|Default|GetShotT) 13.0)
    (Variables|Default|SetShotT 0.0)
    (Variables|Default|SetShot (Math|Integer|%(Integer) (+ (Variables|Default|GetShot) 1) (Utilities|Array|Length (Variables|Default|GetShotA)))))
  (bind t (Variables|Default|GetShotT))
  (bind r (Utilities|Array|Get(acopy) (Variables|Default|GetShotR) n))
  (Transformation|SetActorLocationAndRotation (Variables|Default|GetCam)
    (Math|Vector|Lerp(Vector) (Utilities|Array|Get(acopy) (Variables|Default|GetShotA) n) (Utilities|Array|Get(acopy) (Variables|Default|GetShotB) n) (/ t 13.0))
    (Math|Rotator|MakeRotator 0.0 (.x r) (.y r)) false true)
  (Class|CameraComponent|SetFieldOfView :self (Actor|GetComponentbyClass (Variables|Default|GetCam) "/Script/Engine.CameraComponent") :FieldOfView (- (.z r) (* t 0.16)))
  (if (<= (Variables|Default|GetStarting) 0.0)
    (CameraFades|SetManualCameraFade (Game|GetPlayerCameraManager 0) (Math|Float|Clamp(Float) (Math|Float|Max(Float) (- 1.0 (/ t 1.4)) (/ (- t 11.9) 1.0)) 0.0 1.0) (Math|Color|MakeColor 0.0 0.0 0.0 1.0) false)))
''', "Film")
    write(C, '''
(fn Feed ()
  (bind p (Variables|Default|GetPeople))
  (bind w (Variables|Default|GetWill))
  (bind c (Variables|Default|GetCar))
  (bind busy (Variables|Default|GetDriving))
  (Class|BPPeople|SetInCar :self p :InCar busy)
  (Class|BPPeople|SetAwake :self p :Awake (and (== (Variables|Default|GetPage) 0) (and (not busy) (not (Class|BPWill|GetLimp w)))))
  (if busy
    (Class|BPPeople|SetFoe :self p :Foe (Transformation|GetActorLocation c))
    (Class|BPPeople|SetFoeV :self p :FoeV (Transformation|GetVelocity c))
    (Class|BPPeople|SetCarFwd :self p :CarFwd (Transformation|GetActorForwardVector c))
    (Class|BPPeople|SetQuiet :self p :Quiet false)
    (Class|BPPeople|SetAiming :self p :Aiming false)
    (else
      (Class|BPPeople|SetFoe :self p :Foe (Transformation|GetActorLocation w))
      (Class|BPPeople|SetFoeV :self p :FoeV (Transformation|GetVelocity w))
      (Class|BPPeople|SetQuiet :self p :Quiet (Class|Character|GetIsCrouched w))
      (Class|BPPeople|SetAiming :self p :Aiming (Class|BPWill|GetAiming w))
      (Class|BPPeople|SetAimAt :self p :AimAt (Math|Vector|GetForwardVector (Pawn|GetControlRotation self)))))
  (if (> (Class|BPPeople|GetBite p) 0.0)
    (if (== (Variables|Default|GetPage) 0) (Class|BPWill|Hurt :self w :Amount (Class|BPPeople|GetBite p)))
    (Class|BPPeople|SetBite :self p :Bite 0.0)))
''', "Feed")
    write(C, '''
(fn Open ()
  (Game|Player|SetViewTargetwithBlend self (Variables|Default|GetCam) 0.0)
  (Variables|Default|SetReady true)
  (CallFunction|Apply)
  (CallFunction|Turn :To 1))
''', "Open")
    # Will is there a moment after the controls are, so this waits for him. Nothing may come after a cast: Epic's writer loses it
    write(C, '''
(fn Wake ()
  (bind w (Utilities|Casting|CastToBP_Will :Object (Pawn|GetControlledPawn self))
      (:then
      (Variables|Default|SetWill w)
      (Variables|Default|SetHome (Transformation|GetActorLocation w))
      (Variables|Default|SetHomeYaw (.yaw (Transformation|GetActorRotation w)))
      (if (SaveGame|DoesSaveGameExist "@S@" 0)
        (bind s (Utilities|Casting|CastToBP_Save :Object (SaveGame|LoadGamefromSlot "@S@" 0))
          (:then
            (Variables|Default|SetSlot s)
            (Variables|Default|SetHasSave true)
            (Variables|Default|SetDiff (Class|BPSave|GetDiff s))
            (Variables|Default|SetLens (Class|BPSave|GetLens s))
            (Variables|Default|SetCap (Class|BPSave|GetCap s))
            (Class|BPClock|SkipTo :self (Variables|Default|GetClock) :NewDay (Class|BPSave|GetDay s) :NewHour (Class|BPSave|GetHour s))
            (CallFunction|Open))
          (:CastFailed))
        (else
          (Variables|Default|SetSlot (Utilities|Casting|CastToBP_Save :Object (SaveGame|CreateSaveGameObject "/Game/Pinehollow/Logic/BP_Save.BP_Save_C")))
          (Class|BPClock|SkipTo :self (Variables|Default|GetClock) :NewDay 1 :NewHour 17.0)
          (CallFunction|Open))))
    (:CastFailed)))
'''.replace("@S@", SAVE), "Wake")
    write(C, '''
(event EventBeginPlay
  (Variables|Default|SetPreset (Math|Integer|Max(Integer) 0 (Settings|GetOverallScalabilityLevel (Settings|GetGameUserSettings))))
  (Variables|Default|SetClock (Actor|GetActorOfClass "/Game/Pinehollow/Logic/BP_Clock.BP_Clock_C"))
  (Variables|Default|SetPeople (Actor|GetActorOfClass "/Game/Pinehollow/Logic/BP_People.BP_People_C"))
  (for a (Actor|GetAllActorswithTag "MenuCam")
    (bind q (Utilities|Casting|CastToCameraActor :Object a)
      (:then (Variables|Default|SetCam q))
      (:CastFailed))))

(event EventTick (DeltaSeconds)
  (if (not (Variables|Default|GetReady)) (CallFunction|Wake))
  (if (Variables|Default|GetReady)
    (bind p (Variables|Default|GetPage))
    (CallFunction|Feed)
    (if (and (> p 0) (!= (Variables|Default|GetPrior) 8)) (CallFunction|Film :Dt DeltaSeconds))
    (if (and (> (Variables|Default|GetStarting) 0.0) (> (Utilities|Time|GetRealTimeSeconds) (Variables|Default|GetStarting))) (CallFunction|Launch))
    (if (and (== p 0) (> (- (Utilities|Time|GetRealTimeSeconds) (Variables|Default|GetSince)) 0.2))
      (CallFunction|Review)
      (if (or (Game|Player|WasInputKeyJustPressed self "Escape") (or (Game|Player|WasInputKeyJustPressed self "P") (Game|Player|WasInputKeyJustPressed self "Gamepad_Special_Right")))
        (CallFunction|Turn :To 8))
      (if (and (> (Utilities|Time|GetGameTimeinSeconds) (Variables|Default|GetSaveAt)) (not (Class|BPWill|GetSwimming (Variables|Default|GetWill)))) (CallFunction|Save))
      (if (or (Game|Player|WasInputKeyJustPressed self "G") (Game|Player|WasInputKeyJustPressed self "Gamepad_DPad_Up")) (CallFunction|NextPreset))
      (if (and (not (Class|BPWill|GetLimp (Variables|Default|GetWill))) (or (Game|Player|WasInputKeyJustPressed self "E") (Game|Player|WasInputKeyJustPressed self "Gamepad_FaceButton_Top")))
        (if (Variables|Default|GetDriving) (CallFunction|Leave) (else (CallFunction|GetInCar)))))
    (if (Variables|Default|GetDriving)
      (bind dark (> (Class|BPClock|GetNight (Variables|Default|GetClock)) 0.35))
      (if (!= dark (Variables|Default|GetLit)) (CallFunction|Lamps :On dark))
      (bind slowing (> (Game|Components|ChaosVehicleMovement|GetBrakeInput (Class|WheeledVehiclePawn|GetVehicleMovementComponent (Variables|Default|GetCar))) 0.05))
      (if (!= slowing (Variables|Default|GetBraking))
        (Variables|Default|SetBraking slowing)
        (Rendering|Material|SetScalarParameterValueonMaterials (Class|WheeledVehiclePawn|GetMesh (Variables|Default|GetCar)) "Brake" (select slowing 1.0 0.0))))))
'''.replace("@S@", SAVE))
    finish(C)
    put(cdo(C), Diff=1, Cap=3)
    A.save_loaded_asset(C, False)

    step_text()
    G = copy("/Game/ThirdPerson/Blueprints/BP_ThirdPersonGameMode", LOGIC + "/BP_Game")
    put(cdo(G), default_pawn_class=W.generated_class(), player_controller_class=C.generated_class(), hud_class=A.load_asset(LOGIC + "/BP_Text").generated_class())
    finish(G)


def step_text():
    """Everything written on the screen: the clock, the hints, and the menu."""
    need(GAME + "/Menu")
    for n in ("title", "shade"):
        if not A.does_asset_exist(f"{GAME}/Menu/T_{n}"):
            t = put(unreal.AssetImportTask(), filename=os.path.join(ROOT, "assets", "textures", f"menu_{n}.png"), destination_path=GAME + "/Menu", destination_name="T_" + n, automated=True, replace_existing=True, save=False)
            TOOLS.import_asset_tasks([t])
        t = put(A.load_asset(f"{GAME}/Menu/T_{n}"), compression_settings=unreal.TextureCompressionSettings.TC_EDITOR_ICON, mip_gen_settings=unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS, lod_group=unreal.TextureGroup.TEXTUREGROUP_UI, never_stream=True)
        A.save_loaded_asset(t, False)
    F = copy("/Engine/EngineFonts/Roboto", GAME + "/Menu/F_Menu")
    put(F, legacy_font_size=30, legacy_font_name="Light")
    A.save_loaded_asset(F, False)
    H = blueprint(LOGIC, "BP_Text", unreal.HUD.static_class())
    var(H, "Ctl", None, cls=A.load_asset(LOGIC + "/BP_Control").generated_class())
    for n in ("Items", "Hints", "Heads", "Body", "Words"):
        var(H, n, "string", array=True)
    var(H, "Counts", "int", array=True)
    for n in ("MX", "MY", "U", "Ease"):
        var(H, n, "float")
    var(H, "Hot", "bool")
    B.compile_blueprint(H)
    function(H, "Say", T="string", X="float", Y="float", Size="float", Shade="float", Gold="bool")
    function(H, "Menu", X="float", Y="float")
    function(H, "Play", X="float", Y="float")
    function(H, "Press")
    B.compile_blueprint(H)
    write(H, '''
(fn Say (T X Y Size Shade Gold)
  (bind u (Variables|Default|GetU))
  (HUD|DrawText self T (Math|Color|MakeColor 0.0 0.0 0.0 (* Shade 0.55)) (+ (* X u) 1.5) (+ (* Y u) 1.5) "@F@" (* Size u) false)
  (HUD|DrawText self T (select Gold (Math|Color|MakeColor 1.0 0.72 0.36 Shade) (Math|Color|MakeColor 0.96 0.93 0.88 Shade)) (* X u) (* Y u) "@F@" (* Size u) false))
'''.replace("@F@", GAME + "/Menu/F_Menu.F_Menu"), "Say")
    write(H, '''
(fn Press ()
  (bind c (Variables|Default|GetCtl))
  (bind p (Class|BPControl|GetPage c))
  (bind n (Utilities|Array|Get(acopy) (Variables|Default|GetCounts) p))
  (bind s (Class|BPControl|GetSel c))
  (bind down (or (Game|Player|WasInputKeyJustPressed c "Down") (or (Game|Player|WasInputKeyJustPressed c "S") (or (Game|Player|WasInputKeyJustPressed c "Gamepad_DPad_Down") (Game|Player|WasInputKeyJustPressed c "Gamepad_LeftStick_Down")))))
  (bind up (or (Game|Player|WasInputKeyJustPressed c "Up") (or (Game|Player|WasInputKeyJustPressed c "W") (or (Game|Player|WasInputKeyJustPressed c "Gamepad_DPad_Up") (Game|Player|WasInputKeyJustPressed c "Gamepad_LeftStick_Up")))))
  (bind side (and (== p 5) (or (Game|Player|WasInputKeyJustPressed c "Right") (or (Game|Player|WasInputKeyJustPressed c "D") (Game|Player|WasInputKeyJustPressed c "Gamepad_DPad_Right")))))
  (bind yes (or (Game|Player|WasInputKeyJustPressed c "Enter") (or (Game|Player|WasInputKeyJustPressed c "SpaceBar") (or (Game|Player|WasInputKeyJustPressed c "Gamepad_FaceButton_Bottom") (and (Variables|Default|GetHot) (Game|Player|WasInputKeyJustPressed c "LeftMouseButton"))))))
  (bind no (or (Game|Player|WasInputKeyJustPressed c "Escape") (or (Game|Player|WasInputKeyJustPressed c "BackSpace") (or (Game|Player|WasInputKeyJustPressed c "Gamepad_FaceButton_Right") (Game|Player|WasInputKeyJustPressed c "RightMouseButton")))))
  (if (and (<= (Class|BPControl|GetStarting c) 0.0) (> (- (Utilities|Time|GetRealTimeSeconds) (Class|BPControl|GetSince c)) 0.18))
    (if down (Class|BPControl|SetSel :self c :Sel (select (>= (+ s 1) n) (Class|BPControl|GetFirst c) (+ s 1)))
      (elif up (Class|BPControl|SetSel :self c :Sel (select (<= s (Class|BPControl|GetFirst c)) (- n 1) (- s 1))))
      (elif (or yes side) (Class|BPControl|Choose c))
      (elif no (Class|BPControl|Back c)))))
''', "Press")
    write(H, '''
(fn Menu (X Y)
  (bind c (Variables|Default|GetCtl))
  (bind p (Class|BPControl|GetPage c))
  (bind u (Variables|Default|GetU))
  (bind age (- (Utilities|Time|GetRealTimeSeconds) (Class|BPControl|GetSince c)))
  (bind top (select (or (== p 6) (== p 7)) 900.0 (select (== p 1) 470.0 420.0)))
  (HUD|DrawTexture self "@M@/T_shade.T_shade" 0.0 0.0 X Y 0.0 0.0 1.0 1.0 (Math|Color|MakeColor 1.0 1.0 1.0 1.0))
  (if (or (== p 1) (< p 5))
    (HUD|DrawTexture self "@M@/T_title.T_title" (* 92.0 u) (* 92.0 u) (* 900.0 u) (* 240.0 u) 0.0 0.0 1.0 1.0 (Math|Color|MakeColor 1.0 1.0 1.0 1.0)))
  (CallFunction|Say :T (Utilities|Array|Get(acopy) (Variables|Default|GetHeads) p) :X 112.0 :Y (select (< p 5) 356.0 (select (== p 8) 320.0 120.0)) :Size 0.8 :Shade 0.75 :Gold true)
  (bind (mx my ok) (Game|Player|GetMousePosition c))
  (bind moved (and ok (or (> (Math|Float|Absolute(Float) (- mx (Variables|Default|GetMX))) 0.5) (> (Math|Float|Absolute(Float) (- my (Variables|Default|GetMY))) 0.5))))
  (Variables|Default|SetHot false)
  (for i (range (Utilities|Array|Get(acopy) (Variables|Default|GetCounts) p))
    (if (>= i (Class|BPControl|GetFirst c))
      (bind y (+ top (* 60.0 (- i (Class|BPControl|GetFirst c)))))
      (bind over (and ok (and (and (> mx (* 90.0 u)) (< mx (* 760.0 u))) (and (>= my (* (- y 8.0) u)) (< my (* (+ y 50.0) u))))))
      (if (and over moved) (Class|BPControl|SetSel :self c :Sel i))
      (if over (Variables|Default|SetHot true))
      (bind on (== i (Class|BPControl|GetSel c)))
      (if on (HUD|DrawRect self (Math|Color|MakeColor 1.0 0.62 0.24 0.95) (* 92.0 u) (* (+ y 4.0) u) (* 4.0 u) (* 36.0 u)))
      (CallFunction|Say :T (Utilities|Array|Get(acopy) (Variables|Default|GetItems) (+ (* p 8) i)) :X (select on 126.0 112.0) :Y y :Size (select on 1.12 1.0) :Shade (* (select on 1.0 0.62) (Math|Float|Clamp(Float) (- (* age 5.0) (* 0.35 i)) 0.0 1.0)) :Gold false)
      (if (and (== p 5) (< i 4))
        (bind q (select (== i 0) (Class|BPControl|GetPreset c) (select (== i 1) (Class|BPControl|GetCap c) (select (== i 2) (Class|BPControl|GetDiff c) (Class|BPControl|GetLens c)))))
        (CallFunction|Say :T (Utilities|Array|Get(acopy) (Variables|Default|GetWords) (+ (* i 4) q)) :X 470.0 :Y y :Size 1.0 :Shade (select on 1.0 0.7) :Gold true))))
  (if ok
    (Variables|Default|SetMX mx)
    (Variables|Default|SetMY my))
  (CallFunction|Say :T (Utilities|Array|Get(acopy) (Variables|Default|GetHints) (+ (* p 8) (Class|BPControl|GetSel c))) :X 112.0 :Y 985.0 :Size 0.66 :Shade 0.8 :Gold false)
  (if (or (== p 6) (== p 7))
    (for j (range 12)
      (bind k (+ (* 36 (- p 6)) (* j 3)))
      (CallFunction|Say :T (Utilities|Array|Get(acopy) (Variables|Default|GetBody) k) :X 112.0 :Y (+ 200.0 (* 52.0 j)) :Size 0.75 :Shade 0.75 :Gold false)
      (CallFunction|Say :T (Utilities|Array|Get(acopy) (Variables|Default|GetBody) (+ k 1)) :X 620.0 :Y (+ 200.0 (* 52.0 j)) :Size 0.75 :Shade 1.0 :Gold true)
      (CallFunction|Say :T (Utilities|Array|Get(acopy) (Variables|Default|GetBody) (+ k 2)) :X 1080.0 :Y (+ 200.0 (* 52.0 j)) :Size 0.75 :Shade 0.7 :Gold false)))
  (CallFunction|Press))
'''.replace("@M@", GAME + "/Menu"), "Menu")
    write(H, '''
(fn Play (X Y)
  (bind c (Variables|Default|GetCtl))
  (bind w (Class|BPControl|GetWill c))
  (bind u (Variables|Default|GetU))
  (bind h (Class|BPClock|GetHour (Class|BPControl|GetClock c)))
  (bind hh (Math|Float|Truncate h))
  (bind mm (Math|Float|Truncate (Math|Float|%(Float) (* h 60.0) 60.0)))
  (bind wide (/ X u))
  (CallFunction|Say :T (Utilities|String|Append (Utilities|String|Append (Utilities|String|ToString(Integer) hh) (select (< mm 10) ":0" ":")) (Utilities|String|ToString(Integer) mm)) :X 40.0 :Y 30.0 :Size 0.8 :Shade 0.85 :Gold false)
  (CallFunction|Say :T (Utilities|String|Append "Day " (Utilities|String|ToString(Integer) (Class|BPClock|GetDay (Class|BPControl|GetClock c)))) :X 40.0 :Y 68.0 :Size 0.55 :Shade 0.65 :Gold true)
  (if (< (Utilities|Time|GetGameTimeinSeconds) (Class|BPControl|GetShowUntil c))
    (CallFunction|Say :T (Utilities|String|Append "Graphics: " (Utilities|Array|Get(acopy) (Variables|Default|GetWords) (Class|BPControl|GetPreset c))) :X 40.0 :Y 100.0 :Size 0.6 :Shade 0.95 :Gold false))
  (if (< (Utilities|Time|GetRealTimeSeconds) (Class|BPControl|GetHelped c))
    (CallFunction|Say :T "WASD  jog    Alt  walk    Shift  sprint    C  crouch    Space  jump    LMB  strike    E  car    Esc  menu" :X 380.0 :Y 1010.0 :Size 0.6 :Shade 0.85 :Gold false))
  (if (< (Class|BPWill|GetHealth w) 99.0)
    (HUD|DrawRect self (Math|Color|MakeColor 0.0 0.0 0.0 0.45) (* 40.0 u) (- Y (* 50.0 u)) (* 260.0 u) (* 8.0 u))
    (HUD|DrawRect self (Math|Color|MakeColor 0.75 0.10 0.06 0.95) (* 40.0 u) (- Y (* 50.0 u)) (* (* 2.6 u) (Math|Float|Max(Float) 0.0 (Class|BPWill|GetHealth w))) (* 8.0 u))
    (HUD|DrawRect self (Math|Color|MakeColor 0.35 0.0 0.0 (* 0.0035 (- 100.0 (Math|Float|Max(Float) 0.0 (Class|BPWill|GetHealth w))))) 0.0 0.0 X Y))
  (if (Class|BPControl|GetDriving c)
    (CallFunction|Say :T (Utilities|String|Append (Utilities|String|ToString(Integer) (Math|Float|Round (Math|Float|Absolute(Float) (Game|Components|ChaosVehicleMovement|GetForwardSpeedMPH (Class|WheeledVehiclePawn|GetVehicleMovementComponent (Class|BPControl|GetCar c)))))) " mph") :X (- wide 230.0) :Y 980.0 :Size 1.1 :Shade 0.9 :Gold false)
    (else
      (if (Class|BPWill|GetAiming w)
        (HUD|DrawRect self (Math|Color|MakeColor 1.0 1.0 1.0 0.9) (- (/ X 2.0) (* 1.5 u)) (- (/ Y 2.0) (* 1.5 u)) (* 3.0 u) (* 3.0 u))
        (HUD|DrawRect self (Math|Color|MakeColor 1.0 1.0 1.0 0.55) (- (/ X 2.0) (* 18.0 u)) (- (/ Y 2.0) (* 0.75 u)) (* 10.0 u) (* 1.5 u))
        (HUD|DrawRect self (Math|Color|MakeColor 1.0 1.0 1.0 0.55) (+ (/ X 2.0) (* 8.0 u)) (- (/ Y 2.0) (* 0.75 u)) (* 10.0 u) (* 1.5 u)))
      (Class|BPControl|Look c)
      (if (Class|BPControl|GetClose c)
        (CallFunction|Say :T "E / Y   Drive" :X (- (/ wide 2.0) 80.0) :Y 930.0 :Size 0.75 :Shade 0.95 :Gold false)))))
''', "Play")
    write(H, '''
(event EventBeginPlay
  (bind k (Utilities|Casting|CastToBP_Control :Object (HUD|GetOwningPlayerController self))
    (:then (Variables|Default|SetCtl k))
    (:CastFailed)))

(event EventReceiveDrawHUD (SizeX SizeY)
  (Variables|Default|SetU (/ SizeY 1080.0))
  (if (Class|BPControl|GetReady (Variables|Default|GetCtl))
    (if (> (Class|BPControl|GetPage (Variables|Default|GetCtl)) 0)
      (CallFunction|Menu :X SizeX :Y SizeY)
      (else (CallFunction|Play :X SizeX :Y SizeY)))))
''')
    finish(H)
    items, hints = [""] * 72, [""] * 72
    for p, page in enumerate(PAGES):
        for i, (a, b) in enumerate(page[1] if page else []):
            items[p * 8 + i], hints[p * 8 + i] = a, b
    body = [x for rows in (CONTROLS, CREDITS) for r in (rows + ["||"] * 12)[:12] for x in r.split("|")]
    words = [w for k in ("p5_0", "p5_1", "p5_2", "p5_3") for w in (list(WORDS[k]) + [""])[:4]]
    d = cdo(H)
    for n, v in dict(Items=items, Hints=hints, Heads=[p[0] if p else "" for p in PAGES], Counts=[len(p[1]) if p else 0 for p in PAGES], Body=body, Words=words).items():
        d.set_editor_property(n, v)
    A.save_loaded_asset(H, False)


def step_level():
    LEVEL = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    ACT = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    LEVEL.load_level(GAME + "/Maps/Pinehollow")
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    for a in ACT.get_all_level_actors():
        if "game" in [str(t) for t in a.tags] or isinstance(a, unreal.PlayerStart):
            a.destroy_actor()

    def ground(x, y):
        h = unreal.SystemLibrary.line_trace_single(world, unreal.Vector(x, y, 60000), unreal.Vector(x, y, -9000), unreal.TraceTypeQuery.ECC_VISIBILITY, True, [], unreal.DrawDebugTrace.NONE, True)
        return h.to_tuple()[4].z if h else 0

    def stand(cls, x, y, yaw=0, up=0, name=None):
        # x east, y north, metres; yaw as in Blender
        a = ACT.spawn_actor_from_class(cls, unreal.Vector(x * 100, -y * 100, ground(x * 100, -y * 100) + up), unreal.Rotator(roll=0, pitch=0, yaw=-yaw))
        a.tags = ["game"]
        a.set_folder_path("Game")
        if name:
            a.set_actor_label(name)
        return a
    load = lambda p: A.load_asset(p).generated_class()
    stand(load(LOGIC + "/BP_Clock"), 0, 0, name="Clock")
    stand(load(LOGIC + "/BP_People"), 0, 0, name="People")
    for nm, x, y, yaw, label in START:
        stand(load(f"{CARS}/BP_{nm}"), x, y, yaw, 30, label)
    stand(unreal.PlayerStart, *HOME, up=100, name="PlayerStart")
    stand(load(LOGIC + "/BP_Animals"), 0, 0, name="Animals")
    beasts(stand, ground, load(LOGIC + "/BP_Animal"))
    cam = stand(unreal.CameraActor, HOME[0], HOME[1], up=300, name="MenuCam")
    cam.tags = ["game", "MenuCam"]
    put(cam.camera_component, constrain_aspect_ratio=False)
    C = A.load_asset(LOGIC + "/BP_Control")
    v = lambda x, y, h: unreal.Vector(x * 100, -y * 100, ground(x * 100, -y * 100) + h * 100)
    d = cdo(C)
    d.set_editor_property("ShotA", [v(*q[0]) for q in SHOTS]); d.set_editor_property("ShotB", [v(*q[1]) for q in SHOTS])
    d.set_editor_property("ShotR", [unreal.Vector(q[2][0], -q[2][1], q[2][2]) for q in SHOTS])
    A.save_loaded_asset(C, False)
    world.get_world_settings().set_editor_property("default_game_mode", load(LOGIC + "/BP_Game"))
    LEVEL.save_current_level()


# the camera behind the menu: from, to (x, y, metres above the ground), then pitch, direction as in Blender, field of view
SHOTS = (((-2031.4, -2084.6, 1.75), (-2032.6, -2082.9, 1.6), (1, 128, 48)), ((-330, 316.5, 1.5), (-306, 317.5, 2.3), (3, 2, 58)), ((-862, 694, 1.6), (-874, 688, 2.4), (1, 160, 60)),
         ((-2098, -2052, 5.0), (-2086, -2058, 3.2), (-9, -38, 52)), ((-20, 235, 24), (10, 262, 19), (-13, 120, 55)), ((880, -1395, 1.4), (886, -1383, 1.8), (6, 62, 62)))


def beasts(stand, ground, cls):
    """The farm pens, street dogs and cats, the lake, the woods, and Will's own two dogs."""
    rnd = random.Random(365)
    n = 0

    def one(kind, x, y, r, safe=False, afloat=False, name=None, z=None):
        nonlocal n
        a = stand(cls, x, y, rnd.uniform(0, 360), 0, name or f"{kind}_{n}")
        if z is not None:
            l = a.get_actor_location(); a.set_actor_location(unreal.Vector(l.x, l.y, z), False, True)
        a.set_folder_path("Animals")
        m = a.skeletal_mesh_component
        put(m, skeletal_mesh_asset=A.load_asset(f"{BEAST}/{kind}/SK_{kind}"), animation_mode=unreal.AnimationMode.ANIMATION_BLUEPRINT, anim_class=A.load_asset(f"{BEAST}/{kind}/ABP_{kind}").generated_class())
        k = rnd.uniform(.92, 1.1)
        a.set_actor_scale3d(unreal.Vector(k, k, k))
        for q, v in dict(Kind=KINDS.index(kind), HomeR=r * 100.0, Safe=safe, Afloat=afloat).items():
            a.set_editor_property(q, v)
        n += 1

    for p in json.load(open(os.path.join(ROOT, "assets", "pens.json"))):
        c, s, r = math.cos(p["rot"]), math.sin(p["rot"]), min(p["hu"], p["hv"]) - 1.2
        for _ in range(p["n"]):
            u, v = rnd.uniform(-.75, .75) * (p["hu"] - 1.5), rnd.uniform(-.75, .75) * (p["hv"] - 1.5)
            one(p["kind"], p["x"] + u * c - v * s, p["y"] + u * s + v * c, r * .8)
    one("dog", HOME[0] + 1.6, HOME[1] + 1.2, 12, True, name="Atlas"); one("dog", HOME[0] + 2.2, HOME[1] - .9, 12, True, name="Scout")
    for k in range(16):                                                # strays keep to the pavements of Main Street and the lanes behind
        one("dog" if k % 2 else "cat", rnd.uniform(-520, 420), rnd.choice((308.5, 329.0, 262.0, 372.0)) + rnd.uniform(-1, 1), 16)
    for a in range(0, 360, 15):                                        # walk out from the middle of the lake until there is land
        c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
        r = next((r for r in range(60, 760, 4) if ground((-1400 + c * r) * 100, -(600 + s * r) * 100) > LAKE + 25), None)
        if r:
            one("frog", -1400 + c * (r + 1.5), 600 + s * (r + 1.5), 5)
            if a % 30 == 0:
                one("duck", -1400 + c * (r - 14), 600 + s * (r - 14), 9, afloat=True, z=LAKE - 6)
    for k in range(5):
        one("duck", -885 + rnd.uniform(-9, 9), 700 + rnd.uniform(-6, 6), 9, afloat=True, z=LAKE - 6)
    woods = lambda: (rnd.uniform(640, 1720), rnd.uniform(-1900, -1300))
    for k in range(26):
        x, y = woods() if k % 2 else (rnd.uniform(-1900, -900), rnd.uniform(1250, 2050))
        one("deer", x, y, 60)
    for k in range(26):
        x, y = woods() if k % 3 == 0 else (rnd.uniform(-1900, 1800), rnd.uniform(-1900, -700))
        one("rabbit", x, y, 25)
    for k in range(3):                                                 # what bites lives only in the dense woods
        x, y = woods()
        for _ in range(3):
            one("wolf", x + rnd.uniform(-9, 9), y + rnd.uniform(-9, 9), 90)
    for k in range(4):
        x, y = woods() if k < 3 else (-1500, 1800)
        one("bear", x, y, 70)
    say("animals", n)


LAKE = -395.89
# where Will starts, and the cars he may take: name, x, y, direction, label
HOME = (-2036.1, -2080.5, 50)
START = (("family", -2032.7, -2077.6, -22, "Family car"), ("utility", -2043.8, -2073.1, -22, "Work truck"), ("sedan", -150.0, 316.0, 0, "Sedan"), ("pickup", 60.0, 321.2, 180, "Pickup"))


for step in os.environ.get("STEPS", "cars,will,clock,people,animals,control,level").split(","):
    say("STEP", step)
    try:
        globals()["step_" + step]()
    except Exception:
        unreal.log_error("MAP " + step + " stopped: " + traceback.format_exc()[-1200:])
    A.save_directory(LOGIC, True)
    json.dump(written, open(WRITTEN, "w"), indent=0)
    say("ended", step)
say("DONE")
