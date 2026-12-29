# Master prompt for the partner's ChatGPT agent

Continue The Last 365 from the published UE 5.9.0 checkpoint on `swapnil-jchauhan/The-Last-365` main. Pull with Git LFS and follow the latest AGENTS.md, mirrored in CLAUDE.md. Frequently fetch and diff both instruction files. Read ARCHITECTURE.md, README.md, both agent logs, tests/TEST_FAILURE_LOG.md, docs/CONTACT_AUDIT.md and docs/ASSET_SHORTLIST.md. Use the ownership claims before touching shared files. Read docs/STORYLINE.md for context and defer story development and authored dialogue. Use the user's Chrome for web acquisition and library content for major meshes and recorded audio.

Animation first. Running still looks broken in the user's real playtest. Start there with visual and normal-input verification. Keep the UE 5.9 native Blueprint and animation authoring workflow and Game Animation Sample Pose Search pipeline. With licensed sample dependencies and a base player available, apply tools/unreal/retarget_gasp.py, build_motion.py and build_actions.py in that order. The old build_game.py requires a UE 5.9 port before relying on it for clean setup. Avoid overwriting the existing player with the legacy generator. Locally generated assets and Epic dependencies may need recovery or migration from the working machine. Request the five reference images from the project handoff if missing, and keep making progress on animation in the meantime.

Carry out every open item below in order, validating through real gameplay and committing tested work. Aim for fluid, high-quality animations and a visually rich world that feels good to explore and drive in.

# URGENT FIX — UE 5.9 open-world handoff

## 1. Running still looks broken
- [ ] Reproduce the reported running issue with real keyboard and gamepad input. Record front and side views of jogging, sprinting, diagonals, slopes, starts, stops and reversals. Inspect visible Phil alongside the hidden UEFN source, active Pose Search database, retargeted root travel, stride speed and foot contacts. Diagnose the actual mismatch before changing clips or thresholds. Verify foot planting and camera feel. Unit measurements and clean pivot indices alone cannot close this.
- [ ] Finish fluid walk, crouch, jump and land transitions, swimming, water entry and exit, fence vaulting and mantling, vehicle entry and exit, NPC locomotion, recovery, and Phil's face and posture. Handle cold Pose Search indexing. Use GASP, UE 5.9 animation and IK tooling, sourced mocap and species-specific clips.
- [ ] Polish keyboard, mouse and controller movement, camera, turning, crouch, swim, interaction and driving. Verify the normal input path.
- [ ] Polish melee contact timing, reach, direction, misses, blocked strikes, interruptions, chains, reactions, impact sound and broader unarmed combat. Fix rifle support-hand IK, shoulder aim, ADS zoom and FOV, and test equipped movement, reloading and recovery. Keep Phil unarmed at the start and retain rifle progression gating.

## 2. Collision and physics
- [ ] Playtest capsule, visible body and camera clearance against placed walls, fences, cars, dogs and props. Test the farmhouse stair route and fix any remaining blockage. The isolated contact audit measures mesh queries, not placed Pawn collision. Check `docs/CONTACT_AUDIT.md` before repeating its probes.
- [ ] Use Unreal Physics Assets and Chaos for all human ragdolls and natural recovery, including hard falls, impacts and vehicle hits. Tune Chaos vehicle mass, suspension, grip, handling and crash response. Validate parked and traffic collisions and walk into representative obstacles with real inputs.

## 3. Asset replacement
- [ ] Use Fab first, then Sketchfab or another approved library. See `docs/ASSET_SHORTLIST.md`. Replace all old cars across parking, traffic, emergency vehicles, drivable fleet and menu. Replace boats, ambulances and bikes where used, all trees, all animals including dogs and sheep, and other prominent low-quality placeholders. Audit both menu and world. Set up rigging, animal locomotion, natural grazing, reactions, materials, collision and LODs. Keep procedural mesh creation for tiny unobtrusive props. Document source rights.

## 4. Map after animations
- [ ] Use Swapnil's five photos for the mountain lake and forested slopes, red farms, Ouray-style storefronts and curved autumn suburban streets with lifelike multicolored trees, full grass and ground variation. Keep the 5 × 5 km map. Get the original references from Swapnil's handoff if they are missing. Fix floating roads, driveways, terrain joins and spacing. Replace generated surface textures with sourced PBR road, ground and architectural textures and correct UV scale.
- [ ] Finish sky, volumetric lighting and sun shafts, ambient occlusion, wet materials, planar reflections where appropriate, weather/rain and lake presentation. Review underwater caustics for visibility and realism. Check the reported golden sky spikes near Main Street on High.

## 5. Audio, life and final validation
- [ ] Vary repeating forest and rain ambience. Add sourced calls for every animal, spatial vehicle and action audio, NPC chatter, laughter, screams, and reactions to nearby events. Review sparse evening streets and maintain ambient activity. Add subtitle settings and lip-sync support for future dialogue. Defer authored dialogue and story.
- [ ] Port the legacy UE Python generator and fresh-clone bootstrap to UE 5.9, including Setup.bat modifying tracked files, with reproducible local Epic dependencies. Validate main editor launch and play on a second machine. Profile frame times, LODs, lighting, crowds and vehicles on the baseline PC against the 90 FPS target. Play the town, farmhouse, suburb, lake and drives by hand and compare to the references.

## Landed and verified
UE 5.9.0 is the sole target. GASP/Pose Search drives Phil's base locomotion with 18 search states on a hidden UEFN skeleton and retargets to the visible Rocketbox delivery mesh. The live strikes test passed rifle gating and attachment, a staged nonlethal hit, buffered combo and gait-specific pivots. Earlier movement, fall/recovery, swim and underwater caustics probes passed. Forest and rain recordings are imported. Volumetric fog is enabled in scalability. These checks leave the quality and coverage items above open.
