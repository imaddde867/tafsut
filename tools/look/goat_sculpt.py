"""The goat's body, sculpted with numbers: rounded bones, muscles and fat melted into one skin.

Made from scratch for this game (no goat with a clean licence was good enough). Proportions follow small,
short-haired North African goats: about 0.68 m at the withers, scimitar horns, half-hanging ears.
    python goat_sculpt.py out.npz [cell size in metres, default 0.003]
Needs numpy and scikit-image. Axes: x right, y toward the head, z up. Writes V, F (triangles), part numbers.
"""
import sys

import numpy as np
from skimage.measure import marching_cubes

OUT = sys.argv[1]
CELL = float(sys.argv[2]) if len(sys.argv) > 2 else 0.003
LOW, HIGH = np.array([-0.012, -0.60, -0.010]), np.array([0.215, 0.80, 1.00])

axes = [np.arange(LOW[i], HIGH[i], CELL, dtype=np.float32) for i in range(3)]
SHAPE = tuple(len(a) for a in axes)

class Clay:
    """A field of distances to the skin. Only the half x > 0 is worked on, the other half mirrors it."""
    def __init__(self):
        self.d = np.full(SHAPE, 9.0, np.float32)
    def window(self, lo, hi, room):
        s = []
        for i in range(3):
            a = int(np.clip((lo[i] - room - LOW[i]) / CELL, 0, SHAPE[i] - 1))
            b = int(np.clip((hi[i] + room - LOW[i]) / CELL + 2, a + 1, SHAPE[i]))
            s.append(slice(a, b))
        P = np.stack(np.meshgrid(axes[0][s[0]], axes[1][s[1]], axes[2][s[2]], indexing="ij"), -1)
        return tuple(s), P
    def put(self, s, d, k, cut=False):
        a = self.d[s]
        if cut:
            h = np.clip(0.5 - 0.5 * (a + d) / k, 0, 1)
            self.d[s] = a * (1 - h) - d * h + k * h * (1 - h)
        else:
            h = np.clip(0.5 + 0.5 * (a - d) / k, 0, 1)
            self.d[s] = a * (1 - h) + d * h - k * h * (1 - h)
    def limb(self, *points, k=0.02, flat=None, squeeze=1.0, cut=False):
        """A chain of (x, y, z, radius). `squeeze` under 1 thins it along the direction `flat`."""
        p = np.array(points, np.float32)
        s, P = self.window(p[:, :3].min(0), p[:, :3].max(0), p[:, 3].max() * 1.2 + k * 2 + 0.01)
        chain = np.full(P.shape[:3], 9.0, np.float32)
        for a, b in zip(p[:-1], p[1:]):
            ab = b[:3] - a[:3]
            t = np.clip(((P - a[:3]) @ ab) / max(ab @ ab, 1e-9), 0, 1)
            q = P - a[:3] - t[..., None] * ab
            if flat is not None:
                f = np.array(flat, np.float32)
                f /= np.linalg.norm(f)
                q = q + f * ((q @ f) * (1 / squeeze - 1))[..., None]
            soft = t * t * (3 - 2 * t)
            d = np.linalg.norm(q, axis=-1) - (a[3] + (b[3] - a[3]) * soft)
            chain = np.minimum(chain, d * min(1.0, 0.5 + 0.5 * squeeze))
        self.put(s, chain, k, cut)
    def egg(self, c, r, k=0.02, tilt=0.0, cut=False, yaw=0.0):
        """An ellipsoid; `tilt` turns it about x (nose up), `yaw` about z."""
        c, r = np.array(c, np.float32), np.array(r, np.float32)
        s, P = self.window(c - r.max(), c + r.max(), k * 2 + 0.01)
        q = P - c
        if yaw:
            cy, sy = np.cos(yaw), np.sin(yaw)
            q = np.stack([q[..., 0] * cy + q[..., 1] * sy, -q[..., 0] * sy + q[..., 1] * cy, q[..., 2]], -1)
        if tilt:
            ct, st = np.cos(tilt), np.sin(tilt)
            q = np.stack([q[..., 0], q[..., 1] * ct + q[..., 2] * st, -q[..., 1] * st + q[..., 2] * ct], -1)
        n = np.linalg.norm(q / r, axis=-1)
        g = np.linalg.norm(q / (r * r), axis=-1)
        self.put(s, n * (n - 1) / np.maximum(g, 1e-6), k, cut)

