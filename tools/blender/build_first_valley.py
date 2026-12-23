"""Builds the land, plants, houses, stones, people and animals of scenes/levels/first_valley.tscn.

Everything is generated here: no downloaded assets. Run from the project folder:
  "C:/Program Files/Blender Foundation/Blender 5.3/blender.exe" -b --factory-startup \
      --python tools/blender/build_first_valley.py
Optionally add  -- land people  to rebuild only some parts.
After rebuilding "land", also run tools/bake_valley_navmesh.gd (see docs/levels.md).

The look: flat facets with solid colours, warm low sun, violet shadows, like the concept board.
Colours are real sRGB colours stored per face in the vertex colours.

Coordinates are GODOT coordinates (x right/east, y up, -z north), 1 unit = 1 m.
The plan (north is up):

            standing stones (-6,-64)
         west path      mid trail      spring (58,-20)
   lookout (-60,-3)      meadow        east path + stream
                     village (0,62)
                     start (0,86)
"""
import json
import math
import os
import sys

import bpy
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_tamza_site as kit  # shared helpers (noise, Builder, tubes, cut stones)
from build_tamza_site import Builder, fbm, vnoise, smooth, tube, rot, ico, rock_variants

kit.MODELS = MODELS = os.path.join(kit.ROOT, "assets", "models", "first_valley")
ONLY = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
MATERIALS = "res://assets/materials/first_valley/"


def hexc(h):
    """'#rrggbb' -> linear rgb."""
    s = np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)]) / 255
    return np.where(s <= 0.04045, s / 12.92, ((s + 0.055) / 1.055) ** 2.4)


def mix(a, b, t):
    t = np.asarray(t, float)
    return a + (b - a) * (t[..., None] if t.ndim else t)


ROCK_L, ROCK_D = hexc("#cfae93"), hexc("#7b6170")
STONE_L, STONE_D = hexc("#c9b3a4"), hexc("#7d6a78")
DAUB, DAUB_D = hexc("#dcb083"), hexc("#a8744f")
THATCH, THATCH_D = hexc("#b87a3c"), hexc("#7c4a2e")
WOOD, WOOD_D = hexc("#80583e"), hexc("#4d3431")
LEAF_D, LEAF, LEAF_L = hexc("#3f5a36"), hexc("#5d7a3c"), hexc("#a3a954")
DARK = hexc("#23161f")
CLAY = hexc("#b9653a")


class Flat(Builder):
    """A Builder where every face is separate and has one solid colour."""

    def poly(self, pts, color):
        self.add(pts, [list(range(len(pts)))], color)

    def solid(self, v, faces, color, up=None, jitter=0.0, rng=None):
        """color: rgb, or f(center, normal) -> rgb. up: optional second colour for faces that look up."""
        v = np.asarray(v, float)
        for f in faces:
            p = v[list(f)]
            n = np.cross(p - p.mean(0), np.roll(p, -1, 0) - p.mean(0)).sum(0)
            n = n / (np.linalg.norm(n) + 1e-9)
            c = color(p.mean(0), n) if callable(color) else color
            if up is not None:
                c = mix(c, up, float(np.clip(n[1], 0, 1)))
            if jitter:
                c = c * (1 + rng.uniform(-jitter, jitter))
            self.add(p, [list(range(len(p)))], c)

    def tube(self, pts, radii, sides, color, jitter=0.0, rng=None):
        t = Builder()
        tube(t, pts, radii, sides)
        self.solid(t.v[0], t.f, color, jitter=jitter, rng=rng)

    def lathe(self, profile, sides, color, jitter=0.0, rng=None, squash=1.0, turn=0.0, at=(0, 0, 0)):
        a = np.linspace(0, 2 * math.pi, sides + 1) + turn
        rows = np.array([np.stack([np.cos(a) * r, np.full_like(a, y), np.sin(a) * r * squash], 1) for r, y in profile])
        rows = rows + np.array(at)
        for i in range(len(profile) - 1):
            for j in range(sides):
                q = [rows[i, j], rows[i + 1, j], rows[i + 1, j + 1], rows[i, j + 1]]
                if profile[i][0] < 1e-4:
                    q = q[1:]
                elif profile[i + 1][0] < 1e-4:
                    q = [q[0], q[1], q[3]]
                self.solid(q, [list(range(len(q)))], color, jitter=jitter, rng=rng)

    def box(self, center, size, color, m=None, **kw):
        v = np.array([(x, y, z) for x in (-.5, .5) for y in (-.5, .5) for z in (-.5, .5)]) * np.array(size)
        if m is not None:
            v = v @ np.asarray(m).T
        f = [[0, 1, 3, 2], [4, 6, 7, 5], [0, 4, 5, 1], [2, 3, 7, 6], [0, 2, 6, 4], [1, 5, 7, 3]]
        self.solid(v + np.array(center), f, color, **kw)

    def beam(self, p0, p1, th, color, **kw):
        p0, p1 = np.array(p0, float), np.array(p1, float)
        d = p1 - p0
        L = np.linalg.norm(d)
        self.box((p0 + p1) / 2, (th, th, L), color, rot(math.atan2(d[0], d[2]), -math.asin(np.clip(d[1] / L, -1, 1))), **kw)

    def blob(self, center, size, color, sub=2, rough=0.16, seed=0, **kw):
        v, f = ico(sub)
        v = v * (1 + rough * vnoise(v * 1.7 + seed * 3.1, seed))[:, None]
        self.solid(v * np.array(size) + np.array(center), f, color, **kw)

    def put(self, name, material="flat", at=(0, 0, 0)):
        """Links the object. at = its pivot: geometry must be relative to it."""
        o = self.obj(name, material)
        o.location = (at[0], -at[2], at[1])
        return o


def export(name):
    kit.export(name)
    path = os.path.join(MODELS, name + ".glb.import")
    subs = ",\n".join('"%s": {"use_external/enabled": true, "use_external/fallback_path": "%s%s.tres", "use_external/path": "%s%s.tres"}'
                      % (m, MATERIALS, m, MATERIALS, m) for m in ("flat", "plant", "blade", "water", "far", "glow"))
    with open(path, "w", newline="\n") as fh:
        fh.write('[remap]\n\nimporter="scene"\nimporter_version=1\ntype="PackedScene"\n\n[deps]\n\n'
                 'source_file="res://assets/models/first_valley/%s.glb"\n\n[params]\n\nmeshes/generate_lods=false\n'
                 'meshes/ensure_tangents=false\n_subresources={\n"materials": {\n%s\n}\n}\n' % (name, subs))


# --- The plan -------------------------------------------------------------------------------

def curve(pts, step=0.5):
    """Smooth line through points (Catmull-Rom), evenly resampled."""
    p = np.array(pts, float)
    p = np.concatenate([[2 * p[0] - p[1]], p, [2 * p[-1] - p[-2]]])
    out = []
    for i in range(1, len(p) - 2):
        t = np.linspace(0, 1, 40, endpoint=False)[:, None]
        a, b, c, d = p[i - 1], p[i], p[i + 1], p[i + 2]
        out.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t ** 2 + (3 * b - a - 3 * c + d) * t ** 3))
    out = np.concatenate(out + [p[-2:-1]])
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(out, axis=0), axis=1))])
    q = np.arange(0, s[-1], step)
    return np.stack([np.interp(q, s, out[:, 0]), np.interp(q, s, out[:, 1])], 1)


VILLAGE = (0.0, 62.0)
RING = (-6.0, -64.0)          # center of the ring of stones
RING_AX = (22.0, 24.0)        # its half axes
MOUND = (-6.0, -76.0)
FIGHT = (-6.0, -57.5)         # open ground in front of the mound
SPRING = (57.0, -21.0)
LOOKOUT = (-61.0, -3.0)

EAST = curve([(0, 90), (1, 74), (5, 60), (18, 46), (33, 32), (40, 15), (41, -2), (43, -17), (34, -30), (19, -36), (6, -35), (-3, -39), (-4, -50)])
WEST = curve([(1, 74), (-8, 60), (-22, 48), (-38, 36), (-51, 18), (-57, -2), (-50, -22), (-36, -36), (-20, -37), (-9, -36), (-5, -40), (-5, -50)])
MID = curve([(4, 60), (2, 44), (-6, 26), (-3, 8), (-9, -10), (-6, -28), (-5, -42)])
FORD = curve([(40, 12), (49, 8), (60, 5), (72, -2)])
TOSPRING = curve([(43, -17), (50, -19), (54, -20)])
WAYOUT = curve([(0, 88), (-2, 100), (-8, 126)])
PATHS = [(EAST, 1.7), (WEST, 1.6), (MID, 0.75), (FORD, 1.1), (TOSPRING, 1.0), (WAYOUT, 1.6)]
STREAM = curve([(140, -66), (112, -56), (88, -46), (70, -32), (58, -20), (52, -6), (50, 8), (47, 24), (45, 38), (54, 54), (74, 66), (100, 78), (140, 92)])
STREAM_LEN = len(STREAM) * 0.5
FIELD = (-37.0, 57.0, 8.0, 6.0, 0.25)  # barley: center, half size, turn

# Where the walls of the world are (invisible, dressed with rocks and thicket). Counter-clockwise from the south.
BOUNDARY = [(0, 97), (22, 91), (38, 78), (50, 63), (62, 46), (76, 30), (88, 12), (90, -10), (80, -30), (64, -42), (46, -50),
            (32, -66), (22, -84), (8, -95), (-14, -97), (-32, -88), (-40, -70), (-48, -50), (-62, -34), (-70, -16), (-71, 4),
            (-66, 24), (-60, 42), (-56, 60), (-48, 76), (-26, 90)]

HUTS = [  # x, z, radius, height of wall
    (-13.5, 73, 3.0, 1.95), (12.5, 74, 3.3, 2.05), (-18.5, 60.5, 2.7, 1.85), (21, 66, 2.9, 1.95), (-11, 85, 2.6, 1.85), (14, 87, 2.8, 1.9)]
STORE = (14.5, 57.0, 0.5)     # square stone-footed house: x, z, yaw
BOAT = (-29.0, 71.0, 0.35)    # long house like an upturned hull
PEN = (28.0, 54.0, 5.2)       # thorn fence


