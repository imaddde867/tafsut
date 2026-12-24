"""Writes everything about the valley's land that valley_world.gd needs: heights, ground cover, water, the country
around it, and where every plant and stone stands.

  python tools/look/build_land.py <project folder> [heights] [cover] [water] [far] [layout]

Afterwards bake the giant's walking map again: see docs/levels.md. Shape and plan: valley_plan.py."""
import json
import math
import os
import sys

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from meshio import write_glb
from valley_plan import *

ROOT = sys.argv[1]
ONLY = sys.argv[2:]
OUT = ROOT + "/assets/models/valley/land/"
os.makedirs(OUT, exist_ok=True)
VILLAGE_PLAN = json.load(open(ROOT + "/scenes/world/village/village_props_layout.json"))
SPRING_POOL = (55.5, -15.5)


def normals(x, z, f, e=0.6):
    dx, dz = f(x + e, z) - f(x - e, z), f(x, z + e) - f(x, z - e)
    n = np.stack([-dx, np.full_like(dx, 2 * e), -dz], -1)
    return n / np.linalg.norm(n, axis=-1, keepdims=True)


# --- Ground cover ------------------------------------------------------------------------------

def cover():
    """Two pictures of the ground, 0.25 m per pixel.
    ground_mask: r trodden, g wet bank, b ploughed field; r and b together = the cold bare floor inside the stones.
    ground_cover: r how much tall grass, g how much short grass, b how green."""
    g = (np.arange(1024) + 0.5) * 0.25 - 128
    parts = [cover_strip(*np.meshgrid(g, rows)) for rows in np.split(g, 16)]     # in strips: the whole thing at once needs too much memory
    save("ground_mask", np.concatenate([p[0] for p in parts]))
    save("ground_cover", np.concatenate([p[1] for p in parts]))


def cover_strip(x, z):
    p = np.stack([x, 0 * x, z], -1)
    wob = 0.45 * vnoise(p * 0.55, 411) + 0.25 * vnoise(p * 1.7, 412)
    dp = np.full_like(x, 1e9)
    for line, w in PATHS:
        dp = np.minimum(dp, dist_to(line, x, z)[0] - w)
    for c, r in (((0.5, 64), 8.5), (LOOKOUT, 3.0), ((PEN[0], PEN[1]), 4.6), ((71, -2), 3.5)):
        dp = np.minimum(dp, np.hypot(x - c[0], z - c[1]) - r + wob * 2.4)
    for x0, z0 in GATE_FIRES:
        dp = np.minimum(dp, np.hypot(x - x0, z - z0) - 1.0 + wob * 0.6)
    for h in HUTS:   # trodden around every house, most at the door
        dp = np.minimum(dp, np.hypot(x - h[0], z - h[1]) - h[2] - 0.75 + wob)
    dp = np.minimum(dp, np.hypot(x - STORE[0], z - STORE[1]) - 3.7 + wob)
    path = smooth(0.35, -0.45, dp + wob)
    ds = dist_to(STREAM, x, z)[0] - 2.0 * bump(x, z, SPRING_POOL, 2, 5.5)
    wet = smooth(0.8, -0.8, ds - 4.5 + wob * 1.6)
    ca, sa = math.cos(FIELD[4]), math.sin(FIELD[4])
    fx, fz = (x - FIELD[0]) * ca + (z - FIELD[1]) * sa, -(x - FIELD[0]) * sa + (z - FIELD[1]) * ca
    df = np.maximum(np.abs(fx) - FIELD[2], np.abs(fz) - FIELD[3])
    field = smooth(0.3, -0.3, df + wob)
    mask = np.stack([path * (1 - wet), wet, field], -1)

    s = slope(x, z)
    flat = smooth(1.3, 0.8, s)
    patch = fbm(p * 0.045, 3, 431)                      # where the tall grass thins out
    near_path = smooth(-0.1, 1.2, dp + wob * 0.9)
    bare = np.maximum.reduce([smooth(0.2, -0.6, dp + wob), field, smooth(0.7, 0.0, ds - 3.2 + wob)])
    in_ring = smooth(3.0, -1.0, (((x - RING[0]) / RING_AX[0]) ** 2 + ((z - RING[1]) / RING_AX[1]) ** 2 - 1) * 11)
    tall = near_path * flat * (1 - bare) * np.clip(1.0 + 1.0 * patch, 0.45, 1) * (1 - 0.12 * in_ring)
    short = flat * (1 - bare) * np.clip(1.15 - 0.85 * tall, 0, 1) * smooth(-0.35, 0.6, dp + wob * 0.6)
    green = np.clip(smooth(13, 3, ds) * 0.95 + 0.30 * smooth(0.1, 0.5, fbm(p * 0.03, 3, 432)) + 0.42 * smooth(1.3, 0.1, dp), 0, 1)
    return mask, np.stack([tall, short, green], -1)


