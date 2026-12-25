"""Builds the village of the first valley in the approved look: houses, fences, walls, pots, tools.
Run:  python build_village.py SOURCES OUT CACHE [name ...]
  SOURCES  folder with Poly Haven models as SOURCES/mod/<name>/<name>.gltf (see village_sources.py)
  OUT      assets/models/valley/village
  CACHE    any scratch folder
Needs bpy (only to read the scans), numpy and embreex. Every name can be built alone, for example: round_a pottery

Known: round houses of wattle and daub, a square house on a stone footing, grinding stones, barley, handmade pots
(Kach Kouch); long houses like upturned hulls under mats (Sallust on the mapalia). Guessed: the roofs, how doors were
closed, ropes and stone weights on the thatch, the looks of racks, looms, frames and tools.
"""
import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import village_kit as kit
from village_kit import Shape, noise, rot, smooth, unit, grid_faces

SRC, OUT, CACHE = sys.argv[1:4]
ONLY = sys.argv[4:]
RES = "res://assets/models/valley/village/"
pi = math.pi

# Cells of straw_cards.png: (left, top, right, bottom)
def cell(k, n=4, rows=2, a=0.0, b=1.0, top=0.0):
    x, y = k % n / n, k // n / rows
    e = 0.002
    return (x + a / n + e, y + top / rows + e, x + b / n - e, y + 1 / rows - e)


THICK, LOOSE, STRAY, EARS = [cell(k) for k in range(4)], [cell(4), cell(5)], cell(6), cell(7)
GOLD, GREY, BROWN = np.array([1.10, 1.02, 0.88]), np.array([0.80, 0.82, 0.84]), np.array([0.72, 0.60, 0.48])


def lerp(a, b, t):
    return np.asarray(a, float) + (np.asarray(b, float) - np.asarray(a, float)) * t


def rope(S, pts, r=0.012, c=0.42, sides=5, seed=0):
    S.tube("rope", pts, r, sides, c, tile=0.32, caps=True, seed=seed, turns=1)


def pole(S, p0, p1, r0, r1, rng, sides=7, c=0.5, bend=0.02, rings=None, wobble=0.18, mat="wood", tile=0.7):
    """A cut branch: a little bent, a little knotty."""
    p0, p1 = np.asarray(p0, float), np.asarray(p1, float)
    L = np.linalg.norm(p1 - p0)
    m = rings or max(3, int(L / 0.28) + 1)
    t = np.linspace(0, 1, m)[:, None]
    side = unit(np.cross(p1 - p0, rng.normal(size=3)))
    pts = p0 + (p1 - p0) * t + side * np.sin(t * pi * rng.uniform(0.8, 1.7)) * bend * L + rng.normal(0, bend * L * 0.12, (m, 3)) * np.sin(t * pi)
    tone = np.asarray(c, float) * rng.uniform(0.85, 1.12)
    S.tube(mat, pts, np.linspace(r0, r1, m) * (1 + rng.normal(0, 0.05, m)), sides, tone, tile=tile, wobble=wobble, seed=int(rng.integers(999)))
    return pts


def lashing(S, at, axis, r, rng, turns=4, width=0.05, c=0.4):
    """Cord wound round a joint."""
    axis = unit(axis)
    a = unit(np.cross(axis, [0.3, 1, 0.2] if abs(axis[1]) < 0.9 else [1, 0, 0.2]))
    b = np.cross(axis, a)
    w = np.linspace(0, turns * 2 * pi, turns * 9 + 1)
    pts = np.asarray(at, float) + (np.cos(w)[:, None] * a + np.sin(w)[:, None] * b) * r + axis * ((w / w[-1] - 0.5) * width)[:, None] + rng.normal(0, 0.0015, (len(w), 3))
    S.tube("rope", pts, 0.0065, 4, c, tile=0.32, caps=False)


# --- Stones --------------------------------------------------------------------------------------------

_scans = {}


def scan_stones(tri):
    if tri not in _scans:
        _scans[tri] = kit.scans(os.path.join(SRC, "mod"), ["namaqualand_rocks_01"], tri, os.path.join(CACHE, "stones_%d.npz" % tri))
    return _scans[tri]


def stone(S, at, size, rng, tri=90, m=None, c=0.5, blocks=True, square=0.0):
    """One scanned stone, stretched to size (x, y, z). square: how much it is pushed out into a block."""
    v, f, uv, n = scan_stones(tri)[rng.integers(4)]
    ext = v.max(0) - v.min(0)
    if square:
        q = v / ext * 2
        v = v * ((np.linalg.norm(q, axis=1) / (np.abs(q).max(1) + 1e-6)) ** square)[:, None]
        ext = v.max(0) - v.min(0)
        n = kit.vertex_normals(v, f, True)
    turn = rot(rng.choice([0, pi]) + rng.normal(0, 0.12), rng.choice([0, pi]) + rng.normal(0, 0.08), rng.normal(0, 0.08))
    k = np.diag(np.asarray(size, float) / ext)
    full = (np.eye(3) if m is None else np.asarray(m)) @ turn @ k
    c = np.asarray(c, float) * rng.uniform(0.82, 1.15) * (1 + rng.normal(0, 0.03, 3))
    S.add("stone", v @ full.T + np.asarray(at, float), f, uv, unit(n @ np.linalg.inv(full)), c, blocks=blocks)


GREYSTONE = np.array([0.40, 0.43, 0.45])


def stone_rows(S, rng, path, L, height, depth=0.3, start=0.0, row=0.17, width=(0.22, 0.42), y0=-0.45, tri=90, top=None, back=True, tone=GREYSTONE, both=False):
    """Dry-stone work along path(s) -> (point, outward normal). height: metres, or a function of s."""
    hf = height if callable(height) else (lambda s: height)
    y, k = y0, 0
    ymax = max(hf(s) for s in np.linspace(0, L, 20))
    while y < ymax - 0.03:
        h = row * rng.uniform(0.85, 1.2) * (1.25 if y < 0 else 1)
        s = start - rng.uniform(0, 0.15)
        while s < L:
            w = rng.uniform(*width)
            mid = min(max(s + w / 2, 0), L)
            if y + h * 0.4 < hf(mid):
                (px, pz), (nx, nz) = path(mid)
                yaw = math.atan2(nx, nz)
                for side in ((1, -1) if both else (1,)):
                    d = depth * rng.uniform(0.85, 1.1)
                    off = (depth * 0.42 if both else 0) * side + rng.normal(0, 0.012)
                    tilt = rot(yaw) @ rot(rng.normal(0, 0.05), rng.normal(0, 0.05), rng.normal(0, 0.06))
                    mossy = lerp(tone, tone * [0.95, 1.0, 0.8], rng.random())
                    stone(S, (px + nx * off, y + h / 2 + rng.normal(0, 0.008), pz + nz * off), (w * 1.12, h * 1.18, d), rng, tri, tilt, mossy * (0.78 if y < 0.02 else 1), square=1.0)
            s += w * 0.97
        y += h * 0.94
        k += 1


# --- Daub walls ---------------------------------------------------------------------------------------------

def ticks(a, b, step, fine=(), exact=()):
    """Positions from a to b, closer together inside the fine ranges [(from, to, step)], always hitting the exact ones."""
    x = [a]
    while x[-1] < b - 1e-6:
        st = step
        for f0, f1, fs in fine:
            if f0 - step * 0.5 <= x[-1] <= f1:
                st = min(st, fs)
        x.append(min(x[-1] + st, b))
    x = np.array(x)
    for e in exact:
        x[np.argmin(np.abs(x - e))] = e
    return x


def daub_wall(S, rng, path, L, top, seed, door=None, patches=(), posts=(), step=0.11, low=-0.6, closed=False, thick=0.17, inside=True, eave=2.0, uv0=(0, 0), wattle=True, foot=0.0, soot=1.0):
    """path(s) -> ((x, z), (nx, nz)). top: height or function of s. door: (s, half width, height).
    patches: (s, y, half width, half height) where the clay has fallen off."""
    topf = top if callable(top) else (lambda s: top)
    fine = [(p[0] - p[2] * 1.4, p[0] + p[2] * 1.4, step * 0.4) for p in patches]
    exact = []
    if door:
        fine.append((door[0] - door[1] - 0.12, door[0] + door[1] + 0.12, step * 0.5))
        exact = [door[0] - door[1], door[0] + door[1]]
    s = ticks(0, L, step, fine, exact)
    yf = [(p[1] - p[3] * 1.4, p[1] + p[3] * 1.4, step * 0.45) for p in patches] + [(-0.02, 0.2, step * 0.6)]
    y = ticks(low, eave, step, yf, [door[2]] if door else [])
    extra = 6 if callable(top) else 0
    P = np.array([[*path(q)[0], *path(q)[1]] for q in s])
    tops = np.array([topf(q) for q in s])
    Yg = np.concatenate([np.tile(y[:, None], (1, len(s))), eave + (tops[None] - eave) * np.linspace(0, 1, extra + 1)[1:, None]]) if extra else np.tile(y[:, None], (1, len(s))) * 1.0
    if not extra:
        Yg = np.where(Yg > eave - 1e-6, tops[None], Yg)
    Sg = np.tile(s[None], (len(Yg), 1))
    at = np.stack([np.tile(P[None, :, 0], (len(Yg), 1)), Yg, np.tile(P[None, :, 1], (len(Yg), 1))], -1)
    q = at + seed * 13.1
    # Hands pushed this clay on: broad swells, palm-sized dabs, a foot thickened again after every winter.
    d = 0.030 * noise(q, 1.1, seed, 2) + 0.016 * noise(q * [1, 1.6, 1], 0.33, seed + 1, 2) + 0.006 * noise(q, 0.12, seed + 2, 1)
    wavy = 0.10 * noise(q * [1, 0, 1], 0.7, seed + 3, 2)
    d += 0.055 * (1 - smooth(0.0, 0.34, Yg + wavy)) + foot * (1 - smooth(-0.1, 0.5, Yg))
    d -= 0.030 * np.exp(-((Yg - 0.40 - wavy) / 0.10) ** 2)
    for ps in posts:
        d += 0.022 * np.exp(-((Sg - ps) / 0.13) ** 2)
    keep = np.ones((len(Yg) - 1, len(s) - 1), bool)
    crack = smooth(0.05, 0.75, noise(q, 0.8, seed + 4, 3)) * 0.75
    gone = np.zeros_like(Yg)
    for (ps, py, pa, pb) in patches:
        n1 = noise(np.stack([Sg, Yg, 0 * Sg], -1) + seed, 0.22, seed + 6, 3)
        f = np.hypot((Sg - ps) / pa, (Yg - py) / pb) + 0.38 * n1
        g = 1 - smooth(0.88, 1.06, f)
        gone = np.maximum(gone, g)
        crack = np.maximum(crack, 1 - smooth(0.9, 1.7, f + 0.25 * noise(q, 0.35, seed + 5, 2)))
        d += 0.012 * np.exp(-((f - 1.12) / 0.12) ** 2)     # the lip that is about to fall next
    d -= gone * 0.115
    if door:
        ds = np.abs(Sg - door[0]) - door[1]
        dy = Yg - door[2]
        near = np.maximum(ds, dy)
        d *= smooth(-0.02, 0.25, near)
        d -= 0.045 * np.exp(-np.clip(near, 0, None) / 0.05)
        for i in range(len(Yg) - 1):
            keep[i] = ~((np.abs((s[:-1] + s[1:]) / 2 - door[0]) < door[1]) & ((Yg[i] [0] + Yg[i + 1][0]) / 2 < door[2]))
    V = at.copy()
    V[..., 0] += P[None, :, 2] * d
    V[..., 2] += P[None, :, 3] * d
    # Colours: baked by sun, splashed with earth below, rubbed by hands and smoked by the doorway.
    tone = 0.50 * (1 + 0.13 * noise(q, 1.3, seed + 7, 3))
    C = tone[..., None] * lerp([1.0, 1.0, 1.0], [1.05, 0.96, 0.86], smooth(-0.4, 0.6, noise(q, 0.8, seed + 8, 2))[..., None])
    dirt = 1 - smooth(0.05, 0.62, Yg + 0.22 * noise(q * [1, 0.4, 1], 0.30, seed + 9, 3))
    C = C * lerp([1, 1, 1], [0.52, 0.45, 0.40], (dirt * 0.92)[..., None])
    runs = smooth(0.25, 0.9, noise(q * [1, 0.10, 1], 0.16, seed + 10, 2)) * smooth(0.3, 1.5, Yg)
    C *= 1 - 0.16 * runs[..., None]
    fresh = smooth(0.35, 0.6, noise(q * [1, 1.3, 1], 0.6, seed + 12, 2))      # patched with new clay
    C = C * lerp([1, 1, 1], [1.10, 0.98, 0.84], fresh[..., None])
    damp = np.clip(dirt * 0.8 * smooth(0.45, 0.0, Yg), 0, 1)
    C = C * (1 - 0.35 * gone[..., None])
    if door:
        up = np.exp(-((Sg - door[0]) / (door[1] * 1.1)) ** 2) * smooth(door[2] - 0.2, door[2] + 0.15, Yg) * soot
        C *= lerp([1, 1, 1], [0.34, 0.31, 0.30], up[..., None])
        hands = np.exp(-(np.clip(ds, 0, None) / 0.16) ** 2) * np.exp(-((Yg - 1.0) / 0.45) ** 2)
        C *= lerp([1, 1, 1], [0.66, 0.60, 0.55], hands[..., None])
    UV = np.stack([Sg / 2.0 + uv0[0], -Yg / 2.0 + uv0[1]], -1)
    f = grid_faces(len(Yg), len(s), keep, flip=True)
    # smooth over the seam of a closed wall
    n = kit.vertex_normals(V.reshape(-1, 3), grid_faces(len(Yg), len(s), flip=True)).reshape(V.shape)
    if closed:
        n[:, 0] = n[:, -1] = unit(n[:, 0] + n[:, -1])
    S.add("daub", V, f, UV, n.reshape(-1, 3), C.reshape(-1, 3), uv2=np.stack([crack * (1 - gone), damp], -1))

    def spot(ss, yy, off):
        (px, pz), (nx, nz) = path(ss)
        return np.array([px + nx * off, yy, pz + nz * off])

    if wattle:
        for (ps, py, pa, pb) in patches:
            for k in np.arange(-pa * 1.25, pa * 1.26, 0.19):       # upright stakes
                x = ps + k + rng.normal(0, 0.012)
                pole(S, spot(x, py - pb * 1.35, -0.058), spot(x + rng.normal(0, 0.02), py + pb * 1.35, -0.058), 0.017, 0.014, rng, 6, 0.55, 0.008, 6, mat="wattle", tile=0.35)
            for j, yy in enumerate(np.cumsum(rng.uniform(0.018, 0.031, int(pb * 2.6 / 0.0245))) + py - pb * 1.3):
                xs = np.arange(-pa * 1.3, pa * 1.31, 0.095)
                r = rng.uniform(0.008, 0.0145)
                off = -0.058 + 0.022 * np.cos((xs / 0.19 + j) * pi)
                a, b = (0, len(xs))
                if rng.random() < 0.3:      # some have snapped
                    a, b = (rng.integers(0, 5), len(xs)) if rng.random() < 0.5 else (0, len(xs) - rng.integers(0, 5))
                if b - a < 4:
                    continue
                pts = [spot(ps + x, yy + rng.normal(0, 0.005) + 0.010 * math.sin(x * 4 + j * 1.7), o) for x, o in zip(xs[a:b], off[a:b])]
                S.tube("wattle", pts, r, 4, np.array([0.42, 0.40, 0.38]) * rng.uniform(0.55, 1.2), tile=0.3, seed=j, caps=False)
    if inside:
        si = np.unique(np.concatenate([np.linspace(0, L, max(3, int(L / 0.5))), exact]))
        yi = np.unique([low, 0.5, 1.2] + ([door[2]] if door else []) + [eave])
        Pi = np.array([[*path(k)[0], *path(k)[1]] for k in si])
        VI = np.stack([Pi[None, :, 0] - Pi[None, :, 2] * thick, 0, Pi[None, :, 1] - Pi[None, :, 3] * thick], -1) if False else np.empty((len(yi) + (1 if extra else 0), len(si), 3))
        ti = np.array([topf(k) for k in si])
        for i in range(len(VI)):
            VI[i, :, 0] = Pi[:, 0] - Pi[:, 2] * thick
            VI[i, :, 2] = Pi[:, 1] - Pi[:, 3] * thick
            VI[i, :, 1] = yi[i] if i < len(yi) else ti
        if not extra:
            VI[-1, :, 1] = ti
        ki = np.ones((len(VI) - 1, len(si) - 1), bool)
        if door:
            for i in range(len(VI) - 1):
                ki[i] = ~((np.abs((si[:-1] + si[1:]) / 2 - door[0]) < door[1]) & (i + 1 < len(yi) + 0 and yi[min(i + 1, len(yi) - 1)] <= door[2] + 1e-6))
        ci = lerp([0.42, 0.38, 0.34], [0.16, 0.14, 0.13], smooth(0.4, 1.9, VI[..., 1])[..., None])
        S.add("daub", VI, grid_faces(len(VI), len(si), ki), np.stack([np.tile(si[None], (len(VI), 1)) / 2, -VI[..., 1] / 2], -1), None, ci.reshape(-1, 3))
    if door:    # the thickness of the wall, seen in the doorway
        rows = [i for i in range(len(y)) if y[i] <= door[2] + 1e-6]
        for e in (-1, 1):
            j = int(np.argmin(np.abs(s - (door[0] + e * door[1]))))
            A = V[rows, j]
            B = np.array([spot(s[j], y[i], -thick) for i in rows])
            M = (A + B) / 2 + (np.array([spot(s[j], 0, 0)]) * 0) + 0
            tang = unit(spot(door[0] + 0.01, 0, 0) - spot(door[0] - 0.01, 0, 0))
            M = M - tang * e * 0.018
            J = np.stack([A, M, B], 1)
            cj = np.stack([C[rows, j], C[rows, j] * 0.75, C[rows, j] * 0.45], 1)
            S.add("daub", J, grid_faces(len(rows), 3, flip=e > 0), np.stack([np.tile([0, 0.05, 0.1], (len(rows), 1)) + 0.3, -J[..., 1] / 2], -1), None, cj.reshape(-1, 3))
        cols = [j for j in range(len(s)) if abs(s[j] - door[0]) <= door[1] + 1e-6]
        i = int(np.argmin(np.abs(y - door[2])))
        A = V[i, cols]
        B = np.array([spot(s[j], door[2], -thick) for j in cols])
        J = np.stack([A, B], 1)
        S.add("daub", J, grid_faces(len(cols), 2), np.stack([np.tile([0, 0.1], (len(cols), 1)), J[..., 0] / 2], -1), None, 0.14)
    return spot


