"""The plan of the first valley: where everything is, and the shape of the ground. No drawing here.

Coordinates are Godot's (x east, y up, -z north), 1 unit = 1 m:

            standing stones (-6,-64)
         west path      mid trail      spring (58,-20)
   lookout (-60,-3)      meadow        east path + stream
                     village (0,62)
                     start (0,86)
"""
import math
import os

import numpy as np
from scipy.ndimage import map_coordinates, spline_filter
from scipy.spatial import cKDTree


def _hash(ix, iy, iz, seed):
    h = (ix.astype(np.int64) * 374761393 + iy.astype(np.int64) * 668265263
         + iz.astype(np.int64) * 2147483647 + seed * 974634777) & 0xFFFFFFFF
    h = ((h ^ (h >> 13)) * 1274126177) & 0xFFFFFFFF
    h = ((h ^ (h >> 16)) * 2246822519) & 0xFFFFFFFF
    return ((h ^ (h >> 15)) & 0xFFFFFF) / float(0xFFFFFF)


def vnoise(p, seed=0):
    """Smooth value noise in -1..1. p: (..., 3)."""
    i = np.floor(p)
    f = p - i
    f = f * f * f * (f * (f * 6 - 15) + 10)
    ix, iy, iz = i[..., 0], i[..., 1], i[..., 2]
    out = 0.0
    for dx in (0, 1):
        wx = f[..., 0] if dx else 1 - f[..., 0]
        for dy in (0, 1):
            wy = f[..., 1] if dy else 1 - f[..., 1]
            for dz in (0, 1):
                wz = f[..., 2] if dz else 1 - f[..., 2]
                out = out + wx * wy * wz * _hash(ix + dx, iy + dy, iz + dz, seed)
    return out * 2 - 1


def fbm(p, octaves=4, seed=0):
    out, amp, total = 0.0, 1.0, 0.0
    for o in range(octaves):
        out = out + amp * vnoise(p * (2.03 ** o), seed + o * 17)
        total += amp
        amp *= 0.5
    return out / total


def ridged(p, octaves=5, seed=0):
    out, amp, total = 0.0, 1.0, 0.0
    for o in range(octaves):
        out = out + amp * (1 - np.abs(vnoise(p * (2.03 ** o), seed + o * 17))) ** 2
        total += amp
        amp *= 0.5
    return out / total


def smooth(a, b, x):
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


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
PICTURE = (-6.2, -28.1)       # where the approved pictures begin: ring_picture.npz holds their stones, plants and hills
RING = (-6.2, -58.1)          # center of the ring of stones
RING_AX = (27.0, 27.0)        # its half axes
MOUND = (-6.0, -74.0)
FIGHT = (-6.0, -57.5)         # open ground in front of the mound
GATE_FIRES = [(-9.9, -38.3), (-1.9, -39.7)]   # burning on both sides of the way into the ring
SPRING = (57.0, -21.0)
LOOKOUT = (-61.0, -3.0)

EAST = curve([(0, 90), (1, 74), (5, 60), (18, 46), (33, 32), (40, 15), (41, -2), (43, -17), (34, -30), (19, -34), (6, -29.5), (-3, -28), (-6, -30.5)])
WEST = curve([(1, 74), (-8, 60), (-22, 48), (-38, 36), (-51, 18), (-57, -2), (-50, -22), (-37, -34), (-24, -28.5), (-13, -26.5), (-6, -29.5)])
MID = curve([(4, 60), (2, 44), (-6, 26), (-3, 8), (-9, -10), (-7, -24), (-6, -30.5)])
WAYIN = np.array([(1.1 * math.sin(y * 0.16) + 0.2 + PICTURE[0], PICTURE[1] - y) for y in np.arange(-2.5, 60, 0.5)])   # the narrow way of the pictures
FORD = curve([(40, 12), (49, 8), (60, 5), (72, -2)])
TOSPRING = curve([(43, -17), (50, -19), (54, -20)])
WAYOUT = curve([(0, 88), (-2, 100), (-8, 126)])
PATHS = [(EAST, 1.7), (WEST, 1.6), (MID, 0.75), (FORD, 1.1), (TOSPRING, 1.0), (WAYOUT, 1.6), (WAYIN, 0.9)]
STREAM = curve([(140, -66), (112, -56), (88, -46), (70, -32), (58, -20), (52, -6), (50, 8), (47, 24), (45, 38), (54, 54), (74, 66), (100, 78), (140, 92)])
STREAM_LEN = len(STREAM) * 0.5
UPSTREAM = curve([(140, -66), (175, -80), (215, -90), (262, -118), (330, -150)])     # beyond the valley, only seen from afar
DOWNSTREAM = curve([(140, 92), (180, 105), (218, 128), (262, 140), (330, 172)])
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