def save(name, a):
    Image.fromarray((np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8)).save(OUT + name + ".png")


# --- Water -------------------------------------------------------------------------------------

def water():
    """A ribbon along the stream. Colour r = foam, g = steepness (0 calm, 1 falling), b = 0 middle, 1 edge.
    Texture coordinates run with the water, in meters."""
    line = np.concatenate([UPSTREAM[:0:-1], STREAM, DOWNSTREAM[1:]])
    before, after = len(UPSTREAM) - 1, len(DOWNSTREAM) - 1
    t = (np.arange(len(line)) - before) * 0.5 / STREAM_LEN
    lv = water_level(np.clip(t, 0, 1)) + 0.05 * 0.5 * np.maximum(before - np.arange(len(line)), 0) - 0.012 * 0.5 * np.maximum(np.arange(len(line)) - before - len(STREAM), 0)
    d = np.gradient(line, axis=0)
    d /= np.linalg.norm(d, axis=1)[:, None]
    side = np.stack([-d[:, 1], d[:, 0]], 1)
    wide = 4.4 + 2.6 * np.exp(-((line[:, 0] - 55.5) ** 2 + (line[:, 1] + 15.5) ** 2) / 22)
    steep = np.clip(np.abs(np.gradient(lv)) * 5 - 0.12, 0, 1)
    foam = np.clip(steep + np.exp(-np.abs(t - 0.361) * 70) * 0.9, 0, 1)
    ks = np.linspace(-1, 1, 15)
    v = np.stack([np.stack([line[:, 0] + side[:, 0] * k * wide, lv + 0.05 * steep * vnoise(np.stack([np.full(len(t), k * 4.0), t * 0, t * 900], 1), 71),
                            line[:, 1] + side[:, 1] * k * wide], 1) for k in ks], 1)
    uv = np.stack([np.stack([k * wide, np.arange(len(t)) * 0.5], 1) for k in ks], 1)
    c = np.stack([np.stack([foam, steep, np.full(len(t), abs(k))], 1) for k in ks], 1)
    n = np.zeros_like(v)
    gu, gv = np.gradient(v, axis=0), np.gradient(v, axis=1)
    n = np.cross(gu, gv)
    n *= np.sign(n[..., 1:2])
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    write_glb(OUT + "water.glb", {"Water": [grid(v, n, uv, c)]})


def grid(v, n, uv=None, c=None):
    a, b = v.shape[:2]
    i = np.arange(a * b).reshape(a, b)
    q = np.stack([i[:-1, :-1], i[1:, :-1], i[1:, 1:], i[:-1, 1:]], -1).reshape(-1, 4)
    f = np.concatenate([q[:, [0, 1, 2]], q[:, [0, 2, 3]]])
    p = v.reshape(-1, 3)
    face = np.cross(p[f[:, 1]] - p[f[:, 0]], p[f[:, 2]] - p[f[:, 0]])
    flip = (face * n.reshape(-1, 3)[f[:, 0]]).sum(1) < 0      # glTF fronts wind counter-clockwise
    f[flip] = f[flip][:, ::-1]
    r = lambda q: None if q is None else q.reshape(-1, q.shape[-1])
    return dict(v=p, n=r(n), uv=r(uv), c=r(c), f=f)


# --- The country around ------------------------------------------------------------------------

def far():
    """Squares around the valley, each a bit further out. The first one is the edge of the inner ground, point for point."""
    half = (N - 1) / 2 * CELL
    e = np.arange(-half, half) / half
    o = np.ones_like(e)
    ring = np.concatenate([np.stack([e, -o], 1), np.stack([o, e], 1), np.stack([-e, o], 1), np.stack([-o, -e], 1)])
    sizes = [half]
    while sizes[-1] < 3600:
        sizes.append(sizes[-1] * 1.022 + 1.2)
    rows = []
    for k, s in enumerate(sizes):
        # squares turn into circles, so the horizon has no corners
        rnd = smooth(half, 900, s)
        q = ring * s * (1 - rnd + rnd / np.linalg.norm(ring, axis=1, keepdims=True))
        rows.append(np.concatenate([q, q[:1]]))
    q = np.array(rows)
    x, z = q[..., 0], q[..., 1]
    H = land(x, z)
    H[0] = ground(x[0], z[0])
    n = normals(x, z, land, 1.0)
    n = np.where((x[..., None] ** 2 + z[..., None] ** 2) > 500 ** 2, normals(x, z, country, 5.0), n)
    v = np.stack([x, H, z], -1)
    write_glb(OUT + "country.glb", {"Country": [grid(v, n)]})
    print("country", v.shape)


