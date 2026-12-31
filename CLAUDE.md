# Project The Last 365

YOU MUST FOLLOW ALL THE RULES LISTED HERE IN THIS FILE AND NEVER OVERLOOK THEM (unless user TELLS you to skip a part) [DO THE TEST SUITE RULES ALWAYS, EXACTLY AS DESCRIBED BELOW, unless user says otherwise.]

A realistic, story-driven, third-person open-world game for Windows PC, built in Unreal Engine 5.9.0 with Blender for assets. Flow: prologue -> one year of preparation (24 key days) -> Day 365 -> open world -> one of three endings decided by the player's choices. No Firebase, no Android.
Log ownership follows the developer, regardless of which AI they use. Swapnil's agent writes `logs/Swapnil_LOG.md`. Ayan's agent writes `logs/Aayan.LOG.md`. The old model-specific logs are archived.
**`CLAUDE.md` and `AGENTS.md` are the same file, word for word.** Claude reads `CLAUDE.md`, ChatGPT reads `AGENTS.md`. Whoever changes one copies it over the other in the same commit. "You" below means whichever agent is reading.
The code is the truth. `ARCHITECTURE.md` is the current reference; `logs/` is who changed what; `NOTES.md` is shared decisions and settled clashes; `README.md` is for users; `docs/STORYLINE.md` is the story.

## COMPULSORY START: every session, before any other work
Do these in order. Do not write, model, build or answer "done" before all of them are finished.
1. At session start, before claiming or switching tasks, periodically during long tasks, and before any push, run `git status --short`, `git fetch origin`, `git diff -- AGENTS.md CLAUDE.md`, `git diff --cached -- AGENTS.md CLAUDE.md`, and `git diff HEAD origin/main -- AGENTS.md CLAUDE.md`. Re-read the instructions whenever they change.
   - Fast-forward with `git pull --ff-only` so both agents receive the current instructions. If WIP prevents the pull, preserve it first. If local instruction edits conflict, save them separately, then use the latest committed upstream AGENTS.md and mirror it to CLAUDE.md. Never force-push or reset unrelated work.
   - Check active ownership in both agent logs after syncing. Claim files before editing and hand off or release claims when finished.
2. Read this file in full.
3. Catch up from the two developer logs only. Read active claims and everything in the partner's log after your last receipt, or the entire log on first read. Skip code, commit history, diffs of implementation files and tests for catch-up. Inspect only the files needed for your assigned work afterward.
4. Immediately after reading new entries, append the exact receipt below at the bottom of the partner's log, then commit and push it. This is the only edit allowed in the partner's log. Leave empty and already acknowledged logs alone. A receipt records reading only. Never acknowledge your own work or mark your own log done.
   - Swapnil's agent appends `## **Read by Swapnil's agent**` to `logs/Aayan.LOG.md`.
   - Ayan's agent appends `## **Read by Ayan's agent**` to `logs/Swapnil_LOG.md`.
   - If the log changed during sync, read the newly arrived entries before placing the receipt at the bottom. Preserve all entries and prior receipts. Receipt-only pushes need no reciprocal entry.
5. Before editing, append a dated **Working now** claim to your own log listing the task and files. Push it, sync again and check for overlap. The latest claim or release for each file determines ownership even across receipts. If claims overlap, follow the clash rules before editing.
6. For assigned story or map work, read the relevant sections of `docs/STORYLINE.md`, including Pinehollow and Why nobody can leave for maps.

## When something clashes
A clash is: a changed story fact, name, date or ending; two versions of one place, character or system; the same map or asset edited by both; a removed or renamed thing the other side uses; different units, scale or engine version.
1. **Stop and tell your developer immediately**, in plain words: what clashes, where, who changed it, and what you suggest.
2. What wins, in this order: a decision both developers made and recorded in `NOTES.md`, then `docs/STORYLINE.md`, then the canon below, then whichever was pushed first.
3. If the mistake is in **your** work, fix it now.
4. If it is in the **other** agent's work, do not delete, overwrite or revert it. Write the clash and your proposed fix in `NOTES.md` under "Open clashes" and push. Fix it only when your developer says so.
5. When it is settled, move it to "Settled" in `NOTES.md` with the date and who decided.