# --- Thatch -------------------------------------------------------------------------------------------------------

def thatch_roof(S, rng, surf, length_at, slope, seed, closed=True, thick=0.22, course=0.33, width=0.46, density=2.1, lod=0, around=64, up=16, soot_from=0.78, wall_v=0.2,
                v_top=0.93, age=0.5, ends=False, uv_across=1.5, inside_dark=0.13):
    """surf(a, v) -> points; a 0..1 along the eave, v 0..1 from eave to ridge. length_at(v): metres along a at v."""
    e = 1e-3

    def frame(a, v):
        p = surf(a, v)
        da = surf(a + e, v) - surf(a - e, v)
        dv = surf(a, v + e) - surf(a, v - e)
        n = unit(np.cross(da, dv))
        return p, n, unit(dv)

    test = frame(np.array([0.3]), np.array([0.4]))[1]
    sign = 1.0 if test[0, 1] > 0 else -1.0

    def fr(a, v):
        p, n, d = frame(np.asarray(a, float), np.asarray(v, float))
        return p, n * sign, d

    def tone(p, v):
        """Old thatch is grey, new bundles are gold, smoke comes out at the top."""
        g = np.clip(age + 0.55 * noise(p, 1.0, seed + 20, 2) + 0.2 * noise(p, 0.3, seed + 21, 1), 0, 1)
        c = lerp(GOLD, GREY, np.asarray(g)[..., None]) * (1 + 0.12 * noise(p, 0.5, seed + 22, 2))[..., None]
        damp = smooth(0.35, 0.9, noise(p * [1, 0.3, 1], 0.55, seed + 23, 2))
        c = lerp(c, c * [0.62, 0.60, 0.55], damp[..., None])
        s = smooth(soot_from, 1.0, np.asarray(v) + 0.10 * noise(p, 0.4, seed + 24, 2))
        return lerp(c, c * [0.26, 0.24, 0.24], (s * 0.95)[..., None])

    # The solid body, folded round the eave and back up inside.
    A = np.linspace(0, 1, around + 1)
    vo = np.linspace(1, 0, up) ** 1.0
    vi = np.array([0.015, wall_v * 0.55, wall_v, 0.35, 0.6, 0.85, 0.985])
    rows, cols, shade = [], [], []
    for v in vo:
        p, n, _ = fr(A, np.full(len(A), min(max(v, 0.012), 0.998)))
        lump = 0.022 * noise(p, 0.28, seed + 30, 2) if v < 0.97 else 0
        rows.append(p + n * (np.asarray(lump) * np.ones(len(A)))[:, None])
        cols.append(tone(p, np.full(len(A), v)) * 0.40)
        shade.append(v)
    for k, off in enumerate((0.35, 0.75, 1.0)):
        p, n, d = fr(A, np.zeros(len(A)))
        rows.append(p - n * thick * off - d * 0.02 * k)
        cols.append(np.tile([[0.20, 0.17, 0.14], [0.13, 0.11, 0.09], [0.10, 0.085, 0.07]][k], (len(A), 1)))
    for v in vi:
        p, n, _ = fr(A, np.full(len(A), v))
        rows.append(p - n * thick)
        cols.append(np.tile(np.array([1.0, 0.86, 0.72]) * (inside_dark if v > wall_v else 0.24), (len(A), 1)))
    R = np.array(rows)
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(R.mean(1) if not closed else R[:, 0], axis=0), axis=1))])
    uv = np.stack([np.tile(A * max(1, round(length_at(0) / uv_across)), (len(R), 1)), np.tile(s[:, None] / uv_across, (1, len(A)))], -1)
    f = grid_faces(len(R), len(A), flip=sign < 0)
    n = kit.vertex_normals(R.reshape(-1, 3), f).reshape(R.shape)
    if closed:
        n[:, 0] = n[:, -1] = unit(n[:, 0] + n[:, -1])
    S.add("thatch", R, f, uv, n.reshape(-1, 3), np.concatenate(cols))
    if ends:   # the cut ends of a ridge roof
        for j, flip in ((0, True), (-1, False)):
            o, i = R[:up, j], R[-len(vi):, j][::-1]
            iv = np.linspace(0, 1, 9)
            oo = np.array([np.interp(iv, np.linspace(0, 1, len(o)), o[:, k]) for k in range(3)]).T
            ii = np.array([np.interp(iv, np.linspace(0, 1, len(i)), i[:, k]) for k in range(3)]).T
            G = np.stack([oo, ii], 1)
            S.add("thatch", G, grid_faces(9, 2, flip=(flip != (sign < 0))), np.stack([np.tile([0, 0.12], (9, 1)), np.tile(iv[:, None] * 1.5, (1, 2))], -1), None, 0.22)

    # The courses: bundles laid from the eave up, each over the ends of the one below.
    L = course * 1.75
    vs = np.arange(-0.02, v_top, course / slope)
    seg = 3 if lod == 0 else 2
    for row, v0 in enumerate(vs):
        around_m = length_at(v0)
        cnt = max(5, int(around_m / (width / density)))
        for i in range(cnt):
            a = (i + rng.uniform(-0.4, 0.4)) / cnt
            if not closed:
                a = min(max(a, 0.012), 0.988)
            v = v0 + rng.normal(0, 0.10) * course / slope
            vt = min(v + L / slope, 0.985)
            p, n, d = (q[0] for q in fr([a], [vt]))
            pb, nb, db = (q[0] for q in fr([a], [v]))
            lift = rng.uniform(0.035, 0.075)
            base = p + n * rng.uniform(0.0, 0.012)
            tip = pb + nb * lift
            k = rng.random()
            c = tone(pb[None], np.array([v]))[0] * rng.uniform(0.80, 1.22) * 0.5
            if rng.random() < 0.10:
                c = c * [1.16, 1.02, 0.78] * 1.12
            uvc = THICK[rng.integers(4)]
            if rng.random() < 0.5:
                uvc = (uvc[2], uvc[1], uvc[0], uvc[3])
            tilt = unit(lerp(n, nb, 0.5) + rng.normal(0, 0.10, 3))
            S.card("straw", base, tip - base, n, width * rng.uniform(0.85, 1.2), np.linalg.norm(tip - base), uvc, c * [0.55, 0.52, 0.48], c, seg, droop=-0.01, normal=tilt, flex=0.0)
            if lod == 0 and rng.random() < 0.16:        # stalks that have worked loose
                q = STRAY if rng.random() < 0.85 else LOOSE[rng.integers(2)]
                S.card("straw", base + n * 0.03, tip - base + n * rng.uniform(0.02, 0.09), n, 0.4, L * rng.uniform(0.8, 1.15), q, c * 0.9, c * 1.1, seg, normal=tilt, flex=0.5)
    # The eave: a thick cut edge, layer under layer, and a hanging fringe.
    around_m = length_at(0)
    layers = ((0.02, 0.10, 0.62, 1.0), (0.09, 0.05, 0.52, 0.80), (0.16, 0.0, 0.42, 0.62)) if lod == 0 else ((0.03, 0.08, 0.6, 1.0), (0.14, 0.0, 0.42, 0.65))
    cnt = int(around_m / (width / (2.8 if lod == 0 else 1.5)))
    for i in range(cnt):         # stalks bent over the cut edge
        a = (i + rng.uniform(-0.4, 0.4)) / cnt
        if not closed:
            a = min(max(a, 0.012), 0.988)
        p, n, d = (q[0] for q in fr([a], [0.0]))
        c = tone(p[None], np.array([0.0]))[0] * rng.uniform(0.75, 1.15) * 0.50
        reach, hang = rng.uniform(0.03, 0.09), rng.uniform(0.16, 0.30)
        h0 = rng.uniform(0.0, 0.02)
        path = [p + d * 0.26 + n * (0.004 + h0), p + d * 0.08 + n * (0.012 + h0), p - d * reach * 0.6 + n * (h0 - 0.005), p - d * (reach + 0.03) - n * hang * 0.40, p - d * (reach + 0.02) - n * hang]
        ns = [n, n, unit(n - d * 0.6), unit(n * 0.35 - d), unit(n * 0.2 - d + rng.normal(0, 0.15, 3))]
        S.strip("straw", path, ns, np.cross(d, n), width * rng.uniform(0.9, 1.2), THICK[rng.integers(4)], [c * 0.8, c, c * 1.05, c * 0.9, c * 0.75], 0.3)
    for off, past, long_, dark in layers:
        cnt = int(around_m / (width / (1.9 if lod == 0 else 1.3)))
        for i in range(cnt):
            a = (i + rng.uniform(-0.4, 0.4)) / cnt
            if not closed:
                a = min(max(a, 0.012), 0.988)
            p, n, d = (q[0] for q in fr([a], [0.0]))
            down = unit(-d + np.array([0, -0.18, 0]))
            base = p - n * off + d * (long_ - past - rng.uniform(-0.03, 0.04)) * 0.96
            c = tone(p[None], np.array([0.0]))[0] * rng.uniform(0.8, 1.15) * 0.5 * dark
            S.card("straw", base, down, n, width * rng.uniform(0.9, 1.2), long_, THICK[rng.integers(4)], c * 0.6, c, seg, droop=-0.03, normal=unit(n + rng.normal(0, 0.12, 3)), flex=0.35)
            if rng.random() < (0.8 if lod == 0 else 0.3):
                S.card("straw", base + n * rng.uniform(-0.02, 0.05), down + rng.normal(0, 0.08, 3), n, 0.45, long_ * rng.uniform(1.0, 1.18), LOOSE[rng.integers(2)], c * 0.7, c * 1.1, seg, droop=-0.07,
                       normal=unit(n + rng.normal(0, 0.15, 3)), flex=1.0)
    return fr


def crown(S, rng, at, r, h, seed, lod=0, c=np.array([0.17, 0.155, 0.15])):
    """Where a round roof is gathered and tied: a collar hanging down, a cord, a tuft standing up."""
    at = np.asarray(at, float)
    n = 18 if lod == 0 else 8
    S.lathe("thatch", [(r * 1.25, -h * 0.55), (r * 0.85, -h * 0.25), (r * 0.42, 0.0), (r * 0.40, h * 0.10), (r * 0.62, h * 0.36), (0.0, h * 0.42)], 14 if lod == 0 else 8, 0.16, (1, 1), 0.08, seed, at)
    for i in range(n * 2):
        a = i * 2.39996
        out = np.array([math.cos(a), 0, math.sin(a)])
        k = c * rng.uniform(0.7, 1.7) * [1.1, 1.0, 0.9]
        S.card("straw", at + out * r * 0.34 + [0, 0.01, 0], out * (r * rng.uniform(1.0, 1.5)) + [0, -h * 0.8, 0], out + [0, 0.5, 0], 0.34, h * rng.uniform(0.9, 1.15), THICK[i % 4], k * 0.8, k * 1.3, 3, droop=-0.05, normal=unit(out + [0, 0.7, 0]), flex=0.2)
    for i in range(n):
        a = i * 2.39996 + 1
        out = np.array([math.cos(a), 0, math.sin(a)])
        k = c * rng.uniform(0.9, 2.0) * [1.1, 1.0, 0.9]
        S.card("straw", at + out * r * 0.2 - [0, 0.04, 0], out * rng.uniform(0.15, 0.75) + [0, 1, 0], out, 0.26, h * rng.uniform(0.6, 0.95), (THICK if i % 3 else LOOSE)[i % 2], k * 0.7, k * 1.2, 3, droop=0.07, normal=unit(out + [0, 0.5, 0]), flex=1.0)
    if lod == 0:
        w = np.linspace(0, 2 * pi * 4, 60)
        S.tube("rope", at + np.stack([np.cos(w) * r * 0.45, -0.03 + w / w[-1] * 0.09, np.sin(w) * r * 0.45], 1), 0.013, 5, [0.30, 0.25, 0.2], 0.32)


# --- Doorways and rooms ----------------------------------------------------------------------------------------------

