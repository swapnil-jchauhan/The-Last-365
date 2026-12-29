"""UE 5.9 local bootstrap. Never reimport the shared FBX or edit existing vehicles."""
import json
import os
from pathlib import Path

import unreal

ROOT = str(Path(__file__).resolve().parents[2])
B = unreal.BlueprintToolset
OUT = os.path.join(ROOT, "assets", "export")
GAME = "/Game/Pinehollow"
CARS, PEOPLE, LOGIC, MAT, BEAST = GAME + "/Cars", GAME + "/People", GAME + "/Logic", GAME + "/Materials", GAME + "/Animals"
A = unreal.EditorAssetLibrary
TOOLS = unreal.AssetToolsHelpers.get_asset_tools()
SUB = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
SL = unreal.SubobjectDataBlueprintFunctionLibrary


def put(o, **kw):
    for k, v in kw.items():
        o.set_editor_property(k, v)
    return o


def parts(bp):
    """{component name: template object} of a Blueprint."""
    out = {}
    for h in SUB.k2_gather_subobject_data_for_blueprint(bp):
        d = SUB.k2_find_subobject_data_from_handle(h)
        o = SL.get_object_for_blueprint(d, bp)
        if o:
            out[str(SL.get_variable_name(d))] = o
    return out


def cdo(bp):
    return unreal.get_default_object(bp.generated_class())



def copy(src, dst):
    if A.does_asset_exist(dst):
        raise RuntimeError("Refusing to replace " + dst)
    result = A.duplicate_asset(src, dst)
    if not result:
        raise RuntimeError("Cannot duplicate " + src)
    return result


def finish(bp):
    B.compile_blueprint(bp)
    if bp.get_editor_property("status") != unreal.BlueprintStatus.BS_UP_TO_DATE:
        raise RuntimeError("Compile failed " + bp.get_path_name())
    if not A.save_loaded_asset(bp, False):
        raise RuntimeError("Save failed " + bp.get_path_name())
    unreal.log("PH59 saved " + bp.get_path_name())


# Wheel and suspension tuning from build_game.step_cars, using published meshes.
FEEL = dict(family=(1780, 265, 5600, 14, 170, .035, 2.4, "FRONT_WHEEL_DRIVE", 25), sedan=(1420, 225, 6000, 11, 165, .06, 2.6, "FRONT_WHEEL_DRIVE", 17), suv=(2100, 330, 5400, 17, 180, .025, 2.3, "ALL_WHEEL_DRIVE", 33),
            pickup=(2150, 345, 5000, 17, 195, .025, 2.2, "REAR_WHEEL_DRIVE", 30), utility=(3200, 470, 4400, 16, 290, .03, 2.1, "REAR_WHEEL_DRIVE", 42), police=(1700, 400, 6400, 10, 215, .12, 2.9, "ALL_WHEEL_DRIVE", 12))


def step_cars():
    data = json.load(open(os.path.join(OUT, "drive", "cars.json")))
    src = "/Game/VehicleTemplate/Blueprints/SportsCar/"
    for nm, c in data["cars"].items():
        if A.does_asset_exist(f"{CARS}/BP_{nm}"):
            continue
        body = A.load_asset(f"{CARS}/SKM_{nm}")
        wheel = A.load_asset(f"{CARS}/SM_Wheel_{nm}")
        if not body or not wheel:
            raise RuntimeError("Missing vehicle mesh for " + nm)
        mass, torque, revs, travel, spring, bar, grip, drive, high = FEEL[nm]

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


