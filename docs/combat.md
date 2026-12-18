# Combat (Lies of P style), state as of 2026-12-18

## Hero (`scripts/hero.gd`)
- Movement: 5 m/s run, accel 22, decel 30, turn 8. Approved by Imad, don't change without asking.
- Camera: custom rig `CameraArm` (top-level Node3D, sphere-cast collision; see docs/scale.md), Lies of P framing: pivot 1.6 m, 2.8 m back, 0.15 m right, FOV 52; lock-on 3.4 m back, 0.85 m right. Mouse 0.0015, smoothing 12, lock smoothing 7.
  Lock-on (Q / MMB) drives camera yaw toward the target; wheel or fast flick switches target.
- Attack (LMB): 3-hit looping combo, 10/10/25 dmg, 7/7/14 poise, 16 stamina per swing.
  Buffered clicks fire when the blade stops; jump, dodge, guard and getting hit cancel attacks.
- Guard (RMB hold): 20% damage through, stamina cost 1.5x damage. Perfect guard if raised <= 0.15 s
  before impact: no damage, 35 poise to attacker. Out of stamina while blocking = guard break (0.8 s).
- Dodge (Shift): 3.8 m roll, i-frames 0.03-0.30 s; no input = backstep.
- Hit stun 0.4 s when hit. Fatal Attack (LMB near a groggy enemy): 60 dmg.

## Brute (`scripts/enemy.gd`)
- 200 HP, 4.2 m/s, poise 100 (drains after 2.5 s), groggy 3 s.
- Moves (data in `ATTACKS`): slam 22, delayed slam 26 (0.85-1.45 s hold), sweep combo 14+16,
  jab 12, red unblockable charge 35 (3.5-6 m, 5 s cooldown).
- Orange glow = blockable, red = unblockable. Tracks the hero during windup, commits in the last 0.15 s.
- Windup jitter +/-15%, 35% follow-up chains, circles the hero sometimes, retaliating jab after 3 quick hits.

## Balance check
Bot fights: a LMB masher must lose, a perfect-guard-and-punish player must win.
Last result: masher 0/4, skilled 4/4.

## Collision layers
1 world, 2 hero, 3 (value 4) enemies. Hero mask 5, enemy mask 3, hero hitbox mask 4, enemy attack box mask 2.