def doorway(S, rng, spot, s0, half, h, lod=0, mat_side=-1, hang="mat", cover=0.55):
    """Posts, a lintel, a worn threshold and a mat half drawn aside. spot(s, y, out) from daub_wall."""
    dark = np.array([0.40, 0.36, 0.33])
    heads = []
    for e in (-1, 1):
        a, b = spot(s0 + e * (half + 0.055), -0.55, 0.045), spot(s0 + e * (half + 0.045), h + 0.17, 0.03)
        pole(S, a, b, 0.078, 0.062, rng, 9 if lod == 0 else 5, dark, 0.012, None if lod == 0 else 2)
        heads.append(b)
    out = unit(spot(s0, 0, 1) - spot(s0, 0, 0))
    along = unit(heads[1] - heads[0])
    lift = np.array([0, -0.075, 0]) + out * 0.085
    pole(S, heads[0] - along * 0.24 + lift, heads[1] + along * 0.20 + lift + [0, 0.02, 0], 0.062, 0.050, rng, 9 if lod == 0 else 5, dark * 1.05, 0.012)
    if lod == 0:
        for k in (0, 1):
            lashing(S, heads[k] + lift * 0.6, unit(np.array([0, 1, 0]) + along * (0.7 if k else -0.7)), 0.088, rng, 5, 0.06)
        # second, inner lintel that carries the clay
        a, b = spot(s0 - half - 0.12, h + 0.035, -0.10), spot(s0 + half + 0.12, h + 0.035, -0.10)
        pole(S, a, b, 0.05, 0.045, rng, 7, dark * 0.6, 0.01)
    # threshold stone, sunk and worn
    p = spot(s0, 0.0, 0.10)
    yaw = math.atan2(out[0], out[2])
    stone(S, p + [0, -0.03, 0], (half * 2.0, 0.17, 0.42), rng, 240 if lod == 0 else 90, rot(yaw), GREYSTONE * 1.15)
    # hanging
    n, m = (15, 13) if lod == 0 else (4, 3)
    x = np.linspace(0, 1, n)[None]
    t = np.linspace(0, 1, m)[:, None]
    span = 2 * half * cover * (1 - 0.16 * t ** 1.5) + 0.05
    e = mat_side
    sx = s0 + e * (half - 0.02) - e * x * span
    fold = 0.035 * np.sin(x * 3 * 2 * pi + 0.5 * t) * (0.35 + 0.65 * t) * (0.4 + 0.6 * x)
    yy = (h + 0.10) - t * (h + 0.02 - 0.10 * x * t) + 0.012 * np.sin(x * 9)
    P = np.array([[spot(sx[i, j], yy[i, j], 0.055 + fold[i, j] + 0.03 * t[i, 0]) for j in range(n)] for i in range(m)])
    fray = 0.5 * lerp([1.0, 0.98, 0.95], [0.60, 0.53, 0.46], smooth(0.78, 1.0, t + 0.04 * np.sin(x * 23))[..., None]) * (1 - 0.35 * np.clip(-np.sin(x * 6 * pi + 0.5 * t), 0, 1) * (0.3 + 0.7 * t))[..., None]
    mat = {"mat": "mat", "wool": "wool", "hide": "hide"}[hang]
    w = 2 * half * cover
    S.add(mat, P, grid_faces(m, n, flip=e < 0), np.stack([np.tile(x * w / 0.5, (m, 1)), np.tile(t * h / 0.5, (1, n))], -1), None, np.broadcast_to(fray, P.shape).reshape(-1, 3), blocks=False)
    if lod == 0:
        for k in np.linspace(0.04, 0.96, 5):    # loops that hold it to the pole
            c = spot(s0 + e * (half - 0.02) - e * k * w, h + 0.10, 0.085)
            lashing(S, c, along, 0.068, rng, 2, 0.02)


def room(S, rng, r, seed, lod=0, low=0.0):
    """What the open door shows: a beaten floor, a small hearth, a bed place, the post that holds the roof."""
    n = 28 if lod == 0 else 12
    w = np.linspace(0, 2 * pi, n + 1)
    rr = np.array([0, 0.4, 0.75, 1.0]) * r
    P = np.stack([np.sin(w)[None] * rr[:, None], 0.025 + 0 * w[None] * rr[:, None], np.cos(w)[None] * rr[:, None]], -1)
    P[..., 1] += 0.012 * noise(P, 0.5, seed)
    S.add("earth", P, grid_faces(4, n + 1), P[..., [0, 2]] / 1.4, [0, 1, 0], 0.36)
    if lod:
        return
    pole(S, (0.35, 0, 0.75), (0.25, 3.0, 0.7), 0.085, 0.07, rng, 8, 0.3)
    for i in range(8):
        a = i / 8 * 2 * pi + 0.2
        stone(S, (math.cos(a) * 0.36, 0.05, -0.1 + math.sin(a) * 0.36), (0.22, 0.15, 0.16), rng, 60, rot(-a + pi / 2), GREYSTONE * 0.6)
    S.lathe("ash", [(0.34, 0.03), (0.22, 0.06), (0.0, 0.08)], 14, 0.4, (0.5, 0.5), 0.1, 3, (0, 0, -0.1))
    for a in (0.3, 2.2, 4.4):
        pole(S, (math.cos(a) * 0.30, 0.07, -0.1 + math.sin(a) * 0.30), (math.cos(a) * 0.03, 0.12, -0.1 + math.sin(a) * 0.03), 0.028, 0.02, rng, 6, 0.16, mat="char", tile=0.4)
    S.lathe("ember", [(0.17, 0.075), (0.08, 0.10), (0.0, 0.105)], 10, 0.5, (0.3, 0.3), 0.2, 4, (0, 0, -0.1))
    # a sleeping mat and a folded blanket on the left, two jars at the back
    x, z = np.meshgrid(np.linspace(-0.45, 0.45, 5), np.linspace(-0.95, 0.95, 7), indexing="ij")
    Q = np.stack([x, 0.05 + 0.012 * noise(np.stack([x, 0 * x, z], -1), 0.4, 9), z], -1) @ rot(0.35).T + [-r * 0.55, 0, 0.35]
    S.add("mat", Q, grid_faces(5, 7), np.stack([x / 0.5, z / 0.5], -1), None, 0.36)
    S.box("wool", (0.62, 0.14, 0.42), (-r * 0.55 + 0.35, 0.13, 1.05), rot(0.35), 0.42, 0.5, 0.055, 3, 2)
    S.merge(jar("medium", rng, 0.35, sides=20), at=(r * 0.45, 0.02, r * 0.45))
    S.merge(jar("pot", rng, 0.3, sides=18), at=(r * 0.18, 0.02, r * 0.62))


# --- Pots -----------------------------------------------------------------------------------------------------------------

PROFILES = {
    # (radius, height) from the foot to the lip, then a little way down inside
    "store": [(0, 0), (0.10, 0.0), (0.155, 0.02), (0.235, 0.14), (0.305, 0.31), (0.335, 0.47), (0.318, 0.62), (0.262, 0.75), (0.195, 0.83), (0.172, 0.875), (0.180, 0.92), (0.205, 0.955), (0.212, 0.968), (0.203, 0.976), (0.186, 0.962), (0.160, 0.90), (0.158, 0.84), (0.21, 0.76), (0.0, 0.70)],
    "medium": [(0, 0), (0.08, 0.0), (0.115, 0.015), (0.175, 0.10), (0.215, 0.22), (0.212, 0.32), (0.172, 0.41), (0.128, 0.46), (0.120, 0.49), (0.140, 0.53), (0.146, 0.54), (0.138, 0.545), (0.118, 0.52), (0.105, 0.48), (0.11, 0.45), (0.0, 0.41)],
    "pot": [(0, 0), (0.05, 0.002), (0.10, 0.018), (0.158, 0.075), (0.182, 0.15), (0.168, 0.225), (0.130, 0.27), (0.122, 0.29), (0.138, 0.32), (0.143, 0.328), (0.134, 0.33), (0.116, 0.30), (0.112, 0.27), (0.13, 0.23), (0.0, 0.19)],
    "bowl": [(0, 0), (0.05, 0.0), (0.075, 0.010), (0.122, 0.045), (0.150, 0.085), (0.158, 0.105), (0.156, 0.111), (0.149, 0.108), (0.138, 0.082), (0.108, 0.044), (0.05, 0.022), (0, 0.02)],
}
CLAYS = {"red": (np.array([0.30, 0.095, 0.045]), np.array([0.42, 0.17, 0.085])), "brown": (np.array([0.20, 0.105, 0.06]), np.array([0.33, 0.19, 0.11])),
         "black": (np.array([0.045, 0.038, 0.036]), np.array([0.12, 0.085, 0.065])), "buff": (np.array([0.36, 0.215, 0.12]), np.array([0.47, 0.31, 0.19]))}


def jar(kind, rng, tone=0.5, clay="red", sides=40, extras=True):
    """Built up by hand from coils, rubbed smooth and fired in an open fire: that leaves dark clouds."""
    S = Shape()
    prof = np.array(PROFILES[kind])
    dense = []
    for a, b in zip(prof[:-1], prof[1:]):     # round the corners off
        k = 2 if np.linalg.norm(b - a) > 0.05 else 1
        dense += [a + (b - a) * i / k for i in range(k)]
    P = np.array(dense + [prof[-1]])
    seed = int(rng.integers(9999))
    dark, light = CLAYS[clay]
    H = prof[:, 1].max()
    lip = int(np.argmax(P[:, 1]))

    turn = rot(0.7 + seed, 0.6, 0.5)      # off the grid of the noise, or the clouds come out square

    def color(p):
        inp, p = p, p @ turn.T
        p = p + 0.05 * np.stack([noise(p + 9 * i, 0.09, seed + 7 + i, 2) for i in range(3)], -1)
        n1, n2 = noise(p + seed, 0.30 * max(H, 0.35), seed, 3), noise(p + seed + 50, 0.22 * max(H, 0.35), seed + 1, 2)
        c = lerp(dark, light, np.clip(0.5 + 0.5 * n1, 0, 1)[..., None])
        p = inp
        cloud = smooth(0.05, 0.62, n2)
        c = lerp(c, np.array([0.035, 0.03, 0.03]), (cloud * 0.88)[..., None])
        c = lerp(c, light * 1.25, (smooth(0.35, 0.8, -n2) * 0.4)[..., None])      # where flame touched, paler
        if kind == "pot":     # cooked in: black below
            c = lerp(c, np.array([0.022, 0.02, 0.02]), (1 - smooth(0.3, 0.75, p[..., 1] / H + 0.15 * n1))[..., None] * 0.92)
        dust = (1 - smooth(0.0, 0.18 * H + 0.03, p[..., 1])) * 0.55
        c = lerp(c, np.array([0.27, 0.19, 0.12]), dust[..., None])
        inner = np.arange(len(p)) > lip + 1
        c[inner] *= 0.35
        return c * tone / 0.4      # the picture is grey 0.8
    S.lathe("pottery", P, sides, color, (0.5, 0.5), 0.035, seed)
    if extras and kind in ("store", "medium"):     # small lugs and a pressed cordon, no wheel, no paint
        k = 1.0 if kind == "store" else 0.6
        ry = (0.62, 0.318) if kind == "store" else (0.33, 0.208)
        for e in (0, pi):
            a = np.linspace(-1, 1, 7)
            pts = np.stack([a * 0.055 * k, ry[0] - 0.012 * a ** 2 * k, ry[1] - 0.012 + 0.042 * k * np.sqrt(np.clip(1 - a ** 2 * 0.98, 0, 1))], 1) @ rot(e + 0.3).T
            c = color(pts[None] * 0.999)[0]
            S.tube("pottery", pts, np.array([1.5, 1.15, 0.95, 0.9, 0.95, 1.15, 1.5]) * 0.0145 * k, 7, c, 0.5, caps=False)
        if kind == "store":
            w = np.linspace(0, 2 * pi, 64)
            rr = 0.241 + 0.004 * np.cos(w * 26)
            yy = 0.785 + 0.004 * noise(np.stack([np.cos(w), np.sin(w), 0 * w], 1), 0.5, seed)
            pts = np.stack([np.sin(w) * rr, yy, np.cos(w) * rr], 1)
            S.tube("pottery", pts, 0.011 * (1 + 0.28 * np.cos(w * 26)), 6, color(pts[None])[0], 0.5, caps=False)
    return S


# --- Houses ---------------------------------------------------------------------------------------------------------------------

def round_house(seed, r, h, lod=0, patches=((0.95, 0.85, 0.42, 0.36),), ropes="net", hang="mat", mat_side=-1, age=0.5, brow=0.40):
    """Door at -z. patches: (angle from the door, height, half width, half height)."""
    rng = np.random.default_rng(seed)
    S = Shape()

    def wob(a):
        return 1 + 0.018 * math.sin(2 * a + seed) + 0.012 * math.sin(3 * a + seed * 2)

    # s runs from the back (+z), so the seam of the wall is behind the house
    def path(s):
        a = s / r - pi
        k = r * wob(a)
        return (math.sin(a) * k, -math.cos(a) * k), (math.sin(a), -math.cos(a))

    L, s0 = 2 * pi * r, pi * r
    posts = [s0 + r * a for a in np.concatenate([[-0.34, 0.34], np.array([0.72, 1.35, 1.95, 2.6]) + rng.normal(0, 0.06, 4), -np.array([0.8, 1.4, 2.05, 2.65]) + rng.normal(0, 0.06, 4)])]
    posts = [p for p in posts if all(abs(p - (s0 + a * r)) > w * 0.7 for a, _, w, _ in patches)]
    door = (s0, 0.54, 1.62)
    pt = [(s0 + a * r, y, w, q) for a, y, w, q in patches]
    lean = 0.05     # the wall leans in a little
    spot = daub_wall(S, rng, path, L, h + 0.12, seed, door, pt, posts, 0.125 if lod == 0 else 0.42, closed=True, eave=h + 0.12, uv0=(seed * 0.17, 0), wattle=lod == 0)
    for k, p in enumerate(posts[2 if lod else 0:]):
        pole(S, spot(p, -0.55, 0.075), spot(p + rng.normal(0, 0.03), h + 0.15, 0.0), 0.062 * rng.uniform(0.85, 1.15), 0.05, rng, 8 if lod == 0 else 4, 0.46, 0.006, None if lod == 0 else 2)
    doorway(S, rng, spot, s0, door[1], door[2], lod, mat_side, hang)

    # Roof
    H, re, ye = r * 1.04, r + 0.70, h - 0.27
    ya = h + H
    slope = math.hypot(re, ya - ye)

    def surf(a, v):
        a, v = np.asarray(a, float), np.asarray(v, float)
        w = (a - 0.5) * 2 * pi
        rad = re * (1 - v) * (1 + 0.012 * np.sin(2 * w + seed) + 0.01 * np.sin(5 * w + seed * 3)) * (1 + 0.05 * np.sin(v * pi))
        y = ye + (ya - ye) * v + 0.045 * np.sin(3 * w + seed) * (1 - v) + brow * np.exp(-(w / 0.36) ** 2) * (1 - v) ** 2.2
        return np.stack([np.sin(w) * rad, y, -np.cos(w) * rad], -1)

    fr = thatch_roof(S, rng, surf, lambda v: 2 * pi * re * (1 - v), slope, seed, lod=lod, around=60 if lod == 0 else 20, up=14 if lod == 0 else 5, course=0.34 if lod == 0 else 0.85, width=0.46 if lod == 0 else 0.95,
                     density=2.0 if lod == 0 else 1.5, age=age, wall_v=0.2, v_top=0.92 if lod == 0 else 0.8)
    crown(S, rng, (0, ya - 0.20, 0), 0.30, 0.55, seed, lod)
    if lod == 0:
        for i in range(22):     # rafters under the eave
            a = (i + 0.5 + rng.uniform(-0.2, 0.2)) / 22
            p, n, d = (q[0] for q in fr([a], [0.03]))
            q2, n2, _ = (q[0] for q in fr([a], [0.30]))
            pole(S, p - n * 0.25, q2 - n2 * 0.26, 0.030, 0.036, rng, 6, 0.33, 0.006, 3)
        w = np.linspace(0, 1, 40)           # the ring they are tied to
        p, n, _ = fr(w, np.full(40, 0.055))
        S.tube("wattle", p - n * 0.225, 0.016, 4, 0.34, 0.4, caps=False)
    def on_roof(a, v, off):
        p, n, _ = fr(np.asarray(a, float) % 1.0, v)
        return p + n * np.asarray(off)[..., None] if np.ndim(off) else p + n * off
    m = 16 if lod == 0 else 5
    if ropes == "net":       # esparto cord over the thatch, held down with stones
        lines = 11
        for i in range(lines):
            a0 = (i + 0.5) / lines + rng.normal(0, 0.006)
            v = np.linspace(0.93, 0.0, m)
            pts = on_roof(a0 + 0.012 * np.sin(v * 7 + i), v, 0.052 + 0.012 * np.sin(v * 40 + i))
            end = pts[-1] + np.array([0, -0.16, 0])
            pts = np.concatenate([pts, [lerp(pts[-1], end, 0.5) + unit(pts[-1] * [1, 0, 1]) * 0.05, end + unit(pts[-1] * [1, 0, 1]) * 0.03]])
            rope(S, pts, 0.0115 if lod == 0 else 0.013, [0.50, 0.48, 0.44], 5 if lod == 0 else 3, i)
            if abs(a0 - 0.5) > 0.07:
                st = end + unit(end * [1, 0, 1]) * 0.03 + [0, -0.10, 0]
                stone(S, st, (0.17, 0.21, 0.15), rng, 90 if lod == 0 else 24, None, GREYSTONE * 1.05)
                if lod == 0:
                    lashing(S, st, (0, 0, 1), 0.105, rng, 1, 0.01); lashing(S, st, (1, 0, 0.2), 0.10, rng, 1, 0.01)
        for v in (0.16, 0.46, 0.74):
            a = np.linspace(0, 1, 48 if lod == 0 else 14)
            rope(S, on_roof(a, np.full(len(a), v) + 0.01 * np.sin(a * 2 * pi * lines), 0.062), 0.0115 if lod == 0 else 0.013, [0.50, 0.48, 0.44], 5 if lod == 0 else 3)
    elif ropes == "poles":   # rings of split branches pegged into the thatch
        for v in (0.13, 0.34, 0.55, 0.75):
            a = np.linspace(0, 1, 52 if lod == 0 else 16)
            S.tube("wattle", on_roof(a, np.full(len(a), v) + 0.006 * np.sin(a * 31), 0.05 + 0.01 * np.sin(a * 47)), 0.017, 4 if lod == 0 else 3, [0.42, 0.37, 0.32], 0.5, caps=False)
            if lod == 0:
                for k in np.linspace(0, 1, int(26 * (1 - v)) + 4, endpoint=False):
                    p = on_roof([k], np.array([v]), 0.055)[0]
                    p0, p1 = on_roof([k], np.array([v + 0.012]), 0.03)[0], on_roof([k], np.array([v - 0.012]), 0.03)[0]
                    S.tube("rope", [p0, p + unit(p * [1, 0, 1]) * 0.016, p1], 0.007, 4, 0.35, 0.32, caps=False)
    room(S, rng, r - 0.16, seed, lod)
    if lod == 0:             # stones and crumbled clay that gather at the foot of a wall
        for _ in range(17):
            a = rng.uniform(0.35, 2 * pi - 0.35)
            k = r + abs(rng.normal(0.10, 0.10))
            q = rng.uniform(0.07, 0.24)
            stone(S, (math.sin(a) * k, q * 0.12, -math.cos(a) * k), (q, q * 0.6, q * 0.8), rng, 60, rot(rng.uniform(0, 6)), GREYSTONE * rng.uniform(0.85, 1.2))
    S.bake(1.5, 40 if lod == 0 else 24, indoors=lambda v: (np.hypot(v[:, 0], v[:, 2]) < r - 0.10) & (v[:, 1] < ye + (ya - ye) * (1 - np.hypot(v[:, 0], v[:, 2]) / re) - 0.15))
    return S


