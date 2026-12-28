# Phase 1 farmhouse contact audit

This is a diagnostic for the first item in [URGENT FIX](../URGENT%20FIX.md). It does not close a playtest item. Run it from a fresh command-line editor, with the project root as the current directory, after Git LFS has hydrated the assets. Point UE_EDITOR at the local UnrealEditor-Cmd.exe. Close other Unreal processes first.

```powershell
$project = (Resolve-Path TheLast365.uproject).Path
$script = (Resolve-Path tools/unreal/contact_audit.py).Path
& $env:UE_EDITOR $project /Engine/Maps/Entry -NoRestoreOpenAssetTabs -NoLoadStartupPackages -NoLiveCoding "-ExecutePythonScript=$script" -unattended -nullrhi -nop4 -NoSound -NoCrashDialog -FullStdOutLogOutput
```

Require a zero exit, no errors and the contact pass marker from this run before using Saved/contact_audit.json. The command creates a temporary blank scene, places the exported farmhouse and sedan meshes on BlockAll components and probes the resulting Play In Editor world without saving the scene. It does not require generated BP_Will or Epic template content. Distances are in centimetres.

## Scope

- The wall check sweeps a 42 cm radius, 96 cm half-height capsule against an intact section of the partition at Unreal Y = 340. A clear line through the stair entrance and a hit above it distinguish a real opening from a missing partition.
- Four outside-in sweeps test both sides and ends of the parked sedan asset. Each positive probe must start outside the target and hit that exact actor. These are Visibility queries. Placed foliage collision, Pawn responses and contact with a moving vehicle require separate gameplay checks.
- The clip checks use the eleven sequences selected by step_control / BP_Will in tools/unreal/build_game.py. For each sampled bone the report records its maximum horizontal distance from the animation origin and the frame index. Pelvis drift is measured relative to its first sample. These are evaluated skeleton-space poses. An extended hand can legitimately project past a character capsule. A radius is neither a penetration depth nor proof of a collision defect.

## UE 5.9.0 results on 28 December 2026

Tested against the shared game content at 3db7e51 with engine build 61469031. This is a local 5.9 test requested by CHIXSON11, not a migration of the 5.8 project. All seven contact probes passed. The wall and header hit Y = 346 and the opening stayed clear. Relative to the sedan origin the sides hit Y = ±93.01 and the ends hit X = −240.82 and +243.82. These fixtures do not establish the profiles on placed components in the town.

| Clip | Samples | Max pelvis travel from first sample (cm) | Peak head radius (cm) | Peak hand radius (cm) |
|---|---:|---:|---:|---:|
| idle_neutral_02 | 465 | 2.62 | 2.35 | 28.31 |
| walk_neutral | 32 | 145.42 | 150.79 | 162.03 |
| run_slow_01 | 23 | 177.2 | 183.35 | 195.53 |
| run_fast_01 | 18 | 333.68 | 346.18 | 343.55 |
| crouch_still | 150 | 0.4 | 20.7 | 46.63 |
| crouch_walk | 32 | 145.42 | 169.61 | 188.71 |
| air | 40 | 0 | 9.88 | 69.24 |
| swim | 42 | 0 | 66.11 | 109.54 |
| tread | 48 | 0 | 12.97 | 70.76 |
| aim | 120 | 0.27 | 6.32 | 48.93 |
| aim_walk | 32 | 112.76 | 124.1 | 167.6 |

## Interpretation for the movement owner

The neutral walk and slow and fast running sequences have substantial horizontal travel in the evaluated poses. The pelvis peak occurs on the last sampled frame of each. Both walking variants generated from the neutral walk also carry travel. Idle and stationary aiming are useful controls. The earlier 170.8 cm live hand measurement in the 27 December log is consistent with this lead, but the measurements have different origins and cannot be subtracted.

The existing Animate function in tools/unreal/build_game.py changes a looping montage on gait changes and scales its playback speed. CharacterMovement also moves the actor. Before changing collision radii, log the capsule, mesh component, root, pelvis, hands and rifle socket in one frame during a walk into the partition. Compare the horizontal root travel in the playing clip with the component-to-capsule offset while input stays held and immediately after release. Check a sharp reversal and an aim transition. A stopped capsule plus a moving pelvis points to animation displacement. A crossing capsule needs a separate check of Pawn responses and the placed component. A hand alone crossing a wall is not proof that the body crossed it.

If displacement survives playback, compare an in-place copy of each affected gait against the original in the movement owner's sandbox. Preserve the vertical pose, stride timing and arm movement. Keep a single authority for locomotion before regenerating any shared clips. Recheck crouch walk and aim walk as well as walk, run and sprint. Do not change shared Rocketbox sources for all NPCs on this evidence.

Living animals have a different problem. step_animals explicitly gives the skeletal component NoCollision, and the step logic uses obstacle traces for its own travel. That alone cannot provide a solid Pawn barrier for Will. Coordinate any blocker with following, ragdoll and recovery, especially in the stair doorway. This audit does not test dogs or fences. Keep the urgent checklist open pending the hands-on playtest.

## Test record, 28 December 2026

The single temporary pytest contact case used the repository live harness. The first invocation resolved a relative script path under the engine binaries. The retry with an absolute path loaded the clips but returned no partition hit in a commandlet. A direct editor-world check also returned no hits on solid controls. The test now waits for a Play In Editor world. The first PIE sweep began in contact with the perpendicular wall at X = −254 cm (42 cm from the original centre). Moving its origin and endpoint from X = −212 to −200 gives initial clearance and keeps the target on the same solid section. The check also requires an impact within 3 cm of the partition face at Y = 346. Only the failed case was rerun. No authored collision was changed. Final result on UE 5.9.0 was one case passed in 57.75 seconds, 1,002 samples across 11 clips and 7 contact probes. The agent-rules consistency test and Git LFS integrity check also passed.