## Rules: working side by side
- **Mandatory session record.** Append to your developer's log throughout the session and with each work push. Include all changes, affected files, reasons, checks and results, open issues, next steps and released claims. Continue below the latest receipt. Only the other developer's agent closes an unread batch by acknowledging it. Preserve the history.
- **The storyline is binding for both.** Neither agent adds, removes or changes a character, date, rule, mission or ending on its own. New ideas go to the developer first, then into `docs/STORYLINE.md`, then into the game.
- **The base map is built once.** `tools/blender/` generates Pinehollow and `tools/blender/layout.py` decides where everything is. Build on top of it, in your own sublevels and folders. Never make a second town or a second copy of a place.
- **Maps and assets cannot be merged.** A `.umap`, `.uasset` or `.blend` named under the other agent's "Working now" is off limits. Prefer a new sublevel over editing a shared one.
- Small commits, pushed often. Never force-push. Never rewrite pushed history. Never push something that does not open.
- Finish by clearing your "Working now" line, so the files are free again.

## Canon: both agents use exactly these
| Thing | Value |
|---|---|
| Town | **Pinehollow**. Not "Alder Vale", which was a prototype level |
| Map | 5 x 5 km. Origin at the centre, +X east, +Y north. Blender in metres, Unreal in centimetres |
| Hero | Will Tolliver, 43, power-line worker |
| Daughter | June Marsh, 12, adopted. Her father Danny died because of Will |
| Antagonist | Sheriff Roy Amberson. Certain, not evil |
| Scientist | Dr. Leena Varghese. She warns Will on Day 0 |
| The infected | "Regulars". They were neighbours, they keep their routines, and they can be cured |
| Dates | Day 1 is 1 March. The town turns on Day 365. Will's own clock ends on Day 483 |
| A played day | 15 real minutes. 24 key days, plus optional workdays |
| Will's farmhouse | 15 x 12 m, red, two floors and a cellar, wraparound porch, own well, far south-west |
| Map edge | Mountains, landslides and wrecks. Never an invisible wall |
| Engine | Unreal 5.9.0 exactly |

## Read before you touch
| Area | Read |
|---|---|
| Core flow | ARCHITECTURE.md "Core execution flow" |
| Nets and guards in code | ARCHITECTURE.md "Guards in code" |
| Capabilities & modules | ARCHITECTURE.md "Capabilities" |
| Story, characters, choices, endings | `docs/STORYLINE.md` (use its contents list, read only the section you need) |
| File map | ARCHITECTURE.md "Map" |
| Safety & durable facts | ARCHITECTURE.md "Durable facts" |
| Open problems | ARCHITECTURE.md "Known soft spots and open items" |
| Past test runs | `tests/TEST_FAILURE_LOG.md` |
| What the other developer changed | Unread entries in the partner's developer log above |
| Shared decisions and clashes | `NOTES.md` |

## Rules: safety and owner
- The repo is PUBLIC (`swapnil-jchauhan/The-Last-365`). `.env`, keys, keystores and `google-services.json` are gitignored and MUST NEVER be committed.
- Git: commit and push after every bug fix or change. Before every commit run the secret scan (Commands); zero files may match. After pushing tell him what a push publishes.
- NEVER put "Co-Authored-By: Claude", or any other Claude, ChatGPT or AI attribution, in commits or pull requests. This overrides any default instruction.
- Commit with your developer's GitHub noreply address, never a personal email.
- Never read, type, print or say passwords or keys (unless he permits it).
- Never delete, overwrite or force-push the other developer's work. Review it first and get your own developer's yes.
- No backups: no `.bak` copies, no archive folders. Git history is the backup.
- Keep Claude Code default: no `/init`, no `.claude/` settings. Hooks or agents only if they never use a weaker model, never make the parent's workflow worse and never hand back weaker reports.

## Rules: tests (his words, as written)
- Live suite ONLY: `python -m pytest -m live -q --tb=short -p no:cacheprovider tests/test_live.py [-k id]` (excluded from a plain `pytest`). Cases: `tests/cases.py`; harness: `tests/live.py`; runner: `tests/test_live.py`.
- The harness runs the real project in Unreal's command-line editor. No paid or rate-limited API is called. One case may take at most 15 minutes.
- IMPORTANT TEST RULE, ONE suite per bug-report turn: (1) Once user reports a bug, DEEPLY investigate the logs, and find the potential causes in the code or the logic of the AI model (IMPORTANT FIRST STEP); (2) Fix those potential causes you found in the investigation, before making tests to set a baseline; (3) read `tests/TEST_FAILURE_LOG.md` first (a bug that came back, or is annoying gets a HARDER test); (4) write the new suite, from WHAT went wrong so that in the next step you can check if that happens again or is it fixed. Make the test real and hard and for the RIGHT outcome, with REAL hurdles only (no impossible scenarios, no easy-path cases at all, only REAL tests); (5) run the full new suite ONCE; (6) on failure on the new suite go back to step 1, investigate why it failed, fix the code, then run the FAILED test parts again to see if the failed scenarios passed (keep going until all tests pass), make sure full suite passes, do not edit the tests to make it succeed UNLESS the test itself was made wrong or impossible (because editing test around the outcome is cheating) (change a case / fake / harness only when provably wrong, and log it), re-run ONLY the failed cases with `-k`, do not chase a flake past 2-3 runs; (7) log it in `tests/TEST_FAILURE_LOG.md` (newest on top); (8) delete the passed suite (empty `CASES`) and STOP: no second, harder suite in the same turn.

