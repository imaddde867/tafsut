# World scale

1 Godot unit = 1 meter. Everything is built to real human proportions.

| Thing | Size |
|---|---|
| Hero | 1.8 m tall, 0.6 m wide (capsule) |
| Run speed | 5 m/s (action-adventure jog), ~0.25 s to full speed |
| Sprint speed | 7.5 m/s |
| Jump | 1.2 m apex (tap = ~0.6 m), ~0.55 s in the air |
| Floor grid | thin line every 1 m, thick line every 5 m |
| Tamza's floor | round, 23 m across, ring wall about 1 m high |
| Training room floor | 30 x 30 m |
| Pillars | 4 m tall, on a 10 x 10 m square |
| Crates | 1 m cubes |
| Steps (east side) | 0.5 m, 1.0 m, 1.5 m (1.5 m is intentionally too high to jump) |
| Doorway (north) | 1.2 m wide, 2.2 m high |
| Grey figure | 1.8 m, a copy of the hero's size for comparison |

## Camera
Modeled on Lies of P: close and nearly level, hero almost centered and cut off around the knees.
Pivot at 1.6 m, 2.8 m back, 0.15 m right, starts tilted 5 degrees down, 52 degree vertical FOV.
Mouse orbits, pitch -60..+20. The pivot trails the hero a little (softer vertically).
A sphere cast keeps the camera out of walls: snaps in instantly, slides back out gently.
Lock-on eases to a wider framing (3.4 m back, 0.85 m right) so the hero doesn't hide the enemy,
aims at the target's chest; mouse pitch is ignored while locked.
