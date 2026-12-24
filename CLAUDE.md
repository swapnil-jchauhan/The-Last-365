# Project The Last 365

YOU MUST FOLLOW ALL THE RULES LISTED HERE IN THIS FILE AND NEVER OVERLOOK THEM (unless user TELLS you to skip a part) [DO THE TEST SUITE RULES ALWAYS, EXACTLY AS DESCRIBED BELOW, unless user says otherwise.]

A realistic, story-driven, third-person open-world game for Windows PC, built in Unreal Engine 5.8.4 with Blender for assets. Flow: prologue -> one year of preparation (24 key days) -> Day 365 -> open world -> one of three endings decided by the player's choices. No Firebase, no Android.
Two developers build it, each with their own AI agent: **Swapnil with Claude**, and **CHIXSON11 with ChatGPT**. The agents never see each other's chats. This repository is the only thing they share.
**`CLAUDE.md` and `AGENTS.md` are the same file, word for word.** Claude reads `CLAUDE.md`, ChatGPT reads `AGENTS.md`. Whoever changes one copies it over the other in the same commit. "You" below means whichever agent is reading.
The code is the truth. `ARCHITECTURE.md` is the current reference; `logs/` is who changed what; `NOTES.md` is shared decisions and settled clashes; `README.md` is for users; `docs/STORYLINE.md` is the story.

## COMPULSORY START: every session, before any other work
Do these in order. Do not write, model, build or answer "done" before all of them are finished.
1. `git status`, then `git pull --ff-only`. Never work on a stale copy. If the pull fails, stop and tell your developer.
2. Read this file in full.
3. Read the **other** agent's log: `logs/CLAUDE_LOG.md` or `logs/GPT_LOG.md`. Read its "Working now" and every entry since your own last entry. Then read your own "Working now".
4. Run `git log --oneline -20` and look at the actual files the other agent changed. A log entry is a claim, the files are the fact.
5. Read the sections of `docs/STORYLINE.md` that your task touches. For maps, also read "Pinehollow" and "Why nobody can leave".
6. Compare. Does anything the other agent did clash with the storyline, the canon below, the map, or your task? If yes, follow "When something clashes" first.
7. Write your task under "Working now" in **your own** log, with the files you will touch, then commit and push that line. This is how the other agent knows to stay out.

## When something clashes
A clash is: a changed story fact, name, date or ending; two versions of one place, character or system; the same map or asset edited by both; a removed or renamed thing the other side uses; different units, scale or engine version.
1. **Stop and tell your developer immediately**, in plain words: what clashes, where, who changed it, and what you suggest.
2. What wins, in this order: a decision both developers made and recorded in `NOTES.md`, then `docs/STORYLINE.md`, then the canon below, then whichever was pushed first.
3. If the mistake is in **your** work, fix it now.
4. If it is in the **other** agent's work, do not delete, overwrite or revert it. Write the clash and your proposed fix in `NOTES.md` under "Open clashes" and push. Fix it only when your developer says so.
5. When it is settled, move it to "Settled" in `NOTES.md` with the date and who decided.

## Rules: working side by side
- **Your own log, every time.** Claude writes only in `logs/CLAUDE_LOG.md`, ChatGPT only in `logs/GPT_LOG.md`. Newest on top. Every push has an entry: what changed, which files, why, what is untested, and what the other agent must know.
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
| Engine | Unreal 5.8.4 exactly |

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
| What the other agent did | `logs/CLAUDE_LOG.md`, `logs/GPT_LOG.md` |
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

- Any bug report or feature change counts as asking for the 1 live suite: ALWAYS run the single new live suite on every code fix without waiting to be asked. EACH bug fix needs to be verified with a newly written live test suite. Only skip live suites if Swapnil explicitly tells you to skip them.
- Real hurdles mean: look-alike inputs, edge-case malformed data, ambiguity, stale caches, a cold or refused service, a failing step, noisy inputs, race conditions, or rejected confirmations. Keep cases short and single-turn where possible.
- The real core logic, skills, and guards run; only the destructive network / OS / hardware edge is simulated, so nothing breaks his live system or reaches external users during tests.

## Rules: running and operating The Last 365
- After EVERY code edit reload the project in Unreal yourself and check that it opens without errors, without asking Swapnil to run anything manually. If the editor is open with unsaved work, never close it: ask first.
- Logs: `Saved/Logs/TheLast365.log`: grep / tail only.
- Everyone uses Unreal 5.8.4. Never save assets in another version.
- Maps and assets are binary and cannot be merged. Pull first, and check that the partner is not editing the same map.
- Asset order: model -> textures -> material -> lighting. Look at the result before moving on.

## Rules: 3D assets, animation, physics, audio & build order (STRICT)