def body():
    c = Clay()
    # Barrel: deep chest, belly hanging a little lower behind it, wider low than high.
    c.egg((0, 0.13, 0.500), (0.108, 0.235, 0.150), 0.03)
    c.egg((0.020, -0.03, 0.475), (0.122, 0.245, 0.140), 0.05)
    c.egg((0.022, -0.16, 0.482), (0.112, 0.170, 0.128), 0.05)
    c.egg((0, 0.262, 0.462), (0.070, 0.078, 0.100), 0.07)                      # breast
    # Back line: sharp withers, slight dip, hip bones, sloping rump.
    c.limb((0, 0.27, 0.648, 0.026), (0, 0.18, 0.658, 0.026), (0, 0.10, 0.642, 0.027), (0, 0.02, 0.630, 0.028), (0, -0.16, 0.630, 0.030), (0, -0.23, 0.633, 0.031), (0, -0.30, 0.628, 0.032), (0, -0.36, 0.611, 0.031), (0, -0.41, 0.585, 0.030), k=0.065)
    c.egg((0.060, -0.215, 0.622), (0.024, 0.040, 0.018), 0.055)                # hip bone
    c.egg((0.042, -0.405, 0.560), (0.022, 0.028, 0.022), 0.035)                # pin bone
    c.egg((0.126, -0.125, 0.592), (0.040, 0.060, 0.034), 0.07, cut=True)       # hollow of the flank
    # Hindquarters
    c.egg((0.066, -0.300, 0.530), (0.052, 0.115, 0.108), 0.045, tilt=-0.35)
    c.limb((0.078, -0.285, 0.52, 0.074), (0.088, -0.235, 0.405, 0.052), k=0.04, flat=(1, 0, 0), squeeze=0.72)
    c.limb((0.072, -0.385, 0.52, 0.044), (0.080, -0.345, 0.40, 0.034), (0.086, -0.335, 0.335, 0.020), k=0.04, flat=(1, 0, 0), squeeze=0.8)
    c.egg((0.094, -0.200, 0.408), (0.024, 0.030, 0.034), 0.03)                 # stifle
    c.limb((0.092, -0.225, 0.400, 0.042), (0.088, -0.290, 0.310, 0.0265), (0.084, -0.352, 0.225, 0.0165), k=0.025, flat=(1, 0, 0), squeeze=0.78)
    c.limb((0.087, -0.300, 0.370, 0.026), (0.086, -0.335, 0.290, 0.016), k=0.030, flat=(1, 0, 0), squeeze=0.7)   # calf
    c.limb((0.086, -0.330, 0.340, 0.012), (0.084, -0.379, 0.245, 0.0110), k=0.030)        # heel cord
    c.egg((0.084, -0.372, 0.236, ), (0.0165, 0.022, 0.026), 0.012)             # hock
    c.limb((0.084, -0.360, 0.220, 0.0170), (0.083, -0.347, 0.150, 0.0128), (0.082, -0.338, 0.095, 0.0135), k=0.010, flat=(1, 0, 0), squeeze=0.88)
    # Forequarters
    c.limb((0.052, 0.215, 0.630, 0.026), (0.074, 0.280, 0.490, 0.030), k=0.08, flat=(1, 0, 0), squeeze=0.6)     # shoulder blade
    c.egg((0.066, 0.285, 0.480), (0.020, 0.024, 0.040), 0.07)                 # point of the shoulder
    c.limb((0.070, 0.268, 0.480, 0.036), (0.081, 0.240, 0.405, 0.037), k=0.06, flat=(1, 0, 0), squeeze=0.75)
    c.egg((0.082, 0.225, 0.450), (0.030, 0.050, 0.060), 0.04)                  # triceps
    c.limb((0.084, 0.243, 0.400, 0.038), (0.080, 0.262, 0.320, 0.0245), (0.077, 0.272, 0.245, 0.0165), k=0.022, flat=(1, 0, 0), squeeze=0.85)
    c.egg((0.077, 0.277, 0.222), (0.0180, 0.0190, 0.027), 0.012)               # front knee
    c.limb((0.077, 0.274, 0.205, 0.0150), (0.077, 0.272, 0.140, 0.0118), (0.077, 0.273, 0.092, 0.0130), k=0.010)
    # Pasterns and dew claws; hooves are a piece of their own.
    for x, y in ((0.077, 0.273), (0.082, -0.338)):
        c.egg((x, y, 0.082), (0.0165, 0.0185, 0.020), 0.010)
        c.limb((x, y, 0.080, 0.0145), (x, y + 0.016, 0.040, 0.0150), k=0.008)
        for s in (-1, 1):
            c.egg((x + s * 0.0095, y - 0.0165, 0.070), (0.0055, 0.0055, 0.0085), 0.006)
    # Neck, flat from side to side, wide where it meets the shoulders.
    c.limb((0, 0.245, 0.565, 0.098), (0, 0.345, 0.655, 0.078), (0, 0.425, 0.750, 0.060), (0, 0.475, 0.815, 0.050), k=0.05, flat=(1, 0, 0), squeeze=0.70)
    c.limb((0.018, 0.330, 0.540, 0.030), (0.016, 0.425, 0.680, 0.024), (0.012, 0.500, 0.775, 0.020), k=0.03)     # windpipe side
    # Tail stump
    c.limb((0, -0.405, 0.598, 0.021), (0, -0.445, 0.628, 0.0165), (0, -0.470, 0.668, 0.0105), (0, -0.476, 0.695, 0.005), k=0.015, flat=(0, 0.5, 0.4), squeeze=0.6)
    head(c)
    return c