# --- Where things stand ------------------------------------------------------------------------

SCANS = {"stone_1": (.70, .55), "stone_4": (.75, .99), "stone_5": (.39, .55), "stone_menhir": (.52, .23), "stone_3": (1.63, 2.08), "stone_6": (1.05, 1.8)}
MID = {"stone_1": (-.04, -.015), "stone_4": (-.075, .055), "stone_5": (-.005, -.005), "stone_menhir": (0, .005), "stone_3": (-.015, -.03), "stone_6": (-.015, -.03)}


def layout():
    rng = np.random.default_rng(7)
    items = {k: [] for k in ("olive", "bush_0", "bush_1", "bush_2", "palm", "diss", "reed", "barley", "rock", "pebble", "grit", "branch")}
    stones, taken, solid, soft, distant = [], [], [], [], []

    def put(kind, x, z, s, yaw=None, sink=0.0):
        if in_picture(x, z):
            return
        items[kind].append([round(float(v), 2) for v in (x, float(ground(x, z)) - sink * s, z, rng.uniform(0, 6.28) if yaw is None else yaw, s)])

    trails = np.concatenate([np.concatenate([l, np.full((len(l), 1), w)], 1) for l, w in PATHS])
    to_path = lambda x, z: float((np.hypot(trails[:, 0] - x, trails[:, 1] - z) - trails[:, 2]).min())
    to_stream = lambda x, z: float(np.hypot(STREAM[:, 0] - x, STREAM[:, 1] - z).min())
    house_spots = [(h[0], h[1], h[2] + 1.6) for h in HUTS] + [(STORE[0], STORE[1], 4.5), (BOAT[0], BOAT[1], 6), PEN, (71, -2, 7), SPRING_POOL + (5,)]
    house_spots += [(t["x"], t["z"], 1.6) for t in VILLAGE_PLAN["props"]]

    def in_ring(x, z, r):
        return ((x - RING[0]) / (RING_AX[0] + 3 + r)) ** 2 + ((z - RING[1]) / (RING_AX[1] + 3 + r)) ** 2 < 1

    def clear(x, z, r=0.0):
        """Free of paths, water, houses and the stones."""
        if to_path(x, z) < r + 0.5 or to_stream(x, z) < 4.4 + r or in_ring(x, z, r):
            return False
        if math.hypot(x - VILLAGE[0], z - VILLAGE[1]) < 15 + r or math.hypot(x - LOOKOUT[0], z - LOOKOUT[1]) < 5 + r:
            return False
        if abs(x - FIELD[0]) < FIELD[2] + 2.5 + r and abs(z - FIELD[1]) < FIELD[3] + 3 + r:
            return False
        return all(math.hypot(x - a, z - b) > c + r for a, b, c in house_spots + taken)

    def view_of_stones(x, z):
        """The corridor from the start of the game to the ring: nothing tall may stand in it."""
        a = math.degrees(math.atan2(x - 0.4, 85 - z))
        return -17 < a < 3 and z > -70 and z < 85

    def sprinkle(kinds, count, where, size, r=1.0, keep=1.0, sink=0.0, tall=False):
        done = 0
        for _ in range(count * 60):
            if done >= count:
                return
            x, z = where()
            if abs(x) > 126 or abs(z) > 126 or not clear(x, z, r) or float(slope(x, z)) > 0.8 or (tall and view_of_stones(x, z)):
                continue
            put(kinds[rng.integers(len(kinds))], x, z, rng.uniform(*size), sink=sink)
            taken.append((x, z, keep))
            done += 1

    around = lambda cx, cz, sx, sz: lambda: (rng.normal(cx, sx), rng.normal(cz, sz))
    P = np.array(BOUNDARY + BOUNDARY[:1], float)

    def inside():
        while True:
            x, z = rng.uniform(-75, 92), rng.uniform(-98, 98)
            if boundary_dist(x, z) < -1:
                return x, z

    def edge(lo, hi):
        def f():
            k = rng.integers(len(P) - 1)
            e = P[k + 1] - P[k]
            n = np.array([e[1], -e[0]]) / np.linalg.norm(e)
            q = P[k] + e * rng.random()
            if boundary_dist(*(q + n)) < 0:
                n = -n
            return tuple(q + n * rng.uniform(lo, hi))
        return f

    def scan(kind, x, z, yaw, w, h, d, tilt=(0, 0), sink=0.12, block=True, fallen=False):
        """A scanned rock stretched into a box of w x h x d. Its solid box is what the old plan gave it."""
        aw, ad = SCANS[kind]
        mw, md = MID[kind]
        turned = (aw > ad) != (w > d) and kind != "stone_menhir"
        if turned:
            sx, sz = d * 1.12 / aw, w * 1.12 / ad
        else:
            sx, sz = w * 1.12 / aw, d * 1.12 / ad
        flip = rng.random() < .5
        base = rot_y(yaw + (math.pi / 2 if turned else 0) + (math.pi if flip else 0))
        lean = rot_x(tilt[0]) @ rot_z(tilt[1])
        y = float(ground(x, z))
        if fallen:
            m = rot_y(yaw) @ rot_z(math.pi / 2 - 0.06) @ np.diag([d * 1.1 / min(aw, ad) if aw < ad else d * 1.1 / aw, h * 1.05, w * 1.1 / ad])
            at = np.array([x, y + d * .30, z]) - m @ np.array([mw, .5, md])
        else:
            m = lean @ base @ np.diag([sx, h + sink + .06, sz])
            at = np.array([x, y - sink, z]) - m @ np.array([mw, 0, md])
        stones.append([kind] + [round(float(q), 4) for q in np.concatenate([m, at[:, None]], 1).ravel()])
        if block:
            solid.append([round(float(q), 2) for q in ((x, y + .3, z, yaw, h, .9, w) if fallen else (x, y + h * .5 - .1, z, yaw, w, h + .2, d))])

    # --- The ring: stone for stone as in the approved pictures.
    for kind in SCANS:
        for m in picture_pieces(kind):
            x, z = m[0, 3], m[2, 3]
            m[1, 3] += float(ground(x, z))
            stones.append([kind] + [round(float(q), 4) for q in m.ravel()])
            wide, tall, deep = np.linalg.norm(m[:, :3], axis=0)
            solid.append([round(float(q), 2) for q in (x, float(ground(x, z)) + tall * .42, z, math.atan2(-m[2, 0], m[0, 0]), SCANS[kind][0] * wide * .9, tall * .9, SCANS[kind][1] * deep * .9)])
    for m in picture_pieces("trunk"):
        m[1, 3] += float(ground(m[0, 3], m[2, 3]))
        stones.append(["trunk"] + [round(float(q), 4) for q in m.ravel()])
    # The tall ones on the west side. The real tallest is called El Uted, "the peg".
    for x, z, yaw, w, h, d in ((-28.6, -60.2, 1.5, 1.15, 5.4, 0.85), (-28.9, -68.4, 1.62, 1.05, 4.1, 0.8)):
        scan("stone_5", x, z, yaw, w, h, d, (rng.normal(0, .05), rng.normal(0, .05)))
    # And everything else in the pictures: bushes, trees, palms, small rocks, the stones on the path.
    for kind, names in (("olive", ("olive",)), ("bush_0", ("bush_0",)), ("bush_1", ("bush_1",)), ("bush_2", ("bush_2",)), ("palm", ("palm",)), ("diss", ("diss",)),
                        ("rock", ("PH_rock",)), ("pebble", ("PH_namaqualand_rocks",)), ("grit", ("PH_namaqualand_stones",))):
        for m in picture_pieces(*names):
            x, z, s = m[0, 3], m[2, 3], float(np.linalg.norm(m[:, 0]))
            near = max(abs(x), abs(z)) < 125
            here = [x, float((ground if near else land)(x, z)) + m[1, 3], z, math.atan2(-m[2, 0], m[0, 0]), s]
            if near:
                items[kind].append([round(float(v), 2) for v in here])
            else:
                distant.append([kind] + [round(float(v), 2) for v in here])
    for a in np.arange(0, 6.28, 0.094):     # low kerb around the mound
        x, z = MOUND[0] + math.cos(a) * 10.4, MOUND[1] + math.sin(a) * 10.4
        if rng.random() < .12 or z > MOUND[1] + 6:
            continue
        scan(["stone_3", "stone_6"][rng.integers(2)], x, z, -a + math.pi / 2, .85, .36, .55, (rng.normal(0, .08), rng.normal(0, .08)), sink=.15, block=False)
    # --- Stones along the way in: the gate of the village, and lone ones that lead the eye up the hill.
    for kind, x, z, yaw, w, h, d, t in (
            ("stone_5", -5.4, 76.2, .35, 1.75, 4.7, 1.15, (.02, .07)), ("stone_1", 6.3, 78.6, -.4, 1.7, 2.7, 1.2, (-.03, -.06)),
            ("stone_4", -8.4, 78.9, 1.0, 1.3, 1.25, 1.1, (0, .1)), ("stone_1", -11.5, 33.0, .8, 1.2, 2.5, .9, (.05, -.08)),
            ("stone_5", 3.2, 12.0, 0, 1.0, 2.9, .7, (0, -.1)), ("stone_menhir", -12.6, -16.0, .3, 1.3, 2.7, .6, (.06, .05)),
            ("stone_5", 3.0, -26.0, .1, 1.1, 3.1, .8, (.03, .06)), ("stone_1", -44.0, 22.0, .8, 1.3, 2.4, 1.0, (.04, .1)),
            ("stone_menhir", -54.0, -27.0, .6, 1.2, 2.6, .6, (.05, -.05)), ("stone_1", 36.0, 3.0, .2, 1.3, 2.2, 1.0, (0, .09))):
        scan(kind, x, z, yaw, w, h, d, t, sink=.35)
        taken.append((x, z, 1.6))
    # --- The fall runs between boulders.
    i = int(0.348 * len(STREAM))
    q, along = STREAM[i], STREAM[i + 3] - STREAM[i - 3]
    along /= np.linalg.norm(along)
    across = np.array([-along[1], along[0]])
    for k, off, h, sink in ((-3.7, .2, 2.3, .8), (-2.5, .9, 1.35, .6), (-1.0, .3, 1.7, 1.0), (.5, 1.1, 1.0, .6), (1.75, .1, 1.95, .9), (2.8, 1.0, 1.2, .5), (3.9, -.1, 2.5, .8), (-.4, 2.6, .7, .3), (2.2, 3.3, .8, .4), (-2.4, 3.4, .75, .3)):
        x, z = q + across * k + along * off
        kind = ["stone_3", "stone_6", "stone_4"][rng.integers(3)]
        aw, ad = SCANS[kind]
        scan(kind, x, z, rng.uniform(0, 6.28), aw * h * .8, h, ad * h * .8, sink=sink, block=False)
    # One wall for all of them: gaps between boulders are traps.
    x, z = q + along * .7
    solid.append([round(float(v), 2) for v in (x, float(ground(*(q + along * 3))) + .9, z, math.atan2(-across[1], across[0]), 10.0, 3.4, 2.6)])
    # --- Boulders and outcrops.
    for kind, x, z, s in (("stone_3", -66, 7, 1.3), ("stone_6", -64.5, -14, 1.6), ("stone_6", 53.5, -24.5, 2.0), ("stone_3", 62, -17, 1.4), ("stone_4", 60.5, -27.5, 2.6),
                          ("stone_4", 77, -7, 3.1), ("stone_3", 79, 2, 1.9), ("stone_6", 75, 7, 1.7), ("stone_3", -14, 14, 1.15), ("stone_6", -17, 11, 1.1), ("stone_4", 12, 0, 2.0)):
        aw, ad = SCANS[kind]
        h = s * .95
        scan(kind, x, z, rng.uniform(0, 6.28), aw * h * .95, h, ad * h * .95, sink=.25)
        taken.append((x, z, 1.6 * s))
    for _ in range(26):
        x, z = inside()
        if clear(x, z, 1.4) and float(slope(x, z)) > .16:
            kind = ["stone_3", "stone_6", "stone_4"][rng.integers(3)]
            h = rng.uniform(.6, 1.35)
            aw, ad = SCANS[kind]
            scan(kind, x, z, rng.uniform(0, 6.28), aw * h * .95, h, ad * h * .95, sink=.25)
            taken.append((x, z, 2.0))
    cliffs = []
    for kind, x, z, yaw, s, sink in ((1, 66.5, -34.0, 0.5, 1.05, 1.6), (0, 56.0, -30.5, .25, 1.0, 1.0), (1, 86, -22, 1.2, 1.1, 2.0), (0, 74.5, -36.5, -.4, 1.35, 1.2),
                                     (0, -76.5, 6, -1.6, 1.3, 2.2), (0, -77.0, -13, -1.5, 1.45, 2.5), (1, -70.5, -34, -1.2, .8, 2.4), (0, 40.0, -64.0, .8, 1.3, 1.5), (1, 28.0, -93.0, .7, 1.0, 3.0)):
        if in_picture(x, z):
            continue
        cliffs.append(["cliff_%d" % kind, x, round(float(ground(x, z)) - sink, 2), z, yaw, s])

    # --- Trees. One kind: wild olive, old ones big, young ones small.
    put("olive", LOOKOUT[0] + 1.0, LOOKOUT[1] - 7.5, 2.7, .6)
    taken.append((LOOKOUT[0] + 1, LOOKOUT[1] - 7.5, 6))
    put("olive", 11.8, 66.5, 1.75, 2.1)
    taken.append((11.8, 66.5, 3))
    put("olive", 9.5, 45.0, 2.1, .4)
    taken.append((9.5, 45.0, 4))
    sprinkle(["olive"], 17, around(30, -14, 9, 13), (1.35, 2.1), 1.6, 3.6, .02, True)
    sprinkle(["olive"], 8, around(70, 16, 9, 9), (1.3, 2.0), 1.6, 3.6, .02, True)
    sprinkle(["olive"], 9, around(-38, -20, 11, 8), (1.5, 2.3), 2.2, 4.8, .02, True)
    sprinkle(["olive"], 6, around(28, 74, 9, 8), (1.5, 2.2), 2.2, 4.6, .02, True)
    sprinkle(["olive"], 6, around(-34, 16, 7, 7), (1.4, 2.1), 2.0, 4.2, .02, True)
    # --- A hedge of thicket and rock just past the edge, so the invisible wall is never a surprise.
    hedge = []
    for _ in range(900):
        x, z = edge(.3, 4.2)()
        if to_stream(x, z) < 5 or (x < -58 and abs(z + 4) < 24) or float(np.hypot(WAYOUT[:, 0] - x, WAYOUT[:, 1] - z).min()) < 2.4 or any(math.hypot(x - a, z - b) < 1.7 for a, b in hedge):
            continue
        hedge.append((x, z))
        if rng.random() < .2:
            put("rock", x, z, rng.uniform(.6, 1.2), sink=.15)
        else:
            put("bush_%d" % rng.choice(3, p=[.45, .4, .15]), x, z, rng.uniform(.62, 1.12), sink=.08)
    for _ in range(46):                       # low rocks along the lookout's rim
        x, z = edge(0, 1.4)()
        if x < -58 and abs(z + 4) < 30:
            put("rock", x, z, rng.uniform(.35, .7), sink=.2)
    # --- Woods beyond the edge, thinning into the hills.
    woods = []
    for _ in range(1500):
        x, z = edge(5, 44)()
        if abs(x) > 126 or abs(z) > 126 or float(slope(x, z)) > 1.0 or to_stream(x, z) < 6 or float(np.hypot(WAYOUT[:, 0] - x, WAYOUT[:, 1] - z).min()) < 4:
            continue
        if (x < -60 and (abs(z + 2) < 40 or rng.random() < .6)) or (z < -80 and x < 25 and rng.random() < .35):
            continue          # the plain stays open for the elephants; nothing behind the stones
        tree = rng.random() < .33
        if any(math.hypot(x - a, z - b) < (4.6 if tree else 2.9) for a, b in woods):
            continue
        woods.append((x, z))
        put("olive" if tree else "bush_%d" % rng.integers(2), x, z, rng.uniform(1.4, 2.3) if tree else rng.uniform(.8, 1.5), sink=.05)
    # --- Small things inside.
    sprinkle(["bush_0", "bush_1", "bush_2", "bush_2"], 80, inside, (.42, .8), .9, 1.7, .05)
    sprinkle(["palm"], 190, inside, (.75, 1.45), .5, .8)
    sprinkle(["diss"], 170, inside, (.8, 1.25), .5, .8)
    sprinkle(["rock"], 80, inside, (.16, .5), .5, .8, .25)
    sprinkle(["branch"], 30, inside, (.9, 1.6), .2, .5)
    for line, w in PATHS:                     # stones kicked to the sides of the paths
        for k in range(int(len(line) * (0 if line is WAYIN else 4))):
            q = line[rng.integers(len(line))]
            a = rng.uniform(0, 6.28)
            r = w * abs(rng.normal(.85, .42))
            x, z = q[0] + math.cos(a) * r, q[1] + math.sin(a) * r
            if abs(x) < 110 and abs(z) < 100 and to_stream(x, z) > 4.2 and (line is WAYIN or not in_ring(x, z, -5)) and math.hypot(x - .5, z - 64) > 8:
                put("pebble", x, z, float(np.clip(rng.lognormal(-0.95, .6), .16, 1.7)), sink=.01)
    for _ in range(620):                      # and washed up by the stream
        q = STREAM[rng.integers(len(STREAM))]
        a = rng.uniform(0, 6.28)
        r = rng.uniform(2.6, 5.4)
        x, z = q[0] + math.cos(a) * r, q[1] + math.sin(a) * r
        if abs(x) < 100 and abs(z) < 100:
            if rng.random() < .75:
                put("pebble", x, z, rng.uniform(.3, 1.4), sink=.02)
            else:
                put("rock", x, z, rng.uniform(.14, .42), sink=.15)
    for _ in range(210):                       # and standing in the current
        j = rng.integers(len(STREAM))
        a, r = rng.uniform(0, 6.28), rng.uniform(0, 2.7)
        x, z = STREAM[j, 0] + math.cos(a) * r, STREAM[j, 1] + math.sin(a) * r
        if abs(x) < 112 and float(np.hypot(FORD[:, 0] - x, FORD[:, 1] - z).min()) > 1.2:
            put("rock", x, z, rng.uniform(.16, .5), sink=.1)
    k = 0
    while k < 900:                            # reeds, leaving gaps at the ford, the pool and along the path
        k += 1
        j = rng.integers(len(STREAM))
        a, r = rng.uniform(0, 6.28), rng.uniform(3.2, 4.9)
        x, z = STREAM[j, 0] + math.cos(a) * r, STREAM[j, 1] + math.sin(a) * r
        if abs(x) > 112 or not 3.2 < to_stream(x, z) < 5.0 or float(np.hypot(FORD[:, 0] - x, FORD[:, 1] - z).min()) < 3.6 or math.hypot(x - 54, z + 17) < 7:
            continue
        if vnoise(np.array([[x * .13, 5.0, z * .13]]), 423)[0] < -.05 or to_path(x, z) < .6:
            continue
        put("reed", x, z, rng.uniform(.75, 1.25))
    ca, sa = math.cos(FIELD[4]), math.sin(FIELD[4])
    for u in np.arange(-FIELD[2] + .4, FIELD[2] - .3, .36):
        for v in np.arange(-FIELD[3] + .3, FIELD[3] - .2, .2):
            a, b = u + rng.normal(0, .05), v + rng.normal(0, .05)
            put("barley", FIELD[0] + a * ca - b * sa, FIELD[1] + a * sa + b * ca, rng.uniform(.82, 1.12))

    # --- Far hills: dots of bush and tree, thicker in the hollows.
    while len(distant) < 3400:
        a, r = rng.uniform(0, 2 * math.pi), 125 + 1150 * rng.random() ** 1.9
        x, z = math.sin(a) * r, -math.cos(a) * r
        if max(abs(x), abs(z)) < 129 or in_picture(x, z):
            continue
        y, thick = float(land(x, z)), float(fbm(np.array([[x * .009, 0, z * .009]]), 3, 440)[0])
        west = x < -60 and abs(z + 10) < 120
        if y < SEA + 3 or rng.random() > (.5 + 2.2 * thick) * (.12 if west else 1) or (abs(math.degrees(math.atan2(x, -z)) + 4) < 14 and r < 330):
            continue
        distant.append(["olive" if rng.random() < .3 else "bush_%d" % rng.integers(2), round(x, 1), round(y - .2, 1), round(z, 1), round(rng.uniform(0, 6.28), 2), round(rng.uniform(1.0, 2.1) + (.4 if r > 500 else 0), 2)])

    # The stones on the path end where the pictures end. Carry them on through the ring; nobody stumbles over these.
    for k in range(230):
        q = WAYIN[rng.integers(60, len(WAYIN))]
        x, z, s = q[0] + rng.normal(0, .75), q[1] + rng.uniform(-.3, .3), float(np.clip(rng.lognormal(-.25, .45), .4, 1.5))
        items["pebble" if rng.random() < .5 else "grit"].append([round(float(v), 2) for v in (x, float(ground(x, z)) - .01, z, rng.uniform(0, 6.28), s)])

    # --- What is solid. Walls stop the camera too; "soft" things (trunks, bushes) only stop walkers.
    soft += [[i[0], i[1], i[2], round(.17 * i[4], 2), 4.0] for i in items["olive"] if boundary_dist(i[0], i[2]) < 1]
    for kind, r in (("bush_0", 1.0), ("bush_1", .8), ("bush_2", .55)):
        soft += [[i[0], i[1], i[2], round(r * i[4] * .8, 2), 2.0] for i in items[kind] if boundary_dist(i[0], i[2]) < .3]
    for i in items["rock"]:
        if i[4] > .3 and boundary_dist(i[0], i[2]) < 1 and to_stream(i[0], i[2]) > 4:
            s = i[4]
            solid.append([i[0], round(i[1] + .45 * s, 2), i[2], i[3], round(1.7 * s, 2), round(1.1 * s, 2), round(1.9 * s, 2)])
    for x, z, r, h in HUTS:
        y = float(ground(x, z))
        for k in range(3):                    # three crossed boxes make a good-enough drum
            solid.append([x, round(y + 1.2, 2), z, round(k * math.pi / 3, 3), round(r * 1.02, 2), 3.4, round(2 * r * .93, 2)])
    solid.append([STORE[0], round(float(ground(STORE[0], STORE[1])) + 1.3, 2), STORE[1], STORE[2], 5.4, 3.6, 4.4])
    solid.append([BOAT[0], round(float(ground(BOAT[0], BOAT[1])) + 1.2, 2), BOAT[1], BOAT[2], 8.4, 3.0, 3.6])
    for b in VILLAGE_PLAN["solid"]:
        if not any(math.hypot(b[0] - h[0], b[2] - h[1]) < 1 for h in HUTS + [STORE, BOAT]):
            solid.append([b[0], round(float(ground(b[0], b[2])) + b[1], 2)] + b[2:])
    soft += [[c[0], round(float(ground(c[0], c[1])), 2), c[1], c[2], c[3]] for c in VILLAGE_PLAN["soft"]]
    solid.append([71.5, round(float(ground(71.5, -2.5)) + .75, 2), -2.5, .5, 5.6, 1.1, 1.3])   # the abandoned stone

    data = {"cell": CELL, "size": N, "boundary": BOUNDARY, "items": items, "stones": stones, "cliffs": cliffs, "distant": distant, "solid": solid, "soft": soft,
            "stream": [[round(float(v), 2) for v in p] for p in STREAM[::8]], "footprints": footprints()}
    with open(OUT + "layout.json", "w", newline="\n") as fh:
        json.dump(data, fh, separators=(",", ":"))
    print({k: len(v) for k, v in items.items()}, "stones", len(stones), "solid", len(solid), "soft", len(soft))


