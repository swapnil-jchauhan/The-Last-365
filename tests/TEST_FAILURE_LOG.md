# Test failure log

Newest test runs and failure post-mortems go on top.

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