# The head is laid out in its own frame: u forward along the face, w up from the face, and placed by H().
ANGLE = np.radians(-37)
POLL = np.array([0, 0.505, 0.870])
def H(x, u, w, *r):
    ca, sa = np.cos(ANGLE), np.sin(ANGLE)
    return (x, POLL[1] + u * ca - w * sa, POLL[2] + u * sa + w * ca, *r)

def head(c):
    side = (1, 0, 0)
    c.egg(H(0, 0.030, -0.030), (0.043, 0.062, 0.050), 0.03, tilt=ANGLE)                               # brain case
    c.limb(H(0, 0.050, -0.026, 0.045), H(0, 0.125, -0.034, 0.0345), H(0, 0.200, -0.041, 0.0245), k=0.02, flat=side, squeeze=0.80)   # face
    c.limb(H(0, 0.045, 0.004, 0.022), H(0, 0.110, -0.006, 0.0170), H(0, 0.190, -0.0235, 0.0125), k=0.018)      # bridge of the nose
    c.limb(H(0.024, 0.045, -0.066, 0.026), H(0.018, 0.110, -0.066, 0.0170), H(0.008, 0.185, -0.0625, 0.0125), k=0.018)               # lower jaw
    c.egg(H(0.034, 0.030, -0.060), (0.0125, 0.034, 0.032), 0.018, tilt=ANGLE)                          # cheek muscle
    c.limb(H(0.0330, 0.070, -0.0420, 0.0080), H(0.027, 0.125, -0.0460, 0.0060), k=0.022)               # cheek bone
    c.egg(H(0, 0.205, -0.0420), (0.0235, 0.0230, 0.0270), 0.016, tilt=ANGLE)                           # muzzle
    c.egg(H(0.010, 0.215, -0.0480), (0.0140, 0.0160, 0.0130), 0.010, tilt=ANGLE)                       # upper lip
    c.egg(H(0, 0.196, -0.0650), (0.0130, 0.0170, 0.0090), 0.007, tilt=ANGLE)                           # chin
    # Mouth line: a thin cut running back along the side.
    c.limb(H(0.006, 0.234, -0.0585, 0.0022), H(0.021, 0.205, -0.0590, 0.0022), H(0.026, 0.165, -0.0570, 0.0020), H(0.027, 0.145, -0.0540, 0.0010), k=0.005, cut=True)
    # Nostril: a slanting comma.
    c.limb(H(0.0105, 0.2290, -0.0360, 0.0036), H(0.0170, 0.2220, -0.0300, 0.0030), H(0.0220, 0.2110, -0.0290, 0.0014), k=0.005, cut=True)
    # Eye: brow ridge, socket, lids. The eyeball itself is a separate piece.
    c.limb(H(0.033, 0.038, -0.0080, 0.0085), H(0.040, 0.064, -0.0110, 0.0085), H(0.034, 0.090, -0.0220, 0.0065), k=0.012)
    c.egg(EYE, (0.0165, 0.0175, 0.0125), 0.006, tilt=ANGLE, cut=True)
    c.limb(H(0.0420, 0.0460, -0.0230, 0.0034), H(0.0480, 0.0560, -0.0165, 0.0040), H(0.0480, 0.0700, -0.0160, 0.0040), H(0.0400, 0.0850, -0.0270, 0.0034), k=0.007)   # upper lid
    c.limb(H(0.0420, 0.0460, -0.0250, 0.0032), H(0.0450, 0.0580, -0.0375, 0.0036), H(0.0440, 0.0720, -0.0375, 0.0036), H(0.0400, 0.0850, -0.0290, 0.0032), k=0.008)   # lower lid
    # Horn buds
    c.limb(H(0.021, 0.018, 0.010, 0.0215), H(0.024, 0.010, 0.026, 0.0190), k=0.014)
    # Ear root
    c.limb(H(0.034, 0.000, -0.030, 0.0140), H(0.050, -0.007, -0.026, 0.0085), k=0.016)