def square_house(lod=0):
    """4.2 wide, 5.2 deep, door in the gable at -z. Clay walls on dry stone, thatched ridge roof."""
    seed, W, D, eave, rise = 71, 4.2, 5.2, 2.32, 1.38
    rng = np.random.default_rng(seed)
    S = Shape()
    x, z = W / 2, D / 2
    k = 0.62   # height of the footing
    sides = [((x, -z), (-x, -z), (0, -1), W, True), ((-x, -z), (-x, z), (-1, 0), D, False), ((-x, z), (x, z), (0, 1), W, True), ((x, z), (x, -z), (1, 0), D, False)]
    for i, (a, b, n, L, gable) in enumerate(sides):
        a, b = np.array(a), np.array(b)
        # The clay stands a hand back from the face of the stones.
        path = lambda s, a=a, b=b, n=n, L=L: (tuple(a + (b - a) * s / L - np.array(n) * 0.10), n)
        face = lambda s, a=a, b=b, n=n, L=L: (tuple(a + (b - a) * s / L + np.array(n) * 0.02), n)
        top = (lambda s, L=L: eave + 0.05 + rise * (1 - abs(s / L * 2 - 1))) if gable else eave + 0.18
        door = (W / 2, 0.56, 1.80) if i == 0 else None
        patch = [(1.35, 1.45, 0.42, 0.30)] if i == 3 else ([(3.3, 1.25, 0.30, 0.34)] if i == 1 else [])
        posts = [p for p in np.linspace(0.05, L - 0.05, 4 if gable else 5) if not door or abs(p - W / 2) > 0.8]
        posts = [p for p in posts if all(abs(p - q[0]) > q[2] * 0.8 for q in patch)]
        spot = daub_wall(S, rng, path, L, top, seed + i * 5, door, patch, posts, 0.13 if lod == 0 else 0.6, low=0.3 if i else -0.5, eave=eave, uv0=(i * 0.37, 0), wattle=lod == 0, soot=0.7)
        for p in posts:
            t = top(p) if gable else eave + 0.1
            pole(S, spot(p, 0.4, 0.015), spot(p + rng.normal(0, 0.02), t, 0.0), 0.085, 0.066, rng, 8 if lod == 0 else 4, 0.46, 0.005, None if lod == 0 else 2)
        if lod == 0:
            if door:
                g = W / 2 - 0.66
                stone_rows(S, rng, face, g, k, 0.30, 0.0, 0.16, tri=44)
                stone_rows(S, rng, lambda s: face(s + W - g), g, k, 0.30, 0.0, 0.16, tri=44)
            else:
                stone_rows(S, rng, face, L, k, 0.30, -0.08, 0.16, tri=44)
        else:
            for q in ([(0, W / 2 - 0.62), (W / 2 + 0.62, W)] if door else [(0, L)]):
                p0, p1 = np.array(face(q[0])[0]), np.array(face(q[1])[0])
                mid, ln = (p0 + p1) / 2, np.linalg.norm(p1 - p0)
                S.box("dry_stone", (ln if n[0] == 0 else 0.3, k + 0.5, 0.3 if n[0] == 0 else ln), (mid[0], k / 2 - 0.25, mid[1]), c=[0.42, 0.52, 0.62], tile=1.4)
        if lod == 0:   # what lies behind the gaps
            p0, p1 = np.array(face(0)[0]), np.array(face(L)[0])
            for q in ([(0, W / 2 - 0.62), (W / 2 + 0.62, W)] if door else [(0, L)]):
                p0, p1 = np.array(face(q[0])[0]) - np.array(n) * 0.03, np.array(face(q[1])[0]) - np.array(n) * 0.03
                mid, ln = (p0 + p1) / 2, np.linalg.norm(p1 - p0)
                S.box("dry_stone", (ln if n[0] == 0 else 0.2, k + 0.36, 0.2 if n[0] == 0 else ln), (mid[0], k / 2 - 0.22, mid[1]), c=np.array([0.42, 0.52, 0.62]) * 0.5, tile=0.8)
        if i == 0:
            doorway(S, rng, lambda s, y, o: spot(s, y, o + 0.02), W / 2, 0.56, 1.80, lod, 1, "wool", 0.5)
    # Roof: one surface per side; a runs along the ridge.
    over, past = 0.62, 0.55
    run = x + over
    ridge, low = eave + rise + 0.36, eave - over * (rise / x) + 0.16
    half = z + past
    slope = math.hypot(run, ridge - low)
    for e in (-1, 1):
        def surf(a, v, e=e):
            a, v = np.asarray(a, float), np.asarray(v, float)
            zz = (a - 0.5) * 2 * half
            sag = -0.07 * np.cos((a - 0.5) * pi) * v - 0.05 * np.sin(v * pi) + 0.03 * np.sin(a * 9 + e) * (1 - v)
            return np.stack([e * run * (1 - v) * (1 + 0.012 * np.sin(a * 13 + e)), low + (ridge - low) * v + sag, zz], -1)
        fr = thatch_roof(S, rng, surf, lambda v: 2 * half, slope, seed + e, closed=False, lod=lod, around=26 if lod == 0 else 5, up=10 if lod == 0 else 4, course=0.34 if lod == 0 else 0.85,
                         width=0.46 if lod == 0 else 0.95, density=2.0 if lod == 0 else 1.5, soot_from=0.9, v_top=0.95, ends=True, age=0.35, wall_v=0.25)
        if lod == 0:
            for q in (0.14, 0.46, 0.78):        # rods that hold the thatch down
                a = np.linspace(0.01, 0.99, 22)
                p, n, _ = fr(a, np.full(22, q) + 0.008 * np.sin(a * 23))
                S.tube("wattle", p + n * 0.055, 0.017, 4, [0.42, 0.37, 0.32], 0.5)
            for a in np.linspace(0.05, 0.95, 9):    # rafter ends
                p, n, d = (g[0] for g in fr([a], [0.02])); p2, n2, _ = (g[0] for g in fr([a], [0.4]))
                pole(S, p - n * 0.25, p2 - n2 * 0.27, 0.036, 0.042, rng, 6, 0.33, 0.004, 3)
        for end in (0.0, 1.0):      # ragged ends of the gables
            for v in np.arange(0.0, 0.97, 0.055 if lod == 0 else 0.2):
                p, n, d = (g[0] for g in fr([end], [v]))
                out = np.array([0, 0, 1.0 if end else -1.0])
                for off in ((0.02, 0.10, 0.17) if lod == 0 else (0.05,)):
                    c = (GOLD * 0.33 if off < 0.05 else BROWN * 0.36) * rng.uniform(0.8, 1.2)
                    S.card("straw", p - n * off + d * 0.38 - out * 0.10, unit(-d * 1.0 + out * 0.32 + rng.normal(0, 0.06, 3)), n if off < 0.05 else unit(n + out), 0.40, rng.uniform(0.36, 0.56), THICK[rng.integers(4)], c * 0.7, c * 1.2, 2, normal=unit(n * 0.6 + out), flex=0.3)
    # The ridge: a fat roll of straw bent over the top and tied through.
    zz = np.linspace(-half - 0.02, half + 0.02, 15 if lod == 0 else 4)
    yy = ridge - 0.07 * np.cos(zz / half * pi / 2) - 0.02
    S.tube("thatch", np.stack([0 * zz, yy, zz], 1), 0.13, 9 if lod == 0 else 5, 0.36, 1.2)
    for i in range(int((40 if lod == 0 else 12))):
        q = -half + (i + rng.random()) / (40 if lod == 0 else 12) * 2 * half
        yq = np.interp(q, zz, yy) + 0.14
        for e in (-1, 1):
            c = lerp(GOLD, GREY, rng.uniform(0, 0.7)) * rng.uniform(0.38, 0.55)
            S.card("straw", (0.0, yq, q), (e * 0.78, -0.55, rng.normal(0, 0.06)), (e * 0.6, 1, 0), 0.46 if lod == 0 else 0.9, 0.62, THICK[rng.integers(4)], c * 0.95, c, 3, droop=-0.10, normal=unit([e * 0.7, 1, rng.normal(0, 0.1)]), flex=0.2)
    if lod == 0:
        for q in np.linspace(-half + 0.25, half - 0.25, 8):
            yq = np.interp(q, zz, yy)
            pts = [(-0.52, yq - 0.32, q), (-0.30, yq - 0.06, q), (-0.12, yq + 0.13, q + 0.02), (0.10, yq + 0.14, q), (0.30, yq - 0.05, q), (0.52, yq - 0.31, q)]
            S.tube("wattle", pts, 0.013, 5, 0.42, 0.4)
        for e in (-1, 1):
            S.tube("wattle", np.stack([0 * zz + e * 0.34, yy - 0.075, zz], 1), 0.016, 5, 0.42, 0.5)
    # Inside
    S.box("earth", (W - 0.3, 0.05, D - 0.3), (0, 0.02, 0), c=0.34, tile=1.5)
    if lod == 0:
        for q in ((-1.2, 1.7), (-0.6, 1.95), (0.1, 1.9), (1.2, 1.5)):
            S.merge(jar("store" if q[0] != -0.6 else "medium", rng, 0.35, "buff", 22, False), rot(q[0]), (q[0], 0.04, q[1]))
        S.lathe("ember", [(0.10, 0.09), (0.0, 0.11)], 8, 0.0, (0.3, 0.3), 0.2, 4, (0, 0, 0.3))
        for _ in range(12):
            side = rng.integers(3)
            px, pz = [(x + 0.2, rng.uniform(-z, z)), (-x - 0.2, rng.uniform(-z, z)), (rng.uniform(-x, x), z + 0.2)][side]
            q = rng.uniform(0.08, 0.26)
            stone(S, (px + rng.normal(0, 0.06), q * 0.1, pz + rng.normal(0, 0.06)), (q, q * 0.6, q * 0.8), rng, 60, rot(rng.uniform(0, 6)), GREYSTONE * rng.uniform(0.85, 1.2))
    S.bake(1.5, 40 if lod == 0 else 24, indoors=lambda v: (np.abs(v[:, 0]) < x - 0.2) & (np.abs(v[:, 2]) < z - 0.2) & (v[:, 1] < eave + rise * (1 - np.abs(v[:, 0]) / x) + 0.02))
    return S


