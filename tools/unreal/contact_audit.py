"""Read-only Phase 1 diagnostics. Run via -executepythonscript in a fresh editor process."""
import json
import math
from pathlib import Path

import unreal as u

ROOT = Path(__file__).resolve().parents[2]
REPORT = ROOT / "Saved" / "contact_audit.json"
CLIPS = ("idle_neutral_02", "walk_neutral", "run_slow_01", "run_fast_01",
         "crouch_still", "crouch_walk", "air", "swim", "tread", "aim", "aim_walk")
BONES = ("Pelvis", "Head", "L-Hand", "R-Hand", "L-Foot", "R-Foot")


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def measure(clip):
    """World in AnimPose means skeleton space, before any actor/montage transform."""
    anim = u.load_asset("/Game/Pinehollow/People/A_m_" + clip)
    require(isinstance(anim, u.AnimSequence), "Missing animation " + clip)
    count = u.AnimationLibrary.get_num_frames(anim)
    require(count > 1, "Empty sequence " + clip)
    opt = u.AnimPoseEvaluationOptions()
    api = u.AnimPoseExtensions
    peaks = {bone: (-1, 0) for bone in BONES}
    drift = 0
    for i in range(count):
        pose = api.get_anim_pose_at_frame(anim, i, opt)
        if i == 0:
            names = set(map(str, api.get_bone_names(pose)))
            missing = {"Bip01-" + b for b in BONES} - names
            require(not missing, f"{clip} missing {missing}")
        for bone in BONES:
            pos = api.get_bone_pose(pose, "Bip01-" + bone, u.AnimPoseSpaces.WORLD).translation
            radius = math.hypot(pos.x, pos.y)
            require(math.isfinite(radius), f"Invalid pose {clip} {bone} {i}")
            if radius > peaks[bone][0]:
                peaks[bone] = (radius, i)
            if bone == "Pelvis":
                if i == 0:
                    start = (pos.x, pos.y)
                drift = max(drift, math.hypot(pos.x - start[0], pos.y - start[1]))
    return dict(samples=count, pelvis_from_first_cm=round(drift, 2),
                peak_xy_cm={k: round(v[0], 2) for k, v in peaks.items()},
                peak_frame={k: v[1] for k, v in peaks.items()})


def prepare():
    """Leave the authored map, packages, actor profiles and saves untouched."""
    world = u.EditorLoadingAndSavingUtils.new_blank_map(False)
    actors = u.get_editor_subsystem(u.EditorActorSubsystem)
    V = u.Vector

    def fixture(name, x):
        mesh = u.load_asset("/Game/Pinehollow/Meshes/" + name)
        require(isinstance(mesh, u.StaticMesh), "Missing fixture " + name)
        actor = actors.spawn_actor_from_class(u.StaticMeshActor, V(x, 0, 0))
        component = actor.static_mesh_component
        actor.set_editor_property("tags", [name])
        component.set_static_mesh(mesh)
        component.set_collision_profile_name("BlockAll")
        u.log(f"CONTACT {name} {actor.get_actor_bounds(True)}")
        return actor

    fixture("Will_Farmhouse_001", 0)
    fixture("V_sedan_001", 2500)
    return world


def contacts(world):
    V = u.Vector
    home, = u.GameplayStatics.get_all_actors_with_tag(world, "Will_Farmhouse_001")
    sedan, = u.GameplayStatics.get_all_actors_with_tag(world, "V_sedan_001")
    args = (u.TraceTypeQuery.ECC_VISIBILITY, False, [], u.DrawDebugTrace.NONE, True)
    results = {}

    def trace(label, target, start, end, capsule=True):
        if capsule:
            hit = u.SystemLibrary.capsule_trace_single(world, start, end, 42, 96, *args)
        else:
            hit = u.SystemLibrary.line_trace_single(world, start, end, *args)
        result = hit.to_tuple() if hit else None
        if target is None:
            require(not result or not result[0], label + " obstructed")
            results[label] = "clear"
        else:
            require(result and result[0] and not result[1] and result[9] == target,
                    f"{label}: missed intended surface or started overlapping, {result}")
            results[label] = [round(a, 2) for a in (result[5].x, result[5].y, result[5].z)]

    # Authored y=-3.4 metres maps to +340 cm. Probe above the floor and below the lintel.
    # Keep the 42 cm sweep away from the perpendicular return at x=-254.
    trace("partition", home, V(-200, 438, 177), V(-200, 284, 177))
    require(abs(results["partition"][1] - 346) < 3, "Unexpected wall contact")
    trace("stair_opening", None, V(113, 438, 208), V(113, 310, 208), False)
    trace("wall_above_opening", home, V(113, 438, 340), V(113, 310, 340), False)
    for sign in (-1, 1):
        trace(f"sedan_side_{sign}", sedan, V(2500, sign*320, 100), V(2500, 0, 100))
        trace(f"sedan_end_{sign}", sedan, V(2500+sign*420, 0, 100), V(2500, 0, 100))
    return results


def main():
    require(u.SystemLibrary.is_unattended() if hasattr(u.SystemLibrary, "is_unattended")
            else "-unattended" in u.SystemLibrary.get_command_line().lower(), "Unattended test only")
    require("-executepythonscript" in u.SystemLibrary.get_command_line().lower(), "Use a fresh editor")
    clips = {name: measure(name) for name in CLIPS}
    u.log("CONTACT clips " + str(len(clips)))
    prepare()
    level = u.get_editor_subsystem(u.LevelEditorSubsystem)
    editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
    keep = u.EditorPythonScripting
    keep.set_keep_python_script_alive(True)
    level.editor_request_begin_play()

    def run():
        try:
            for _ in range(900):
                if level.is_in_play_in_editor() and editor.get_game_world():
                    break
                yield
            else:
                raise RuntimeError("PIE failed to start")
            for _ in range(90):
                yield
            save(clips, editor.get_game_world())
        except Exception:
            import traceback
            u.log_error(traceback.format_exc())
        finally:
            if level.is_in_play_in_editor():
                level.editor_request_end_play()
            while level.is_in_play_in_editor():
                yield
            for _ in range(30):
                yield
            u.unregister_slate_post_tick_callback(handle)
            keep.set_keep_python_script_alive(False)

    job = run()

    def tick(dt):
        if not job.gi_running:
            next(job, None)

    handle = u.register_slate_post_tick_callback(tick)


def save(clips, world):
    probes = contacts(world)
    u.log("CONTACT editor verified")
    report = dict(engine=u.SystemLibrary.get_engine_version(), clips=clips,
                  visibility_hits_cm=probes, capsule_radius_cm=42, capsule_half_height_cm=96)
    REPORT.parent.mkdir(exist_ok=True)
    REPORT.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    u.log(f"CONTACT PASS {len(clips)} clips {len(probes)} probes")


if __name__ == "__main__":
    main()