def sandbox():
    folder = "/Game/tmp/PH59/Walk"
    src = "/Game/ThirdPerson/Blueprints/"
    if A.does_asset_exist(folder + "/BP_Explore"):
        return
    mesh = A.load_asset(PEOPLE + "/SK_Delivery_Male_01")
    factory = put(unreal.AnimBlueprintFactory(), target_skeleton=mesh.skeleton,
                  parent_class=unreal.AnimInstance.static_class())
    anim = TOOLS.create_asset("ABP_Explore", folder, unreal.AnimBlueprint, factory)
    B.add_variable(anim, "Gait", "int")
    B.compile_blueprint(anim)
    clips = ["idle_neutral_02", "walk_neutral", "run_slow_01", "run_fast_01", "air", "crouch_still", "crouch_walk"]
    nodes = []
    pins = []
    for i, name in enumerate(clips):
        seq = A.load_asset(PEOPLE + "/A_m_" + name)
        nodes.append(f'(bind S{i} (`SequencePlayer` :`Sequence` "{seq.get_path_name()}" :`bLoopAnimation` true))')
        pins.append(f':`BlendPose_{i}` S{i}')
    graph = "(animgraph `AnimGraph` " + " ".join(nodes) + """
        (bind Body (`BlendListByInt` :`ActiveChildIndex` (`PropertyAccess|Gait`) """ + " ".join(pins) + """))
        (bind Output (`Root` :`Result` Body)))"""
    update = """(event `self.BlueprintUpdateAnimation`
      (params (DeltaTimeX :type "Float (single-precision)"))
      (bind pawn (`self.TryGetPawnOwner` self))
      (if (`KismetSystemLibrary.IsValid` pawn)
        (bind speed (`KismetMathLibrary.VSizeXY` (`Actor.GetVelocity` pawn)))
        (bind walk (select `bool` (> speed 10.0) :`false` 0 :`true` 1))
        (bind run (select `bool` (> speed 200.0) :`false` walk :`true` 2))
        (bind sprint (select `bool` (> speed 470.0) :`false` run :`true` 3))
        (bind owner (cast `Character` pawn))
        (bind low (select `bool` (> speed 10.0) :`false` 5 :`true` 6))
        (bind ground (select `bool` (`Character.bIsCrouched` owner) :`false` sprint :`true` low))
        (set `self.Gait` (select `bool` (`NavMovementComponent.IsFalling` (`Pawn.GetMovementComponent` pawn)) :`false` ground :`true` 4))))"""
    for tool, code, scope in [(unreal.AnimBlueprintDslToolset, graph, ""),
                              (unreal.BlueprintDslToolset, update, "EventGraph")]:
        result = unreal.get_default_object(tool).call_method("Write", (anim.get_path_name(), code, scope))
        if not result.get_editor_property("dsl"):
            raise RuntimeError(str(result))
        B.compile_blueprint(anim)
    finish(anim)
    player = copy(src + "BP_ThirdPersonCharacter", folder + "/BP_Explorer")
    write = unreal.get_default_object(unreal.BlueprintDslToolset)
    controls = """(event `self.ReceiveTick`
      (params (DeltaSeconds :type "Float (single-precision)"))
      (bind pc (`GameplayStatics.GetPlayerController` 0))
      (if (`KismetSystemLibrary.IsValid` pc)
        (bind fast (or (`PlayerController.IsInputKeyDown` pc "LeftShift") (`PlayerController.IsInputKeyDown` pc "Gamepad_LeftThumbstick")))
        (bind stride (select `bool` (`PlayerController.IsInputKeyDown` pc "LeftAlt") :`true` 165.0 :`false` 330.0))
        (set `CharacterMovementComponent.MaxWalkSpeed` (`self.CharacterMovement`) (select `bool` fast :`true` 570.0 :`false` stride))
        (if (or (`PlayerController.IsInputKeyDown` pc "C") (or (`PlayerController.IsInputKeyDown` pc "LeftControl") (`PlayerController.IsInputKeyDown` pc "Gamepad_FaceButton_Right")))
          (`self.Crouch` self)
          (else (`self.UnCrouch` self)))))"""
    result = write.call_method("Write", (player.get_path_name(), controls, "EventGraph"))
    if result.get_editor_property("entry_fallbacks"):
        raise RuntimeError(str(result))
    B.compile_blueprint(player)
    d = cdo(player)
    put(d.mesh, skeletal_mesh_asset=mesh, animation_mode=unreal.AnimationMode.ANIMATION_BLUEPRINT,
        anim_class=anim.generated_class(), relative_location=unreal.Vector(0, 0, -96),
        relative_rotation=unreal.Rotator(yaw=-90), relative_scale3d=unreal.Vector(1, 1, 1))
    put(d.character_movement, max_walk_speed=330.0, max_acceleration=1800.0,
        enable_physics_interaction=False, max_walk_speed_crouched=125.0,
        braking_deceleration_walking=2000.0, jump_z_velocity=430.0)
    nav = d.character_movement.get_editor_property("nav_agent_props")
    nav.set_editor_property("can_crouch", True)
    d.character_movement.set_editor_property("nav_agent_props", nav)
    put(parts(player)["CameraBoom"], target_arm_length=300.0, socket_offset=unreal.Vector(0, 42, 52))
    finish(player)
    mode = copy(src + "BP_ThirdPersonGameMode", folder + "/BP_Explore")
    put(cdo(mode), default_pawn_class=player.generated_class(),
        player_controller_class=A.load_asset(src + "BP_ThirdPersonPlayerController").generated_class())
    finish(mode)