EYE = H(0.0360, 0.0650, -0.0268)

def skin(c, name):
    """Skin of the clay, mirrored to both sides and joined exactly in the middle."""
    d = c.d
    # The first planes lie at x < 0: replace them by the mirrored ones, so the seam is smooth.
    zero = int(round(-LOW[0] / CELL))
    half = d[zero:]
    full = np.concatenate([half[:0:-1], half], 0)
    v, f, _, _ = marching_cubes(full, 0.0, spacing=(CELL,) * 3)
    v = v + np.array([-(half.shape[0] - 1) * CELL, LOW[1], LOW[2]])
    print(name, len(v), "points")
    return v, f

# Make the planes land exactly on x = 0.
axes[0] = (np.arange(SHAPE[0], dtype=np.float32) - round(-LOW[0] / CELL)) * CELL

def tube(path, radii, around=20, shape=None, ridges=None):
    """A closed tube along a path; `shape` stretches the section, `ridges` makes growth rings."""
    path, radii = np.array(path, float), np.array(radii, float)
    n = len(path)
    t = np.gradient(path, axis=0)
    t /= np.linalg.norm(t, axis=1)[:, None]
    ref = np.array([1.0, 0, 0])
    v = []
    for i in range(n):
        a = ref - t[i] * (ref @ t[i])
        a /= np.linalg.norm(a)
        b = np.cross(t[i], a)
        for j in range(around):
            w = 2 * np.pi * j / around
            sx, sy = shape[i] if shape is not None else (1, 1)
            v.append(path[i] + radii[i] * (a * np.cos(w) * sx + b * np.sin(w) * sy))
    f = []
    for i in range(n - 1):
        for j in range(around):
            k = (j + 1) % around
            p, q, r, s = i * around + j, i * around + k, (i + 1) * around + k, (i + 1) * around + j
            f += [(p, q, r), (p, r, s)]
    c0, c1 = len(v), len(v) + 1
    v += [path[0], path[-1]]
    for j in range(around):
        k = (j + 1) % around
        f += [(c0, k, j), (c1, (n - 1) * around + j, (n - 1) * around + k)]
    return np.array(v), np.array(f)

def bezier(p, n):
    p = np.array(p, float)
    t = np.linspace(0, 1, n)[:, None]
    while len(p) > 1 and p.ndim == 2:
        p = np.array([p[i] for i in range(len(p))])
        break
    from math import comb
    m = len(p) - 1
    return sum(comb(m, i) * (1 - t) ** (m - i) * t ** i * p[i] for i in range(m + 1))

def horn():
    n = 90
    path = bezier([H(0.022, 0.014, 0.018), H(0.030, 0.020, 0.090), H(0.044, -0.030, 0.165), H(0.066, -0.120, 0.185), H(0.082, -0.185, 0.135)], n)
    t = np.linspace(0, 1, n)
    r = 0.0195 * (1 - t) ** 0.75 + 0.0016
    ring = np.abs(np.sin(np.pi * 15 * t ** 0.85)) ** 0.7
    r = r * (1 + 0.075 * (ring - 0.5) * (1 - t) ** 0.6)
    shape = np.stack([0.72 + 0 * t, 1.12 - 0.1 * t], 1)       # flat from side to side, keeled in front
    return tube(path, r, 28, shape)