def dist_to(line, x, z):
    """Distance to a sampled line, and which sample is nearest."""
    x, z = np.asarray(x, float), np.asarray(z, float)
    shp = x.shape
    q = np.stack([x.ravel(), z.ravel()], 1)
    best, idx = np.full(len(q), 1e9), np.zeros(len(q), int)
    for k in range(0, len(line), 256):
        d = np.linalg.norm(q[:, None] - line[None, k:k + 256], axis=2)
        j = d.argmin(1)
        m = d[np.arange(len(q)), j]
        idx = np.where(m < best, j + k, idx)
        best = np.minimum(best, m)
    return best.reshape(shp), idx.reshape(shp)


def bump(x, z, c, r0, r1):
    return smooth(r1, r0, np.hypot(x - c[0], z - c[1]))


def water_level(t):
    """Stream surface along its length, 0..1. One small fall just above the spring pool."""
    s = np.asarray(t, float)
    fall = 0.348
    return 5.4 - 1.0 * np.clip(s / fall, 0, 1) - 1.5 * smooth(fall - 0.004, fall + 0.006, s) - 1.2 * np.clip((s - fall) / (1 - fall), 0, 1)


def boundary_dist(x, z):
    """Signed distance to the edge of the walkable land: negative inside."""
    P = np.array(BOUNDARY, float)
    x, z = np.asarray(x, float), np.asarray(z, float)
    d, inside = np.full(x.shape, 1e9), np.zeros(x.shape, bool)
    for a, b in zip(P, np.roll(P, -1, 0)):
        e = b - a
        t = np.clip(((x - a[0]) * e[0] + (z - a[1]) * e[1]) / (e @ e), 0, 1)
        d = np.minimum(d, np.hypot(x - a[0] - e[0] * t, z - a[1] - e[1] * t))
        cross = (a[1] > z) != (b[1] > z)
        with np.errstate(divide="ignore", invalid="ignore"):
            inside ^= cross & (x < (b[0] - a[0]) * (z - a[1]) / (b[1] - a[1] if b[1] != a[1] else 1e-9) + a[0])
    return np.where(inside, -d, d)


def land(x, z):
    """Height of the ground before it is cut into facets."""
    x, z = np.asarray(x, float), np.asarray(z, float)
    p = np.stack([x, 0 * x, z], -1)
    ds, js = dist_to(STREAM, x, z)
    dp = np.minimum.reduce([dist_to(l, x, z)[0] - w for l, w in PATHS])
    out = boundary_dist(x, z)
    h = 4.4 + 1.3 * fbm(p * 0.02, 3, 401) + smooth(0, 4, dp) * (0.55 * fbm(p * 0.09, 3, 402))
    h = h + 2.0 * bump(x, z, VILLAGE, 16, 40)
    # The hill of the stones: a broad flat top with a steep back.
    hill = bump(x, z, (RING[0], RING[1] - 2), 25, 56)
    h = h + 8.0 * hill
    # West ridge, ending in an escarpment over the plain.
    h = h + 6.0 * smooth(20, 4, np.abs(x + 62)) * smooth(52, 18, np.abs(z + 2)) * (x > -80)
    # East side climbs away from the stream; so does the south behind the village.
    h = h + 0.22 * np.maximum(x - 66, 0) + 0.2 * np.maximum(z - 84, 0)
    # Outside the edge: up in the east and south, down in the west and north (long views).
    west = smooth(-30, -62, x) * smooth(100, 60, z)
    north = smooth(-52, -84, z) * smooth(70, 30, x)
    down = np.clip(west + north, 0, 1)
    o = np.maximum(out, 0)
    h = h + (1 - down) * (0.34 * o + 1.2 * smooth(1, 6, o) * (1 + vnoise(p * 0.16, 403))) - down * 13.5 * smooth(0.5, 17, o)
    h = np.where(down > 0.5, np.maximum(h, -5.5 + 1.2 * fbm(p * 0.03, 3, 404)), h)
    # The map ends behind the crest of the hills, never in a cut edge.
    rim = smooth(109, 127, np.maximum(np.abs(x), np.abs(z)))
    h = h * (1 - rim) - 9.0 * rim
    # Even out the paths, the village green and the ground inside the stones.
    flat_v, flat_r = bump(x, z, VILLAGE, 12, 24), bump(x, z, (RING[0], RING[1] + 3), 19, 30)
    h = h * (1 - flat_v) + 6.5 * flat_v
    h = h * (1 - flat_r) + 12.6 * flat_r
    h = h + 2.9 * smooth(10.5, 1.5, np.hypot(x - MOUND[0], z - MOUND[1]))
    # Cut the stream bed.
    lvl = water_level(js * 0.5 / STREAM_LEN)
    pool = bump(x, z, (55.5, -15.5), 2.0, 5.5)
    ds = ds - 2.2 * pool
    bank = smooth(8.5, 2.6, ds) * (1 - rim)
    bed = lvl - 0.42 + 0.35 * smooth(1.2, 3.2, ds)
    h = h * (1 - bank) + np.minimum(bed, h) * bank
    return h - 0.06 * smooth(1.0, -0.6, dp) * (1 - bank)


N, CELL = 129, 2.0            # grid points per side, meters
_g = (np.arange(N) - (N - 1) / 2) * CELL
GX, GZ = np.meshgrid(_g, _g)  # row = z, column = x
_H = None


def heights():
    global _H
    if _H is None:
        h = land(GX, GZ)
        # No cliff steeper than about 50 degrees: this grid turns those into pleated curtains.
        steep = CELL * (1.15 + 0.5 * vnoise(np.stack([GX, 0 * GX, GZ], -1) * 0.11, 405))
        for _ in range(30):
            q = np.pad(h, 1, mode="edge")
            for dx, dz in ((0, 1), (2, 1), (1, 0), (1, 2), (0, 0), (0, 2), (2, 0), (2, 2)):
                far = 1.0 if 1 in (dx, dz) else 1.414
                h = np.minimum(h, q[dz:dz + N, dx:dx + N] + steep * far)
        _H = np.round(h, 3)
    return _H


def ground(x, z):
    """Exact height of the faceted ground (cells split along alternating diagonals)."""
    H = heights()
    fx, fz = np.asarray(x, float) / CELL + (N - 1) / 2, np.asarray(z, float) / CELL + (N - 1) / 2
    i, j = np.clip(np.floor(fx).astype(int), 0, N - 2), np.clip(np.floor(fz).astype(int), 0, N - 2)
    u, v = fx - i, fz - j
    a, b, c, d = H[j, i], H[j, i + 1], H[j + 1, i], H[j + 1, i + 1]  # a b / c d
    even = (i + j) % 2 == 0
    h_even = np.where(u >= v, a + (b - a) * u + (d - b) * v, a + (d - c) * u + (c - a) * v)           # diagonal a-d
    h_odd = np.where(u + v <= 1, a + (b - a) * u + (c - a) * v, d + (c - d) * (1 - u) + (b - d) * (1 - v))  # diagonal b-c
    return np.where(even, h_even, h_odd)


def slope(x, z):
    return np.hypot(ground(x + 1, z) - ground(x - 1, z), ground(x, z + 1) - ground(x, z - 1)) / 2


# --- Land -----------------------------------------------------------------------------------

def build_land():
    """Ground cover and water. The ground mesh itself is built from the heights in layout.json by valley_world.gd."""
    # What covers the ground, 0.25 m per pixel. R = trodden path, G = wet bank, B = ploughed field.
    n = 1024
    g = (np.arange(n) + 0.5) * 0.25 - 128
    x, z = np.meshgrid(g, g)
    p = np.stack([x, 0 * x, z], -1)
    wob = 0.45 * vnoise(p * 0.55, 411) + 0.25 * vnoise(p * 1.7, 412)
    path = np.zeros_like(x)
    for line, w in PATHS:
        path = np.maximum(path, smooth(0.35, -0.35, dist_to(line, x, z)[0] - w + wob))
    for c, r in (((0.5, 64), 8.5), (LOOKOUT, 3.0), ((PEN[0], PEN[1]), 4.6), ((71, -2), 3.5)):
        path = np.maximum(path, smooth(0.6, -0.6, np.hypot(x - c[0], z - c[1]) - r + wob * 3.2))
    wet = smooth(0.6, -0.6, dist_to(STREAM, x, z)[0] - 4.3 + wob * 1.6 - 2.0 * bump(x, z, (55.5, -15.5), 2, 5.5))
    ca, sa = math.cos(FIELD[4]), math.sin(FIELD[4])
    fx, fz = (x - FIELD[0]) * ca + (z - FIELD[1]) * sa, -(x - FIELD[0]) * sa + (z - FIELD[1]) * ca
    field = smooth(0.3, -0.3, np.maximum(np.abs(fx) - FIELD[2], np.abs(fz) - FIELD[3]) + wob)
    # Red and blue together = the cold trodden ground inside the stones.
    ash = smooth(1.0, -1.0, np.hypot((x - FIGHT[0]) / 1.25, z - FIGHT[1] - 1.0) - 12.0 + wob * 5)
    path, field = np.maximum(path * (1 - ash), ash), np.maximum(field, ash)
    kit.TEXTURES, keep = MODELS, kit.TEXTURES
    kit.save_png("ground_mask", np.stack([path * (1 - wet), wet, field], -1)[::-1])
    kit.TEXTURES = keep

    # Water: a ribbon along the stream. Colour R = foam (at the fall and along the edges), G = 0..1 along.
    w = Builder()
    s = np.arange(len(STREAM))
    d = np.gradient(STREAM, axis=0)
    d /= np.linalg.norm(d, axis=1)[:, None]
    side = np.stack([-d[:, 1], d[:, 0]], 1)
    lv = water_level(s * 0.5 / STREAM_LEN) - 14 * smooth(112, 126, np.abs(STREAM[:, 0]))
    wide = 4.4 + 2.6 * np.exp(-((STREAM[:, 0] - 55.5) ** 2 + (STREAM[:, 1] + 15.5) ** 2) / 22)
    pts, cc = [], []
    fall = np.clip(np.abs(np.gradient(lv)) * 6, 0, 1)
    fall = np.maximum(fall, np.exp(-np.abs(s * 0.5 / STREAM_LEN - 0.36) * 90) * 0.8)
    for k in np.linspace(-1, 1, 7):
        q = STREAM + side * (k * wide)[:, None]
        pts.append(np.stack([q[:, 0], lv + 0.0 * s, q[:, 1]], 1))
        cc.append(np.stack([fall, s * 0.5 / STREAM_LEN, np.full(len(s), abs(k))], 1))
    w.grid(np.array(pts), np.array(cc), flip=False)
    w.obj("Water", "water", sharp_deg=180)
    export("water")
    build_layout()


