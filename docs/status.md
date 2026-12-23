# Where we are

Last updated 2026-12-23. Read this first when picking the project up again, then `architecture.md`.

## Setting up a new machine
1. Install Godot 4.8 stable (the standard version, not .NET). Blender 5.3 is only needed to rebuild models or sounds.
2. `git clone https://github.com/imaddde867/tafsut.git`, then `git checkout claude/bodies-and-fight-sounds`. Until the pull requests are merged, `main` does not have the valley.
3. Open `project.godot` in Godot. The first opening takes longer because it imports the assets. Press F5 to play.
4. Set the commit email in the new copy to the GitHub no-reply address: this repository is public.

## Branches, each built on the one before
| Pull request | Branch | Adds |
|---|---|---|
| 1 | `claude/tamza-threshing-floor` | Tamza's threshing floor, the first arena |
| 2 | `claude/first-valley-300bc` | The open valley, village, path and stone ring |
| 3 | `claude/bodies-and-fight-sounds` | Moving bodies and fight sounds. **Newest, has everything** |

All three are drafts and none is merged. Merge in the order 1, 2, 3, only when Imad says so.

## Approved by Imad, do not change without asking
- Movement, combat and camera feel. Numbers are in `combat.md`; `tests/feel_metrics.gd` checks them.
- Combat direction: deliberate and punishing one-on-one fights in the style of Lies of P.
- Enemies keep tracking during windups. A sideways step must never be a safe answer.
- Lock-on must not switch targets on normal mouse movement.
- Controls are always listed on screen.
- The overall direction of the vision board.

## Proposals, waiting for Imad's playtest
- The era (around 300 BC), the place, the lost-goat story and every spoken line.
- The flat look as the final style, and the look of both bodies.
- Every sound. They were checked by measurement only; nobody has listened to them.
- Tamza's threshing floor as a setting.

Who the hero is stays undecided on purpose. The player figure is a neutral stand-in.

## Known rough edges
- The giant's orange warning glow reads yellow against the gold hill.
- The tunic is stiff during rolls.
- Goats walk through things.

## Next
Imad plays the valley and says what felt wrong. Fix that before adding more. Later idea from Imad: a sprint.

## How we work
Imad directs and playtests, and Claude writes the code, tests it and explains the why in plain words.
