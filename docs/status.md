# Where we are

Last updated 2026-12-24. Read this first when picking the project up again, then `architecture.md`.

## Setting up a new machine
1. Install Godot 4.8 stable (the standard version, not .NET). Blender 5.3 is only needed to rebuild models or sounds.
2. `git clone https://github.com/imaddde867/tafsut.git`; `main` has the whole game.
3. Open `project.godot` in Godot. The first opening takes longer because it imports the assets. Press F5 to play.
4. Set the commit email in the new copy to the GitHub no-reply address: this repository is public.

## Branches
Everything is on `main` (merged 2026-12-23, in this order): Tamza's threshing floor, the first valley, moving bodies and
fight sounds, the sprint, then pull requests 20 to 25: the giant's paths, fight and story fixes, screen and controls, the
steering red charge, the pause menu. On 2026-12-24 came the look (28) and its late afternoon test scene (29). Start new work from `main`. Known problems are the open issues on GitHub.

## Approved by Imad, do not change without asking
- Movement, combat and camera feel. Numbers are in `combat.md`; `tests/feel_metrics.gd` checks them.
- Combat direction: deliberate and punishing one-on-one fights in the style of Lies of P.
- Enemies keep tracking during windups. A sideways step must never be a safe answer.
- Lock-on must not switch targets on normal mouse movement.
- Controls are always listed on screen.
- The overall direction of the vision board.
- The visual identity: stylized realism, as shown in `visual_identity.md`. The valley is built to match it.
- The giant's fight is at night, and the ring should be a replica of the approved day and night pictures.

## Proposals, waiting for Imad's playtest
- The era (around 300 BC), the place, the lost-goat story and every spoken line.
- The look of both bodies in the game now. They are stand-ins. Their movement will be reworked later.
- The giant is 5.4 m tall now: he reaches 3.5 m, charges from 5 to 8.5 m, and the camera pulls back 1.7 m near him.
- The sprint: its speed, its button, and that it can't be used to circle a nearby enemy.
- The red charge: it now steers toward you while it runs, and a roll shakes it off.
- The pause menu, and the health bar over the valley's giant instead of numbers.
- Every sound. They were checked by measurement only; nobody has listened to them.
- Tamza's threshing floor as a setting.

Who the hero is stays undecided on purpose. The player figure is a neutral stand-in.

## Known rough edges
- The giant's orange warning glow reads yellow against the gold hill.
- The tunic is stiff during rolls.
- Goats walk through things.

## Next
1. Check flicker, shadows and speed on Imad's PC. Ask first, the graphics card may be busy.
2. A larger world that plays like a game rather than a tutorial (Imad's wish, 2026-12-24).
3. Movement and animation of both bodies.

Later: our own giant, a source for realistic animation, a home for large assets, the license (issue 18).

## How we work
Imad directs and playtests, and Claude writes the code, tests it and explains the why in plain words.