### 1. Code-to-3D is DEAD LAST priority (HARD RULE)
Never procedurally code 3D models (animals, cars, trees, grass, buildings, props, weapons, or characters) in Python/Blender when a real model exists. Follow this exact source priority order:
1. **Fab (`fab.com`, Epic's free Unreal Engine library & Quixel Megascans):** Primary source for photorealistic trees, dense grass and foliage, rocks, roads, modular buildings, environment packs, Epic's free **Game Animation Sample (Motion Matching)**, and **MetaHumans** (with optimized LODs).
2. **Sketchfab (free downloadable CC0 / CC-BY):** Primary source for realistic vehicles, rigged animals (dogs, sheep, cows, horses, wolves, bears, deer, etc.), weapons, furniture, props, and hero buildings.
3. **Poly Haven (CC0):** Keep ON strictly for **PBR textures/materials, HDRIs, and scanned rocks/props**. Do not rely on Poly Haven alone for cars, rigged animals, or characters.
4. **Humans & NPCs:** Use realistic, properly rigged, high-polygon human meshes with complex anatomical bone structures — Epic **MetaHumans** (strictly LOD-optimized for VRAM) for key story characters and properly rigged **Fab / Sketchfab / Microsoft Rocketbox** human models for crowd NPCs. Never build tube/stick-figure coded humans or animals.
5. **Code-to-3D (LAST RESORT ONLY):** Write procedural Blender/Python mesh code **only** after searching Fab, Sketchfab, and free CC0/CC-BY libraries and confirming no usable model exists anywhere. Log why in `logs/`.

### 2. Autonomous visual model selection (do not irritate the developer)
- Search Sketchfab, Fab, and free CC0/CC-BY libraries yourself.
- Visually inspect candidate models (thumbnails, preview renders, topology/rig checks, or your own Blender/Unreal screenshots), rank them on realism, rigging quality, poly budget, and licence (CC0 / CC-BY / Fab Standard Free), and pick the best ones autonomously without pestering the developer for every asset.
- Record all model credits and licences in `README.md`.
- **Visual honesty:** Never rubber-stamp broken screenshots (clipped bodies, twisted animal necks, floating weapons, low-poly blobs, sideways tires). Inspect close-up eye-level frames critically and fix or replace broken assets before calling anything done.

### 3. Animations, controls, ragdoll physics & vehicles
- **Motion-captured quality everywhere:** Zero single-clip montage-swap hacks (`PlaySlotAnimationasDynamicMontage` swapping raw clips by speed). Use Epic's free **Game Animation Sample (Motion Matching)** or proper Unreal **BlendSpaces + State Machines** paired with **Mixamo** motion-captured animations across Will **and** all NPCs (walking, running, sprinting, smooth directional turns, starts, stops, crouching, jumping, fence vaulting/mantling, swimming, aiming, reloading).
- **GTA 5-style ragdoll physics (GPU/CPU optimized):** When Will or any NPC jumps/falls hard, hits an obstacle at speed, gets struck by a car, or gets shot, trigger responsive Unreal Physics Asset + Physical Animation ragdoll physics with natural recovery — tuned to run smoothly on the baseline GPU/CPU.
- **Solid collisions & real sockets:** Every wall, fence, building, vehicle, animal, and NPC must have solid, reliable collision (convex/box simple collision — never thin single-sided complex-only walls or `NoCollision` ghosts on dogs, cars, or NPCs). Attach the rifle and all gear strictly to proper skeletal mesh **Sockets** (`hand_r`, `spine_03`, etc.), never hardcoded offset hacks.
- **Vehicles & GTA-style compressible damage boxes:** Use realistic Chaos Vehicle handling and suspension tuning plus **compressible damage-box deformation** (localized impact-zone mesh denting/crumpling, detachable bumpers/hoods/doors, glass shatter, and wheel damage — close to soft-body feel without BeamNG CPU cost).

### 4. Audio, voices & lip-sync
- **Voices:** Distinct, natural voice for every speaking character (with breaths, pacing, and zero robotic delivery) using **Fish Audio** during development/prototyping. Check Fish Audio's commercial terms before any public release, or render final commercial-safe lines using a commercial plan or local open-source TTS (**Kokoro-82M / Chatterbox / F5-TTS**).
- **Sound effects & world ambience:** Pull studio-grade, free, commercial-safe audio libraries first — **Sonniss GDC Game Audio Bundles** (100+ GB free royalty-free footsteps, guns, cars, weather, animals, foley) plus **Freesound.org (CC0)** and **Pixabay SFX** — supplemented by custom generated SFX layers only where libraries have a gap.
- **Lip-sync:** Drive facial and jaw movement automatically from character voice audio using **NVIDIA Audio2Face** (free Unreal plugin) or **OVRLipSync** — never manual mouth-movement hacks.

### 5. Build order & 25 km² optimization (Sandbox FIRST, Story SECOND)
- **Non-negotiable scope:** Keep **Unreal Engine 5.8.4** and the full **5 x 5 km (25 km²) Pinehollow map**, designed to scale into a **20 to 30 hour story** (no shrinking the world or switching engines).
- **Relentless optimization for the baseline PC** (Ryzen 5 5500U, Radeon Vega 7 iGPU, 3 GB UMA VRAM buffer, 21 GB dual-channel RAM): Treat performance as an optimization engineering problem (the PC runs GTA 5 at 60 FPS and BeamNG at 40 FPS). Use **World Partition streaming, strict LODs and HLODs, GPU instancing, distance culling, texture streaming budgets sized for 3 GB VRAM, pooled NPCs, and lightweight/baked lighting (avoiding heavy Lumen/Nanite overhead on Low/Medium/High)**.
- **Required build sequence (do not skip ahead):**
  1. **Phase 1 — Farmhouse Sandbox Perfection:** Make the area around Will's farmhouse genuinely fun and polished first: zero clipping, solid collisions, smooth motion-captured movement/controls/vaulting, GTA 5 ragdoll physics, real Sketchfab/Fab vehicles with compressible damage boxes, real rigged animals, real dense trees/grass/roads, and real rigged NPCs that are fun to bump into and interact with.
  2. **Phase 2 — Full 5 x 5 km World Rebuild:** Rebuild Pinehollow across all 25 km² using real Fab/Sketchfab assets, Poly Haven materials, real spline roads flush with terrain, and full streaming optimization.
  3. **Phase 3 — Prologue + Day 0 + Playable Chapter 1:** Only once the sandbox and world feel great, implement the Prologue (Tower Fourteen), Day 0, and Chapter 1 with voices, SFX, lip-sync, missions, and cutscenes — then scale up toward the full 20 to 30 hour story.

## Rules: what he wants
- Speed & efficiency: the goal is smooth, high frame rates (targeting up to 90 FPS on Medium and High presets at 1080p on his PC: Ryzen 5 5500U, Vega 7 iGPU, 3 GB UMA VRAM, 21 GB dual-channel RAM; capped at 120 FPS on stronger PCs) through real UE5 optimization (World Partition, LODs/HLODs, instancing, VRAM budgeting). Measure with `tools/unreal/run.py tour`, never assume.
- Breathtaking, realistic with a slightly stylised touch. It must never feel cheap, linear or AI-made.
- Keyboard and mouse, and controller, both fully supported.
- Many cinematic cutscenes, all skippable, all subtitled. Graphics presets for weak and strong PCs.
- Story follows `docs/STORYLINE.md`. Do not change an agreed story decision without asking him.
- Free tools and assets only. Models: Fab (free Unreal library / Quixel Megascans) and Sketchfab (CC0 or CC-BY) first, Poly Haven for PBR materials/HDRIs, code-to-3D dead last — with all credits recorded in `README.md`. Audio: Fish Audio (or commercial-safe TTS before release) for distinct voices, Sonniss GDC / Freesound CC0 for SFX, and Audio2Face / OVRLipSync for lip-sync.
- No adverts and no in-app purchases.
- No invented actions or claims. His own words are the task.
- Smart behaviour from structure or the model, NEVER brittle keyword gates.
- Docs current in the same change: your own log (newest first), `NOTES.md` when a shared decision is made, `README.md`, `ARCHITECTURE.md`. Edit CLAUDE.md and AGENTS.md only when a rule here changes, and always both.
- No code is locked: deeply investigate root causes. Core logic and parameters may change whenever it makes The Last 365 faster, better, more accurate or more reliable; no logged failure is needed first.
- New capability = its files under `Content/` or `Config/`, a LIVE CASE FIRST in `tests/cases.py`, docs.

## Commands
The live suite is in "Rules: tests" above. A plain `python -m pytest` checks that both agent files match.
```
git grep --cached -l -E "gsk_[A-Za-z0-9]{20,}|hf_[A-Za-z0-9]{20,}|nvapi-[A-Za-z0-9_-]{20,}|thk_live_[A-Za-z0-9]{10,}|sk-[A-Za-z0-9_-]{20,}|ghp_[A-Za-z0-9]{20,}|AIza[A-Za-z0-9_-]{30,}"   # before every commit (file names only)
& "C:\Program Files\Epic Games\UE_5.8\Engine\Binaries\Win64\UnrealEditor.exe" "C:\Users\swapn\The Last 365\TheLast365.uproject"   # open the project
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

## MANDATORY TURN-END CHECKLIST (Every Code Edit — Pre-Authorized by Swapnil)
Never end your response after editing code until ALL 6 steps are executed in this turn:
1. Investigate logs & root causes deeply, apply the baseline code fix first, and read `tests/TEST_FAILURE_LOG.md`.
2. Write the new hard live case in `tests/cases.py` and run `python -m pytest -m live -q --tb=short -p no:cacheprovider tests/test_live.py -k <id>` once.
3. If any case fails, fix the code (never cheat by editing the test around the outcome) and re-run failed cases with `-k <id>` until the full suite passes; then log the run at the top of `tests/TEST_FAILURE_LOG.md` and empty `CASES` in `tests/cases.py`.
4. Update your own log in `logs/` (newest first), `NOTES.md` if a decision was made, and any affected docs (`ARCHITECTURE.md`, `README.md`).
5. Reload the project in Unreal via shell and verify it opens without errors (never tell the user to do it manually).
6. Run the git secret scan command (`git grep --cached ...`), then `git pull --ff-only`, `git commit` and `git push` (you are explicitly pre-authorized to commit and push on every fix) and state what the push published.
NOTE: Ignore the live test suite ONLY if Swapnil explicitly says so; otherwise ALWAYS write a fresh, difficult live test suite after fixing the baseline code and verify it passes.