def motion_player():
    """Bind the generated motion graphs to a new exploration pawn only."""
    folder = "/Game/tmp/PH59/Motion"
    if A.does_asset_exist(folder + "/BP_Explore"):
        return
    base = GAME + "/Motion/"
    source = A.load_asset("/Game/Characters/UEFN_Mannequin/Meshes/SKM_UEFN_Mannequin")
    locomotion = A.load_asset(base + "ABP_PH_Locomotion")
    transfer = A.load_asset(base + "ABP_PH_Retarget")
    jump = A.load_asset(base + "PH_MM_Jump")
    land = A.load_asset(base + "PH_MM_Land")
    if not all((source, locomotion, transfer, jump, land)):
        raise RuntimeError("Missing motion assets. See docs/MOTION_HANDOFF.md")
    player = copy("/Game/tmp/PH59/Walk/BP_Explorer", folder + "/BP_Explorer")
    root = SUB.k2_gather_subobject_data_for_blueprint(player)[0]
    handle, reason = SUB.add_new_subobject(unreal.AddNewSubobjectParams(
        parent_handle=root, new_class=unreal.SkeletalMeshComponent, blueprint_context=player))
    if not SUB.rename_subobject(handle, "MotionSource"):
        raise RuntimeError(str(reason))
    for name in ("JumpClip", "LandClip"):
        B.add_object_variable(player, name, unreal.AnimSequenceBase.static_class())
    B.compile_blueprint(player)
    hidden = parts(player)["MotionSource"]
    put(hidden, skeletal_mesh_asset=source, anim_class=locomotion.generated_class(),
        animation_mode=unreal.AnimationMode.ANIMATION_BLUEPRINT,
        relative_location=unreal.Vector(0, 0, 0), relative_rotation=unreal.Rotator(yaw=-90),
        hidden_in_game=True, cast_shadow=False,
        visibility_based_anim_tick_option=unreal.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES)
    hidden.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
    B.compile_blueprint(player)
    # Native writes upsert these events, keeping the base template input graph.
    events = """(event `self.ReceiveBeginPlay`
      (`SceneComponent.K2_AttachToComponent` (`self.Mesh`) (`self.MotionSource`) "None" "KeepWorld" "KeepWorld" "KeepWorld" false))
    (event `self.OnJumped`
      (`AnimInstance.PlaySlotAnimationAsDynamicMontage` (`SkeletalMeshComponent.GetAnimInstance` (`self.Mesh`)) (`self.JumpClip`) "DefaultSlot" 0.1 0.14 1.0 1 -1.0 0.0))
    (event `self.OnLanded`
      (params (Hit))
      (`AnimInstance.PlaySlotAnimationAsDynamicMontage` (`SkeletalMeshComponent.GetAnimInstance` (`self.Mesh`)) (`self.LandClip`) "DefaultSlot" 0.1 0.14 1.0 1 -1.0 0.0))"""
    writer = unreal.get_default_object(unreal.BlueprintDslToolset)
    result = writer.call_method("Write", (player.get_path_name(), events, "EventGraph"))
    if result.get_editor_property("entry_fallbacks"):
        raise RuntimeError(str(result))
    B.compile_blueprint(player)
    d = cdo(player)
    put(d, JumpClip=jump, LandClip=land)
    d.mesh.modify()
    put(d.mesh, anim_class=transfer.generated_class())
    finish(player)
    mode = copy("/Game/tmp/PH59/Walk/BP_Explore", folder + "/BP_Explore")
    put(cdo(mode), default_pawn_class=player.generated_class())
    finish(mode)



if __name__ == "__main__":
    step_cars()
    sandbox()
    if "-PHMotion" in unreal.SystemLibrary.get_command_line():
        motion_player()
    unreal.log("PH59 COMPLETE")
