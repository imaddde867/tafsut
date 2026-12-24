# Levels

## The first valley (`scenes/levels/first_valley.tscn`), the game starts here
A small open valley in the north of today's Morocco, imagined around 300 BC: a village, a land to wander,
and a ring of standing stones on the hill where the Brute waits. The era and this first place are proposals.

**Why this shape:** the stones and their smoke stand on the skyline from the first step, so the player always
knows where the story is and can take any way there. Three paths leave the village and meet at the ring:

| Way | What is on it |
|---|---|
| East | Goat pen, stream, giant footprints, the falling water (heals, and becomes the place you wake up), ford to a stone that never arrived |
| Middle | Short and direct |
| West | Barley field, the climb to the lookout: elephants on the plain, the sea |

**Story, in any order:** the shepherd misses a goat, something heavy walked after her. Beat the giant, call the goat,
lead her home. Nothing is locked. Lines live in `scripts/levels/first_valley.gd`.

### Rules to keep when changing it
- The ring is the scene of the approved pictures, piece by piece (`tools/look/ring_picture.npz`): stones, plants, path and
  hills. Seen from the way in (camera at -6.2, -27.5, looking north) it must keep matching `docs/look/day.jpg` and `night.jpg`.
- **The fight is at night.** By day and in the evening light the ring is empty and its fires are cold. Resting at the ashes
  brings the night, the fires and the giant; resting at the village fire turns night to day and back. The giant is in the
  group `enemy` only while he is there. Tests that need him set the hour to night first.
- Who the hero is stays open: nobody in the valley names them or says where they come from.
- Ground, paths, plants, colliders and the edge of the land come from `layout.json`, written by `tools/look/build_land.py`.
  People, props, sounds, sun, fog and story spots are placed in the scene. Nodes in the group `on_ground` are set down
  on the ground when the level loads, so only their x and z matter.
- After moving stones, hills or villagers, bake the Brute's walking map of the whole valley again (second command).

### Rebuilding
```
python tools/look/build_land.py . [heights] [cover] [water] [far] [layout]
python tools/look/build_grass.py
godot --headless --path . --import
godot --headless --path . --script res://tools/bake_valley_navmesh.gd
```
The Python scripts need numpy, scipy and pillow; those that read models also need `bpy` (Blender as a Python package).
The plan of the land is in `valley_plan.py`. `tools/shoot.gd` takes pictures without playing. Sources and licences:
`visual_identity.md`.

### What is real and what is invented
Documented:
- **Mzora (Msoura)**, near Asilah: about 167 stones around a mound, most of them low, the tallest over 5 m and called
  El Uted, "the peg", with the taller stones in the west. Usually dated to the 4th or 3rd century BC, not certain. A
  legend makes it the tomb of the giant Antaeus. ([Msoura](https://en.wikipedia.org/wiki/Msoura),
  [Wondermondo](https://www.wondermondo.com/msoura-stone-circle/))
- **Round houses** of wattle and daub, probably with plant roofs, a square house on a stone base, barley, goats, sheep,
  cattle, grinding stones and handmade pots: the settlement of Kach Kouch.
  ([Antiquity, 2025](https://www.cambridge.org/core/journals/antiquity/article/rethinking-late-prehistoric-mediterranean-africa-architecture-farming-and-materiality-at-kach-kouch-morocco/62D5077593941A815BA6B1C14E9185BB))
- **The long house like an upturned boat**: Sallust describes such houses, *mapalia*, for the Numidians.
  ([Jugurtha 18](https://lexundria.com/sal_jug/18/r))
- Wild olive, mastic and dwarf palm grow in this region. Pliny writes of elephants in Mauretania (*Natural History* 8).

Stretched:
- Kach Kouch was left around 600 BC and Sallust wrote in the 1st century BC about lands further east. Using both for
  300 BC here is a guess.
- Our ring has fewer stones than Mzora, and its mound is a low rise at the north end so there is room to fight.
- The two great stones at the way in, with fires on both sides, are ours.

Invented, or without a source yet:
- This valley, its people, everything they say, the giant, the goat, the footprints, the abandoned stone.
- Clothes, hides on frames, asphodel and poppies, the snowy mountains so close by.

## Tamza's threshing floor (`scenes/levels/tamza_floor.tscn`)
A round paved threshing floor high in the Atlas, abandoned since the ogress moved into the cave above it.

**Why this place:** a threshing floor is round, flat and empty, so it is naturally a duel arena. The
fighting space has no obstacles and no corners, so the Brute can't get stuck without pathfinding.

| Bearing | What is there |
|---|---|
| North | Low cliff, rock ledge, Tamza's cave, bones, an oversized hand mill |
| East | Drop into the valley, distant snowy ridges |
| South | Gate choked with fallen stone, two piers, juniper tree. The hero starts here |
| West | Ruined granary, storage jars, mountain slope |

### Rules to keep when changing it
- Nothing solid inside 11.6 m of the center.
- Nothing taller than about 1.1 m between 11.6 m and 15 m: the camera swings through that band.
- `Gameplay/Boundary` (physics layer 4) stops characters, not the camera. The ring wall has its own low
  collision, so the camera looks over it.
- Keep the scene cool and muted, tonemapping on Filmic and glow off. Orange and red are reserved for the
  Brute's attack warnings; ACES or glow washes both toward white.
- Sun, fog, sky and prop positions are edited in the scene. Rock, wall and ground shapes come from the script.

### Rebuilding the models
```
"C:/Program Files/Blender Foundation/Blender 5.3/blender.exe" -b --factory-startup --python tools/blender/build_tamza_site.py
```
Add `-- cliff grass` to rebuild only some parts. All models and textures are generated by that script; no
downloaded assets. Colors live in `assets/materials/tamza_floor/`.

### What is real and what is invented
- Checked: *anrar* is the word for the threshing floor in High Atlas sources (*tawala n anrar*, threshing in
  turns). Collective stone or earth granaries (*agadir*, *ighrem*) are real, and Megdaz in the High Atlas has them.
  Tales about Lunja and an ogress with a den are told across the Maghreb.
- Not confirmed by a source yet: the name Tamza for the ogress, and the exact look of a High Atlas threshing
  floor (round, slab-paved, ring-walled). Check with a knowledgeable person before presenting them as fact.
- Invented for the game: this site, its abandonment, the cave beside it, the oversized mill, the bones.
