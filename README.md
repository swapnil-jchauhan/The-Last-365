# The Last 365

A realistic, story-driven, third-person open-world game for Windows PC, built in Unreal Engine 5.9.0 and Blender.

Will Tolliver has one year before his whole town turns. He works, builds and pretends everything is fine, while hiding from the girl he adopted that he caused her father's death.

**Status:** the world is playable: the whole town of Pinehollow, its people and animals, driving, swimming, day and night, three key days. Missions, dialogue, sound and cutscenes are not built yet. The first playtest found serious faults: see [URGENT FIX.md](<URGENT FIX.md>).

## Play
**Double-click `Play.bat`.** On a second PC run `Setup.bat` once first (see "Setup for a second PC").

Paste this into PowerShell:
```
& "C:\Program Files\Epic Games\UE_5.9\Engine\Binaries\Win64\UnrealEditor.exe" "C:\Users\swapn\The Last 365\TheLast365.uproject" -game -fullscreen -ResX=1920 -ResY=1080
```
The first start can take a few minutes while Unreal prepares shaders. Then: **New Game**, difficulty, graphics, starting day.

| Do | Keyboard and mouse | Controller |
|---|---|---|
| Jog, look | W A S D, mouse | sticks |
| Walk / sprint | hold Left Alt / Shift | tilt / hold left stick button |
| Jump | Space | A |
| Crouch and sneak | C or Ctrl | B |
| Swim up, dive | Space, C | A, B |
| Punch, repeat for combo | left mouse | RT |
| Aim, shoot (after rifle unlock) | right mouse, left mouse | LT, RT |
| Get in or out of a car | E | Y |
| Drive, hand brake | W A S D, Space | RT LT stick, A |
| Graphics preset | G | D-pad up |
| Pause, back | Esc or P | Menu |
| Skip 3 hours, next key day (for testing) | T, N | |

If it stutters on a weak PC, choose Low in Settings.

## Setup for a second PC
1. Install **Unreal Engine 5.9.0** from the Epic Games Launcher. Everyone must use the same version.
2. Install [Git LFS](https://git-lfs.com), run `git lfs install` once, then clone. The download is about 1.5 GB. Do not use GitHub's "Download ZIP".
3. On a fresh clone, hydrate Git LFS assets with `git lfs pull`. Acquire Epic's UE 5.9 Game Animation Sample from Fab and use the locally installed UE Third Person template. The public checkout excludes Epic packages and generated Blueprints tied to them.
4. The existing local UE 5.9 project is playable through `Play.bat`. Fresh-clone bootstrap needs the UE 5.9 generator port documented in [URGENT FIX](URGENT%20FIX.md). The motion authoring scripts require a generated base player Blueprint and migrated sample dependencies.

Building the town itself again from Blender is described in [ARCHITECTURE.md](ARCHITECTURE.md).

## Documents
- [The full storyline](docs/STORYLINE.md) (contains every spoiler)
- [Architecture and current state](ARCHITECTURE.md)
- [Shared decisions and clashes](NOTES.md)
- What each AI agent changed: [Claude](logs/CLAUDE_LOG.md), [ChatGPT](logs/GPT_LOG.md)
- Rules both agents must follow: [CLAUDE.md](CLAUDE.md) and [AGENTS.md](AGENTS.md), identical

## Credits
- People and their movements: [Microsoft Rocketbox](https://github.com/microsoft/Microsoft-Rocketbox), MIT licence, copyright Microsoft Corporation.
- Ground, bark, concrete and rock photographs, some rocks and stumps: [Poly Haven](https://polyhaven.com), CC0.
- Vehicle physics and base character: Unreal Engine templates, Epic Games (not included here, see step 3).
- Town, land, houses, cars, animals, plants and menu: made for this game.

## Working together
- Pull before you start and push when you finish.
- Unreal maps and assets cannot be merged. Agree on who is editing a map before opening it.