# --- Where things stand ---------------------------------------------------------------------

def build_layout():
    """Positions of every plant, rock and collider, written to layout.json for scripts/levels/valley_world.gd."""
    rng = np.random.default_rng(7)
    items = {k: [] for k in ("olive_a", "olive_b", "oak_a", "oak_b", "bush_a", "bush_b", "palm", "asphodel", "reed", "barley",
                             "flower", "rock_a", "rock_b", "rock_c")}
    taken = []  # (x, z, r) that nothing else may overlap

    def put(kind, x, z, s, yaw=None, sink=0.0):
        items[kind].append([round(float(v), 2) for v in (x, float(ground(x, z)) - sink * s, z, rng.uniform(0, 6.28) if yaw is None else yaw, s)])

    def clear(x, z, r=0.0):
        """Free of paths, water, houses and the stones."""
        if min(float(dist_to(l, x, z)[0]) - w for l, w in PATHS) < r + 0.5 or float(dist_to(STREAM, x, z)[0]) < 4.4 + r:
            return False
        if ((x - RING[0]) / (RING_AX[0] + 3 + r)) ** 2 + ((z - RING[1]) / (RING_AX[1] + 3 + r)) ** 2 < 1:
            return False
        if math.hypot(x - VILLAGE[0], z - VILLAGE[1]) < 15 + r or math.hypot(x - LOOKOUT[0], z - LOOKOUT[1]) < 5 + r:
            return False
        if abs(x - FIELD[0]) < FIELD[2] + 2.5 + r and abs(z - FIELD[1]) < FIELD[3] + 3 + r:
            return False
        spots = [(h[0], h[1], h[2] + 1.6) for h in HUTS] + [(STORE[0], STORE[1], 4.5), (BOAT[0], BOAT[1], 6), PEN + (), (71, -2, 7), (55.5, -15.5, 5)]
        return all(math.hypot(x - a, z - b) > c + r for a, b, c in spots + taken)

    def sprinkle(kinds, count, where, size, r=1.0, keep=1.0, tries=60, sink=0.0):
        done = 0
        for _ in range(count * tries):
            if done >= count:
                return
            x, z = where()
            if abs(x) > 126 or abs(z) > 126 or not clear(x, z, r) or float(slope(x, z)) > 0.9:
                continue
            put(kinds[rng.integers(len(kinds))], x, z, rng.uniform(*size), sink=sink)
            taken.append((x, z, keep))
            done += 1

    def around(cx, cz, sx, sz):
        return lambda: (rng.normal(cx, sx), rng.normal(cz, sz))

    def inside():
        while True:
            x, z = rng.uniform(-75, 92), rng.uniform(-98, 98)
            if boundary_dist(x, z) < -1:
                return x, z

    def edge(lo, hi):
        P = np.array(BOUNDARY + BOUNDARY[:1], float)

        def f():
            k = rng.integers(len(P) - 1)
            t = rng.random()
            e = P[k + 1] - P[k]
            n = np.array([e[1], -e[0]]) / np.linalg.norm(e)
            q = P[k] + e * t
            if boundary_dist(*(q + n)) < 0:
                n = -n
            q = q + n * rng.uniform(lo, hi)
            return q[0], q[1]
        return f

    # The one big tree at the lookout, a landmark from everywhere in the west.
    put("oak_a", LOOKOUT[0] + 1.0, LOOKOUT[1] - 7.5, 1.45, 0.6)
    taken.append((LOOKOUT[0] + 1.0, LOOKOUT[1] - 7.5, 6))
    # Olive grove along the stream, oaks on the way up to the stones and in the south-east.
    sprinkle(["olive_a", "olive_b"], 17, around(30, -14, 9, 13), (0.8, 1.2), 1.6, 3.4)
    sprinkle(["olive_a", "olive_b"], 8, around(70, 16, 9, 9), (0.8, 1.15), 1.6, 3.4)
    sprinkle(["oak_a", "oak_b"], 9, around(-38, -20, 11, 8), (0.75, 1.05), 2.2, 4.6)
    sprinkle(["oak_a", "oak_b"], 6, around(28, 74, 9, 8), (0.7, 1.0), 2.2, 4.4)
    sprinkle(["oak_b", "olive_a"], 5, around(-34, 16, 7, 7), (0.7, 0.95), 2.0, 4.0)
    # A hedge of thicket and rock just past the edge, so the invisible wall is never a surprise.
    for _ in range(420):
        x, z = edge(0.5, 3.4)()
        if float(dist_to(STREAM, x, z)[0]) < 4 or (x < -58 and abs(z + 4) < 24):  # keep the lookout open
            continue
        put(["bush_a", "bush_b", "bush_a", "rock_b"][rng.integers(4)], x, z, rng.uniform(1.0, 1.7), sink=0.1)
    for _ in range(46):  # low rocks along the lookout's rim
        x, z = edge(0.0, 1.4)()
        if x < -58 and abs(z + 4) < 30:
            put(["rock_a", "rock_c"][rng.integers(2)], x, z, rng.uniform(0.6, 1.1), sink=0.25)
    # Woods beyond the edge.
    for _ in range(330):
        x, z = edge(4, 34)()
        if abs(x) > 124 or abs(z) > 124 or float(slope(x, z)) > 1.0 or float(dist_to(STREAM, x, z)[0]) < 6 or float(dist_to(WAYOUT, x, z)[0]) < 4:
            continue
        if x < -60 and (abs(z + 2) < 34 or rng.random() < 0.6):
            continue  # the plain stays open for the elephants
        if z < -80 and x < 25 and rng.random() < 0.8:
            continue  # nothing behind the stones: they stand against the sky
        put(["olive_a", "olive_b", "oak_a", "oak_b"][rng.integers(4)], x, z, rng.uniform(0.8, 1.35), sink=0.1)
    # Small stuff inside.
    sprinkle(["bush_a", "bush_b"], 95, inside, (0.55, 1.15), 0.9, 1.5, sink=0.08)
    sprinkle(["palm"], 80, inside, (0.7, 1.25), 0.5, 0.9)
    sprinkle(["rock_a", "rock_b", "rock_c"], 60, inside, (0.35, 1.1), 0.6, 1.0, sink=0.2)
    big_rocks = [("rock_b", -66, 7, 2.2), ("rock_a", -64.5, -14, 2.0), ("rock_c", 53.5, -24.5, 2.6), ("rock_a", 62, -17, 2.2), ("rock_b", 60.5, -27.5, 2.4),
                 ("rock_b", 77, -7, 3.2), ("rock_c", 79, 2, 3.0), ("rock_a", 75, 7, 2.2), ("rock_a", -14, 14, 1.9), ("rock_c", -17, 11, 1.5), ("rock_b", 12, 0, 2.0)]
    for k, x, z, s in big_rocks:
        put(k, x, z, s, sink=0.22)
    # Asphodels in drifts over the meadow and around the hill.
    for _ in range(2600):
        x, z = inside()
        if vnoise(np.array([[x * 0.06, 3.0, z * 0.06]]), 421)[0] < 0.08 or not clear(x, z, -0.2):
            continue
        put("asphodel", x, z, rng.uniform(0.75, 1.25))
    for _ in range(3000):
        x, z = inside()
        if vnoise(np.array([[x * 0.09, 9.0, z * 0.09]]), 422)[0] < 0.22 or not clear(x, z, -0.2):
            continue
        put("flower", x, z, rng.uniform(0.7, 1.3))
    k = 0
    while k < 520:  # reeds on the banks, leaving gaps at the ford, the pool and along the path
        j = rng.integers(len(STREAM))
        a = rng.uniform(0, 6.28)
        r = rng.uniform(3.2, 4.8)
        x, z = STREAM[j, 0] + math.cos(a) * r, STREAM[j, 1] + math.sin(a) * r
        k += 1
        if abs(x) > 110 or not 3.0 < float(dist_to(STREAM, x, z)[0]) < 5.0 or float(dist_to(FORD, x, z)[0]) < 3.5 or math.hypot(x - 54, z + 17) < 7:
            continue
        if vnoise(np.array([[x * 0.13, 5.0, z * 0.13]]), 423)[0] < -0.05 or min(float(dist_to(l, x, z)[0]) - w for l, w in PATHS) < 0.6:
            continue
        put("reed", x, z, rng.uniform(0.8, 1.25))
    ca, sa = math.cos(FIELD[4]), math.sin(FIELD[4])
    for u in np.arange(-FIELD[2] + 0.4, FIELD[2] - 0.3, 0.42):
        for v in np.arange(-FIELD[3] + 0.3, FIELD[3] - 0.2, 0.3):
            a, b = u + rng.normal(0, 0.05), v + rng.normal(0, 0.06)
            put("barley", FIELD[0] + a * ca - b * sa, FIELD[1] + a * sa + b * ca, rng.uniform(0.85, 1.15))

    # Solid things. Walls stop the camera too; "soft" ones (trunks, bushes) only stop walkers.
    solid, soft = [], []   # solid: [x, y, z, yaw, sx, sy, sz] boxes; soft: [x, y, z, radius, height]
    for kind, r in (("olive_a", 0.34), ("olive_b", 0.36), ("oak_a", 0.42), ("oak_b", 0.4)):
        soft += [[i[0], i[1], i[2], round(r * i[4], 2), 4.0] for i in items[kind] if boundary_dist(i[0], i[2]) < 1]
    for kind in ("bush_a", "bush_b"):
        soft += [[i[0], i[1], i[2], round(0.62 * i[4], 2), 2.0] for i in items[kind] if boundary_dist(i[0], i[2]) < 0.3]
    for kind, size in (("rock_a", (1.25, 0.9, 1.0)), ("rock_b", (1.0, 1.25, 0.95)), ("rock_c", (1.6, 0.7, 1.15))):
        for i in items[kind]:
            if i[4] > 0.55 and boundary_dist(i[0], i[2]) < 1:
                s = i[4]
                solid.append([i[0], round(i[1] + size[1] * s * 0.45, 2), i[2], i[3]] + [round(q * s * 0.86, 2) for q in size])
    for x, z, r, h in HUTS:
        y = float(ground(x, z))
        for k in range(3):  # three crossed boxes make a good-enough drum
            solid.append([x, round(y + 1.2, 2), z, round(k * math.pi / 3, 3), round(r * 1.02, 2), 3.4, round(2 * r * 0.93, 2)])
    solid.append([STORE[0], round(float(ground(STORE[0], STORE[1])) + 1.3, 2), STORE[1], STORE[2], 5.4, 3.6, 4.4])
    solid.append([BOAT[0], round(float(ground(BOAT[0], BOAT[1])) + 1.2, 2), BOAT[1], BOAT[2], 8.4, 3.0, 3.6])
    for a in np.arange(0, 6.28, 6.28 / 14):  # the pen, open toward the green
        if abs((a - 2.75 + math.pi) % (2 * math.pi) - math.pi) > 0.32:
            x, z = PEN[0] + math.cos(a) * PEN[2], PEN[1] + math.sin(a) * PEN[2]
            soft.append([round(x, 2), round(float(ground(x, z)), 2), round(z, 2), 0.75, 1.6])
    for st in ring_stones():
        x, z, yaw, w, hh, d, fallen = st
        y = float(ground(x, z))
        solid.append([round(v, 2) for v in ((x, y + 0.3, z, yaw, hh, 0.9, w) if fallen else (x, y + hh * 0.5 - 0.1, z, yaw, w, hh + 0.2, d))])
    solid.append([71.5, round(float(ground(71.5, -2.5)) + 0.75, 2), -2.5, 0.5, 5.6, 1.1, 1.3])  # the abandoned stone
    data = {"cell": CELL, "size": N, "heights": [float(v) for v in heights().ravel()],
            "boundary": BOUNDARY, "items": items, "solid": solid, "soft": soft,
            "paths": {"east": [[round(float(v), 2) for v in p] for p in EAST[::6]], "west": [[round(float(v), 2) for v in p] for p in WEST[::6]],
                      "mid": [[round(float(v), 2) for v in p] for p in MID[::6]]},
            "stream": [[round(float(v), 2) for v in p] for p in STREAM[::8]]}
    with open(os.path.join(MODELS, "layout.json"), "w", newline="\n") as fh:
        json.dump(data, fh, separators=(",", ":"))
    print("LAYOUT", {k: len(v) for k, v in items.items()}, "solid", len(solid), "soft", len(soft))