def long_house(lod=0):
    """8.6 x 3.9 m, door in the long side at -z. Bent poles under overlapping reed mats, like a hull turned over."""
    seed, L = 83, 8.6
    rng = np.random.default_rng(seed)
    S = Shape()

    def hull(t, a, off=0.0):
        """t -1..1 along the house, a 0..pi over it, starting at the door side (-z)."""
        t, a = np.broadcast_arrays(np.asarray(t, float), np.asarray(a, float))
        w = 1.93 * (1 - 0.36 * np.abs(t) ** 3.0)
        hh = 2.62 * (1 - 0.20 * np.abs(t) ** 3.4) + 0.03 * np.sin(t * 7)
        s, c = np.sin(a), np.cos(a)
        p = np.stack([t * L / 2 * (1 - 0.045 * s * np.abs(t) ** 3), np.abs(s) ** 0.78 * hh, -np.sign(c) * np.abs(c) ** 0.9 * w], -1)
        n = unit(np.stack([0 * t, s / hh * 1.6, -c / w * 1.6], -1))
        return p + n * np.asarray(off)[..., None] if np.ndim(off) else p + n * off

    td, dw, dh = 0.0, 0.56, 1.62     # doorway in the middle
    ad = math.asin((dh / 2.62) ** (1 / 0.78))
    tw = dw / (L / 2)
    # An under-skin, dark, so no light shows between mats.
    ts = np.unique(np.concatenate([np.linspace(-1, 1, 25 if lod == 0 else 9), [-tw, tw]]))
    aa = np.unique(np.concatenate([np.linspace(0, pi, 17 if lod == 0 else 8), [ad]]))
    T, A = np.meshgrid(ts, aa, indexing="ij")
    keep = ~((np.abs((T[:-1, :-1] + T[1:, 1:]) / 2) < tw) & ((A[:-1, :-1] + A[1:, 1:]) / 2 < ad))
    P = hull(T, A, -0.065 if lod == 0 else -0.03)
    P[:, 0, 1] = P[:, -1, 1] = -0.55
    P[:, [0, -1], 2] *= 0.95
    S.add("thatch", P, grid_faces(len(ts), len(aa), keep, flip=True), np.stack([A * 1.4, T * L / 2 / 1.5], -1), None, 0.17)
    # ribs
    for t in np.linspace(-0.985, 0.985, 13 if lod == 0 else 5):
        if abs(t) < tw:
            continue
        a = np.linspace(-0.02, pi + 0.02, 15 if lod == 0 else 7)
        p = hull(np.full(len(a), t) + 0.004 * np.sin(a * 5 + t * 9), np.clip(a, 0, pi), -0.035)
        p[0, 1] = p[-1, 1] = -0.5
        S.tube("wood", p, 0.034 * rng.uniform(0.9, 1.2), 6 if lod == 0 else 4, 0.42, 0.6, wobble=0.15, seed=int(rng.integers(99)))
    # Mats: from the ground up, each hanging over the one below. Reeds run up and down, so rain runs off.
    girth = lambda t: 4.9 + 0.5 * abs(t)
    size, up = (1.18, 1.16) if lod == 0 else (2.2, 1.5)
    for e in (1, -1):              # near side, far side
        rows = [(-0.03, 0.33), (0.255, 0.56), (0.49, 0.80), (0.74, 1.05)] if lod == 0 else [(-0.02, 0.55), (0.5, 1.04)]
        for ri, (a0, a1) in enumerate(rows):
            cnt = int(L / (size * 0.80))
            for i in range(cnt):
                tc = -1 + (i + 0.5 + rng.uniform(-0.13, 0.13) + 0.3 * (ri % 2)) * 2 / cnt
                hw = size / 2 / (L / 2) * rng.uniform(0.95, 1.12)
                t0, t1 = max(tc - hw, -1.0), min(tc + hw, 1.0)
                lo, hi = a0 + rng.normal(0, 0.010), a1 + rng.normal(0, 0.012)
                if t1 - t0 < 0.05:
                    continue
                if e == 1 and t0 < tw + 0.02 and t1 > -tw - 0.02 and lo * pi / 2 < ad:       # leave the doorway open
                    if hi * pi / 2 > ad + 0.12:
                        lo = ad / (pi / 2) - 0.02
                    elif tc >= 0:
                        t0, t1 = tw + 0.012, max(t1, tw + 0.16)
                    else:
                        t0, t1 = min(t0, -tw - 0.16), -tw - 0.012
                m, n = (8, 7) if lod == 0 else (3, 3)
                u, v = np.meshgrid(np.linspace(0, 1, m), np.linspace(0, 1, n), indexing="ij")   # u up the wall, v along
                tilt = rng.normal(0, 0.014)
                aa_ = (lo + (hi - lo) * u + tilt * (v - 0.5)) * pi / 2
                tt = t0 + (t1 - t0) * v
                lift = 0.028 + 0.012 * (i % 2) + 0.012 * ri + 0.040 * (1 - u) ** 2 * (0.5 + 0.5 * noise(np.stack([v * 3 + i, u * 0, v * 0 + ri], -1), 1.0, seed + i, 1)) \
                    + 0.045 * np.clip(np.abs(v - 0.5) * 2 - 0.7, 0, 1) * (1 - u) * rng.uniform(0, 1.3)
                p = hull(tt, aa_ if e == 1 else pi - aa_, lift)
                p[..., 1] -= 0.018 * np.sin(v * pi) * (1 - u) + (0.10 * (1 - u) if ri == 0 else 0)
                age = np.clip(0.45 + 0.5 * noise(p, 1.4, seed + 40, 2), 0, 1)
                c = 0.5 * lerp([1.12, 1.0, 0.82], [0.80, 0.80, 0.80], age[..., None]) * rng.uniform(0.68, 1.16)
                foot = 1 - smooth(0.0, 0.7, p[..., 1] + 0.12 * noise(p, 0.4, seed + 41, 2))
                c = c * lerp([1, 1, 1], [0.55, 0.48, 0.42], foot[..., None]) * (1 - 0.25 * smooth(0.75, 1.0, u))[..., None]
                uv = np.stack([1 - u * min(1.0, 0.94) - 0.03 * 0, v * (t1 - t0) * L / 2 + rng.random()], -1)
                uv[..., 0] = 0.0 + 0.95 * u          # the frayed left edge of the picture is the lower hem
                S.add("reed_mat", p, grid_faces(m, n, flip=(e == 1)), uv, None, c.reshape(-1, 3), blocks=False)
    # Ends: mats hung on the last rib
    for e in (-1, 1):
        a = np.linspace(0, pi, 11)
        rim = hull(np.full(11, e), a, 0.0)
        mid = np.stack([rim[:, 0] + e * 0.10, rim[:, 1] * 0.5, rim[:, 2] * 0.5], 1)
        low = np.stack([rim[:, 0] + e * 0.04, 0 * rim[:, 1] - 0.4, rim[:, 2] * 0.98], 1)
        G = np.stack([rim, lerp(rim, low, 0.5) + [e * 0.06, 0, 0], low], 1)
        S.add("thatch", G, grid_faces(11, 3, flip=e < 0), np.stack([G[..., 2] / 1.4, G[..., 1] / 1.4], -1), None, 0.2)
        cols_ = 4 if lod == 0 else 2
        for r_ in range(3 if lod == 0 else 2):
            for i in range(cols_):
                zc = (-1 + (i + 0.5 + rng.uniform(-0.1, 0.1)) * 2 / cols_) * 1.15
                y1 = (0.95, 1.60, 2.2)[r_] if lod == 0 else (1.4, 2.2)[r_]
                m, n = (5, 5) if lod == 0 else (2, 2)
                wd = 0.95 if lod == 0 else 1.7
                u, v = np.meshgrid(np.linspace(0, 1, m), np.linspace(-0.5, 0.5, n), indexing="ij")
                y = y1 - (1 - u) * 1.12 * (1 if lod == 0 else 1.5)
                zz = zc + v * wd
                cap = 2.10 * np.sqrt(np.clip(1 - (zz / 1.27) ** 2, 0.0, 1)) ** 0.9
                y = np.minimum(y, cap + 0.03)
                zz = np.clip(zz, -1.22, 1.22)
                x = e * (L / 2 * 0.985 + 0.10 + 0.012 * r_ + 0.03 * (1 - u) + 0.02 * (i % 2) - 0.03 * (y / 2.1) ** 2)
                p = np.stack([x, y, zz], -1)
                c = 0.5 * lerp([1.1, 1.0, 0.82], [0.78, 0.78, 0.78], rng.random()) * rng.uniform(0.8, 1.1)
                foot = 1 - smooth(0.0, 0.7, y)
                cc = c * lerp([1, 1, 1], [0.55, 0.48, 0.42], foot[..., None])
                S.add("reed_mat", p, grid_faces(m, n, flip=e > 0), np.stack([0.95 * u, v * wd + rng.random()], -1), None, cc.reshape(-1, 3), blocks=False)
    # Bundles of straw over the top, where the mats of both sides meet
    for i in range(46 if lod == 0 else 10):
        t0 = -0.99 + 1.98 * (i + rng.random()) / (46 if lod == 0 else 10)
        for e in (0, 1):
            aa_ = pi / 2 + (-1 if e == 0 else 1) * np.array([-0.06, 0.10, 0.24, 0.24 + rng.uniform(0.10, 0.22)])
            ps = hull(np.full(4, t0), aa_, np.array([0.085, 0.085, 0.08, 0.075]) + rng.uniform(0, 0.02))
            c = lerp(GOLD, GREY, rng.uniform(0.1, 1.0)) * rng.uniform(0.34, 0.54)
            S.strip("straw", ps, ps * [0, 0.6, 1] + [0, 0.3, rng.normal(0, 0.15)], (-1 if e else 1, 0, rng.normal(0, 0.10)), 0.42 if lod == 0 else 1.0, THICK[rng.integers(4)], np.array([0.9, 1, 1, 1.05])[:, None] * c, 0.3)
    # Ridge pole, poles laid along the outside, cords thrown over and weighted.
    t = np.linspace(-1.11, 1.11, 17 if lod == 0 else 6)
    top = hull(np.clip(t, -1, 1), np.full(len(t), pi / 2), 0.075)
    top[:, 0] = t * L / 2
    top[:, 1] += np.clip(np.abs(t) - 1, 0, 1) * 0.5
    S.tube("wood", top, np.interp(np.abs(t), [0, 1.1], [0.055, 0.042]), 7 if lod == 0 else 4, 0.45, 0.7, wobble=0.15)
    for e in (0, 1):
        for q in (0.36, 0.72):
            t = np.linspace(-1.03, 1.03, 15 if lod == 0 else 5)
            if q * pi / 2 < ad + 0.1 and e == 0:
                parts = [t[t < -tw - 0.02], t[t > tw + 0.02]]
            else:
                parts = [t]
            for t_ in parts:
                a = np.full(len(t_), q * pi / 2) + 0.012 * np.sin(t_ * 8)
                S.tube("wattle", hull(np.clip(t_, -1, 1), a if e == 0 else pi - a, 0.085) + np.stack([(t_ - np.clip(t_, -1, 1)) * L / 2, 0 * t_, 0 * t_], 1), 0.021, 5 if lod == 0 else 3, 0.42, 0.5)
    for i, t0 in enumerate(np.linspace(-0.93, 0.93, 9)):
        if abs(t0) < tw + 0.03:
            continue
        a = np.linspace(0.03, pi - 0.03, 19 if lod == 0 else 8)
        p = hull(np.full(len(a), t0) + 0.008 * np.sin(a * 3 + i), a, 0.098 + 0.012 * np.sin(a * 9 + i))
        rope(S, p, 0.013, [0.50, 0.48, 0.44], 5 if lod == 0 else 3, i)
        for q in (p[0], p[-1]):
            stone(S, q + [0, 0.02, 0.10 * np.sign(q[2])], (0.30, 0.22, 0.24), rng, 110 if lod == 0 else 30, rot(rng.uniform(0, 6)), GREYSTONE)
    # Doorway
    def spot(s, y, o):
        a = math.asin(min(max(y, 0.0) / 2.62, 1.0) ** (1 / 0.78)) if y > 0 else 0.0
        z = -1.93 * abs(math.cos(a)) ** 0.9
        return np.array([-(s), y, max(z, -1.93) * 0.5 - 1.93 * 0.5 + 0.18 - o])
    for e in (-1, 1):      # a short porch, so the door stands upright in the curved wall
        zf = spot(0, 1, 0)[2]
        ys = np.linspace(-0.5, 1.72, 7)
        zb = [hull(0.0, math.asin((max(y, 0.0) / 2.63) ** (1 / 0.78)), 0.02)[2] + 0.12 for y in ys]
        g = np.array([[(e * (dw + 0.06), y, spot(0, y, 0)[2]), (e * (dw + 0.09), y, max(b, spot(0, y, 0)[2] + 0.02))] for y, b in zip(ys, zb)])
        S.add("thatch", g, grid_faces(7, 2, flip=e < 0), np.stack([g[..., 2], g[..., 1]], -1), None, 0.3)
    doorway(S, rng, spot, 0.0, dw, 1.60, lod, -1, "hide", 0.42)
    for i in range(9 if lod == 0 else 4):         # a brow of straw over it
        q = (i + 0.5) / (9 if lod == 0 else 4) * 1.7 - 0.85
        c = GREY * rng.uniform(0.42, 0.6)
        S.card("straw", (q, 2.02 + rng.normal(0, 0.02), -1.10), (0, -0.62, -0.95), (0, 0.9, -0.6), 0.42 if lod == 0 else 0.7, 0.92, THICK[i % 4], c * 0.7, c, 3, droop=-0.05, normal=(0, 0.8, -0.6), flex=0.3)
        S.card("straw", (q, 1.93 + rng.normal(0, 0.02), -1.12), (0, -0.55, -0.90), (0, 0.9, -0.6), 0.42 if lod == 0 else 0.7, 0.88, THICK[(i + 1) % 4], c * 0.4, c * 0.6, 3, droop=-0.05, normal=(0, 0.8, -0.6), flex=0.3)
    # Inside
    ft = np.linspace(-0.93, 0.93, 13)         # the floor narrows with the hull
    P = np.array([[hull(t, 0.0) * [1, 0, e] + [0, 0.045, 0] - [0, 0, 0] for e in (0.9, 0.0, -0.9)] for t in ft])
    S.add("earth", P, grid_faces(13, 3, flip=True), P[..., [0, 2]] / 1.5, [0, 1, 0], 0.32)
    if lod == 0:
        S.lathe("ember", [(0.16, 0.06), (0.0, 0.10)], 10, 0.5, (0.3, 0.3), 0.2, 4, (0.35, 0, 0.35))
        for i in range(8):
            a = i / 8 * 2 * pi
            stone(S, (0.35 + math.cos(a) * 0.34, 0.05, 0.35 + math.sin(a) * 0.34), (0.2, 0.14, 0.15), rng, 60, rot(-a), GREYSTONE * 0.6)
        S.merge(jar("store", rng, 0.35, "brown", 20, False), at=(-0.9, 0.03, 0.9))
        for q in (-1.4, 1.3):
            pole(S, (q, 0, 0.2), (q, 2.3, 0.1), 0.06, 0.05, rng, 7, 0.28)
    S.bake(1.5, 40 if lod == 0 else 24, indoors=lambda v: (np.abs(v[:, 0]) < L / 2 - 0.2) & (np.abs(v[:, 2]) < 1.5) & (v[:, 1] < 2.0))
    return S


# --- Fences and walls --------------------------------------------------------------------------------------------------------------

def thorn_cell(k):
    x, y = k % 2 / 2, k // 2 / 2
    return (x + 0.004, y + 0.496, x + 0.496, y + 0.004)     # the root of the twig is at the bottom of the picture


THORN = np.array([0.46, 0.43, 0.41])


def thorn_branch(S, rng, p, d, length, r, depth, lod):
    """A cut branch of jujube or wild olive, dead for a season: crooked wood, then a haze of thorny twigs."""
    m = max(3, int(length / (0.17 if lod == 0 else 0.4)))
    pts, q, d = [np.asarray(p, float)], np.asarray(p, float), unit(d)
    for i in range(m):
        d = unit(d + rng.normal(0, 0.20, 3) + [0, 0.05 if q[1] < 0.15 else -0.06, 0])
        q = q + d * length / m
        q[1] = max(q[1], 0.03)
        pts.append(q.copy())
    pts = np.array(pts)
    tone = THORN * rng.uniform(0.6, 1.25)
    S.tube("wattle", pts, np.linspace(r, r * 0.35, m + 1), 5 if depth else 4, tone, 0.4, caps=depth == 2, wobble=0.2, seed=int(rng.integers(99)), cut=[0.6, 0.52, 0.42])
    for i in range(1, m + 1):
        if depth and rng.random() < 0.62:
            side = unit(np.cross(d, rng.normal(size=3)))
            thorn_branch(S, rng, pts[i], unit(pts[i] - pts[i - 1]) * 0.6 + side, length * rng.uniform(0.28, 0.5), r * 0.5, depth - 1, lod)
    return pts


def thorn_twig(S, rng, p, d, size, tone=1.0):
    d = unit(d)
    n = unit(np.cross(d, rng.normal(size=3)))
    c = THORN * rng.uniform(0.7, 1.35) * tone
    S.card("thorn", p, d, n, size, size, thorn_cell(rng.integers(4)), c * 0.7, c, 2, normal=unit(n * 0.5 + d * 0.3 + [0, 0.8, 0]), flex=0.6)


def thorn_fence(seed, lod=0, L=2.5):
    """A heap 2.5 m long (x), 0.9 m deep, about a metre high. Butts out, thorns up: neither goat nor jackal goes through."""
    rng = np.random.default_rng(seed)
    S = Shape()
    if lod == 0:
        for i in range(13):
            y = 0.06 + 0.62 * (i / 13) ** 0.8
            e = rng.choice([-1, 1])
            p = [-e * L * rng.uniform(0.25, 0.55), y + rng.normal(0, 0.05), rng.normal(0, 0.16) * (1.2 - y)]
            pts = thorn_branch(S, rng, p, [e, rng.normal(0.08, 0.10), rng.normal(0, 0.22)], rng.uniform(1.1, 1.9), rng.uniform(0.018, 0.036), 2 if i % 2 else 1, lod)
        for i in range(5):       # some stand up out of the heap
            p = [rng.uniform(-L / 2, L / 2), 0.1, rng.normal(0, 0.12)]
            thorn_branch(S, rng, p, [rng.normal(0, 0.4), 1, rng.normal(0, 0.35)], rng.uniform(0.8, 1.15), 0.02, 1, lod)
    else:
        for i in range(5):
            e = 1 if i % 2 else -1
            thorn_branch(S, rng, [-e * L * 0.4, 0.1 + 0.13 * i, rng.normal(0, 0.12)], [e, 0.05, rng.normal(0, 0.2)], 1.8, 0.035, 0, lod)
    for i in range(140 if lod == 0 else 26):
        x, h = rng.uniform(-L / 2, L / 2) * 1.05, rng.random() ** 0.8
        z = rng.normal(0, 0.24) * (1.15 - h * 0.7)
        p = np.array([x, 0.02 + h * 0.70, z])
        d = np.array([rng.normal(0, 0.8), rng.uniform(0.0, 0.9), np.sign(z) * rng.uniform(0.1, 0.9)])
        thorn_twig(S, rng, p, d, rng.uniform(0.34, 0.62) if lod == 0 else rng.uniform(0.7, 0.95), 0.55 + 0.6 * h)
    S.bake(0.6, 24, floor=0.25)
    for ps in S.parts.values():        # darker in the depth of the heap, where no ray was stopped by a cut-out
        for q in ps:
            deep = np.exp(-(q["v"][:, 2] / 0.25) ** 2) * (1 - smooth(0.25, 0.85, q["v"][:, 1]))
            q["ao"] *= 1 - 0.55 * deep
            q["c"] *= (1 - 0.45 * deep)[:, None]
    return S


