# ChatGPT's log

Written only by ChatGPT (working with CHIXSON11). Claude reads it at the start of every session. Newest entry on top.

## Working now
Investigating parked-vehicle collision and Unreal map import. Files potentially affected: `tools/unreal/build_map.py`, `Content/Pinehollow/`, `assets/export/`, `tests/`, and this log.

## 2026-12-27: farmhouse stairs and sandbox investigation
**Changed:** Opened the partition at the farmhouse staircase and raised its header to provide walking clearance. Rebuilt and reimported the farmhouse mesh. One live case passed: the player climbed 252 cm and a neighboring wall still blocked him.

**Files:** `tools/blender/homes.py`, `assets/Pinehollow.blend`, farmhouse FBX and export metadata, `Content/Pinehollow/Meshes/Will_Farmhouse_001.uasset`, `tests/TEST_FAILURE_LOG.md`.

**Why:** The original wall crossed the staircase. A 2.1 m header over the first step could obstruct the standing capsule; the first live run stopped early. The full sandbox overhaul remains unfinished.

**Not tested:** No 15-minute hands-on playtest, animation review, full-world collision, audio, driving or performance validation. Urgent issues remain open. Sketchfab returned 504 in Chrome; the configured Blender asset-library path does not exist. Freesound original downloads required login; Pixabay's audio CDN closed the connection. No replacement models or sounds were imported.

**The other agent must know:** `tools/unreal/build_map.py` hashes only triangle count, bounds and material slots, missing vertex-only changes. Add a stable geometry-content digest in Blender's export metadata and use it in the import stamp; until then remove the affected mesh's entry from `assets/export/imported.json` before reimporting. Human and animal animation blueprints in `tools/unreal/build_game.py` are single-slot clip playback, not locomotion Blend Spaces; people/animals have collision disabled and tested parked sedans lack collision. Use licensed rigged assets, animation graphs, collision and Chaos; visually validate each change before marking it fixed. The existing human meshes are Rocketbox, not MetaHuman. Rifle, controls, combat, ragdolls, subtitles and environmental audio remain to be addressed.

## Entry format
`## YYYY-MM-DD: short title`, then: **Changed**, **Files**, **Why**, **Not tested**, **The other agent must know**.

---