_trees = {}


def dist_to(line, x, z):
    """Distance to a sampled line, and which sample is nearest."""
    x, z = np.broadcast_arrays(np.asarray(x, float), np.asarray(z, float))
    tree = _trees.setdefault(id(line), None) or cKDTree(line)
    _trees[id(line)] = tree
    return tree.query(np.stack([x, z], -1))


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


SEA = -13.0


def country(x, z):
    """Height of the land around the valley: a plain and the sea in the west, hills rising to mountains elsewhere."""
    x, z = np.asarray(x, float), np.asarray(z, float)
    p = np.stack([x, 0 * x, z], -1)
    r = np.hypot(x, z)
    turn = np.degrees(np.arctan2(x, -z))          # 0 north, 90 east, -90 west
    turn = turn + 9 * vnoise(p * 0.004, 501)
    west = smooth(-22, -48, turn) * smooth(-150, -118, turn)
    # The hills keep low behind the standing stones, so those stand against the sky.
    gap = smooth(46, 24, np.abs(turn))
    amp = (1 - west) * (1 - 0.94 * gap)
    near = smooth(120, 460, r) * 46 * (0.62 + 1.0 * fbm(p * 0.0062, 4, 502))
    mid = smooth(420, 1500, r) * 120 * (0.15 + 0.95 * ridged(p * 0.0017, 5, 503))
    high = smooth(1300, 2900, r) * 330 * (0.1 + 1.0 * ridged(p * 0.00085, 6, 504))
    plain = -4.8 + 2.2 * fbm(p * 0.011, 3, 505) + 7 * smooth(300, 700, r) * np.clip(fbm(p * 0.0045, 3, 506), 0, 1)
    shore = r + 170 * vnoise(p * 0.0035, 507)
    plain = plain - (plain - SEA + 7) * smooth(650, 860, shore)
    return amp * (near + mid + high) + plain * west + (1 - west) * 2.0


_picture = np.load(os.path.join(os.path.dirname(os.path.abspath(__file__)), "ring_picture.npz"))
_hills = spline_filter(_picture["hills"].astype(np.float64), 3)    # every 4 m, from (-560, -20) on; made once from the pictures' own scene


def picture_hills(x, z):
    """The rolling hills behind the ring in the approved pictures, and how much they count here (0-1)."""
    px, py = np.asarray(x, float) - PICTURE[0], PICTURE[1] - np.asarray(z, float)
    px, py = np.broadcast_arrays(px, py)
    h = map_coordinates(_hills, [np.atleast_1d(py + 20) / 4, np.atleast_1d(px + 560) / 4], order=3, prefilter=False, mode="nearest").reshape(px.shape)
    w = smooth(-10, 16, py - 32 - 0.5 * np.abs(px)) * smooth(700, 520, py) * smooth(530, 400, np.abs(px))
    return h, w


def picture_pieces(*kinds):
    """Pieces of the approved pictures, set down here: 3x4 matrices, with the height above the ground in place of y."""
    a = np.concatenate([_picture[k] for k in _picture.files if k.startswith(kinds)]).astype(float)
    a[:, 0, 3] += PICTURE[0]
    a[:, 2, 3] += PICTURE[1]
    return a


