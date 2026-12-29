"""Read-only UE 5.9 registry report for the Pinehollow animation handoff."""
import json
from pathlib import Path

import unreal as ue


GAME = "/Game/Pinehollow/"
SOURCE = "/Game/Characters/UEFN_Mannequin/"
MOTION = GAME + "Motion/"


def databases():
    # Match build_motion.py including the intentional shared pivot database.
    states = {"Idles": "Stand_Idles", "LowIdle": "Crouch_Idles"}
    for gait, prefix in (("Walk", "Stand_Walk_F"), ("Run", "Stand_Run_F"),
                         ("Sprint", "Stand_Sprint"), ("Low", "Crouch_Walk")):
        for phase in ("Loops", "Starts", "Stops", "Pivots"):
            base = prefix.removesuffix("_F") if phase == "Stops" else prefix
            states[gait + phase] = base + "_" + phase
    states["SprintPivots"] = states["RunPivots"]
    return states


def report():
    reg = ue.AssetRegistryHelpers.get_asset_registry()
    reg.wait_for_completion()
    options = ue.AssetRegistryDependencyOptions(
        include_hard_package_references=True, include_soft_package_references=False)
    states = databases()
    groups = {
        "world": [GAME + "Maps/Pinehollow", GAME + "People/SK_Delivery_Male_01"],
        "gameplay": [GAME + "Logic/" + n for n in
                     ("BP_Game", "BP_Control", "BP_Will", "IMC_Drive")],
        "motion": [MOTION + n for n in
                   ("IK_Delivery", "RTG_Delivery", "ABP_PH_Locomotion", "ABP_PH_Retarget")],
        "actions": [MOTION + "PH_MM_" + n for n in
                    ("Jump", "Fall_Loop", "Land", "Attack_01", "Attack_02", "Attack_03")],
        "generated_databases": [MOTION + "PSD_PH_" + s for s in sorted(set(states.values()))],
        "sample_rig": [SOURCE + "Meshes/SKM_UEFN_Mannequin", SOURCE + "Rigs/IK_UEFN_Mannequin"],
        "sample_databases": [SOURCE + "Animations/MotionMatchingData/Databases/Relaxed/PSD_Relaxed_" + s
                             for s in sorted(set(states.values()))],
    }
    found = {}
    missing = {}
    for group, names in groups.items():
        missing[group] = [n for n in names if not reg.get_assets_by_package_name(n, True)]
        found[group] = sorted(set(names) - set(missing[group]))
        ue.log(f"MOTION {group} {len(found[group])}/{len(names)}")
    # Resolve the installed roots independently of optional authoring inputs.
    pending = {n for group, names in found.items() if not group.startswith("sample_") for n in names}
    visited = set()
    unresolved = {}
    while pending:
        path = pending.pop()
        visited.add(path)
        for name in reg.get_dependencies(path, options) or []:
            dep = str(name)
            if not dep.startswith("/Game/") or dep in visited or dep in pending:
                continue
            if reg.get_assets_by_package_name(dep, True):
                pending.add(dep)
            else:
                unresolved.setdefault(dep, []).append(path)
    data = dict(engine=ue.SystemLibrary.get_engine_version(), states=states,
                found=found, missing=missing, packages=sorted(visited),
                unresolved={k: sorted(v) for k, v in unresolved.items()})
    output = Path(ue.Paths.project_saved_dir()) / "motion_handoff.json"
    output.write_text(json.dumps(data, indent=2, sort_keys=True), encoding="utf-8")
    ue.log(f"MOTION report written, {len(visited)} packages, {len(unresolved)} unresolved")


if __name__ == "__main__":
    report()
