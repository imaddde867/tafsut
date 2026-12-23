# Combat (Lies of P style), state as of 2026-12-23

## Hero (`scripts/hero/hero.gd`)
- Movement: 5 m/s run, accel 22, decel 30, turn 8. Approved by Imad, don't change without asking.
- Sprint (hold Ctrl; gamepad: click the left stick once, let it go to stop): 7.5 m/s. Free while exploring, 14 stamina/s
  while an enemy is after you (15 needed to start). Attack, guard and hits end it; a roll doesn't, a jump keeps the speed.
  Within 4 m of a hunting enemy it only works for running away: sprinting circles dodged about 70% of the Brute's swings
  (running: about 30%). Checked by `tests/sprint.gd`. Waiting for Imad's playtest.
- Camera: `scenes/camera/camera_rig.tscn` (top-level Node3D, sphere-cast collision; see docs/scale.md), Lies of P framing: pivot 1.6 m, 2.8 m back, 0.15 m right, FOV 52; lock-on 3.4 m back, 0.85 m right. Mouse 0.0015, smoothing 12, lock smoothing 7.
  Lock-on (Q / MMB) drives camera yaw toward the target; wheel or fast flick switches target.
- Attack (LMB): 3-hit looping combo, 10/10/25 dmg, 7/7/14 poise, 16 stamina per swing.
  Buffered clicks fire when the blade stops; jump, dodge, guard and getting hit cancel attacks.
- Guard (RMB hold): 20% damage through, stamina cost 1.5x damage. Perfect guard if raised <= 0.15 s
  before impact: no damage, 35 poise to attacker. Guard breaks (0.8 s helpless) when stamina is below
  1.5x the incoming damage; 60% of that hit then gets through.
- Dodge (Shift): 3.8 m roll, i-frames 0.03-0.30 s; no input = backstep.
- Stamina: 100 max, regen 35/s after 0.6 s. Costs: swing 16, dodge 20, jump 8.
- Hit stun 0.4 s when hit (no jumping or dodging out of it). Fatal Attack (LMB within 3 m of a groggy enemy): 60 dmg.
- Stones and walls taller than the chest stop every blow, both ways, and the giant walks around them instead of swinging at them.
- An attack pressed during a roll comes out when the roll ends. Next to a groggy enemy it is a Fatal Attack.
- Hit-stop freezes go through `HitStop.request(seconds)` (`scripts/core/hit_stop.gd`), never `Engine.time_scale` directly.

## Brute (`scripts/enemies/brute.gd`, scene `scenes/enemies/brute.tscn`)
- 200 HP, 4.2 m/s, poise 100 (drains after 2.5 s), groggy 3 s.
- Moves (data files in `resources/attacks/brute/`): slam 22, delayed slam 26 (0.85-1.45 s hold), sweep combo 14+16,
  jab 12, red unblockable charge 35 (3.5-6 m, 5 s cooldown).
- States: IDLE, CHASE, WINDUP, ATTACK, RECOVER, GROGGY (Fatal prompt), DOWN (1.6 s after a Fatal), DEAD.
- Orange glow = blockable, red = unblockable. Tracks the hero during windup, commits in the last 0.15 s (charge: 0.2 s,
  but it keeps turning toward you while it runs, so running aside is not enough. A roll makes it lose its aim. A sideways sprint
  that starts early still gets clear, see the open issues).
- Windup jitter +/-15%, 35% follow-up chains, circles the hero sometimes, retaliating jab after 3 quick hits.

## Controls
Keyboard/mouse: WASD move, Ctrl (hold; Option on a Mac) sprint, LMB attack, RMB guard, Shift dodge, Space jump, Q or MMB lock on,
wheel or fast mouse flick switch target, Esc frees the mouse, F1 hides help, F11 fullscreen.
The screen names the buttons of the device used last (`scripts/ui/controls.gd`).
Gamepad (Xbox names): left stick move, left stick click sprint, right stick look, RB attack, LB guard, B dodge, A jump,
R3 lock on, right stick flick switch target, Start frees the mouse, Back hides help.

## Balance check
Bot fights (`tests/balance_bots.gd`): a masher must lose, a perfect-guard-and-punish player must win.
Last result (2026-12-18, after the structure refactor): masher 0/4, skilled 4/4.

## Collision layers
1 world, 2 hero, 3 (value 4) enemies, 4 (value 8) arena boundary (named in Project Settings > Layer Names). Hero mask 13, Brute mask 11, camera mask 1, hero hitbox mask 4, enemy attack box mask 2.