def dry_wall(seed, L, lod=0, broken=0.0):
    """Two faces of field stones with rubble between, 0.7 m high."""
    rng = np.random.default_rng(seed)
    S = Shape()
    hf = lambda s: 0.68 + 0.05 * math.sin(s * 3 + seed) - broken * float(smooth(L * 0.55, L, s)) - 0.12 * (s < 0.15 or s > L - 0.15)
    path = lambda s: ((s - L / 2, 0.02 * math.sin(s * 2 + seed)), (0, -1))
    if lod == 0:
        stone_rows(S, rng, path, L, hf, 0.30, 0.0, 0.17, (0.20, 0.44), -0.42, 64, both=True)
        s = 0.0
        while s < L:                      # cap stones across the top
            w = rng.uniform(0.26, 0.5)
            stone(S, (s + w / 2 - L / 2, hf(min(s + w / 2, L)) + 0.03, rng.normal(0, 0.02)), (w * 1.05, 0.14, 0.50), rng, 110, rot(rng.normal(0, 0.1), rng.normal(0, 0.05), rng.normal(0, 0.06)), GREYSTONE * 1.12)
            s += w
        for _ in range(int(5 + broken * 30)):       # what has rolled off
            q = rng.uniform(0.09, 0.26)
            stone(S, (rng.uniform(-L / 2, L / 2) if broken == 0 else L * rng.uniform(0.1, 0.65), q * 0.2, rng.choice([-1, 1]) * rng.uniform(0.28, 0.55)), (q * 1.3, q * 0.8, q), rng, 60, rot(rng.uniform(0, 6)), GREYSTONE)
    for a in np.arange(0, L - 0.01, L / 4):
        top = min(hf(a), hf(a + L / 4)) - (0.10 if lod == 0 else 0.0)
        S.box("dry_stone", (L / 4, top + 0.45, 0.36 if lod == 0 else 0.5), (a + L / 8 - L / 2, top / 2 - 0.225, 0), c=np.array([0.42, 0.52, 0.62]) * (0.4 if lod == 0 else 1.0), tile=1.2)
    S.bake(0.8, 32)
    return S


def wattle_fence(seed=5, lod=0, L=2.4, H=1.05):
    """Hazel-thin rods woven between stakes, sagging a little."""
    rng = np.random.default_rng(seed)
    S = Shape()
    n = 7
    xs = np.linspace(-L / 2 + 0.05, L / 2 - 0.05, n)
    for x in xs:
        pole(S, (x, -0.6, 0), (x + rng.normal(0, 0.03), H + rng.uniform(0.02, 0.2), rng.normal(0, 0.03)), 0.030, 0.022, rng, 7 if lod == 0 else 4, 0.42, 0.012, 6 if lod == 0 else 2)
    if lod:
        g = np.array([[(-L / 2, 0, 0), (L / 2, 0, 0)], [(-L / 2, H * 0.94, 0), (L / 2, H * 0.94, 0)]])
        S.add("wattle", g, grid_faces(2, 2, flip=True), np.array([[0, 0], [0, 4], [2, 0], [2, 4]]), None, 0.30)
    y, j = 0.0, 0
    while y < H * 0.95 and lod == 0:
        r = rng.uniform(0.009, 0.017)
        a, b = -L / 2 - rng.uniform(0, 0.12), L / 2 + rng.uniform(0, 0.12)
        x = np.linspace(a, b, 20)
        z = 0.030 * np.cos((x - xs[0]) / (xs[1] - xs[0]) * pi + j * pi)
        S.tube("wattle", np.stack([x, y + 0.012 * np.sin(x * 2.2 + 1) * y + rng.normal(0, 0.003, 20) + 0.008 * np.sin(x * 5 + j * 2), z], 1), np.linspace(r, r * 0.65, 20)[:: rng.choice([-1, 1])], 4, np.array([0.44, 0.41, 0.38]) * rng.uniform(0.6, 1.25), 0.4, caps=True,
               seed=j, cut=[0.6, 0.5, 0.4])
        y += r * rng.uniform(1.7, 2.3)
        j += 1
    S.bake(0.5, 24)
    return S


def raised_store(lod=0):
    """A small round bin of woven rods on legs, under its own thatch: grain off the ground, away from mice. A guess."""
    rng = np.random.default_rng(31)
    S = Shape()
    legs = [(-0.62, -0.62), (0.62, -0.62), (0.62, 0.62), (-0.62, 0.62)]
    for x, z in legs:
        pole(S, (x * 1.08, -0.6, z * 1.08), (x, 0.92, z), 0.062, 0.05, rng, 8 if lod == 0 else 4, 0.42, 0.015)
        stone(S, (x * 1.0, 0.95, z), (0.34, 0.07, 0.32), rng, 80 if lod == 0 else 24, None, GREYSTONE * 0.95)      # a flat stone no mouse climbs past
    for z in (-0.62, 0.62):
        pole(S, (-0.88, 1.03, z), (0.88, 1.03, z), 0.052, 0.045, rng, 7 if lod == 0 else 4, 0.42, 0.01)
    for x in np.linspace(-0.8, 0.8, 15 if lod == 0 else 5):
        pole(S, (x, 1.10, -0.82 + rng.normal(0, 0.03)), (x + rng.normal(0, 0.02), 1.10, 0.82 + rng.normal(0, 0.03)), 0.036 if lod == 0 else 0.07, 0.03, rng, 6 if lod == 0 else 3, 0.45, 0.01, 4 if lod == 0 else 2)
    r = 0.66
    k = 15
    for i in range(k):
        a = i / k * 2 * pi
        pole(S, (math.sin(a) * r, 1.12, math.cos(a) * r), (math.sin(a) * r * 1.03, 2.06, math.cos(a) * r * 1.03), 0.018, 0.015, rng, 5 if lod == 0 else 3, 0.42, 0.01, 4 if lod == 0 else 2)
    S.lathe("daub", [(r * 0.955, 1.10), (r * 0.99, 2.06)], 24 if lod == 0 else 10, 0.26 if lod == 0 else 0.36, (1, 1))
    y, j = 1.13, 0
    while y < 2.04 and lod == 0:
        q = rng.uniform(0.009, 0.015)
        a = np.linspace(0, 2 * pi, 31) + j
        rr = r * (1 + 0.03 * (y - 1.1)) + 0.022 * np.cos(a * k / 2 + j * pi)
        S.tube("wattle", np.stack([np.sin(a) * rr, y + 0.004 * np.sin(a * 5 + j), np.cos(a) * rr], 1), q, 3, np.array([0.44, 0.41, 0.38]) * rng.uniform(0.6, 1.25), 0.4, caps=False, seed=j)
        y += q * 2.1
        j += 1
    re, ye, ya = 1.02, 1.86, 2.92
    surf = lambda a, v: np.stack([np.sin((np.asarray(a, float) - 0.5) * 2 * pi) * re * (1 - np.asarray(v, float)), ye + (ya - ye) * np.asarray(v, float) + 0.02 * np.sin((np.asarray(a, float)) * 6 * pi), -np.cos((np.asarray(a, float) - 0.5) * 2 * pi) * re * (1 - np.asarray(v, float))], -1)
    thatch_roof(S, rng, surf, lambda v: 2 * pi * re * (1 - v), math.hypot(re, ya - ye), 31, lod=lod, around=28 if lod == 0 else 10, up=8 if lod == 0 else 4, thick=0.13, course=0.24 if lod == 0 else 0.6, width=0.36 if lod == 0 else 0.6,
                density=1.9 if lod == 0 else 1.4, v_top=0.85, age=0.4, soot_from=1.2)
    crown(S, rng, (0, ya - 0.10, 0), 0.17, 0.34, 32, 1, np.array([0.42, 0.38, 0.32]))
    S.bake(1.0, 28)
    return S


# --- Working places ------------------------------------------------------------------------------------------------------------------

def mat_sheet(S, material, P, tile, c, rows, cols, u=None):
    P = np.asarray(P, float)
    a, b = np.meshgrid(np.linspace(0, 1, rows), np.linspace(0, 1, cols), indexing="ij")
    S.add(material, P, grid_faces(rows, cols), np.stack([a * tile[0], b * tile[1]], -1), None, c, blocks=True)


def loom():
    """Warp-weighted loom under a mat awning. Front at -z. Plausible for the time, not proven for this place."""
    rng = np.random.default_rng(17)
    S = Shape()
    for x in (-1.25, 1.25):
        for z, h in ((-0.85, 2.05), (0.95, 2.30)):
            pole(S, (x, -0.5, z), (x + rng.normal(0, 0.03), h + 0.1, z), 0.05, 0.04, rng, 8, 0.42, 0.012)
    for z, h in ((-0.85, 2.05), (0.95, 2.30)):
        pole(S, (-1.5, h, z), (1.5, h + 0.02, z), 0.042, 0.036, rng, 7, 0.42, 0.012)
        for x in (-1.25, 1.25):
            lashing(S, (x, h, z), (0.7, 0.7, 0), 0.066, rng, 4, 0.05)
    for x in np.linspace(-1.3, 1.3, 6):
        pole(S, (x, 2.03, -1.15), (x, 2.40, 1.2), 0.024, 0.02, rng, 6, 0.42, 0.01)
    for k, (x0, x1) in enumerate(((-1.42, -0.28), (-0.45, 0.62), (0.45, 1.46))):       # three mats, sagging between poles
        u, v = np.meshgrid(np.linspace(0, 1, 11), np.linspace(0, 1, 7), indexing="ij")
        x, z = x0 + (x1 - x0) * v, -1.32 + 2.62 * u
        y = 2.075 + 0.150 * (z + 1.15) + 0.022 * k + 0.018 * np.cos((x + 1.3) / 0.52 * 2 * pi) - 0.10 * smooth(-1.05, -1.32, z) - 0.02 * np.sin(u * pi)
        P = np.stack([x, y, z], -1)
        c = (0.5 * lerp([1.1, 1.0, 0.84], [0.8, 0.8, 0.8], np.clip(0.5 + 0.6 * noise(P, 0.9, 3 + k), 0, 1)[..., None]))
        S.add("reed_mat", P, grid_faces(11, 7), np.stack([u * 0.97 + 0.0, v * 1.15 + k * 0.3], -1), None, c.reshape(-1, 3))
    # The frame leans back; the threads hang straight.
    lean = lambda y: 0.05 + 0.18 * y / 1.8
    for x in (-0.78, 0.78):
        pole(S, (x, -0.35, lean(-0.35)), (x, 1.86, lean(1.86)), 0.05, 0.042, rng, 8, 0.38, 0.008)
        pole(S, (x, 0.88, lean(0.88)), (x * 0.99, 0.94, lean(0.9) - 0.30), 0.020, 0.018, rng, 6, 0.40, 0.01)
    y0, z0 = 1.74, lean(1.74) - 0.075
    pole(S, (-0.98, y0, z0), (0.98, y0, z0), 0.040, 0.038, rng, 9, 0.42, 0.004)
    pole(S, (-0.92, 0.93, lean(0.9) - 0.22), (0.92, 0.93, lean(0.9) - 0.22), 0.017, 0.015, rng, 7, 0.45, 0.006)      # heddle rod
    pole(S, (-0.86, 0.50, lean(0.5) - 0.02), (0.86, 0.50, lean(0.5) - 0.02), 0.020, 0.018, rng, 7, 0.45, 0.006)       # shed rod
    for x in (-0.78, 0.78):
        lashing(S, (x, y0 - 0.02, lean(y0) - 0.03), (1, 0, 0), 0.075, rng, 4, 0.05)
    cloth_low = 1.06
    n = 15
    x, t = np.linspace(-0.60, 0.60, n), np.linspace(0, 1, 9)
    X, T = np.meshgrid(x, t)
    yy = y0 + 0.03 - T * (y0 + 0.03 - cloth_low - 0.02 * np.sin(X * 11) * T)
    P = np.stack([X * (1 - 0.03 * np.sin(T * pi)), yy, z0 - 0.042 + T * 0.0 + 0.006 * np.sin(X * 14 + T * 3)], -1)
    S.add("wool", P, grid_faces(9, n), np.stack([X / 0.8, T * (y0 - cloth_low) / 0.8], -1), None, 0.5)
    threads = 30
    wool = np.array([0.95, 0.92, 0.86])
    for i in range(threads):
        x = -0.59 + 1.18 * (i + 0.5) / threads
        back = i % 2
        zb = z0 - 0.03 + (0.09 if back else 0.0)
        xe, ye = -0.62 + 1.24 * (i + 0.5) / threads + rng.normal(0, 0.004), 0.26 + 0.05 * back + rng.normal(0, 0.012)
        for e in (-0.010, 0.010):
            S.tube("wool", [(x + e, cloth_low + 0.02, z0 - 0.04), (x + e * 0.9, 0.6, (z0 - 0.035 + zb) / 2 + 0.02), (xe + e * 0.2, ye + 0.05, zb)], 0.0032, 3, wool * 0.55, 0.3, caps=False)
        S.lathe("pottery", [(0.012, -0.012), (0.034, -0.016), (0.042, 0), (0.034, 0.016), (0.012, 0.012), (0.012, -0.012)], 9, np.array([0.30, 0.19, 0.12]) * rng.uniform(0.7, 1.5), (0.4, 0.4), 0.06, i, (xe, ye, zb), rot(0.4 + rng.normal(0, 0.3), pi / 2))
    # wool in a basket, a low stone to sit on, the weaver's mat
    S.merge(basket("wool", rng), at=(0.98, 0, -0.45))
    stone(S, (-0.1, 0.10, -0.75), (0.52, 0.30, 0.36), rng, 240, None, GREYSTONE)
    u, v = np.meshgrid(np.linspace(-0.8, 0.8, 7), np.linspace(-0.55, 0.40, 6), indexing="ij")
    P = np.stack([u, 0.018 + 0.010 * noise(np.stack([u, 0 * u, v], -1), 0.3, 5), v - 0.35], -1)
    S.add("mat", P, grid_faces(7, 6), np.stack([u / 0.5, v / 0.5], -1), None, 0.40)
    S.bake(1.2, 32)
    return S


COILS = 0.020


