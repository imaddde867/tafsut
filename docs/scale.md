# World scale

1 Godot unit = 1 meter. Everything is built to real human proportions.

| Thing | Size |
|---|---|
| Hero | 1.8 m tall, 0.6 m wide (capsule) |
| Run speed | 5 m/s (action-adventure jog), ~0.25 s to full speed |
| Jump | 1.2 m apex (tap = ~0.6 m), ~0.55 s in the air |
| Floor grid | thin line every 1 m, thick line every 5 m |
| Arena floor | 30 x 30 m |
| Pillars | 4 m tall, on a 10 x 10 m square |
| Crates | 1 m cubes |
| Steps (east side) | 0.5 m, 1.0 m, 1.5 m (1.5 m is intentionally too high to jump) |
| Doorway (north) | 1.2 m wide, 2.2 m high |
| Grey figure | 1.8 m, a copy of the hero's size for comparison |

## Camera
Third person, slightly over the right shoulder. Pivot at 1.55 m, 4.0 m back, 0.45 m right,
starts tilted 15 degrees down, 62 degree vertical field of view. Mouse orbits, pitch -60..+20.
The pivot trails the hero a little (softer vertically so jumps don't jolt). A sphere cast keeps
the camera out of walls: snaps in instantly, slides back out gently. Enemies never push it.
Lock-on aims yaw at the target and tilts to frame its chest; mouse pitch is ignored while locked.
