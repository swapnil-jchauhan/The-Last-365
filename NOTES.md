# Notes: shared decisions and clashes

- **2026-12-28, engine target.** Unreal Engine 5.9.0 only. Use Fab and Epic Game Animation Sample Pose Search for player motion. See URGENT FIX.md for pending work.

Both agents write here. Who changed what is in `logs/`. Newest first.

## Open clashes
- **2026-12-24, farmhouse size.** The partner's "Homestead" prototype is 16 x 13 m. The approved blueprint is 15 x 12 m. The base map follows the blueprint. Found by Claude, waiting for both developers to confirm.
- **2026-12-24, two town names.** The partner's prototype level is called "Alder Vale". The story and the map say Pinehollow. Proposed: keep Pinehollow only, and bring the prototype's 13 house designs into it. Found by Claude, waiting for the partner to confirm.

## Settled
- **2026-12-24, animals.** Every animal can be killed, street dogs and cats too. Only Atlas and Scout cannot. The infected leave animals alone. Wolves and bears live only in the dense forest. Decided by Swapnil, `docs/STORYLINE.md` changed to match.
- **2026-12-24, panic comes from people, not from the date.** Townspeople are frightened by what happens near them (aiming a rifle, a shot, shoving, reckless driving, an infected neighbour) on any day. Day 365 only adds more reasons. Decided by Swapnil.
- **2026-12-24, falling is limp.** People and animals that are hit go completely limp (ragdoll), no balancing act. Decided by Swapnil.
- **2026-12-24, the infected look like full zombies**, in high detail and with zombie movement. They are still curable neighbours with routines, as the story says. Decided by Swapnil.
- **2026-12-24, Blackpine forest.** The empty fields in the south became a dense wild forest with walking trails. Decided by Swapnil.
- **2026-12-24, frame rate.** The goal is now 90 FPS on Medium and High. What was measured is in `ARCHITECTURE.md`. Decided by Swapnil.
- **2026-12-24, third-person driving only,** headlights switch on by themselves when it is dark. Will owns a family SUV and a work truck. Decided by Swapnil.
- **2026-12-24, people models.** Microsoft Rocketbox, MIT licence (not CC0 or CC-BY, but as free: it asks only for the credit in `README.md`). Chosen by Claude, both developers may object.
- **2026-12-24, target.** Windows PC, Unreal 5.8.4. No Android and no Firebase. Decided by Swapnil.
- **2026-12-24, houses.** The 13 designs in the partner's House Design Atlas are the basis for Pinehollow's homes, rebuilt in much higher detail. Decided by Swapnil.
- **2026-12-24, map edge.** Landslides and other real obstacles, no invisible walls. Asked for by the partner, agreed by Swapnil.
- **2026-12-24, June's scratch.** Proposed by the partner, written into the storyline by Claude at Swapnil's request.
