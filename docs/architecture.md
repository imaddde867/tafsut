# Architecture (how the code is organized)

Written so a new session (or a new collaborator) can find things fast. Last updated 2026-12-23.

## Folders
| Folder | What lives there |
|---|---|
| `scripts/core/` | Shared building blocks: `Combatant` (anything that can be hit), `HitData` (one hit), `HitStop` (impact freezes) |
| `scripts/hero/`, `scenes/hero/` | The player character |
| `scripts/camera/`, `scenes/camera/` | `CameraRig`, the Lies of P style third-person camera (a child of the hero, but independent code) |
| `scripts/enemies/`, `scenes/enemies/` | `EnemyBase` (shared enemy plumbing), `Brute`, `Dummy`, and the `AttackData` / `AttackHit` resource types |
| `resources/attacks/<enemy>/` | Enemy moves as data (`.tres`), editable in the Inspector |
| `scripts/ui/` | HUD, pause menu (added by the HUD), story prompts, button names (`Controls`) |
| `scenes/levels/`, `scripts/levels/` | Levels: `first_valley.tscn` (the game starts here, see `docs/levels.md`), `tamza_floor.tscn` and `arena.tscn` (grey-box training room with the dummy; the feel tests run in it) |
| `assets/models/<level>/`, `assets/materials/<level>/` | A level's models and the materials they use |
| `tools/blender/` | Scripts that generate the models and textures |
| `scripts/world/`, `scenes/world/` | Life in a level: things to talk to or use, villagers, goats, birds, fire, smoke, sound |
| `tools/audio/` | Script that generates the sounds |
| `tests/` | Headless test scripts (see below) |

## Rules that keep it scalable
- **Damage goes through `Combatant.take_hit(hit: HitData)`.** Attack code never cares what it hits.
- **Every character splits `Pivot` (facing, hitboxes) from `Visual` (model, tilt, squash).** When real
  models and animations arrive they go under `Visual`; collision never moves with visual effects.
- **The hero has one explicit `state`** (FREE, GUARD, ATTACK, DODGE, STUN, FATAL, DEAD); transitions go
  through `_set_state()`, which cleans up whatever was left.
- **Input only records intent; actions happen on the physics tick** (60 Hz), so timing is the same at
  any frame rate. Physics interpolation is on: call `reset_physics_interpolation()` after teleports,
  run tweens with `TWEEN_PROCESS_PHYSICS`.
- **Attack timing is data and timers, tweens only display it.** Swap tweens for animations freely.
- **Freeze frames only via `HitStop.request()`.**
- Groups: the hero is in `player`, enemies in `enemy` (set in the scene files).
- Physics layers: 1 world, 2 hero, 3 enemy, 4 boundary (named in Project Settings). Boundary stops
  characters but not the camera.

## Bodies and fight sounds
Both only watch the fight. The fight code still moves its simple weapon pivot, and the body holds that weapon, so timings, reach and warnings cannot change because of an animation.

- `scripts/characters/body_rig.gd` poses a model made of rigid parts (arms follow the weapon, feet follow the real movement). `hero_body.gd` and `brute_body.gd` say what each fighter is doing.
- `scripts/characters/fight_sounds.gd`, `hero_sounds.gd`, `brute_sounds.gd` play the sounds.
- **F2** in the game swaps bodies and capsules. To remove a body or its sounds for good, delete the `Pivot/Body` or `Sounds` node in `scenes/hero/hero.tscn` or `scenes/enemies/brute.tscn`.
- **To replace the player's figure** (it is a neutral stand-in on purpose): make a model with the same part names as `assets/models/characters/wanderer.glb`, set it as `model` in `scenes/hero/hero_body.tscn`, and adjust the proportions there.
- Rebuild the models: `blender -b --factory-startup --python tools/blender/build_characters.py -- wanderer giant`. Rebuild the sounds: `blender -b --factory-startup --python tools/audio/build_fight_sounds.py`.

## Adding a new enemy type
1. Make `scenes/enemies/<name>.tscn` with the Pivot/Visual layout (copy `brute.tscn`).
2. If it fights like the brute, reuse `brute.gd` and give it its own moveset: new `.tres` files in
   `resources/attacks/<name>/`. For different behavior, write a new script that `extends EnemyBase`.

## Tests (run from the project folder)
```
godot --headless --fixed-fps 60 --path . --script res://tests/regressions.gd   # bug regressions, PASS/FAIL
godot --headless --fixed-fps 60 --path . --script res://tests/feel_metrics.gd  # frame-exact feel numbers
godot --headless --fixed-fps 60 --path . --script res://tests/balance_bots.gd  # masher must lose, skilled must win
godot --headless --fixed-fps 60 --path . --script res://tests/charge.gd        # the red charge: running aside is hit, a timed roll escapes
godot --headless --fixed-fps 60 --path . --script res://tests/tamza_floor.gd   # the level: no escapes, no stuck Brute, camera room, fights
godot --headless --fixed-fps 60 --path . --script res://tests/bodies.gd        # visible weapons, warnings and sounds agree with the real fight
godot --headless --fixed-fps 60 --path . --script res://tests/first_valley.gd  # the valley: paths, edges, giant, story, fights. Add `-- walk` (or edge, brute, chase, home, story, fight) for one part
godot --headless --fixed-fps 60 --path . --script res://tests/sprint.gd        # sprint: speed, stamina, how it ends, no circling, level edges. Add `-- rules` (or strafe, valley, floor) for one part
godot --headless --fixed-fps 60 --path . --script res://tests/screen.gd        # on-screen buttons, bars and enemy labels
godot --headless --fixed-fps 60 --path . --script res://tests/pause.gd         # pausing freezes the fight, and menu presses never reach the hero
```
Run all of them after any change to combat or movement, and the matching level test after any change to a level. `feel_metrics` hit frames, distances and camera
positions must not change unless a feel change was intended. (Stamina values printed after a hit can
wobble slightly between machines because hit-stop runs on real time.)

## Not built yet (planned)
- Pathfinding for more enemies. The Brute already walks around obstacles when a level has a NavigationRegion3D (the first valley does).
- A level/encounter manager that sets spawn points and hands enemies their target (`Brute.set_target`).