def in_picture(x, z):
    """Here everything stands as in the pictures, and nothing else may."""
    px, py = x - PICTURE[0], PICTURE[1] - z
    return math.hypot(px, py - 30) < 29.5 or (abs(px) < 12 and -1 < py < 10) or float(picture_hills(x, z)[1]) > 0.4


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
    hill = bump(x, z, (RING[0], RING[1] - 6), 25, 56)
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
    # Further out this turns into the wide country around the valley.
    rim = smooth(100, 185, np.maximum(np.abs(x), np.abs(z)))
    h = h * (1 - rim) + country(x, z) * rim
    # Even out the paths, the village green and the ground inside the stones.
    flat_v, flat_r = bump(x, z, VILLAGE, 12, 24), bump(x, z, (RING[0], RING[1]), 27, 38)
    h = h * (1 - flat_v) + 6.5 * flat_v
    h = h * (1 - flat_r) + 12.6 * flat_r
    way_in = bump(x, z, (-6, -35.5), 9.5, 31)          # level before the great stones, so the whole ring lies open to the eye
    h = h * (1 - way_in) + 12.6 * way_in
    hills, w = picture_hills(x, z)
    h = h * (1 - w) + (12.6 + hills) * w
    h = h + 0.7 * smooth(10.5, 1.5, np.hypot(x - MOUND[0], z - MOUND[1]))
    # Cut the stream bed.
    lvl = water_level(js * 0.5 / STREAM_LEN)
    pool = bump(x, z, (55.5, -15.5), 2.0, 5.5)
    ds = ds + (0.9 * vnoise(p * 0.30, 451) + 0.35 * vnoise(p * 0.9, 452)) * smooth(9, 6, ds)     # the banks bulge and give way
    ds = ds - 2.2 * pool
    # Toward the edge of the map the stream lies in a shallow valley of its own, that goes on outside.
    h = np.minimum(h, lvl + 0.5 + 0.38 * np.maximum(ds - 5, 0) + 60 * smooth(122, 92, np.abs(x)))
    for line, start, rise in ((UPSTREAM, water_level(0.0), 0.05), (DOWNSTREAM, water_level(1.0), -0.012)):
        d, j = dist_to(line, x, z)
        h = np.minimum(h, start + rise * 0.5 * j - 0.5 + 0.34 * np.maximum(d - 3.5, 0))
    bank = smooth(8.5, 2.6, ds)
    bed = lvl - 0.42 + 0.35 * smooth(1.2, 3.2, ds)
    h = h * (1 - bank) + np.minimum(bed, h) * bank
    return h - 0.06 * smooth(1.0, -0.6, dp) * (1 - bank)


N, CELL = 257, 1.0            # grid points per side, meters
_g = (np.arange(N) - (N - 1) / 2) * CELL
GX, GZ = np.meshgrid(_g, _g)  # row = z, column = x
_H = None


def heights():
    global _H
    if _H is None:
        h = land(GX, GZ)
        # No cliff steeper than about 50 degrees: this grid turns those into pleated curtains.
        steep = CELL * (1.15 + 0.5 * vnoise(np.stack([GX, 0 * GX, GZ], -1) * 0.11, 405))
        for _ in range(60):
            q = np.pad(h, 1, mode="edge")
            for dx, dz in ((0, 1), (2, 1), (1, 0), (1, 2), (0, 0), (0, 2), (2, 0), (2, 2)):
                far = 1.0 if 1 in (dx, dz) else 1.414
                h = np.minimum(h, q[dz:dz + N, dx:dx + N] + steep * far)
        _H = np.round(h, 3)
    return _H


def ground(x, z):
    """Height of the ground, the same way the game reads it."""
    H = heights()
    fx, fz = np.asarray(x, float) / CELL + (N - 1) / 2, np.asarray(z, float) / CELL + (N - 1) / 2
    i, j = np.clip(np.floor(fx).astype(int), 0, N - 2), np.clip(np.floor(fz).astype(int), 0, N - 2)
    u, v = np.clip(fx - i, 0, 1), np.clip(fz - j, 0, 1)
    return (H[j, i] * (1 - u) + H[j, i + 1] * u) * (1 - v) + (H[j + 1, i] * (1 - u) + H[j + 1, i + 1] * u) * v


def slope(x, z):
    return np.hypot(ground(x + 1, z) - ground(x - 1, z), ground(x, z + 1) - ground(x, z - 1)) / 2