def ear():
    """A cupped leaf that stands out sideways and hangs a little."""
    n, m = 16, 7
    root, tip = np.array(H(0.046, -0.006, -0.026)), np.array([0.170, 0.478, 0.812])
    bend = np.array([0.118, 0.488, 0.872])
    line = bezier([root, bend, tip], n)
    v, f = [], []
    for side in (0, 1):
        for i in range(n):
            t = i / (n - 1)
            w = 0.0215 * np.sin(np.pi * min(t ** 0.9 * 0.84 + 0.16, 1.0)) ** 0.9 + 0.0008
            along = line[min(i + 1, n - 1)] - line[max(i - 1, 0)]
            along /= np.linalg.norm(along)
            out = np.array([0, 0.93, 0.36])                    # the open side looks forward
            across = np.cross(along, out)
            across /= np.linalg.norm(across)
            out = np.cross(across, along)
            for j in range(m):
                a = (j / (m - 1) - 0.5) * 2
                cup = (1 - np.sqrt(max(1 - (a * 0.92) ** 2, 0))) * w * (1.25 - 0.65 * t)
                p = line[i] + across * a * w + out * (cup - 0.35 * w)
                thick = 0.0016 * (1 - abs(a) ** 4) + 0.0004
                v.append(p + out * thick * (1 if side else -1))
        base = side * n * m
        for i in range(n - 1):
            for j in range(m - 1):
                a, b, c, d = base + i * m + j, base + i * m + j + 1, base + (i + 1) * m + j + 1, base + (i + 1) * m + j
                f += [(a, b, c), (a, c, d)] if side else [(a, c, b), (a, d, c)]
    edge = [i * m for i in range(n - 1)] + [(n - 1) * m + j for j in range(m)] + [i * m + m - 1 for i in range(n - 2, -1, -1)]
    for a, b in zip(edge[:-1], edge[1:]):
        f += [(a, b, b + n * m), (a, b + n * m, a + n * m)]
    return np.array(v), np.array(f)

def eyeball():
    n, m = 14, 20
    v = [(np.sin(np.pi * i / n) * np.cos(2 * np.pi * j / m), np.sin(np.pi * i / n) * np.sin(2 * np.pi * j / m), np.cos(np.pi * i / n)) for i in range(n + 1) for j in range(m)]
    f = [t for i in range(n) for j in range(m) for t in ((i * m + j, (i + 1) * m + j, (i + 1) * m + (j + 1) % m), (i * m + j, (i + 1) * m + (j + 1) % m, i * m + (j + 1) % m))]
    return np.array(v) * 0.0150 + np.array(EYE[:3]) + [-0.0005, 0, 0], np.array(f)

def hoof(x, y):
    """One half of a cloven hoof."""
    out = []
    for s in (-1, 1):
        ring = []
        for z, scale, shift in ((0.0, 1.0, 0.0), (0.004, 1.02, 0.0), (0.020, 0.90, -0.003), (0.036, 0.76, -0.007), (0.043, 0.60, -0.008)):
            for j in range(18):
                w = 2 * np.pi * j / 18
                yy = np.sin(w)
                xx = np.cos(w) * (1 - 0.35 * max(yy, 0) ** 1.6)
                if xx * s < 0: xx *= 0.55                      # flat on the inside of the cleft
                ring.append((x + s * 0.0088 + xx * 0.0100 * scale - s * 0.0016 * max(yy, 0), y + 0.022 + shift + yy * 0.0265 * scale - z * 0.22, z))
        n = 5
        f = [t for i in range(n - 1) for j in range(18) for t in ((i * 18 + j, i * 18 + (j + 1) % 18, (i + 1) * 18 + (j + 1) % 18), (i * 18 + j, (i + 1) * 18 + (j + 1) % 18, (i + 1) * 18 + j))]
        ring += [(x + s * 0.0088, y + 0.022, 0.0), (x + s * 0.0088, y + 0.012, 0.043)]
        f += [t for j in range(18) for t in ((90, (j + 1) % 18, j), (91, 72 + j, 72 + (j + 1) % 18))]
        out.append((np.array(ring), np.array(f)))
    return out

if __name__ == "__main__":
    V, F, P = [], [], []
    def add(v, f, part, mirror=False):
        n = sum(len(a) for a in V)
        V.append(v), F.append(f + n), P.append(np.full(len(v), part))
        if mirror:
            add(v * [-1, 1, 1], f[:, ::-1], part + 1)
    c = body()
    add(*skin(c, "body"), 0)
    add(*horn(), 1, True)
    add(*ear(), 3, True)
    add(*eyeball(), 5, True)
    for y, x, part in ((0.273, 0.077, 7), (-0.338, 0.082, 9)):
        for v, f in hoof(x, y):
            add(v, f, part, True)
    np.savez(OUT, V=np.concatenate(V).astype(np.float32), F=np.concatenate(F).astype(np.int32), part=np.concatenate(P).astype(np.int16),
             eye=np.array(EYE[:3]), poll=np.array(H(0, 0, 0)[:3]), muzzle=np.array(H(0, 0.23, -0.042)[:3]))
