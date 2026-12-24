# Visual identity

Approved by Imad on 2026-12-24, from the three pictures below. This is the target for everything we build next.
Nothing here is in the game yet: these are Blender stills with glow, sparks and final colours added afterwards.

**The look is stylized realism:** real materials and believable light, with few, big, readable shapes and strong colour.
References: Lies of P, Ghost of Tsushima, Dark Souls 3.

## One place, three hours
| Day | Late afternoon | Night |
|---|---|---|
| ![Day](look/day.jpg) | ![Late afternoon](look/late_afternoon.jpg) | ![Night](look/night.jpg) |
| Calm, explore | Haze and low sun, something feels wrong | Fires lit, the giant is awake |

The place stays the same. Only the light, the haze and what is happening change.

## What makes it work
- **Composition:** one tall stone close by, a path leading in, a small figure seen from behind, soft hills far away.
- **Few things, well made:** golden grass, one kind of tree, low palms, stones. No clutter.
- **Haze gives depth.** Far things fade into the colour of the sky. In the late afternoon the haze glows toward the sun.
- **One warm and one cool colour per hour.** Gold grass and blue cloak by day, amber haze and dark cloak in the late afternoon, orange fire and blue night.
- **Fire is the only warm light at night,** so it tells you where to look.
- **One wind** bends the grass and moves the cloak.
- **Materials show age:** cracked stone, worn bronze, coarse wool, matted fur.
- **True to northern Morocco:** wild olive, mastic, dwarf palm, tall diss grass. No pampas grass (it is South American).
- **Signs of people:** fire pits, small cairns, cut branches.

## Starting numbers for Godot
From the Blender scene. Expect to retune them by eye.

| | Day | Late afternoon | Night |
|---|---|---|---|
| Sun or moon height | 43° | 8.5° | 36° (moon) |
| Direction, from the view ahead | 62° left | 21° right | 40° left |
| Light colour (linear RGB) | 1, .93, .80 | 1, .56, .24 | .42, .60, 1 |
| Haze colour (linear RGB) | .42, .56, .76 | .60, .37, .21 | .03, .058, .105 |
| Haze toward the light | .60, .68, .76 | 1.15, .62, .27 | .036, .066, .115 |
| Haze distance scale | 620 m | 120 m | 62 m |
| Fire colour (linear RGB) | none | none | 1, .42, .13 |

Tone mapping: AgX.

## Still open
- The hero's identity and design. The cloaked figure is a stand-in.
- The giant's design. The minotaur is a stand-in, not our own creature from Amazigh tales. The sculpt has about a million triangles and no skeleton.
- Whether Godot gets this close at a smooth frame rate. Not tested.
- How realistic animation will be made.
- Diss grass is native to Morocco, but we have not confirmed it at Msoura itself.

## Credits
Keep these with the pictures. The three works below are CC BY and were changed for this study.
- Giant: [Minotaur](https://sketchfab.com/3d-models/b7daaf8ad19045bb8f4faca4efd30841) by Gabor Kis-Juhasz
- Hero's body: [Barbarian](https://sketchfab.com/3d-models/5bfda9b6193c434db40b4435b822b8c3) by nadiiaplaunova
- One standing stone: [Men Marz](https://sketchfab.com/3d-models/2b663b9f273b4d3087a52916c4957005) by Loïc Norgeot
- Other rocks, plants, ground and skies: [Poly Haven](https://polyhaven.com) (CC0)
- Vegetation source: [study of two sacred groves near Tangier](https://herbmedit.org/storage/2423/16-0897.pdf)

The models and the Blender scene are kept outside this repository, in the project files under `look-study/v3/`.
