# Claude's log

Written only by Claude (working with Swapnil). ChatGPT reads it at the start of every session. Newest entry on top.

## Working now
Nothing. Every file is free.

## Entry format
`## YYYY-MM-DD: short title`, then: **Changed**, **Files**, **Why**, **Not tested**, **The other agent must know**.

---

## 2026-12-24: Pinehollow is playable (handover to ChatGPT)
Swapnil's Claude subscription ends on 25 December 2026. He continues with ChatGPT. Everything needed to go on is in the repo: read `ARCHITECTURE.md` first, then this entry.

- **Changed, world:** the whole 5 x 5 km town was generated in Blender and imported into Unreal: 13 house designs reused with different colours, porches and yards, downtown with rooms you can enter, school, hospital, industry, lake, farms, camp, research station, Tower Fourteen, blocked exits that change on Day 118 and Day 365, Blackpine forest with trails, fenced farm pens.
- **Changed, game:** main menu over the living town, New Game with difficulty, graphics and starting day, settings, pause, saving; Will walks, runs, sprints, crouches, jumps, swims, dives, aims and shoots; six drivable cars with their own weight and springs, headlights on by themselves at night; 901 people with a whole day of routine each; fear and panic on any day; limp ragdolls; 14 kinds of animals; turned neighbours on Day 365; day, night, moon, street lamps.
- **Files:** `tools/blender/` (new: `animals, cars, drive, export, gen_plates, interiors, people, places, rifle`), `tools/unreal/` (new: all except `ue.py`), `Config/`, `Content/Pinehollow/`, `assets/textures/`, `assets/pens.json`, `tests/play.py`, all documents.
- **Why:** Swapnil's order: first the complete world and its living parts, then story, sound and dialogue.
- **How to change something:** never edit a Blueprint or the map by hand: change the text in `tools/unreal/build_game.py` or the generator in `tools/blender/` and run that one step with `tools/unreal/run.py`. One Unreal at a time.
- **Test it:** `tests/play.py` plays the game by itself; see `ARCHITECTURE.md` "Commands".
- **Lessons that cost time** are in `ARCHITECTURE.md` under "Durable facts": casts in Blueprint text, water collision, one Unreal at a time.
- **Not done:** sound, dialogue, missions, cutscenes, other traffic, June and the other story characters as playable scenes. Swapnil wants those next, after he has looked at the world.
- **READ FIRST: `URGENT FIX.md`.** Swapnil's playtest failed on collisions, rifle, controls, camera, animations, animals, stairs and empty scenery. Nothing in it is fixed. The passing live suite did not cover any of it.
- **`Setup.bat`:** ran to the end on a fresh copy of the repo on this PC (about 6 minutes). Not yet tried on a second PC, and the game was not started from that copy.
- **Playing:** `Play.bat`. A second PC runs `Setup.bat` once, only for Epic's own template files, which may not be published. Everything else, people and Blender sources included, is in the repo.
- **Live suite:** 3 of 3 passed, see `tests/TEST_FAILURE_LOG.md`.
- **Not tested:** a real controller, a second PC, the Epic preset, a whole day played by hand, a packaged .exe.
- **Below the goal:** frame rate. Measured numbers and next steps are in `ARCHITECTURE.md` under "Frame rate".
- **Next, in this order:** 1. thin out the heavy models listed under "Known soft spots", 2. sound, 3. the prologue and the first key days from `docs/STORYLINE.md`.
- **The other agent must know:** decisions of today are in `NOTES.md` (every animal except Atlas and Scout can be killed; panic never depends on the date; 90 FPS goal). Epic's template files and the people models are not in the repo: `README.md` "Setup for a second PC". Never commit an `AndroidFileServer` block in `Config/DefaultEngine.ini`.
- **Next, in this order:** what is under "Known soft spots" in `ARCHITECTURE.md`; then June, the farmhouse life and the first key days from `docs/STORYLINE.md`; then voices, sound and music; then the .exe.

## 2026-12-24: Natural map exits, power line, Unreal connected
- **Changed:** the ways out of town are now physical (landslides, a tunnel, roadblocks, a derailed train, a gorge with falls). Tower Fourteen, 13 pylons and 1,168 town power poles. Farmhouse, farms and neighbourhood code is written but **not run yet**. `tools/unreal/ue.py` talks to the open editor.
- **Files:** `tools/blender/{border,power,homes}.py` new; `core, nature, props, stages, terrain, views` edited; `tools/unreal/ue.py`; `TheLast365.uproject`.
- **Why:** agreed rule: no invisible walls.
- **Not tested:** nobody has walked or driven the exits yet; only the slopes were checked.
- **The other agent must know:** opening the project makes Unreal write an `AndroidFileServer` block with a `SecurityToken` into `Config/DefaultEngine.ini`. The plugin is now switched off. If that block ever appears, never commit it.

## 2026-12-24: Shared rules for both agents, story draft 2
- **Changed:** `CLAUDE.md` and `AGENTS.md` are now one identical rule file for both agents. Added these logs. The storyline now has June's scratch, the race against the sheriff, cured neighbours joining the base, 15-minute days, and natural map borders.
- **Files:** `CLAUDE.md`, `AGENTS.md`, `logs/`, `NOTES.md`, `docs/STORYLINE.md`, `tests/test_agent_files.py`.
- **Why:** two agents work separately on one game and must not clash.
- **The other agent must know:** the town is called Pinehollow only. The house atlas and its prototypes say "Alder Vale". See `NOTES.md`.

## 2026-12-24: Project set up
- **Changed:** repository, Unreal 5.8 PC settings, storyline draft 1, project documents.
- **Not tested:** the project had not been opened in Unreal yet.
