# Test failure log

Newest test runs and failure post-mortems go on top.

## 2026-12-28 | UE 5.9 strikes and pivots

The live strikes case passed in 67.65 seconds. It verified rifle gating and attachment, a staged nonlethal strike, combo buffering and gait-specific pivots. Real-input running is still reported broken. See URGENT FIX.md.

## 2026-12-28 | Phil reached sprint speed while his stride stalled

The gait integer and capsule speed passed even when a single motion matcher kept the previous idle. Separate searches by gait and phase in build_motion.py. The first gameplay rerun still measured only 4.7 cm of sprint foot travel. Both the UEFN source and the visible mesh stalled, so allow a stride between loop searches and keep starts/stops/pivots independent. The direct probe then measured 43 cm of vertical left-foot travel relative to the pelvis. Keep the live body test measuring the visible foot, including after rebuilding the animation graphs.

## 2026-12-28 | Phil hovered in the crouched idle

Bip01 carries hip height. Force Root Lock pinned the crouch near standing height. Subtract only XY travel in retarget_gasp.py, retain vertical movement and verify loop closure under 1 cm. Use measured stride speeds in BP_Will.Natural. UE 5.9 Main Street replay reached gaits 1, 2, 3 and 5 at 165, 330, 570 and 125 cm/s. The stopped crouch returned to ground level in Saved/fixed_low.png. Stairs and pivots remain untested.

## 2026-12-28 | Deep dive loses the lake

A 410 cm dive exceeded the four-metre upward water trace. Phil dropped onto the lakebed, switched to walking and lost underwater rendering. Extend the upward trace to 42 m to cover the existing 40 m floor search plus body offset. Keep the downward probe at four metres. Regression check requires swimming and underwater state together below 4.5 m. UE 5.9 offscreen retest passed at 5.92 m on December 28.

## 2026-12-28 | Live retest passed in UE 5.9

The fixture kept Held enabled after forcing sprint, suppressing normal recovery input. Release Held before falling and check restored jog speed (330 cm/s) before testing the shore. controls-body-swim passed in 109 seconds.

## 2026-12-28 — controls, body and swimming in Unreal 5.9

The live controls-body-swim run passed keyboard and gamepad speed changes, crouching under sprint, jumping, 15 m fall damage, ragdoll, surface swimming and diving. Shore exit failed 9 m short at 63 cm of water depth. The swimming flag correctly cleared. The earlier test invalidated Will's runtime references by triggering editor reconstruction when setting walk speed. The fixture now uses the existing notification-free setter. Fall damage at 15 m had left 1 HP, so the high-speed damage coefficient changed from 0.11 to 0.14.

Windows reserved TCP 7953–8052. Unreal could not bind its default MCP port 8000. Setting ServerPortNumber=18365 under [/Script/ModelContextProtocol.ModelContextProtocolSettings] in Saved/Config/WindowsEditor/EditorPerProjectUserSettings.ini restored the local listener, verified on 127.0.0.1.

## 2026-12-27: mesh content reimport
Live case `mesh-cache` passed in Unreal 5.8.4: a timestamp-only FBX change was skipped, while a vertex-only change with identical triangle count and bounds reimported and moved collision from 0 to 50 cm. The first test incorrectly assumed separately launched Blender exports have identical IDs; Blender uses randomized Python hashes, so the corrected case changes only the timestamp bytes. The next run succeeded in Unreal but the harness could not see normal Python logs until `-FullStdOutLogOutput` was added; the rerun passed. Blender's randomized IDs can cause extra imports between sessions; unknown FBX formats use a full-file hash rather than risk stale geometry.

## 2026-12-27: farmhouse stair and partition collision
Live case `stairs`: first run failed (Will rose 29 cm); a wall still blocked correctly. The partition crossed the stair approach and its 2.1 m header could obstruct the capsule while climbing. Opened the partition, raised its header to 2.5 m, rebuilt and reimported the farmhouse. The rerun passed: Will rose 252 cm and the intact wall stopped him after 1 cm. This checks one route, not a full manual playtest; the header was not isolated from other factors such as shader compilation.

The importer hashes only triangle count, bounds and slots, so the raised header had identical metadata and was initially skipped. Removed this mesh's local import stamp to force reimport. `tools/unreal/build_map.py` needs a stable geometry-content digest in the export metadata and import stamp; triangle count and bounds cannot detect moved vertices.

## 2026-12-24: first self-played run of the whole game
Cases: `menu,body`, `swim,people`, `animals,cars` (scenes of `tests/play.py`, run in the real game). Result: 3 passed in 4 min 50 s.

Found and fixed in the game while building the suite:
- **Menu never appeared.** Epic's Blueprint writer drops every step that comes after a cast. Start-up moved into `Wake` and `Open`; `nest()` in `build_game.py` now refuses such a text.
- **Will stood on the lake.** Unreal gave the water its solid collision back. `use_default_collision` is now off for water.
- **Animals were grey blocks.** Their material did not compile (`PreSkinnedPosition` exists only per vertex). It now goes through a vertex interpolator.
- **White tunnel hill, striped driveway.** A changed material parent was never saved; ground textures lacked full precision.
- **Divide by zero** in Will's walking speed on the first frames.

Changed in the test because the test was wrong:
- Settings were written with a change notice, which resets the running actor.
- People were counted at the far end of Main Street; moved to the middle.
- It expected nobody turned on the morning of Day 365. The storyline says the town turns by morning, so it now checks the day before and noon.
- The shore test began in water too shallow to swim. The car test began on top of a parked car, then drove into a tree.
- The menu test left the player's settings on Low and 30 FPS. The test now puts saved game and settings back.