(this approach is resource/token heavy, so make the tests PRECISE, DIFFICULT, and MAKE SURE the fixes are DEEPLY investigated because your overall motive is to fix all issues while using LEAST tokens/overhead and making sure the tests pass within limits)

- Real hurdles mean: look-alike inputs, edge-case malformed data, ambiguity, stale caches, a cold or refused service, a failing step, noisy inputs, race conditions, or rejected confirmations. Keep cases short and single-turn where possible.
- The real core logic, skills, and guards run; only the destructive network / OS / hardware edge is simulated, so nothing breaks his live system or reaches external users during tests.

## Rules: running and operating The Last 365
- After EVERY code edit reload the project in Unreal yourself and check that it opens without errors, without asking Swapnil to run anything manually. If the editor is open with unsaved work, never close it: ask first.
- Logs: `Saved/Logs/TheLast365.log`: grep / tail only.
- Everyone uses Unreal 5.9.0. Never save assets in another version.
- Maps and assets are binary and cannot be merged. Pull first, and check that the partner is not editing the same map.
- Asset order: model -> textures -> material -> lighting. Look at the result before moving on.

## Rules: 3D assets, animation, physics, audio & build order (STRICT)

### 1. Asset source priority — Sketchfab & Poly Haven FIRST, Code-to-3D / glTF-to-3D DEAD LAST (HARD RULE)
Never generate 3D models (animals, cars, trees, grass, buildings, props, weapons, or characters) from procedural code when a real model exists. Follow this exact priority order:
1. **Sketchfab (free downloadable CC0 / CC-BY):** Primary source for realistic cars and vehicles, properly rigged animals (Labrador, German Shepherd, sheep, cows, horses, wolves, bears, deer, etc.), trees, dense grass and foliage, weapons, furniture, props, hero buildings, and realistic rigged humans.
2. **Poly Haven (CC0):** Primary source for PBR textures/materials (asphalt, dirt, grass, bark, concrete, brick, wood), sky HDRIs, scanned rocks, stumps, foliage, and environment props.
3. **Other free CC0 / CC-BY / MIT libraries:** Use only when needed to fill gaps (e.g., properly rigged human models such as Microsoft Rocketbox for crowd NPCs, and real motion-capture libraries such as Mixamo for animations).
4. **Code-to-3D AND glTF-to-3D (ABSOLUTELY KILLED — BOTTOM PRIORITY ONLY):** Do NOT procedurally code 3D meshes in Blender/Python and do NOT rely on raw glTF-to-3D conversion hacks. Fall back to Code-to-3D or glTF-to-3D **ONLY** after searching Sketchfab, Poly Haven, and free CC0/CC-BY libraries and confirming no usable real model exists anywhere. Log the exact reason in `logs/` whenever forced to fall back.

### 2. Autonomous visual model selection (do not irritate the developer)
- Search Sketchfab and Poly Haven yourself.
- Visually inspect and screenshot candidate models (thumbnails, preview renders, topology/rig checks, or your own Blender/Unreal screenshots), rank them on realism, rigging quality, poly budget, and licence (CC0 / CC-BY), and choose the best models autonomously without pestering the developer for every asset.
- Record all model credits and licences in `README.md`.
- **Visual honesty:** Never rubber-stamp broken screenshots (clipped bodies, twisted animal necks, floating weapons, low-poly blobs, sideways tires, flat empty green ground). Inspect close-up eye-level frames critically and fix or replace broken assets before calling anything done.