def basket(kind, rng, r0=0.15, r1=0.24, h=0.24, lid=False):
    """Coiled esparto. kind: barley, figs, olives, wool or empty."""
    S = Shape()
    n = int(h / COILS)
    bottom = int(r0 / COILS)
    tone = rng.uniform(0.9, 1.15)
    prof, vv = [], []
    for k in range(bottom):
        prof += [(k * COILS, 0.0), ((k + 0.5) * COILS, -0.004 + 0.003)]
        vv += [k, k + 0.5]
    for k in range(n + 1):
        t = k / n
        r = r0 + (r1 - r0) * math.sin(t * pi / 2) ** 0.9 - 0.02 * max(0, t - 0.75) * 4 * (0.5 if kind != "empty" else 1)
        prof.append((r, t * h))
        vv.append(bottom + k)
        if k < n:
            t2 = (k + 0.5) / n
            r2 = r0 + (r1 - r0) * math.sin(t2 * pi / 2) ** 0.9 - 0.02 * max(0, t2 - 0.75) * 4 * (0.5 if kind != "empty" else 1)
            prof.append((r2 + 0.0055, t2 * h))
            vv.append(bottom + k + 0.5)
    rim = prof[-1][0]
    prof += [(rim + 0.004, h + 0.008), (rim - 0.008, h + 0.012), (rim - 0.018, h + 0.002), (rim - 0.02, h * 0.6), (r0 * 0.9, 0.03), (0, 0.025)]
    vv += [bottom + n + 0.4, bottom + n + 0.8, bottom + n + 1, bottom + n + 6, bottom + n + 12, bottom + n + 20]
    sides = 30
    start = {}
    S.lathe("basket", prof, sides, lambda p: np.broadcast_to(np.where((np.arange(len(p)) > len(p) - 5)[:, None, None], 0.25, 0.5) * tone * lerp([1, 1, 1], [0.7, 0.64, 0.58], 1 - smooth(0, 0.08, p[..., 1:2])), p.shape).copy(), (0.32, 0.16), 0.02, int(rng.integers(99)))
    part = S.parts["basket"][-1]
    part["uv"][:, 1] = np.repeat(np.array(vv) / 8, sides + 1)
    part["uv"][:, 0] = np.tile(np.linspace(0, 1, sides + 1) * round(2 * pi * r1 / 0.32), len(prof))
    top, rr = h * 0.86, rim - 0.022
    if kind == "barley":
        S.lathe("grain", [(rr, top), (rr * 0.75, top + 0.035), (rr * 0.4, top + 0.060), (0, top + 0.072)], 20, 0.52, (0.12, 0.12), 0.05, 7)
    elif kind in ("figs", "olives"):
        S.lathe("basket", [(rr, top - 0.03), (0, top - 0.02)], 12, 0.08, (0.3, 0.3))
        big = kind == "figs"
        size, count = (0.026, 34) if big else (0.0145, 62)
        for i in range(count):
            a, q = i * 2.39996, math.sqrt((i + 0.4) / count) * (rr - size)
            y = top - 0.01 + (0.055 if big else 0.045) * (1 - (q / rr) ** 2) + rng.uniform(-0.004, 0.006)
            pr = [(0, -1.0), (0.62, -0.72), (0.98, 0.0), (0.72, 0.62), (0.26, 1.05), (0.0, 1.45)] if big else [(0, -1.35), (0.75, -0.75), (1.0, 0), (0.75, 0.75), (0, 1.35)]
            c = lerp([0.075, 0.030, 0.055], [0.16, 0.13, 0.05], rng.random() ** 2.5) if big else lerp([0.035, 0.022, 0.035], [0.15, 0.15, 0.045], rng.random() ** 1.6)
            S.lathe("fruit", np.array(pr) * size, 8 if big else 6, c / 0.8, (0.2, 0.2), 0.05, i, (math.cos(a) * q, y, math.sin(a) * q), rot(rng.uniform(0, 6), rng.uniform(0, 3), 0))
    elif kind == "wool":
        for i in range(7):
            a, q = i * 2.39996, math.sqrt((i + 0.2) / 7) * rr * 0.72
            c = [np.array([1.1, 1.05, 0.98]), np.array([0.42, 0.36, 0.32]), np.array([0.85, 0.80, 0.74])][i % 3] * 0.55
            S.lathe("sack", [(0, -0.06), (0.045, -0.045), (0.064, 0), (0.045, 0.045), (0, 0.06)], 9, c, (0.12, 0.12), 0.12, i, (math.cos(a) * q, top + 0.01, math.sin(a) * q), rot(i, 0.5))
    return S


def hide_frame():
    rng = np.random.default_rng(41)
    S = Shape()
    W, H = 1.62, 1.55
    y0 = 0.30
    m = rot(0, 0.16)          # leans back a little
    P = lambda x, y, z=0.0: np.array([x, 0, 0]) + m @ np.array([0, y, z])
    for x in (-W / 2, W / 2):
        pole(S, P(x, -0.55), P(x * 0.97, H + y0 + 0.16), 0.045, 0.036, rng, 8, 0.42, 0.012)
    for y in (y0, H + y0 - 0.02):
        pole(S, P(-W / 2 - 0.18, y, -0.06), P(W / 2 + 0.18, y + 0.02, -0.06), 0.038, 0.032, rng, 8, 0.42, 0.012)
        for x in (-W / 2, W / 2):
            lashing(S, P(x * 0.98, y, -0.03), (1, 0.9 * np.sign(x), 0), 0.062, rng, 5, 0.06)
    pole(S, P(-0.1, 1.55, 0.05), (-0.1, -0.35, 1.05), 0.035, 0.03, rng, 7, 0.42, 0.015)      # prop behind
    # A goat hide: neck up, four legs pulled out to the corners.
    n = 48
    a = np.linspace(0, 2 * pi, n + 1)
    pulls = [(0.70, 0.33, 0.27), (2.50, 0.27, 0.30), (3.90, 0.30, 0.25), (5.44, 0.36, 0.28), (1.62, 0.22, 0.36), (4.66, 0.17, 0.42), (0.05, 0.05, 0.30), (3.20, 0.09, 0.28)]
    rad = 0.44 + 0.022 * np.sin(a * 5 + 1) + 0.016 * np.sin(a * 9 + 3) + 0.018 * np.cos(a * n / 3)
    for c, amp, w in pulls:
        dd = (a - c + pi) % (2 * pi) - pi
        rad += amp * np.exp(-np.abs(dd / w) ** 2.2)
    rad[-1] = rad[0]
    rings = np.linspace(0, 1, 9)
    X, Y = np.cos(a)[None] * rad * rings[:, None] * 0.86, np.sin(a)[None] * rad * rings[:, None] * 0.98
    Zq = 0.020 * noise(np.stack([X * 3, Y * 3, 0 * X], -1), 1.0, 8) * (1 - rings[:, None] ** 3) + 0.02 * np.sin(a * 11)[None] * rings[:, None] ** 4
    V = np.stack([X, 0 * X, 0 * X], -1) + (np.stack([0 * X, Y + y0 + H / 2, Zq - 0.045], -1) @ m.T)
    q = np.stack([X, Y, 0 * X], -1)
    pale, dark = np.array([1.15, 1.30, 1.45]), np.array([0.55, 0.50, 0.48])
    k = np.clip(0.62 + 0.5 * noise(q, 0.35, 4, 3) - 0.45 * np.exp(-(X / 0.07) ** 2) * (rings[:, None] < 0.9) - 0.6 * smooth(0.78, 1.0, rings)[:, None], 0, 1)
    S.add("hide", V, grid_faces(9, n + 1), np.stack([X * 1.1 + 0.2, Y * 1.1 + 0.3], -1), None, (lerp(dark, pale, k[..., None]) * 0.62).reshape(-1, 3))
    for i in range(0, n, 3):       # laced to the frame all the way round
        e = V[-1, i] * 1.0
        dx, dy = math.cos(a[i]), math.sin(a[i])
        s = min((W / 2 - 0.03) / max(abs(dx), 1e-6), (H / 2 - 0.02) / max(abs(dy), 1e-6))
        g = P(dx * s, y0 + H / 2 + dy * s, -0.05)
        rope(S, [e, (e + g) / 2 - [0, 0.008, 0], g], 0.0045, [0.55, 0.5, 0.45], 4)
    S.bake(0.8, 28)
    return S


def firewood(lod=0):
    rng = np.random.default_rng(43)
    S = Shape()
    for x in (-0.78, 0.78):
        pole(S, (x, -0.45, 0.02), (x * 1.04, 0.86, 0.0), 0.035, 0.03, rng, 7, 0.40, 0.015)
    y = 0.05
    for row in range(8):
        x, top = -0.70 + rng.uniform(0, 0.05), 0
        while x < 0.68:
            r = rng.uniform(0.032, 0.062)
            z0, z1 = -0.42 + rng.normal(0, 0.05), 0.42 + rng.normal(0, 0.05)
            yy = y + rng.normal(0, 0.008) - 0.02 * abs(x) * (row > 5)
            t = np.linspace(0, 1, 4)[:, None]
            pts = np.array([x + r, yy + r * 0.4, z0]) + (np.array([x + r + rng.normal(0, 0.02), yy + r * 0.4 + rng.normal(0, 0.012), z1]) - np.array([x + r, yy + r * 0.4, z0])) * t + rng.normal(0, 0.008, (4, 3))
            S.tube("wood", pts, r * np.linspace(1, 0.88, 4), 7, np.array([0.46, 0.42, 0.40]) * rng.uniform(0.65, 1.25), 0.55, True, 0.25, int(rng.integers(999)), cut=np.array([0.95, 0.75, 0.52]) * rng.uniform(0.75, 1.1))
            x += r * 1.95
        y += 0.088
    for i in range(6):        # brushwood thrown on top
        p = [rng.uniform(-0.7, 0.3), y + 0.05, rng.uniform(-0.3, 0.3)]
        thorn_branch(S, rng, p, [1, 0.02, rng.normal(0, 0.3)], rng.uniform(0.7, 1.1), 0.018, 1, 0)
    S.bake(0.6, 28)
    return S