def footprints():
    """Huge bare feet, along the east path up to the stones: x, z, turn, left (-1) or right (1)."""
    way = np.concatenate([EAST, WAYIN[8:]])
    d = np.gradient(way, axis=0)
    d /= np.linalg.norm(d, axis=1)[:, None]
    out, left = [], 1
    for i in range(int(len(way) * .56), len(way) - 6, 4):
        left = -left
        p, t = way[i], d[i]
        out.append([round(float(v), 2) for v in (p[0] - t[1] * left * .42, p[1] + t[0] * left * .42, math.atan2(-t[0], -t[1]), left)])
    return out


rot_y = lambda a: np.array([[math.cos(a), 0, math.sin(a)], [0, 1, 0], [-math.sin(a), 0, math.cos(a)]])
rot_x = lambda a: np.array([[1, 0, 0], [0, math.cos(a), -math.sin(a)], [0, math.sin(a), math.cos(a)]])
rot_z = lambda a: np.array([[math.cos(a), -math.sin(a), 0], [math.sin(a), math.cos(a), 0], [0, 0, 1]])

if __name__ == "__main__":
    if not ONLY or "heights" in ONLY:
        heights().astype(np.float32).tofile(OUT + "heights.bin")
    for part in (cover, water, far, layout):
        if not ONLY or part.__name__ in ONLY:
            part()