# --- The standing stones --------------------------------------------------------------------

def ring_stones():
    """x, z, yaw, width, height, depth, fallen. Openings: south (path), west (as at Mzora), a collapsed gap in the east."""
    rng = np.random.default_rng(167)
    out = []
    a = 0.0
    while a < 2 * math.pi:
        x, z = RING[0] + math.sin(a) * RING_AX[0], RING[1] + math.cos(a) * RING_AX[1]  # a = 0 south, 90 deg = east
        w = rng.uniform(0.62, 1.05)
        deg = math.degrees(a)
        a += (w + rng.uniform(0.12, 0.42)) / 23.0
        if min(deg, 360 - deg) < 8.5 or abs(deg - 272) < 8:
            continue
        gone = abs(deg - 98) < 9
        h = float(np.clip(rng.gamma(9, 0.17), 0.7, 2.9))
        yaw = math.radians(deg) + rng.normal(0, 0.09)
        if gone and rng.random() < 0.62:
            continue
        fallen = gone or rng.random() < 0.035
        out.append([x, z, yaw, w, h * (1.25 if fallen else 1), rng.uniform(0.45, 0.7), fallen])
    # The tall ones on the west side, by the opening. The real tallest is called El Uted, "the peg".
    out += [[-28.6, -60.2, 1.5, 1.15, 5.4, 0.85, False], [-28.9, -68.4, 1.62, 1.05, 4.1, 0.8, False],
            [-11.2, -39.4, 0.15, 0.95, 3.0, 0.7, False], [-0.6, -39.3, -0.1, 1.0, 3.3, 0.75, False]]
    return out


def build_stones():
    rng = np.random.default_rng(9)
    var = rock_variants(rng, 24, boxy=False)
    b = Flat()

    def stone(x, y, z, size, m):
        v, f = var[rng.integers(len(var))]
        v = v.copy()
        up = v[:, 1:2] + 0.5
        v[:, [0, 2]] *= 1.12 - rng.uniform(0.15, 0.55) * up ** 1.6  # narrower toward the top
        v[:, 0:1] += rng.normal(0, 0.12) * up ** 2                   # worn to one side
        v[:, 1:2] += rng.normal(0, 0.22) * v[:, 0:1] * up             # slanted head
        v = (v * 1.12 * np.array(size)) @ m.T + np.array([x, y, z])
        tint = rng.uniform(0.88, 1.08)
        lichen = hexc("#c9a65a")
        b.solid(v, f, lambda c, n: mix(mix(STONE_D, STONE_L, float(np.clip(0.55 + 0.45 * n[1] + 0.15 * (c[1] - y), 0, 1))), lichen,
                                      0.35 if vnoise(np.array([c * 1.3]), 77)[0] > 0.35 else 0.0) * tint, jitter=0.05, rng=rng)

    for x, z, yaw, w, h, d, fallen in ring_stones():
        y = float(ground(x, z))
        if fallen:
            stone(x, y + d * 0.35, z, (w, h, d), rot(yaw, 1.45 + rng.normal(0, 0.05), rng.normal(0, 0.1)))
        else:
            stone(x, y + h / 2 - 0.12, z, (w, h + 0.25, d), rot(yaw, rng.normal(0, 0.05), rng.normal(0, 0.05)))
    # Low kerb around the foot of the mound.
    for a in np.arange(0, 6.28, 0.094):
        x, z = MOUND[0] + math.cos(a) * 10.4, MOUND[1] + math.sin(a) * 10.4
        if rng.random() < 0.12 or z > MOUND[1] + 8.6:
            continue
        stone(x, float(ground(x, z)) + 0.08, z, (0.75, 0.42, 0.5), rot(-a + math.pi / 2, rng.normal(0, 0.08), rng.normal(0, 0.08)))
    b.put("Stones")
    export("stones")

    # The stone that never arrived: lying on rollers at the outcrop where it was cut.
    b = Flat()
    v, f = var[3]
    m = rot(0.5, 0.0, 0.06)
    b.solid((v * np.array([6.2, 1.15, 1.35])) @ m.T + np.array([0, 0.95, 0]), f, STONE_D, up=STONE_L, jitter=0.05, rng=rng)
    for k in (-2.1, -0.7, 0.9, 2.3, 4.2):
        q = np.array([k, 0.2, 0]) @ rot(0.5).T
        s = np.array([0, 0, 1.25]) @ rot(0.5 + rng.normal(0, 0.06)).T
        b.tube([q - s, q + s], [0.19, 0.17], 7, WOOD, 0.1, rng)
    for k in (-2.6, 2.4):  # ropes
        q = np.array([k, 0, 0]) @ rot(0.5).T
        s = np.array([0, 0, 1]) @ rot(0.5).T
        ring = [q + s * math.cos(t) * 0.72 + np.array([0, 0.98 + math.sin(t) * 0.62, 0]) for t in np.linspace(0, 6.28, 11)]
        b.tube(ring, [0.05] * 11, 5, hexc("#d2a565"))
    b.put("LostStone")
    export("lost_stone")

    # Huge bare footprints, pressed into the ground along the east path up to the stones.
    b = Flat()
    d = np.gradient(EAST, axis=0)
    d /= np.linalg.norm(d, axis=1)[:, None]
    left = 1
    for i in range(int(len(EAST) * 0.56), len(EAST) - 6, 4):
        left = -left
        p, t = EAST[i], d[i]
        n = np.array([-t[1], t[0]])
        for shape in ([(0.0, 0.0, 0.17, 0.3)] + [(0.33 - 0.03 * abs(k - 0.6), 0.085 * (k - 1.5) * left, 0.036, 0.055) for k in range(4)]):
            fw, sd, rx, rz = shape
            c = p + n * (left * 0.42 + sd) + t * fw
            pts = []
            for a in np.linspace(0, 2 * math.pi, 9)[:-1]:
                q = c + n * math.cos(a) * rx + t * math.sin(a) * rz
                pts.append([q[0], float(ground(q[0], q[1])) + 0.025, q[1]])
            nn = np.cross(np.array(pts[1]) - pts[0], np.array(pts[2]) - pts[0])
            b.poly(pts if nn[1] > 0 else pts[::-1], hexc("#7c5a4b"))
    b.put("Tracks")
    export("tracks")


# --- Houses ---------------------------------------------------------------------------------

def toward_green(x, z):
    return math.atan2(0.5 - x, 63 - z)


