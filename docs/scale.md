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
Third person, centered behind the hero. Pivot at 1.5 m (shoulder height), 4.5 m back,
tilted 15 degrees down, 70 degree field of view. Mouse orbits, pitch limited to -60..+20 degrees.
The spring arm pulls the camera in when a wall is in the way.
