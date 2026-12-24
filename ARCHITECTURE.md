# Architecture

What exists today. Plans are labelled as plans.

## Core execution flow
Today: `TheLast365.uproject` opens Unreal's default template map. There is no game code yet.

Planned: title screen -> prologue (Tower Fourteen) -> Part One, 24 key days -> Day 365 -> open world -> one of three endings. The story source is `docs/STORYLINE.md`.

## Guards in code
- `.gitignore` keeps secrets, `google-services.json` and Unreal's generated folders out of the public repo.
- `.gitattributes` sends maps, assets, models, textures, audio and video to Git LFS.
- `Config/DefaultGameUserSettings.ini` sets a 120 FPS limit. Untested.

## Capabilities
None in game yet. Editor plugins enabled: Modeling Tools, ModelContextProtocol and AllToolsets. The last two were read from 5.9 and must be confirmed in 5.8.

## Map
| Path | Purpose |
|---|---|
| `TheLast365.uproject` | Project file, engine version and plugins |
| `Config/DefaultEngine.ini` | Renderer, startup map, Windows settings |
| `Config/DefaultGameUserSettings.ini` | Default frame rate limit |
| `Config/DefaultGame.ini` | Project name |
| `Config/DefaultInput.ini` | Controller, mouse and keyboard axis defaults |
| `docs/STORYLINE.md` | The complete story |
| `CLAUDE.md`, `AGENTS.md` | The same rules for both AI agents |
| `logs/` | What each agent changed |
| `NOTES.md` | Shared decisions and clashes |
| `tools/blender/` | Scripts that build the Pinehollow map |
| `tests/` | Live test harness, cases and failure log |

## Durable facts
- Windows PC only. Keyboard and mouse, and controller, are both required.
- Unreal Engine 5.8.4 for everyone.
- Baseline PC: Ryzen 5 5500U, integrated Radeon graphics, about 21 GB of usable memory, 1080p display.
- Target: 60 FPS or more at 1080p output on the baseline PC, scaling up to the 120 FPS limit on better ones.
- World: about 25 square kilometres.
- No adverts and no in-app purchases, ever. Built with free tools and assets.
- The repo is public: anything committed can be downloaded by anyone.

## Known soft spots and open items
- **Performance.** An integrated GPU will not run full Lumen and Nanite at native 1080p and 60 FPS. The Low preset will need upscaling, and cheaper lighting and shadows. Measure on the baseline PC from the first scene onwards.
- **Voices.** Fish Audio is the chosen voice tool. Its free plan is for personal, non-commercial use, so its terms must be checked again before any Steam release.
- **Models.** Editing a non-commercial model does not remove its licence. Use CC0 or CC-BY and record every credit.
- **Raw third-party assets.** Check that a licence allows public redistribution before committing the files here.
- **Repo size.** Free Git LFS storage is limited and a 25 square kilometre world is large.
- **Visual Studio** is not installed. It is needed for C++.
- **Camera.** The storyline assumes third person. The original report says first person.
- **Folder name.** The local path contains spaces.