def add_hut(b, rng, x, z, r, h):
    sides = 11
    face = toward_green(x, z)
    y0 = float(ground(x, z))
    a = face + (np.arange(sides) + 0.5) / sides * 2 * math.pi  # a flat side looks at the green
    low = np.stack([np.sin(a) * r, 0 * a - 0.5, np.cos(a) * r], 1)
    top = np.stack([np.sin(a) * r * 0.95, 0 * a + h, np.cos(a) * r * 0.95], 1)
    o = np.array([x, y0, z])
    for i in range(sides):
        j = (i + 1) % sides
        door = i == sides - 1
        cut = 0.55
        lo, hi = low * (1 - cut) + top * cut, top
        t = rng.uniform(0.93, 1.05)
        b.poly(o + np.array([low[i], low[j], lo[j], lo[i]]), mix(DAUB_D, DAUB, 0.45) * t)
        b.poly(o + np.array([lo[i], lo[j], hi[j], hi[i]]), DAUB * t)
        b.beam(o + low[i], o + top[i] * 1.0 + np.array([0, 0.1, 0]), 0.13, WOOD, jitter=0.1, rng=rng)
        if door:
            n = np.array([math.sin(face), 0, math.cos(face)])
            s = np.array([math.cos(face), 0, -math.sin(face)])
            c = o + n * (r * 0.96 * math.cos(math.pi / sides) + 0.03)
            w = min(0.55, r * 0.2)
            b.poly([c - s * w, c + s * w, c + s * w + [0, 1.6, 0] - n * 0.05, c - s * w + [0, 1.6, 0] - n * 0.05], DARK)
            for e in (-1, 1):
                b.beam(c + s * w * e - [0, 0.2, 0], c + s * w * e + [0, 1.72, 0] - n * 0.04, 0.15, WOOD_D)
            b.beam(c - s * (w + 0.2) + [0, 1.68, 0], c + s * (w + 0.2) + [0, 1.68, 0], 0.17, WOOD_D)
            # a woven mat, half drawn across the doorway
            m0 = c - s * w * 0.95 + n * 0.05
            b.poly([m0, m0 + s * w * 0.8, m0 + s * w * 0.72 + [0, 1.6, 0], m0 + [0, 1.6, 0]], hexc("#a8483a"))
            for k in (0.35, 0.75, 1.15):
                b.poly([m0 + [0, k, 0] + n * 0.012, m0 + s * w * 0.77 + [0, k, 0] + n * 0.012, m0 + s * w * 0.76 + [0, k + 0.1, 0] + n * 0.012, m0 + [0, k + 0.1, 0] + n * 0.012], hexc("#ecd3a0"))
    # Thatch: three overlapping skirts, each with a ragged edge.
    H = r * 1.02
    n = 16
    for k, (r0, r1, y1, y2) in enumerate(((r + 0.75, r * 0.6, h - 0.42, h + H * 0.42), (r * 0.76, r * 0.3, h + H * 0.28, h + H * 0.74), (r * 0.42, 0.0, h + H * 0.6, h + H * 1.05))):
        aa = np.arange(n) / n * 2 * math.pi + k * 0.2
        for i in range(n):
            a0, a1 = aa[i], aa[i] + 2 * math.pi / n
            am = (a0 + a1) / 2
            drop = rng.uniform(0.02, 0.2)
            p = lambda ang, rad, yy: o + np.array([math.sin(ang) * rad, yy, math.cos(ang) * rad])
            c = mix(THATCH_D, THATCH, rng.uniform(0.35, 1.0))
            lowmid = p(am, r0 + 0.06, y1 - drop)
            if r1 > 0:
                b.poly([p(a0, r0, y1), lowmid, p(a1, r0, y1), p(a1, r1, y2), p(a0, r1, y2)], c)
            else:
                b.poly([p(a0, r0, y1), lowmid, p(a1, r0, y1), p(0, 0, y2)], c)
            b.poly([p(a1, r0, y1), lowmid, p(a0, r0, y1), p(a0, r0 * 0.8, y1 + 0.1), p(a1, r0 * 0.8, y1 + 0.1)], THATCH_D * 0.7)
    for i in range(6):  # tied tip
        a0 = i * 1.05
        b.beam(o + [0, h + H * 0.92, 0], o + [math.sin(a0) * 0.22, h + H * 1.05 + 0.38, math.cos(a0) * 0.22], 0.05, THATCH_D)


