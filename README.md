# The Last 365

A realistic, story-driven, third-person open-world game for Windows PC, built in Unreal Engine 5.8.4 and Blender.

Will Tolliver has one year before his whole town turns. He works, builds and pretends everything is fine, while hiding from the girl he adopted that he caused her father's death.

**Status:** the world is playable: the whole town of Pinehollow, its people and animals, driving, swimming, day and night, three key days. Missions, dialogue, sound and cutscenes are not built yet.

## Play
**Double-click `Play.bat`.** On a second PC run `Setup.bat` once first (see "Setup for a second PC").

Paste this into PowerShell:
```
& "C:\Program Files\Epic Games\UE_5.8\Engine\Binaries\Win64\UnrealEditor.exe" "C:\Users\swapn\The Last 365\TheLast365.uproject" -game -fullscreen -ResX=1920 -ResY=1080
```
The first start can take a few minutes while Unreal prepares shaders. Then: **New Game**, difficulty, graphics, starting day.

| Do | Keyboard and mouse | Controller |
|---|---|---|
| Walk, look | W A S D, mouse | sticks |
| Run, then sprint | hold Shift | press left stick |
| Jump | Space | A |
| Crouch and sneak | C or Ctrl | B |
| Swim up, dive | Space, C | A, B |
| Aim, shoot | right mouse, left mouse | LT, RT |
| Get in or out of a car | E | Y |
| Drive, hand brake | W A S D, Space | RT LT stick, A |
| Graphics preset | G | D-pad up |
| Pause, back | Esc or P | Menu |
| Skip 3 hours, next key day (for testing) | T, N | |

If it stutters on a weak PC, choose Low in Settings.

## Setup for a second PC
1. Install **Unreal Engine 5.8.4** from the Epic Games Launcher. Everyone must use the same version.
2. Install [Git LFS](https://git-lfs.com), run `git lfs install` once, then clone.
3. Some files may not be in a public repository or are too big for it. Install Python 3 and double-click **`Setup.bat`**. It runs these steps:
```
python tools/unreal/get_engine_content.py        # Epic's template content, copied from your own Unreal
python tools/unreal/get_people.py                # people, about 1.9 GB download
python tools/unreal/gen_turned.py                # their infected versions
python tools/unreal/run.py people bodies,clips,turned,moves    # about ten minutes
python tools/unreal/run.py animals limp          # makes the bodies able to fall limp
python tools/unreal/run.py game cars,will,clock,people,animals,control,level
```
4. Open `TheLast365.uproject`, or double-click `Play.bat`.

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
