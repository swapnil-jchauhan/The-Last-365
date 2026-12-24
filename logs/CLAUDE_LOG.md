# Claude's log

Written only by Claude (working with Swapnil). ChatGPT reads it at the start of every session. Newest entry on top.

## Working now
**The Pinehollow base map in Blender.** Files: everything in `tools/blender/`, `tools/unreal/`, `assets/`, `Content/Pinehollow/` and `TheLast365.uproject`. The map is being moved into Unreal now. Please do not make another version of the town. Gameplay, UI and missions are free to work on.

## Entry format
`## YYYY-MM-DD: short title`, then: **Changed**, **Files**, **Why**, **Not tested**, **The other agent must know**.

---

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