def build_village():
    rng = np.random.default_rng(300)
    b = Flat()
    for x, z, r, h in HUTS:
        add_hut(b, rng, x, z, r, h)

    # Square house on a stone footing.
    x, z, yaw = STORE
    o, m = np.array([x, float(ground(x, z)), z]), rot(yaw)
    var = kit.block_variants(rng, 16)
    W, D = 5.2, 4.2
    for side, (L, off) in enumerate(((W, D / 2), (D, W / 2), (W, D / 2), (D, W / 2))):
        q = rot(side * math.pi / 2)
        for row in range(3):
            s = -L / 2 - rng.uniform(0, 0.3)
            while s < L / 2:
                w = rng.uniform(0.45, 0.85)
                v, f = var[rng.integers(len(var))]
                c = np.array([min(s + w / 2, L / 2), -0.05 + row * 0.3, off]) @ q.T
                b.solid((v * np.array([w, 0.33, 0.42])) @ (m @ q).T + c @ m.T + o, f, mix(STONE_D, STONE_L, rng.uniform(0.35, 0.95)))
                s += w
        lo, hi = 0.72, 2.45 if side % 2 == 0 else 2.45
        c = [(-L / 2, lo, off - 0.05), (L / 2, lo, off - 0.05), (L / 2, hi, off - 0.05), (-L / 2, hi, off - 0.05)]
        b.poly(np.array(c) @ q.T @ m.T + o, DAUB * rng.uniform(0.9, 1.05))
        if side % 2:
            c = [(-L / 2, hi, off - 0.05), (L / 2, hi, off - 0.05), (0, hi + 1.25, off - 0.05)]
            b.poly(np.array(c) @ q.T @ m.T + o, DAUB * 0.97)
        for k in np.linspace(-L / 2, L / 2, 4):
            b.beam((np.array([k, 0.6, off]) @ q.T) @ m.T + o, (np.array([k, 2.5, off]) @ q.T) @ m.T + o, 0.14, WOOD)
    dn = -1  # the door looks at the green (north-west side)
    c = np.array([(-0.55, 0, 0), (0.55, 0, 0), (0.55, 1.85, 0), (-0.55, 1.85, 0)])
    q = rot(-math.pi / 2)
    b.poly((c + [0, 0, W / 2 + 0.24]) @ q.T @ m.T + o, DARK)
    for e in (-0.6, 0.6):
        b.beam((np.array([e, 0, W / 2 + 0.26]) @ q.T) @ m.T + o, (np.array([e, 1.95, W / 2 + 0.26]) @ q.T) @ m.T + o, 0.16, WOOD_D)
    b.beam((np.array([-0.8, 1.93, W / 2 + 0.26]) @ q.T) @ m.T + o, (np.array([0.8, 1.93, W / 2 + 0.26]) @ q.T) @ m.T + o, 0.18, WOOD_D)
    for s in (-1, 1):  # thatched ridge roof, in two overlapping bands
        for band, (y0, y1, e0, e1) in enumerate(((2.1, 3.1, D / 2 + 0.6, D / 4), (2.85, 3.95, D / 4 + 0.25, -0.05))):
            for k in range(9):
                x0, x1 = -W / 2 - 0.5 + k * (W + 1) / 9, -W / 2 - 0.5 + (k + 1) * (W + 1) / 9
                pts = [(x0, y0, s * e0), ((x0 + x1) / 2, y0 - rng.uniform(0.03, 0.18), s * (e0 + 0.05)), (x1, y0, s * e0), (x1, y1, s * e1), (x0, y1, s * e1)]
                pts = np.array(pts if s > 0 else pts[::-1])
                b.poly(pts @ m.T + o, mix(THATCH_D, THATCH, rng.uniform(0.3, 1)))
                b.poly(pts[::-1] @ m.T + o - [0, 0.06, 0], THATCH_D * 0.7)

    # The long house: ribs bent over and covered with reed mats, like an upturned hull.
    x, z, yaw = BOAT
    o, m = np.array([x, float(ground(x, z)), z]), rot(yaw)
    L, K = 8.6, 12
    def rib(t, a):  # t -1..1 along, a 0..pi across
        w = 1.95 * (1 - 0.28 * abs(t) ** 2.4)
        hh = 2.35 + 0.55 * abs(t) ** 2.2
        return np.array([t * L / 2, math.sin(a) ** 0.75 * hh, -math.cos(a) * w])
    ts, aa = np.linspace(-1, 1, K + 1), np.linspace(0, math.pi, 10)
    for i in range(K):
        shade = rng.uniform(0.82, 1.05)
        for j in range(9):
            if i == K // 2 and j in (0, 1, 2):
                continue  # doorway, on the north side
            q = np.array([rib(ts[i], aa[j]), rib(ts[i + 1], aa[j]), rib(ts[i + 1], aa[j + 1]), rib(ts[i], aa[j + 1])])
            b.poly(q[::-1] @ m.T + o, mix(THATCH_D, hexc("#cda25c"), 0.45 + 0.5 * ((i + j // 2) % 2)) * shade)
            b.poly(q @ m.T * 0.985 + o, DARK)
        b.tube([rib(ts[i], t) * [1, 1.02, 1.02] @ m.T + o for t in np.linspace(0, math.pi, 9)], [0.055] * 9, 5, WOOD)
    for t in (-1, 1):
        q = np.array([rib(t, a) for a in aa] )
        b.poly((q if t < 0 else q[::-1])[::-1] @ m.T + o, mix(DAUB_D, DAUB, 0.5))
    b.beam((np.array([-L / 2 - 0.5, 3.0, 0])) @ m.T + o, np.array([0, 2.42, 0]) @ m.T + o, 0.13, WOOD)
    b.beam((np.array([L / 2 + 0.5, 3.0, 0])) @ m.T + o, np.array([0, 2.42, 0]) @ m.T + o, 0.13, WOOD)
    b.put("Houses")

    # Thorn fence around the animals: cut branches heaped in a ring.
    f = Flat()
    for _ in range(620):
        a = rng.uniform(0, 2 * math.pi)
        if abs((a - 2.75 + math.pi) % (2 * math.pi) - math.pi) < 0.28:
            continue
        r = PEN[2] + rng.normal(0, 0.22)
        x, z = PEN[0] + math.cos(a) * r, PEN[1] + math.sin(a) * r
        c = np.array([x, float(ground(x, z)) + abs(rng.normal(0.35, 0.25)), z])
        d = np.array([-math.sin(a), 0, math.cos(a)]) * rng.uniform(0.3, 0.8) * rng.choice([-1, 1]) + rng.normal(0, 0.28, 3)
        f.beam(c - d * 0.7, c + d * 0.7, rng.uniform(0.02, 0.055), mix(WOOD_D, hexc("#a07e5e"), rng.random()))
    f.put("Fence")
    export("village")


def build_props():
    rng = np.random.default_rng(12)
    # Hand-built jars: a big store jar and a round pot, with a painted band.
    b = Flat()
    band = hexc("#f0d6a6")
    prof = [(0, 0), (0.16, 0.0), (0.33, 0.22), (0.4, 0.5), (0.34, 0.76), (0.2, 0.92), (0.19, 1.0), (0.26, 1.07)]
    b.lathe(prof, 10, lambda c, n: band if 0.55 < c[1] < 0.8 else CLAY, 0.05, rng)
    b.lathe([(0.26, 1.07), (0.15, 0.95), (0, 0.93)], 10, DARK)
    b.put("Jar")
    export("jar")
    b = Flat()
    b.lathe([(0, 0), (0.12, 0), (0.25, 0.12), (0.27, 0.26), (0.18, 0.4), (0.21, 0.46)], 9, lambda c, n: DARK * 1.6 if c[1] < 0.13 else CLAY * 0.9, 0.05, rng)
    b.lathe([(0.21, 0.46), (0.14, 0.38), (0, 0.36)], 9, DARK)
    b.put("Pot")
    export("pot")
    b = Flat()
    b.lathe([(0, 0), (0.3, 0), (0.36, 0.16), (0.42, 0.34)], 11, lambda c, n: hexc("#d9b36a") if int(c[1] * 12) % 2 else hexc("#a9713d"), 0.04, rng)
    b.lathe([(0.42, 0.34), (0.32, 0.28), (0, 0.4)], 11, hexc("#e6c878"))
    b.put("Basket")
    export("basket")

    # Saddle quern: a sloping slab with a rubbing stone (the rubbing stone moves).
    var = rock_variants(rng, 6)
    b = Flat()
    v, f = var[0]
    b.solid((v * np.array([0.5, 0.24, 0.8])) @ rot(0, 0.14).T + [0, 0.1, 0], f, STONE_D, up=hexc("#dccab4"), jitter=0.04, rng=rng)
    b.put("Quern")
    b = Flat()
    b.tube([(-0.22, 0, 0), (0, 0.015, 0), (0.22, 0, 0)], [0.05, 0.075, 0.05], 7, STONE_D * 1.1)
    b.put("Rubber", at=(0, 0.29, 0))
    export("quern")

    # Hearth: ring of stones, charred logs. The flame is a separate object so it can flicker.
    b = Flat()
    for a in np.arange(0, 6.2, 0.57):
        v, f = var[rng.integers(6)]
        b.solid((v * rng.uniform(0.3, 0.42)) @ rot(a).T + [math.cos(a) * 0.72, 0.1, math.sin(a) * 0.72], f, STONE_D * 0.85, up=STONE_L * 0.9)
    for a in (0.2, 1.3, 2.3, 3.6, 4.9):
        b.tube([(math.cos(a) * 0.6, 0.06, math.sin(a) * 0.6), (math.cos(a) * 0.05, 0.36, math.sin(a) * 0.05)], [0.07, 0.05], 6, WOOD_D)
    b.put("Hearth")
    export("hearth")
    b = Flat()
    for k, (r, h, c) in enumerate(((0.34, 0.95, "#ff8a2b"), (0.22, 0.7, "#ffc24a"), (0.12, 0.42, "#fff0b0"))):
        for i in range(5):
            a = i * 1.257 + k * 0.5
            p = np.array([math.cos(a) * r * 0.55, 0.12, math.sin(a) * r * 0.55])
            s = np.array([-math.sin(a), 0, math.cos(a)]) * r * 0.5
            t = np.array([p[0] * 0.3, h * rng.uniform(0.7, 1.05), p[2] * 0.3])
            m = (p + t) / 2 + p * [0.5, 0, 0.5]
            for q in ([p - s, p + s, m + s * 0.8, t, m - s * 0.8],):
                b.poly(q, hexc(c))
                b.poly(q[::-1], hexc(c))
    b.put("Flame", "glow")
    export("flame")

    # A hide stretched on a frame, and a stack of firewood.
    b = Flat()
    for s in (-0.85, 0.85):
        b.tube([(s, -0.2, 0), (s * 0.96, 1.9, 0.02)], [0.05, 0.04], 6, WOOD)
    for y in (0.35, 1.75):
        b.tube([(-1.0, y, 0.0), (1.0, y, 0.0)], [0.04, 0.04], 6, WOOD)
    hide = [(-0.62, 0.5), (-0.3, 0.62), (0, 0.5), (0.35, 0.62), (0.64, 0.48), (0.5, 0.9), (0.66, 1.58), (0.2, 1.5), (0, 1.66), (-0.25, 1.5), (-0.62, 1.6), (-0.5, 0.95)]
    pts = np.array([(x, y, 0.0) for x, y in hide])
    for i in range(len(pts)):
        tri = np.array([[0, 1.05, 0.03], pts[i], pts[(i + 1) % len(pts)]])
        c = mix(hexc("#c98f5e"), hexc("#f0d2a4"), rng.random())
        b.poly(tri, c)
        b.poly(tri[::-1] - [0, 0, 0.02], c * 0.8)
    b.put("HideFrame")
    export("hide_frame")
    b = Flat()
    for row in range(4):
        for k in range(7 - row):
            x = (k - (6 - row) / 2) * 0.2
            b.tube([(x, 0.1 + row * 0.17, -0.55 + rng.normal(0, 0.06)), (x + rng.normal(0, 0.02), 0.1 + row * 0.17, 0.55 + rng.normal(0, 0.06))], [0.095, 0.085], 6, WOOD, 0.15, rng)
    b.put("Firewood")
    export("firewood")


# --- Plants and rocks -----------------------------------------------------------------------

SUN = np.array([-0.72, 0.42, -0.35])
SUN = SUN / np.linalg.norm(SUN)


def leaf_color(rng, base=(LEAF_D, LEAF, LEAF_L)):
    """Dark underneath, bright on the sunny side: the light spot from the concept drawings, painted in."""
    def f(c, n):
        lit = float(n @ SUN)
        col = mix(base[0], base[1], float(np.clip(0.5 + n[1] * 0.8, 0, 1)))
        return mix(col, base[2], float(smooth(0.45, 0.9, lit)) * 0.75)
    return f


def build_plants():
    rng = np.random.default_rng(55)

    def tree(name, trunk_h, spread, blobs, size, base, bark, lean=0.25):
        b = Flat()
        d = np.array([rng.normal(0, lean), 1, rng.normal(0, lean)])
        fork = d * trunk_h
        b.tube([(0, -0.5, 0), (0.03, 0.15, 0), d * trunk_h * 0.55 + rng.normal(0, 0.06, 3), fork], np.array([0.42, 0.3, 0.23, 0.21]) * trunk_h / 2, 7, bark, 0.12, rng)
        for k in range(blobs):
            a = k * 2 * math.pi / max(blobs - 1, 1) + rng.normal(0, 0.25)
            r = spread * (0.0 if k == blobs - 1 else rng.uniform(0.65, 1.0))
            c = fork + np.array([math.cos(a) * r, rng.uniform(0.35, 0.8) * spread + (0.55 * spread if r == 0 else 0), math.sin(a) * r])
            b.tube([fork - d * 0.15, (fork + c) / 2 + rng.normal(0, 0.12, 3), c], np.array([0.15, 0.1, 0.05]) * trunk_h / 2, 5, bark, 0.12, rng)
            s = size * rng.uniform(0.8, 1.12)
            b.blob(c + [0, 0.15 * s, 0], (s, s * 0.74, s), leaf_color(rng, base), 2, 0.2, k + 3, jitter=0.07, rng=rng)
        b.put(name, "plant")
        export(name)

    olive = (hexc("#4a5d47"), hexc("#74855a"), hexc("#b9b873"))
    oak = (hexc("#34502f"), hexc("#4e7036"), hexc("#a0a64a"))
    tree("olive_a", 1.7, 1.35, 6, 1.12, olive, hexc("#7b6458"))
    tree("olive_b", 1.45, 1.15, 5, 1.2, olive, hexc("#74605a"), 0.4)
    tree("oak_a", 2.5, 1.9, 8, 1.6, oak, hexc("#63483f"), 0.18)
    tree("oak_b", 2.2, 1.5, 6, 1.55, oak, hexc("#5a4440"), 0.25)

    for name, k in (("bush_a", 4), ("bush_b", 3)):
        b = Flat()
        for i in range(k):
            a = i * 6.28 / k
            s = rng.uniform(0.55, 0.8)
            b.blob((math.cos(a) * 0.42, s * 0.5, math.sin(a) * 0.42), (s, s * 0.8, s), leaf_color(rng, (hexc("#3b5232"), hexc("#587238"), hexc("#9da04c"))), 1, 0.25, i + 20, jitter=0.1, rng=rng)
        b.put(name, "plant")
        export(name)

    def both(b, pts, c):
        b.poly(pts, c)
        b.poly(pts[::-1], c * 0.86)

    # Dwarf palm: stiff fans on short stalks.
    b = Flat()
    for i in range(11):
        a, tilt = i * 2.4, rng.uniform(0.35, 1.15)
        out = np.array([math.cos(a) * math.cos(tilt), math.sin(tilt), math.sin(a) * math.cos(tilt)])
        side = np.array([-math.sin(a), 0, math.cos(a)])
        up = np.cross(side, out)
        hub = out * rng.uniform(0.35, 0.6)
        b.beam([0, 0, 0], hub, 0.025, LEAF)
        for t in np.linspace(-1.15, 1.15, 8):
            d = out * math.cos(t) + side * math.sin(t)
            w = np.cross(d, up) * 0.035
            L = rng.uniform(0.38, 0.5)
            both(b, [hub, hub + d * L * 0.6 + w, hub + d * L + up * 0.04, hub + d * L * 0.6 - w], mix(hexc("#48683c"), hexc("#94a25a"), rng.random()))
    b.put("palm", "blade")
    export("palm")

    def blades(b, n, h, w, spread, c0, c1):
        for _ in range(n):
            a, lean = rng.uniform(0, 6.28), rng.uniform(0.15, spread)
            d = np.array([math.cos(a), 0, math.sin(a)])
            s = np.array([-d[2], 0, d[0]]) * w * rng.uniform(0.7, 1.2)
            hh = h * rng.uniform(0.65, 1.1)
            both(b, [d * 0.04 - s, d * 0.04 + s, d * (0.04 + lean * hh) + [0, hh, 0]], mix(c0, c1, rng.random()))

    b = Flat()
    blades(b, 9, 0.34, 0.022, 0.7, hexc("#6f8040"), hexc("#c2ae5a"))
    b.put("grass", "blade")
    export("grass")
    b = Flat()
    blades(b, 8, 0.42, 0.02, 0.8, hexc("#5c7a48"), hexc("#86995a"))
    for k in range(2):
        x, z = rng.normal(0, 0.05, 2)
        tip = np.array([x * 2.2, 1.0 - k * 0.22, z * 2.2])
        b.beam([x, 0, z], tip, 0.014, hexc("#7c8a55"))
        for _ in range(9):
            p = np.array([x * 2, 0, z * 2]) + tip * [0, 1, 0] * rng.uniform(0.6, 1.02) + rng.normal(0, 0.035, 3)
            for q in range(2):
                e = rng.normal(0, 0.045, (3, 3))
                both(b, list(p + e), hexc("#fbeee2") if rng.random() < 0.8 else hexc("#e3a99a"))
    b.put("asphodel", "blade")
    export("asphodel")
    b = Flat()
    for k in range(4):
        x, z = rng.normal(0, 0.16, 2)
        h = rng.uniform(0.22, 0.4)
        b.beam([x, 0, z], [x * 1.2, h, z * 1.2], 0.01, LEAF)
        c = hexc("#e2482f") if k % 2 else hexc("#f6c443")
        for q in range(3):
            a = q * 2.1
            both(b, [(x * 1.2, h, z * 1.2), (x * 1.2 + math.cos(a) * 0.06, h + 0.035, z * 1.2 + math.sin(a) * 0.06), (x * 1.2 + math.cos(a + 1.6) * 0.06, h + 0.035, z * 1.2 + math.sin(a + 1.6) * 0.06)], c)
    b.put("flower", "blade")
    export("flower")
    b = Flat()
    for _ in range(7):
        x, z = rng.normal(0, 0.09, 2)
        h = rng.uniform(0.68, 0.9)
        t = np.array([x * 1.8, h, z * 1.8])
        b.beam([x, 0, z], t, 0.012, mix(hexc("#8b9a4a"), hexc("#d6b659"), rng.random()))
        e = np.array([rng.normal(0, 0.05), 0.17, rng.normal(0, 0.05)])
        s = np.array([0.02, 0, 0.012])
        both(b, [t, t + e * 0.4 + s, t + e, t + e * 0.4 - s], hexc("#e9c765"))
    b.put("barley", "blade")
    export("barley")
    b = Flat()
    blades(b, 12, 1.9, 0.028, 0.22, hexc("#7a8a48"), hexc("#b7a75c"))
    for _ in range(3):
        x, z = rng.normal(0, 0.13, 2)
        h = rng.uniform(1.7, 2.2)
        b.beam([x, 0, z], [x * 1.4, h, z * 1.4], 0.016, hexc("#9b8f55"))
        b.beam([x * 1.4, h - 0.3, z * 1.4], [x * 1.42, h, z * 1.42], 0.06, hexc("#c99f6e"))
    b.put("reed", "blade")
    export("reed")

    var = rock_variants(rng, 3, boxy=False)
    for (name, size), (v, f) in zip((("rock_a", (1.45, 1.05, 1.15)), ("rock_b", (1.2, 1.45, 1.1)), ("rock_c", (1.85, 0.85, 1.35))), var):
        b = Flat()
        b.solid(v * np.array(size) + [0, size[1] * 0.42, 0], f, ROCK_D, up=ROCK_L, jitter=0.07, rng=rng)
        b.put(name)
        export(name)


# --- People and animals ---------------------------------------------------------------------

def build_people():
    rng = np.random.default_rng(80)
    SKIN = [hexc("#8d5638"), hexc("#a86a45"), hexc("#7a4a33")]

    def head(b, at, skin, hair, hood=None, beard=False):
        at = np.array(at, float)
        b.blob(at, (0.115, 0.15, 0.125), skin, 1, 0.04)
        b.poly(at + np.array([(-0.022, 0.0, -0.115), (0.0, 0.03, -0.115), (0.022, 0.0, -0.115), (0, -0.015, -0.155)])[::-1], skin * 0.9)  # nose, faces -z
        b.blob(at + [0, 0.062, 0.052], (0.13, 0.125, 0.12), hair, 1, 0.06, 3)
        for ex in (-0.045, 0.045):
            b.blob(at + [ex, 0.022, -0.097], (0.015, 0.013, 0.012), DARK, 1, 0)
        if beard:
            b.blob(at + [0, -0.1, -0.06], (0.085, 0.1, 0.07), hair, 1, 0.1, 5)
        if hood is not None:
            b.lathe([(0.02, 0.24), (0.11, 0.18), (0.165, 0.02), (0.2, -0.18), (0.3, -0.3)], 9, lambda c, n: hood * (1.05 if n[1] > 0.3 else 0.9), at=at + [0, 0, 0.055])

    def robe(b, prof, color, trim, sides=9, at=(0, 0, 0), squash=0.8):
        top = prof[0][1]
        b.lathe(prof[::-1], sides, lambda c, n: (trim if c[1] - at[1] < 0.16 and top > 0.8 else color) * (0.82 + 0.25 * float(np.clip(n @ SUN + 0.3, 0, 1))), 0.05, rng, squash, at=at)

    def arm(b, pts, sleeve, skin):
        b.tube(pts[:-1], [0.085, 0.07, 0.055][:len(pts) - 1], 6, sleeve)
        b.tube(pts[-2:], [0.045, 0.035], 6, skin)
        b.blob(pts[-1], (0.045, 0.05, 0.045), skin, 1, 0)

    # Standing, with a cloak and a staff.
    def standing(name, tunic, cloak, skin, hair, staff, hood, beard):
        b = Flat()
        for s in (-0.1, 0.1):
            b.tube([(s, 0.0, 0), (s, 0.45, 0)], [0.05, 0.065], 6, skin)
            b.blob((s, 0.035, -0.05), (0.055, 0.045, 0.12), skin * 0.8, 1, 0)
        robe(b, [(0.1, 1.46), (0.2, 1.4), (0.225, 1.2), (0.2, 0.98), (0.25, 0.7), (0.31, 0.38)], tunic, tunic * 0.7)
        b.lathe([(0.205, 0.95), (0.212, 1.03)], 9, hexc("#5f3a2c"), squash=0.82)
        # cloak: open at the front, hanging behind
        a = np.linspace(-0.35, math.pi + 0.35, 9)
        rows = [np.stack([np.cos(a) * r, 0 * a + y, np.sin(a) * r * 0.95 + 0.02], 1) for r, y in ((0.13, 1.5), (0.25, 1.38), (0.3, 1.0), (0.38, 0.32))]
        for i in range(3):
            for j in range(8):
                q = np.array([rows[i][j], rows[i][j + 1], rows[i + 1][j + 1], rows[i + 1][j]])
                c = cloak * rng.uniform(0.9, 1.06)
                b.poly(q, c)
                b.poly(q[::-1], c * 0.7)
        head(b, (0, 1.62, -0.01), skin, hair, hood, beard)
        arm(b, [(0.2, 1.36, 0), (0.33, 1.14, -0.06), (0.36, 1.14, -0.3)], cloak * 0.95, skin)
        arm(b, [(-0.2, 1.36, 0), (-0.27, 1.1, 0.0), (-0.2, 0.92, -0.17)], cloak * 0.95, skin)
        if staff:
            b.tube([(0.38, 0, -0.34), (0.36, 1.0, -0.31), (0.37, 1.95, -0.33)], [0.02, 0.022, 0.026], 6, WOOD)
        b.put("Body")
        export(name)

    standing("shepherd", hexc("#e6d3b4"), hexc("#a3532f"), SKIN[0], DARK, True, None, False)
    standing("watcher", hexc("#c98a45"), hexc("#4e4463"), SKIN[1], DARK, True, hexc("#4e4463"), False)

    # Sitting on a log by the fire, wrapped in wool.
    b = Flat()
    b.tube([(-0.6, 0.2, 0.08), (0.6, 0.2, 0.08)], [0.2, 0.19], 8, WOOD, 0.1, rng)
    for ex in (-0.6, 0.6):
        b.blob((ex, 0.2, 0.08), (0.03, 0.19, 0.19), mix(WOOD, hexc("#e0b27c"), 0.6), 1, 0)
    robe(b, [(0.1, 1.05), (0.22, 0.97), (0.26, 0.7), (0.3, 0.42)], hexc("#efe2c8"), hexc("#b9533a"))
    b.solid(*_lap(), hexc("#efe2c8"), up=hexc("#fff4dd"))
    for s in (-0.12, 0.12):
        b.tube([(s, 0.42, -0.42), (s, 0.05, -0.46)], [0.06, 0.045], 6, SKIN[2])
        b.blob((s, 0.035, -0.52), (0.05, 0.045, 0.11), SKIN[2] * 0.8, 1, 0)
    head(b, (0, 1.22, -0.05), SKIN[2], hexc("#d9d0c8"), hexc("#b9533a"))
    arm(b, [(0.21, 0.94, 0), (0.28, 0.72, -0.1), (0.12, 0.62, -0.38)], hexc("#efe2c8"), SKIN[2])
    arm(b, [(-0.21, 0.94, 0), (-0.28, 0.72, -0.1), (-0.1, 0.62, -0.38)], hexc("#efe2c8"), SKIN[2])
    b.put("Body")
    export("elder")

    # Kneeling at the grinding stone. The upper half is its own object and rocks back and forth.
    b = Flat()
    robe(b, [(0.2, 0.5), (0.3, 0.3), (0.36, 0.0)], hexc("#a63d33"), hexc("#a63d33"), squash=1.25, at=(0, 0, 0.1))
    b.put("Legs")
    b = Flat()
    robe(b, [(0.09, 0.58), (0.19, 0.52), (0.21, 0.3), (0.2, 0.0)], hexc("#a63d33"), hexc("#a63d33"))
    b.lathe([(0.21, 0.02), (0.215, 0.1)], 9, hexc("#f0cf8c"), squash=0.82)
    head(b, (0, 0.74, -0.03), SKIN[1], DARK, hexc("#f0dcb4"))
    arm(b, [(0.19, 0.47, 0), (0.25, 0.22, -0.2), (0.14, -0.08, -0.46)], hexc("#a63d33"), SKIN[1])
    arm(b, [(-0.19, 0.47, 0), (-0.25, 0.22, -0.2), (-0.14, -0.08, -0.46)], hexc("#a63d33"), SKIN[1])
    b.put("Torso", at=(0, 0.45, 0.08))
    export("grinder")


def _lap():
    v = np.array([(-0.24, 0.38, 0.05), (0.24, 0.38, 0.05), (0.24, 0.4, -0.42), (-0.24, 0.4, -0.42),
                  (-0.24, 0.6, 0.05), (0.24, 0.6, 0.05), (0.22, 0.55, -0.44), (-0.22, 0.55, -0.44),
                  (-0.26, 0.16, -0.5), (0.26, 0.16, -0.5)])
    return v, [[4, 5, 6, 7][::-1], [7, 6, 9, 8][::-1], [0, 4, 7, 3][::-1], [1, 2, 6, 5][::-1], [3, 7, 8], [2, 9, 6]]


def build_animals():
    rng = np.random.default_rng(90)

    def goat(name, coat, dark, horn):
        b = Flat()
        shade = lambda c, n: mix(coat, coat * 0.72, float(np.clip(-n[1], 0, 1)))
        b.blob((0, 0.56, 0.02), (0.165, 0.185, 0.38), shade, 2, 0.12, 4, jitter=0.05, rng=rng)
        b.tube([(0, 0.62, 0.38), (0, 0.72, 0.46)], [0.035, 0.015], 5, dark)
        b.put("Body")
        for n, x, z in (("LegFL", -0.09, -0.24), ("LegFR", 0.09, -0.24), ("LegBL", -0.09, 0.27), ("LegBR", 0.09, 0.27)):
            b = Flat()
            b.tube([(0, 0.02, 0), (0, -0.24, 0.015), (0, -0.46, 0)], [0.055, 0.032, 0.028], 5, coat * 0.85)
            b.tube([(0, -0.44, 0), (0, -0.5, -0.01)], [0.032, 0.036], 5, DARK)
            b.put(n, at=(x, 0.5, z))
        b = Flat()  # neck and head pivot at the shoulders, so it can graze
        b.tube([(0, -0.03, 0.06), (0, 0.14, -0.1), (0, 0.26, -0.17)], [0.12, 0.085, 0.07], 7, coat)
        b.blob((0, 0.3, -0.25), (0.07, 0.075, 0.14), dark, 1, 0.05)
        b.tube([(0, 0.23, -0.31), (0, 0.13, -0.32)], [0.03, 0.006], 5, dark)
        for s in (-1, 1):
            b.tube([(s * 0.035, 0.36, -0.19), (s * 0.07, 0.48, -0.1), (s * 0.12, 0.49, 0.02)], [0.024, 0.018, 0.006], 5, horn)
            b.poly([(s * 0.06, 0.33, -0.17), (s * 0.19, 0.3, -0.14), (s * 0.08, 0.28, -0.17)][::s], dark)
            b.poly([(s * 0.06, 0.33, -0.17), (s * 0.19, 0.3, -0.14), (s * 0.08, 0.28, -0.17)][::-s], dark)
        b.put("Neck", at=(0, 0.62, -0.28))
        export(name)

    goat("goat_white", hexc("#f3e6d2"), hexc("#b98d66"), hexc("#a08872"))
    goat("goat_dark", hexc("#59382f"), hexc("#3a2427"), hexc("#b79d80"))

    # Elephant, 2.5 m at the shoulder: the North African ones were small.
    G, GD, GL = hexc("#7d6b7c"), hexc("#5a4a60"), hexc("#a58e94")
    shade = lambda c, n: mix(G, GD, float(np.clip(0.2 - n[1], 0, 1)))
    b = Flat()
    b.blob((0, 1.75, 0.1), (0.72, 0.82, 1.3), shade, 2, 0.08, 2, jitter=0.04, rng=rng)
    b.tube([(0, 1.9, 1.35), (0, 1.3, 1.5), (0, 0.95, 1.48)], [0.06, 0.035, 0.05], 5, GD)
    b.put("Body")
    for n, x, z in (("LegFL", -0.4, -0.72), ("LegFR", 0.4, -0.72), ("LegBL", -0.4, 0.85), ("LegBR", 0.4, 0.85)):
        b = Flat()
        b.tube([(0, 0.25, 0), (0, -0.6, 0.03), (0, -1.25, 0)], [0.32, 0.23, 0.25], 8, shade)
        b.poly([(math.cos(a) * 0.25, -1.25, math.sin(a) * 0.25) for a in np.linspace(0, 6.28, 9)[:-1]], GD)
        b.put(n, at=(x, 1.28, z))
    b = Flat()
    b.blob((0, 0.1, -0.35), (0.46, 0.56, 0.5), shade, 2, 0.06, 7, jitter=0.04, rng=rng)
    b.tube([(0, 0.0, -0.75), (0, -0.55, -0.98), (0, -1.15, -0.98), (0, -1.6, -0.9), (0, -1.78, -1.05)], [0.24, 0.17, 0.125, 0.09, 0.075], 7, shade)
    for s in (-1, 1):
        b.tube([(s * 0.2, -0.22, -0.72), (s * 0.27, -0.5, -1.02), (s * 0.24, -0.5, -1.3)], [0.055, 0.045, 0.012], 5, hexc("#fff0d8"))
        ear = np.array([(0.36, 0.42, -0.22), (0.62, 0.55, 0.12), (0.86, 0.2, 0.3), (0.8, -0.3, 0.22), (0.55, -0.6, 0.02), (0.38, -0.2, -0.16)]) * [s, 1, 1]
        b.poly(ear[::-s], GL)
        b.poly(ear[::s], G)
    b.put("Head", at=(0, 2.0, -1.15))
    export("elephant")

    # A kite: long wings, forked tail.
    K, KL = hexc("#4b2f33"), hexc("#c07a48")
    b = Flat()
    b.blob((0, 0, 0), (0.09, 0.08, 0.3), K, 1, 0)
    t = [(0, 0.01, 0.22), (-0.16, 0.01, 0.62), (0, 0.01, 0.5), (0.16, 0.01, 0.62)]
    b.poly(t, KL)
    b.poly(t[::-1], KL)
    b.put("Body")
    for n, s in (("WingL", -1), ("WingR", 1)):
        b = Flat()
        w = np.array([(0, 0, -0.13), (0.42, 0.02, -0.2), (0.86, 0.0, -0.02), (0.8, 0.0, 0.1), (0.4, 0, 0.13), (0, 0, 0.12)]) * [s, 1, 1]
        b.poly(w, K)
        b.poly(w[::-1], KL * 0.8)
        b.put(n, at=(s * 0.06, 0.02, 0))
    export("kite")


# --- Far away -------------------------------------------------------------------------------

def build_far():
    """Hills and mountains in big facets, and the ocean in the west. Haze comes from the scene fog."""
    rng = np.random.default_rng(66)
    b = Flat()
    rings = 118 * (1500 / 118) ** np.linspace(0, 1, 34)
    n = 150
    R, A = np.meshgrid(rings, np.linspace(0, 2 * math.pi, n + 1), indexing="ij")
    A = A + np.where(np.arange(34)[:, None] % 2, math.pi / n, 0)
    x, z = np.sin(A) * R, -np.cos(A) * R  # angle 0 = north, 90 = east
    deg = np.degrees(A) % 360
    p = np.stack([x, 0 * x, z], -1)
    jag = kit.ridged(p * 0.0042, 3, 501)
    soft = 0.5 + 0.5 * fbm(p * 0.006, 3, 502)
    ad = lambda c: np.abs(kit.ang_diff(deg, c))
    west = smooth(95, 45, ad(272))                       # open to the plain and the sea
    high = smooth(85, 25, ad(58)) * smooth(330, 900, R)   # the big range, north-east
    y = -7 + (1 - west) * (smooth(118, 230, R) * 30 * soft + smooth(240, 620, R) * 85 * jag * (0.4 + 0.6 * soft) + high * 330 * jag ** 1.2)
    y = y + west * 6 * soft * smooth(520, 300, R)
    north = smooth(60, 20, ad(352)) * smooth(420, 160, R)
    y = y * (1 - north) + north * (-8 + 6 * soft)
    inner = smooth(150, 118, R)
    y = y * (1 - inner) + inner * -9.0
    y[:, -1] = y[:, 0]
    P = np.stack([x, y, z], -1)
    C = [hexc(c) for c in ("#87904e", "#a9955a", "#9c7568", "#74587a", "#fdf0e4")]
    for i in range(33):
        for j in range(n):
            q = [P[i, j], P[i, j + 1], P[i + 1, j], P[i + 1, j + 1]]
            tris = ([q[0], q[1], q[2]], [q[1], q[3], q[2]]) if i % 2 == 0 else ([q[0], q[1], q[3]], [q[0], q[3], q[2]])
            for t in tris:
                t = np.array(t)
                c = t.mean(0)
                nn = np.cross(t[1] - t[0], t[2] - t[0])
                if nn[1] < 0:
                    t, nn = t[::-1], -nn
                nn /= np.linalg.norm(nn)
                h = c[1] + rng.normal(0, 7)
                k = np.interp(h, [-10, 25, 70, 130], [0, 1, 2, 3])
                col = mix(C[int(k)], C[min(int(k) + 1, 3)], k % 1)
                if h > 165 and nn[1] > 0.42 or h > 230:
                    col = C[4]
                b.add(t, [[0, 1, 2]], col * rng.uniform(0.94, 1.05))
    b.put("Hills", "far")
    s = Flat()
    a = np.radians(np.linspace(215, 330, 24))
    for a0, a1 in zip(a[:-1], a[1:]):
        q = [(math.sin(t) * r, -3.5, -math.cos(t) * r) for t, r in ((a0, 560), (a0, 3400), (a1, 3400), (a1, 560))]
        s.poly(q[::-1], hexc("#7fa6b8"))
    s.put("Sea", "far")
    export("far")


if __name__ == "__main__":
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    PARTS = {"land": build_land, "layout": build_layout, "stones": build_stones, "village": build_village, "props": build_props,
             "plants": build_plants, "people": build_people, "animals": build_animals, "far": build_far}
    for part, fn in PARTS.items():
        if part in ONLY or (not ONLY and part != "layout"):  # "land" writes the layout too
            fn()
    print("VALLEY OK")