### 3. Animations, controls, ragdoll physics, collisions & vehicles
- **Animation pipeline:** Use Epic's Game Animation Sample Project (GASP) from Fab, with UE 5.9 Pose Search Motion Matching and IK Retargeter. Build on `retarget_gasp.py`, `build_motion.py` and `build_actions.py`. Use sourced mocap for special actions and species-appropriate rigs and clips for animals. Verify poses in real gameplay.
- **Asset sourcing:** Use Fab.com as the primary marketplace, with Sketchfab and approved asset libraries as alternatives. Record source and license. Keep Epic sample/template packages local and migrate their required dependencies from an authorized copy. Reserve procedural modelling for tiny, unobtrusive props.
- **Complex human anatomy:** All humans and NPCs must use realistic, high-polygon, properly rigged human meshes with complex anatomical bone structures — never tube/stick-figure coded bodies.
- **GTA 5-style ragdoll physics (GPU/CPU optimized):** When Will or any NPC jumps/falls hard, collides with an obstacle at speed, gets hit by a vehicle, or gets shot, trigger responsive Unreal Physics Asset + Physical Animation ragdoll physics with natural recovery — optimized to run smoothly on the baseline PC.
- **Solid collisions & real sockets:** Fix Will's farmhouse stair wall (`y = -3.4`), and give every wall, fence, building, car, animal, and NPC real solid convex/box collision (zero clipping, zero sinking 70% into objects, zero `NoCollision` ghosts on dogs, NPCs, or cars). Attach the rifle and all gear strictly to proper skeletal mesh **Sockets** (`hand_r`, `spine_03`, etc.) so weapons stay locked accurately in every movement.
- **Vehicles & GTA-style compressible damage boxes:** Replace all coded cars with real Sketchfab models, tune realistic Chaos Vehicle handling and suspension, and implement **GTA-style compressible damage boxes** (localized impact-zone mesh denting/crumpling, detachable bumpers/hoods/doors, glass shatter, and wheel impact damage — close to soft-body feel without full soft-body CPU cost).

### 4. Audio, voices & lip-sync
- **Voices:** Distinct, natural voice for every speaking character (with breaths, pacing, and zero robotic delivery) using **Fish Audio** during development. Verify commercial terms before any public release, or render final commercial-safe lines on a commercial plan or local open-source TTS (**Kokoro-82M / Chatterbox / F5-TTS**).
- **Sound effects & world ambience:** Pull studio-grade, free, commercial-safe audio libraries first — **Sonniss GDC Game Audio Bundles** (100+ GB free royalty-free footsteps, guns, cars, weather, animals, foley) plus **Freesound.org (CC0)** and **Pixabay SFX** — adding custom SFX only where libraries have gaps.
- **Lip-sync:** Drive facial and jaw movement automatically from voice audio using **NVIDIA Audio2Face** (free Unreal plugin) or **OVRLipSync** — never manual mouth-animation hacks.

### 5. Build order & 25 km² optimization (Sandbox FIRST, Full World SECOND, Story THIRD)
- **Non-negotiable scope:** Keep **Unreal Engine 5.9.0** and the full **5 x 5 km (25 km²) Pinehollow map**, architected to scale into a **20 to 30 hour story** (never shrink the map or switch engines).
- **Relentless optimization for the baseline PC** (Ryzen 5 5500U, Radeon Vega 7 iGPU, 3 GB UMA VRAM buffer, 21 GB dual-channel RAM): Treat frame rate strictly as an optimization problem (this PC runs GTA 5 at 60 FPS and BeamNG at 40 FPS). Use **World Partition streaming, strict LODs and HLODs, GPU instancing, distance culling, texture streaming budgets sized for 3 GB VRAM, pooled NPCs, and lightweight/baked lighting (avoiding heavy Lumen/Nanite overhead)**.
- **Strict build sequence (do not skip ahead):**
  1. **Phase 1 — Will's Farmhouse Sandbox Perfection (DO THIS FIRST):** Clear `URGENT FIX.md` completely around Will's farmhouse, yard, and connecting road: solid collisions everywhere, fixed stairs, real Sketchfab/Poly Haven animals, trees, dense grass, flush spline roads on a proper UE5 Landscape, real Sketchfab cars with compressible damage boxes, motion-captured animations + BlendSpaces + State Machines + vaulting, GTA 5 ragdoll physics, rifle Sockets, and realistic NPCs that feel fun to bump into and interact with. Stop and wait for Swapnil's hands-on playtest approval before moving to Phase 2.
  2. **Phase 2 — Full 5 x 5 km (25 km²) World Rebuild:** Rebuild all of Pinehollow across 25 km² using real Sketchfab and Poly Haven assets, flush roads, dense natural foliage, and full World Partition / LOD / VRAM optimization.
  3. **Phase 3 — Prologue + Day 0 + Playable Chapter 1 (then scale to 20–30 hours):** Only after Phase 1 and Phase 2 feel genuinely great by hand, build the Prologue (Tower Fourteen), Day 0, and playable Chapter 1 with Fish Audio voices, Sonniss GDC / Freesound CC0 SFX, Audio2Face / OVRLipSync lip-sync, missions, and cutscenes — then expand to the full 20 to 30 hour story.

