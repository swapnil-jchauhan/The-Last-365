# UE 5.9 player handoff

Run this from the project root in PowerShell with the editor closed. Set UE_ROOT to your local 5.9.0 install. The check reads the asset registry without running the generator or saving packages.

```powershell
$env:UE_ROOT = 'D:\UnrealEngine5\UE_5.9'
& "$env:UE_ROOT\Engine\Binaries\Win64\UnrealEditor-Cmd.exe" "$PWD\TheLast365.uproject" /Engine/Maps/Entry "-ExecutePythonScript=$PWD/tools/unreal/check_motion.py" -unattended -nullrhi -nosound -stdout
if ($LASTEXITCODE -ne 0) { throw 'Registry check failed. Ignore any old report.' }
Get-Content -Raw .\Saved\motion_handoff.json | ConvertFrom-Json | Select-Object -ExpandProperty missing
```

The exit code describes the scan. Check the JSON before attempting play. Compare reports from the working and receiving machines.

- `found` and `missing` group expected packages. Recover the generated game mode, player, controller and driving input from the matching private project. Keep Epic content out of public Git.
- `packages` lists installed roots and their hard /Game dependencies. `unresolved` maps absent packages to the installed packages that reference them. Missing roots can hide deeper dependencies. Soft references, runtime string loads, plugin content and package integrity require separate verification.
- `states` maps 18 motion states to 17 distinct databases. Sprint and run share the pivot search. Sample databases are authoring inputs. A machine with generated databases can lack some source packages. Registry presence alone cannot establish indexing, selection or visible motion.

## Recovery and verification

Use the same licensed Game Animation Sample version on both machines. Use Unreal's Migrate with dependencies from the working project into a staging project. Include referenced car Blueprints and motion assets. Compare conflicts before importing. Preserve the local player and never run the legacy generator over a working installation.

For a rebuild with a compatible base player, run `retarget_gasp.py` in staging, then `build_motion.py`, then `build_actions.py`. Check compile output and recheck dependencies. An already migrated working player should be playtested before regenerating anything.

Confirm BP_Game, BP_Control and BP_Will in actual gameplay. Record cold and warm starts with front and side views for keyboard and controller. Compare starts, steady jog, sprint, diagonals, slopes, stops and reversals. Capture capsule speed, active Pose Search database and index readiness, hidden source and visible foot positions, ground contact and camera behavior in the same frames. Separate source pose stalls from retarget drift and foot sliding before tuning.

## 29 December 2026 on the receiving laptop

At checkpoint 70fdcfe after Git LFS pull, UE 5.9.0 brought Pinehollow up for play in a headless startup check with fallback GameModeBase. The process exited cleanly despite load errors. The one-off live pytest case passed in 196.79 s using the existing harness and a temporary case outside tracked files. It checked detection of missing packages. No visual or input test passed on the strength of this result.

The scan walked 1,682 packages. All five unresolved dependencies matched the launch log exactly. Recover Logic/BP_Game plus Cars/BP_family, BP_pickup, BP_sedan and BP_utility under /Game/Pinehollow. BP_Will, BP_Control and IMC_Drive were also absent. Both world roots were present. The scan found none of the four motion assets, six action clips, two sample rig assets, 17 source databases or 17 generated databases. This describes the installed project, not the working developer's machine.

The five user-supplied visual references are stored privately in Saved/References/Pinehollow on the receiving laptop. In order they show a curved autumn suburb at sunrise, a red farmhouse with white trim, a forested mountain lake and campground, Ouray storefronts and a four-panel comparison. Keep story and world edits deferred during locomotion work.

### Setup reproduction

On this installation Setup.bat looked under Engine/Binaries/ThirdParty/Python3/Win64. The bundled interpreter is under Engine/Binaries/ThirdParty/Python3/3.13/Win64. Running both stages with that interpreter copied all five template folders, then build_game.py line 21 failed importing editor_toolset.toolsets.blueprint. The legacy helpers and graph syntax need a port. Follow the native BlueprintDslToolset approach in build_motion.py. Check the Unreal child exit status in run.py and verify the generated packages before reporting success. Do not overwrite a working player.

## Local exploration mode on UE 5.9.0

With the editor closed, run `.\Pinehollow59.ps1` from PowerShell at the project root. Use `-BuildOnly` for generation without launching. UE_ROOT overrides automatic detection. Launching uses a game mode override for Pinehollow and leaves the map and existing gameplay classes intact. Use WASD, mouse, Left Alt to walk, Shift to sprint, hold C to crouch, Space to jump and Alt+F4 to exit.

This native UE 5.9 bootstrap uses the existing Rocketbox clips and six published vehicle meshes. It generates local vehicle Blueprints and a separate exploration character, animation graph and mode in /Game/tmp/PH59/Walk. The shared map still references BP_Game, so a missing package warning is expected on an incomplete clone. It does not restore the menu, progression, combat, save system, swimming or driving interactions. Avoid saving the map with missing dependencies.

The first contact test tipped the parked family car. Disabling movement component physics interaction on the exploration character kept the vehicle upright on retest. One live pytest case passed in 122.75 s on 29 December 2026. Console-injected key events produced 330 cm/s jog, 570 cm/s sprint, crouch, jump and idle recovery. Four vehicles loaded. Sampled tilt rounded to one degree. Physical gamepad input and full animation quality remain unverified.

## Optional motion preview, 29 December 2026

The receiving laptop now has the licensed UE 5.9 Game Animation Sample in the adjacent GameAnimationSample project. Use `.\Pinehollow59.ps1 -Motion` only on a prepared installation. It requires the existing generated graphs in Pinehollow/Motion. The default exploration option remains independent. No Epic packages are published.

Local staging applied retarget_gasp.py, then the animation graph and registry sections of build_motion.py, excluding the BP_Will edits. Saved/graphs59.py and Saved/animate59.py are local staging scripts only. The bootstrap binds those graphs to a separate character. The shared build_actions.py requires the original gameplay graphs and was deferred. The sample, local temporary scripts and generated packages are excluded from Git. A fresh clone still requires an authorized sample migration and graph generation.

Cold run showed a rigid pose while Pose Search indexed. Recovered missing signed aim angles and numbered animation and audio packages. Saved/Warm59.log subsequently showed only the known missing BP_Game package, with no missing animation entry warnings. Both meshes were attached. The warm run logged 35 sprint samples with 63.24 cm visible and 52.04 cm source left foot vertical range relative to the pelvis. Saved/WarmJog.png shows a running pose. Search skips during indexing and route obstructions remain. These measurements do not establish correct foot planting or a clean cold start. Verify with real keyboard and gamepad before promoting this option.