def water_skin():
    """A goat skin tied at neck and legs, hung in the shade of three poles."""
    rng = np.random.default_rng(47)
    S = Shape()
    top = np.array([0, 1.52, 0])
    for a in (0.5, 2.6, 4.7):
        f = np.array([math.cos(a) * 0.62, -0.25, math.sin(a) * 0.62])
        pole(S, f, top + (top - f) * 0.09, 0.034, 0.026, rng, 7, 0.42, 0.012)
    lashing(S, top, (0, 1, 0), 0.062, rng, 5, 0.07)
    n, k = 20, 15
    t, w = np.linspace(0, 1, k), np.linspace(0, 2 * pi, n + 1)
    r = 0.165 * np.sin(np.clip(t * 1.02, 0, 1) * pi) ** 0.55 * (1 - 0.35 * t) + 0.022
    T, A = np.meshgrid(t, w, indexing="ij")
    x = -0.36 + 0.72 * T
    y = 0.80 + 0.15 * (T - 0.35) ** 2 + 0.06 * T + np.cos(A) * r[:, None] * 1.05 - 0.05 * np.sin(T * pi)
    z = np.sin(A) * r[:, None] * 0.86
    P = np.stack([x, y, z], -1)
    N = noise(P, 0.14, 5, 3)
    P[..., 1:] += ((P[..., 1:] - np.stack([P[..., 1].mean(1), P[..., 2].mean(1)], -1)[:, None]) * (0.10 * N)[..., None])
    c = lerp([0.30, 0.24, 0.21], [0.46, 0.36, 0.29], np.clip(0.5 + 0.7 * N, 0, 1)[..., None])
    f = grid_faces(k, n + 1, flip=True)
    nn = kit.vertex_normals(P.reshape(-1, 3), f).reshape(P.shape)
    nn[:, 0] = nn[:, -1] = unit(nn[:, 0] + nn[:, -1])
    if (nn[k // 2, 0] @ [0, 1, 0]) < 0:
        f, nn = f[:, ::-1], -nn
    S.add("hide", P, f, np.stack([T * 1.2, A / 2 / pi * 1.0], -1), nn.reshape(-1, 3), c.reshape(-1, 3))
    leather = np.array([0.33, 0.26, 0.22])
    S.tube("hide", [P[-1].mean(0), P[-1].mean(0) + [0.07, 0.05, 0], P[-1].mean(0) + [0.12, 0.12, 0.0]], [0.030, 0.020, 0.030], 8, leather, 0.4)
    lashing(S, P[-1].mean(0) + [0.05, 0.035, 0], (0.8, 0.6, 0), 0.026, rng, 4, 0.03)
    for (u, z) in ((0.22, 0.10), (0.22, -0.10), (0.74, 0.08), (0.74, -0.08)):      # tied-off legs
        b = np.array([-0.36 + 0.72 * u, 0.70 + 0.04 * (u > 0.5), z])
        S.tube("hide", [b, b + [0.02 * (1 if u > 0.5 else -1), -0.09, z * 0.35], b + [0.03 * (1 if u > 0.5 else -1), -0.15, z * 0.5]], [0.040, 0.018, 0.024], 7, leather, 0.4)
        lashing(S, b + [0.02 * (1 if u > 0.5 else -1), -0.09, z * 0.35], (0, 1, 0), 0.021, rng, 3, 0.02)
    for x in (-0.33, 0.35):
        rope(S, [(x, 0.87 if x < 0 else 0.95, 0), (x * 0.5, 1.22, 0.01), top - [0, 0.03, 0]], 0.009, [0.5, 0.48, 0.44], 5)
    S.bake(0.8, 28)
    return S


def tools():
    """A hay fork grown from a forked branch, a digging stick with a stone weight, a mallet. They lean toward +z: put a wall there."""
    rng = np.random.default_rng(53)
    S = Shape()
    wood = np.array([0.62, 0.50, 0.40])
    lean = lambda x, y: np.array([x, y, 0.42 * y / 1.7])
    pole(S, lean(-0.32, 0.0), lean(-0.25, 1.30), 0.019, 0.017, rng, 8, wood, 0.012, 7, 0.08, tile=1.2)
    for e in (-1, 0, 1):
        S.tube("wood", [lean(-0.25, 1.27), lean(-0.25 + e * 0.06, 1.38), lean(-0.25 + e * 0.105, 1.55), lean(-0.25 + e * 0.115, 1.74) - [0, 0, 0.05]], [0.016, 0.014, 0.011, 0.005], 7, wood * 1.05, 1.2, wobble=0.06)
    pole(S, lean(0.02, 0.0), lean(0.07, 1.48), 0.021, 0.018, rng, 8, wood * 0.85, 0.01, 7, 0.08, tile=1.2)
    stone(S, lean(0.035, 0.42), (0.15, 0.09, 0.15), rng, 240, None, GREYSTONE)
    pole(S, (0.34, 0.075, -0.20), (0.40, 0.055, 0.42), 0.017, 0.015, rng, 8, wood, 0.006, 5, 0.06, tile=1.2)
    S.tube("wood", [(0.21, 0.085, -0.17), (0.34, 0.09, -0.19), (0.47, 0.085, -0.20)], [0.074, 0.080, 0.072], 10, wood * 0.9, 0.7, wobble=0.10, cut=[0.8, 0.62, 0.45])
    S.bake(0.6, 28)
    return S


def sheaf(S, rng, at, lean, h=0.95):
    """Barley cut and tied in the middle."""
    at, axis = np.asarray(at, float), unit([lean[0], 1, lean[1]])
    waist = at + axis * h * 0.46
    n = 26
    a0 = unit(np.cross(axis, [1, 0, 0.3]))
    b0 = np.cross(axis, a0)
    for i in range(n):
        a = i * 2.39996
        o = a0 * math.cos(a) + b0 * math.sin(a)
        q = math.sqrt((i + 0.5) / n)
        c = np.array([0.56, 0.52, 0.46]) * rng.uniform(0.75, 1.15)
        S.card("straw", waist + o * 0.075 * q, -axis + o * 0.30 * q, o, 0.17, h * 0.50, cell(i % 4, a=0.1, b=0.5), c * 0.85, c * 0.7, 2, normal=unit(o + axis * 0.3))
        S.card("straw", waist + o * 0.07 * q - axis * 0.02, axis + o * 0.42 * q, o, 0.22, h * 0.40, cell(i % 4, a=0.1, b=0.6), c * 0.85, c * 0.95, 2, normal=unit(o + axis * 0.5))
        S.card("straw", waist + o * 0.08 * q + axis * h * 0.12, axis + o * (0.55 * q + rng.normal(0, 0.1)), o, 0.40, 0.46, cell(7), c * 1.0, c * 1.15, 3, droop=0.07 * q, normal=unit(o + axis * 0.7), flex=0.8)
    for k in (0, 0.02):
        w = np.linspace(0, 2 * pi, 18)
        rope(S, waist + axis * k + np.cos(w)[:, None] * a0 * 0.088 + np.sin(w)[:, None] * b0 * 0.088, 0.009, [0.6, 0.55, 0.45], 5)
    S.tube("thatch", [at + axis * 0.06, waist, waist + axis * h * 0.3], [0.15, 0.075, 0.12], 8, 0.24, 0.7, caps=False)


def sheaves():
    rng = np.random.default_rng(59)
    S = Shape()
    for a in (0.4, 1.9, 3.5, 5.0):
        sheaf(S, rng, (math.cos(a) * 0.30, 0, math.sin(a) * 0.30), (-math.cos(a) * 0.24, -math.sin(a) * 0.24), rng.uniform(0.92, 1.04))
    S.bake(0.6, 24)
    return S


def drying_rack():
    """Two forked posts and a pole, hung with strips of hide, herbs and sheaves of barley."""
    rng = np.random.default_rng(61)
    S = Shape()
    for x in (-1.0, 1.0):
        pole(S, (x, -0.55, 0), (x * 0.98, 1.52, 0), 0.05, 0.04, rng, 8, 0.42, 0.015)
        for e in (-1, 1):
            pole(S, (x * 0.98, 1.48, 0), (x * 0.98, 1.78, e * 0.11), 0.030, 0.020, rng, 7, 0.42, 0.01, 3)
    pole(S, (-1.3, 1.60, 0), (1.3, 1.62, 0), 0.034, 0.028, rng, 8, 0.42, 0.012)
    pole(S, (-1.05, 0.95, 0.05), (1.05, 0.97, 0.05), 0.024, 0.02, rng, 7, 0.42, 0.012)
    for i, x in enumerate((-0.84, -0.73, -0.61, -0.50, -0.40)):      # thin strips of meat drying in the wind
        L = rng.uniform(0.26, 0.50)
        wide = rng.uniform(0.026, 0.045)
        for e in (-1, 1):
            t = np.linspace(0, 1, 6)
            P = np.array([[(x + s * wide * (1 - 0.6 * tt ** 2 + 0.25 * math.sin(tt * 9 + i * 2)) + 0.01 * math.sin(tt * 5 + i), 1.625 - tt * L * (1 if e > 0 else 0.85), e * (0.034 + 0.02 * tt) + 0.020 * math.sin(tt * 5 + s * 1.4 + i * 1.7)) for s in (-1, 0, 1)] for tt in t])
            S.add("hide", P, grid_faces(6, 3, flip=e > 0), np.stack([P[..., 0] * 1.5, P[..., 1] * 1.5], -1), None, np.array([0.17, 0.105, 0.09]) * rng.uniform(0.8, 1.2))
    for x in (-0.12, 0.16):           # herbs hung head down
        for i in range(14):
            a = i * 2.4
            o = np.array([math.cos(a), 0, math.sin(a)])
            c = np.array([0.42, 0.50, 0.30]) * rng.uniform(0.6, 1.1)
            S.card("thorn", (x, 1.50, 0) + o * 0.012, o * 0.30 + [0, -1, 0], o, 0.30, 0.42, thorn_cell(i % 4), c * 0.6, c, 2, normal=unit(o + [0, 0.4, 0]), flex=1.0)
        lashing(S, (x, 1.50, 0), (0, 1, 0), 0.022, rng, 5, 0.05)
        rope(S, [(x, 1.50, 0), (x, 1.63, 0)], 0.006, 0.45, 4)
    for x in (0.48, 0.76):            # barley saved for seed
        for i in range(12):
            a = i * 2.4
            o = np.array([math.cos(a), 0, math.sin(a)])
            c = np.array([0.55, 0.52, 0.46]) * rng.uniform(0.8, 1.15)
            S.card("straw", (x, 1.56, 0) + o * 0.02, o * 0.20 + [0, -1, 0], o, 0.30, 0.56, cell(7), c * 0.8, c * 1.1, 3, droop=0.02, normal=unit(o + [0, 0.4, 0]), flex=1.0)
        lashing(S, (x, 1.52, 0), (0, 1, 0), 0.032, rng, 5, 0.05)
        rope(S, [(x, 1.52, 0), (x, 1.63, 0)], 0.007, 0.45, 4)
    S.bake(0.6, 24)
    return S


def work_mat():
    """Barley spread out to dry on a plaited mat, with a scoop."""
    rng = np.random.default_rng(67)
    S = Shape()
    u, v = np.meshgrid(np.linspace(-1.0, 1.0, 17), np.linspace(-0.7, 0.7, 13), indexing="ij")
    q = np.stack([u, 0 * u, v], -1)
    edge = np.maximum(np.abs(u) - 0.86, 0) + np.maximum(np.abs(v) - 0.58, 0)
    y = 0.022 + 0.012 * noise(q, 0.35, 5) + edge * 0.25 * np.clip(noise(q, 0.6, 6), 0, 1)
    S.add("mat", np.stack([u, y, v], -1), grid_faces(17, 13), np.stack([u / 0.5, v / 0.5], -1), None, 0.46)
    n, a = 7, np.linspace(0, 2 * pi, 37)
    rr = np.linspace(0, 1, n)[:, None]
    R = 0.60 * (1 + 0.16 * noise(np.stack([np.cos(a), np.sin(a), 0 * a], 1), 0.6, 9))[None]
    P = np.stack([np.cos(a)[None] * R * rr * 1.25 - 0.1, 0.034 + 0.075 * (1 - rr ** 1.5) * np.ones_like(R) - 0.02 * (rr > 0.99), np.sin(a)[None] * R * rr * 0.80], -1)
    P[..., 1] += 0.012 * noise(P, 0.14, 11) * (1 - rr)
    S.add("grain", P, grid_faces(n, 37), P[..., [0, 2]] / 0.16, None, 0.52)
    for i in range(130):
        t, d = rng.uniform(0, 6.28), rng.uniform(0.9, 1.45)
        k = np.array([math.cos(t) * 0.75 * d - 0.1, 0.040, math.sin(t) * 0.48 * d])
        if abs(k[0]) < 0.95 and abs(k[2]) < 0.66:
            S.lathe("grain", [(0, -0.0045), (0.0022, 0), (0, 0.0045)], 4, 0.6, (0.05, 0.05), 0, 0, k, rot(rng.uniform(0, 6), pi / 2))
    S.merge(wooden_bowl(), rot(0.6, 0.35), (0.62, 0.075, 0.20))
    S.bake(0.4, 24)
    return S


def scan_one(name, tri, i=0):
    return kit.scans(os.path.join(SRC, "mod"), [name], tri, os.path.join(CACHE, "%s_%d.npz" % (name, tri)))[i]


def wooden_bowl():
    S = Shape()
    v, f, uv, n = scan_one("wooden_bowl_01", 1100)
    S.add("scan_bowl", v - [0, v[:, 1].min(), 0], f, uv, n, 0.42)
    return S


def log_seat():
    """A length of fallen trunk by the fire, the top worn by sitting."""
    S = Shape()
    v, f, uv, n = scan_one("dead_tree_trunk", 2600)
    k = np.diag([1.75 / 3.05, 1.25, 1.35])
    v = v @ k
    v[:, 1] -= v[:, 1].min() + 0.035
    worn = smooth(0.24, 0.36, v[:, 1]) * np.exp(-(v[:, 0] / 0.6) ** 2)
    S.add("scan_log", v, f, uv, unit(n @ np.linalg.inv(k)), lerp([0.5, 0.49, 0.48], [0.72, 0.66, 0.58], worn[:, None]))
    S.bake(0.6, 32)
    return S


def quern():
    """Saddle quern and rubbing stone. The rubbing stone is its own part and moves (scripts/world/villager.gd)."""
    rng = np.random.default_rng(73)
    base = Shape()
    n, k = 15, 21
    u, v = np.meshgrid(np.linspace(-1, 1, n), np.linspace(-1, 1, k), indexing="ij")
    P = np.stack([u * 0.24, 0 * u, v * 0.40], -1)
    r = np.hypot(np.abs(u) ** 1.5, np.abs(v) ** 1.5) ** 1.0
    P[..., [0, 2]] *= (1 - 0.16 * (np.abs(u * v)) ** 1.2)[..., None] * (1 + 0.05 * noise(P, 0.25, 3))[..., None]
    P[..., 1] = 0.235 + 0.055 * (v + 0.2) ** 2 * np.sign(1) - 0.06 * v * 0.6 - 0.05 * smooth(0.82, 1.0, np.maximum(np.abs(u), np.abs(v))) + 0.006 * noise(P, 0.08, 4)
    fl = grid_faces(n, k, flip=False)
    base.add("stone", P, fl, P[..., [0, 2]] * 0.45 + 0.30, None, (lerp([0.50, 0.50, 0.50], [0.86, 0.80, 0.72], (1 - smooth(0.3, 0.9, np.maximum(np.abs(u), np.abs(v))))[..., None])).reshape(-1, 3))
    ring = np.concatenate([P[:, 0], P[-1, 1:], P[::-1, -1][1:], P[0, ::-1][1:]])
    lows = ring * [0.92, 0, 0.94] + [0, -0.10, 0] + 0.02 * noise(ring, 0.15, 6)[:, None]
    mid = lerp(ring, lows, 0.5) * [1.06, 1, 1.05]
    mid[:, 1] = 0.10
    G = np.stack([ring, mid, lows], 0)
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(ring, axis=0), axis=1))])
    f = grid_faces(3, len(ring), flip=True)
    nn = kit.vertex_normals(G.reshape(-1, 3), f)
    if (nn[len(ring)] @ (G[1, 0] * [1, 0, 1])) < 0:
        f = f[:, ::-1]
    base.add("stone", G, f, np.stack([np.tile(s * 0.45, (3, 1)), np.tile([[0.2], [0.27], [0.34]], (1, len(ring)))], -1), None, 0.46)
    S = Shape()
    x = np.linspace(-0.23, 0.23, 9)
    S.tube("stone", np.stack([x, 0.012 * np.cos(x * 6), 0 * x], 1), 0.045 * np.sqrt(np.clip(1.06 - (x / 0.23) ** 2 * 0.85, 0.05, 1)) + 0.012, 10, 0.62, 1.4, True, 0.10, 4)
    base.bake(0.6, 32)
    return {"Quern": base, "Rubber": S}


def hearth_bed():
    """What lies in the ring of stones (late_afternoon_test/fire_pit.glb): ash, coals, half-burnt logs."""
    rng = np.random.default_rng(79)
    S, E = Shape(), Shape()
    n, a = 8, np.linspace(0, 2 * pi, 33)
    rr = np.linspace(0, 1, n)[:, None]
    P = np.stack([np.cos(a)[None] * rr * 0.55, 0.06 + 0.10 * (1 - rr ** 2) + 0 * a[None], np.sin(a)[None] * rr * 0.55], -1)
    P[..., 1] += 0.022 * noise(P, 0.13, 3) * (1 - rr ** 4)
    tone = lerp([0.75, 0.75, 0.75], [0.35, 0.33, 0.32], np.clip(rr * 1.1 + 0.3 * noise(P, 0.2, 4), 0, 1)[..., None])
    S.add("ash", P, grid_faces(n, 33), P[..., [0, 2]] / 0.7, None, tone.reshape(-1, 3))
    logs = [(0.2, 0.52, 0.050, 0.62), (1.45, 0.50, 0.044, 0.58), (2.6, 0.54, 0.055, 0.66), (3.75, 0.48, 0.040, 0.54), (5.0, 0.55, 0.048, 0.62)]
    for ang, out_, r, L in logs:
        o = np.array([math.cos(ang), 0, math.sin(ang)])
        p0, p1 = o * out_ + [0, 0.13, 0], -o * (L - out_) * 0.3 + [0, 0.33, 0]
        t = np.linspace(0, 1, 9)[:, None]
        pts = p0 + (p1 - p0) * t + rng.normal(0, 0.006, (9, 3))
        burnt = smooth(0.18, 0.55, t + rng.normal(0, 0.05))
        c = lerp([0.40, 0.36, 0.33], [0.085, 0.08, 0.08], burnt) * (1 + 0.9 * np.clip(rng.normal(0, 0.4, (9, 1)), 0, 1) * burnt)       # grey ash on char
        S.tube("char", pts, r * np.linspace(1, 0.72, 9), 9, c, 0.45, True, 0.22, int(rng.integers(99)), cut=[0.7, 0.55, 0.4])
    # Coals between and under the logs
    for i in range(46):
        q, w = 0.30 * math.sqrt((i + 0.5) / 46), i * 2.39996
        s = rng.uniform(0.018, 0.045)
        v, f, uv, nn = scan_stones(60)[i % 4]
        k = np.diag(np.full(3, s * 1.7) / (v.max(0) - v.min(0))) * rng.uniform(0.8, 1.2)
        m = rot(rng.uniform(0, 6), rng.uniform(0, 3)) @ k
        E.add("ember", v @ m.T + [math.cos(w) * q, 0.15 - 0.14 * q + rng.uniform(0, 0.02), math.sin(w) * q], f, uv, unit(nn @ np.linalg.inv(m)), 0.5 * (1 - q / 0.42) + 0.12)
    E.lathe("ember", [(0.27, 0.115), (0.18, 0.145), (0.0, 0.168)], 16, lambda p: np.broadcast_to(0.5 - 0.9 * np.hypot(p[..., 0], p[..., 2])[..., None], p.shape).copy(), (0.3, 0.3), 0.12, 4)
    S.bake(0.5, 32)
    return {"Bed": S, "Coals": E}


def wanted(name):
    return not ONLY or any(name.startswith(o) for o in ONLY)


def out(name, S, **kw):
    kit.save(os.path.join(OUT, name + ".glb"), S if isinstance(S, dict) else {name: S}, RES, **kw)


HOUSES = {
    "house_round_a": lambda lod: round_house(3, 2.6, 1.85, lod, ((0.80, 0.80, 0.34, 0.30),), "poles", "hide", 1, 0.62),
    "house_round_b": lambda lod: round_house(8, 2.9, 1.95, lod, ((-0.86, 0.92, 0.46, 0.40), (1.9, 0.6, 0.4, 0.3)), "net", "mat", -1, 0.45),
    "house_round_c": lambda lod: round_house(14, 3.3, 2.05, lod, ((0.70, 1.0, 0.36, 0.34), (-1.6, 0.9, 0.5, 0.42)), "poles", "mat", 1, 0.22),
    "house_square": square_house,
    "house_long": long_house,
}

if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    os.makedirs(CACHE, exist_ok=True)
    for name, f in HOUSES.items():
        if wanted(name):
            out(name, f(0))
            out(name + "_far", f(1))
    pots = np.random.default_rng(101)
    made = {
        "jar_store_a": lambda: jar("store", pots, clay="red"), "jar_store_b": lambda: jar("store", pots, clay="brown"),
        "jar_medium_a": lambda: jar("medium", pots, clay="buff", sides=36), "jar_medium_b": lambda: jar("medium", pots, clay="black", sides=36),
        "pot_round": lambda: jar("pot", pots, clay="brown", sides=36),
    }
    for name, f in made.items():
        if wanted(name):
            S = f()
            S.bake(0.5, 32)
            out(name, S, lods=True)
    if wanted("bowls"):
        S = Shape()
        S.merge(jar("bowl", pots, clay="red", sides=30))
        S.merge(jar("bowl", pots, clay="black", sides=30), rot(1.0, 0.07) * 0.9, (0.01, 0.035, 0.0))
        S.merge(jar("bowl", pots, clay="buff", sides=30), rot(2.0), (0.31, 0, 0.12))
        S.bake(0.3, 28)
        out("bowls", S, lods=True)
    baskets = np.random.default_rng(103)
    for name, kind, size in (("basket_barley", "barley", (0.17, 0.27, 0.26)), ("basket_figs", "figs", (0.15, 0.225, 0.15)), ("basket_olives", "olives", (0.14, 0.20, 0.17)), ("basket_wool", "wool", (0.15, 0.24, 0.24))):
        if wanted(name):
            S = basket(kind, baskets, *size)
            S.bake(0.4, 28)
            out(name, S, lods=True)
    for i, k in enumerate("abc"):
        for lod in (0, 1):
            if wanted("thorn_fence_" + k):
                out("thorn_fence_" + k + ("_far" if lod else ""), thorn_fence(200 + i, lod))
            if wanted("stone_wall_" + k):
                out("stone_wall_" + k + ("_far" if lod else ""), dry_wall(210 + i, (3.0, 2.5, 2.0)[i], lod, (0.0, 0.0, 0.5)[i]))
    for name, f in (("wattle_fence", lambda lod: wattle_fence(5, lod)), ("raised_store", raised_store)):
        if wanted(name):
            out(name, f(0))
            out(name + "_far", f(1))
    for f in (loom, hide_frame, firewood, water_skin, tools, sheaves, drying_rack, work_mat, wooden_bowl, log_seat):
        if wanted(f.__name__):
            out(f.__name__, f(), lods=f in (log_seat, wooden_bowl))
    if wanted("quern"):
        out("quern", quern(), places={"Rubber": (0, 0.29, 0)})
    if wanted("hearth_bed"):
        out("hearth_bed", hearth_bed())