## Rules: what he wants
- Speed & efficiency: the goal is smooth, high frame rates (targeting up to 90 FPS on Medium and High presets at 1080p on his PC: Ryzen 5 5500U, Vega 7 iGPU, 3 GB UMA VRAM, 21 GB dual-channel RAM; capped at 120 FPS on stronger PCs) through real UE5 optimization (World Partition, LODs/HLODs, instancing, VRAM budgeting). Measure with `tools/unreal/run.py tour`, never assume.
- Breathtaking, realistic with a slightly stylised touch. It must never feel cheap, linear or AI-made.
- Keyboard and mouse, and controller, both fully supported.
- Many cinematic cutscenes, all skippable, all subtitled. Graphics presets for weak and strong PCs.
- Story follows `docs/STORYLINE.md`. Do not change an agreed story decision without asking him.
- Free tools and assets only. Models: Sketchfab (CC0 or CC-BY) and Poly Haven (CC0) first; Code-to-3D and glTF-to-3D dead last only if nothing exists anywhere — with all credits recorded in `README.md`. Audio: Fish Audio (or commercial-safe TTS before release) for distinct voices, Sonniss GDC / Freesound CC0 for SFX, and Audio2Face / OVRLipSync for lip-sync.
- No adverts and no in-app purchases.
- No invented actions or claims. His own words are the task.
- Smart behaviour from structure or the model, NEVER brittle keyword gates.
- Docs current in the same change: your own developer log (append only), `NOTES.md` when a shared decision is made, `README.md`, `ARCHITECTURE.md`. Edit CLAUDE.md and AGENTS.md only when a rule here changes, and always both.
- No code is locked: deeply investigate root causes. Core logic and parameters may change whenever it makes The Last 365 faster, better, more accurate or more reliable; no logged failure is needed first.
- New capability = its files under `Content/` or `Config/`, a LIVE CASE FIRST in `tests/cases.py`, docs.

## Commands
The live suite is in "Rules: tests" above. A plain `python -m pytest` checks that both agent files match.
```
git grep --cached -l -E "gsk_[A-Za-z0-9]{20,}|hf_[A-Za-z0-9]{20,}|nvapi-[A-Za-z0-9_-]{20,}|thk_live_[A-Za-z0-9]{10,}|sk-[A-Za-z0-9_-]{20,}|ghp_[A-Za-z0-9]{20,}|AIza[A-Za-z0-9_-]{30,}"   # before every commit (file names only)
& "C:\Program Files\Epic Games\UE_5.9\Engine\Binaries\Win64\UnrealEditor.exe" "C:\Users\swapn\The Last 365\TheLast365.uproject"   # open the project
git commit                                            # after every successfully tested code iteration
git push                                              # after every successfully tested code iteration
```

## Gotchas that bit before
- This shell's heredocs EAT backslashes (a `\b` in a Python string became a backspace): write regex edits with Edit / Write or a script file and check with `repr()`.
- README and docs use CRLF with single line breaks: keep each file's line-ending style.
- Context hygiene: `.git`, `Binaries/`, `DerivedDataCache/`, `Intermediate/`, `Saved/`, binary assets and raw logs are huge or binary: grep or slice them.
- The Windows console is cp1252: force UTF-8 on any console/logging output.
- The project path contains spaces: always quote it.
- "June" is the daughter's name, not the month. Write dates in full.

## Execution and verification

Before commands or edits, state a concise numbered checklist. Diagnose, fix and test bugs. Plan, implement and test features. Prefer targeted reads, surgical diffs and static checks. Run at most one live test when critical runtime behavior requires it. If a failure repeats twice, re-read the exact trace and diagnose the cause before editing again. Batch related checks.

Complete the checklist in the same run unless the user pauses or an external blocker prevents progress. Update the agent log, run the staged secret scan, sync, commit and push authorized changes. Log what passed and what remains unverified. Keep CASES empty after recording one-off test results.
