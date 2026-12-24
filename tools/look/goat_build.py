"""Turns the sculpted goat into a game animal: light mesh, painted coat, loose hair, bones.

    python goat_build.py goat.npz out_folder [white|dark|both] [picture size, default 2048]
Run goat_sculpt.py first. Needs Blender as a module, numpy, scipy, Pillow.
"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import beast_kit as kit
from beast_kit import clouds, grain, smooth, strands

SRC, OUT = sys.argv[1], sys.argv[2]
WHICH = sys.argv[3] if len(sys.argv) > 3 else "both"
SIZE = int(sys.argv[4]) if len(sys.argv) > 4 else 2048
TMP = os.path.dirname(os.path.abspath(SRC))
D = np.load(SRC)
V, F, PART = D["V"], D["F"], D["part"]
EYE, POLL = D["eye"], D["poll"]
rng = np.random.default_rng(7)

ANGLE = np.radians(-37)          # the same slope of the face as in goat_sculpt.py
def face(p):
    """Head coordinates: u toward the nose, w up from the face."""
    y, z = p[..., 1] - POLL[1], p[..., 2] - POLL[2]
    return y * np.cos(ANGLE) + z * np.sin(ANGLE), -y * np.sin(ANGLE) + z * np.cos(ANGLE)

def head_share(p):
    u, w = face(p)
    return smooth(-0.03, 0.02, u) * smooth(0.40, 0.50, p[..., 1]) * smooth(0.60, 0.68, p[..., 2])

# ---- Bones. Every leg has four parts, so hocks, knees and fetlocks can all bend. ----
BONES = {
    "Hips": ((0, -0.24, 0.575), (0, -0.06, 0.575), None),
    "Chest": ((0, -0.04, 0.575), (0, 0.20, 0.565), "Hips"),
    "Neck": ((0, 0.215, 0.580), (0, 0.375, 0.705), "Chest"),
    "Neck2": ((0, 0.375, 0.705), (0, 0.495, 0.850), "Neck"),
    "Head": ((0, 0.495, 0.850), (0, 0.650, 0.735), "Neck2"),
    "Jaw": ((0, 0.520, 0.800), (0, 0.640, 0.690), "Head"),
    "Tail": ((0, -0.400, 0.597), (0, -0.450, 0.634), "Hips"),
    "Tail2": ((0, -0.450, 0.634), (0, -0.476, 0.700), "Tail"),
}
for s, x in (("L", -1), ("R", 1)):   # his left is x < 0 when he looks along +y
    BONES["Ear" + s] = ((x * 0.044, 0.492, 0.846), (x * 0.165, 0.480, 0.815), "Head")
    BONES["Blade" + s] = ((x * 0.050, 0.205, 0.640), (x * 0.070, 0.290, 0.482), "Chest")
    fore = [(0.072, 0.292, 0.478), (0.083, 0.238, 0.405), (0.077, 0.277, 0.222), (0.077, 0.273, 0.085), (0.077, 0.310, 0.012)]
    hind = [(0.066, -0.310, 0.530), (0.092, -0.205, 0.408), (0.084, -0.372, 0.236), (0.082, -0.338, 0.085), (0.082, -0.300, 0.012)]
    for tag, chain, root in (("F", fore, "Blade" + s), ("B", hind, "Hips")):
        parent = root
        for i, n in enumerate(("Upper", "Lower", "Cannon", "Foot")):
            name = n + tag + s
            BONES[name] = (tuple(np.array(chain[i]) * [x, 1, 1]), tuple(np.array(chain[i + 1]) * [x, 1, 1]), parent)
            parent = name

HEAT = [b for b in BONES if b not in ("Jaw", "EarL", "EarR", "Hips", "Chest")] + ["Hips", "Chest"]
NAMES = list(BONES)

def weights(points, part, ask):
    w = np.zeros((len(points), len(NAMES)))
    w[:, [NAMES.index(b) for b in HEAT]] = ask(points)
    head = NAMES.index("Head")
    # The skull does not bend, and the lower jaw drops along the mouth.
    u, v = face(points)
    solid = smooth(0.005, 0.035, u) * smooth(0.45, 0.50, points[:, 1])
    solid = np.where((part >= 1) & (part <= 6), 1.0, solid)
    w *= 1 - solid[:, None]
    w[:, head] += solid
    jaw = solid * smooth(-0.0555, -0.0615, v) * smooth(0.06, 0.13, u) * (part == 0)
    w[:, NAMES.index("Jaw")] += jaw
    w[:, head] -= jaw
    for p, b in ((3, "EarR"), (4, "EarL")):
        m = part == p
        w[m] = 0
        t = smooth(0.046, 0.066, np.abs(points[m, 0]))
        w[m, NAMES.index(b)], w[m, head] = t, 1 - t
    for p, b in ((7, "FootFR"), (8, "FootFL"), (9, "FootBR"), (10, "FootBL")):
        w[part == p] = 0
        w[part == p, NAMES.index(b)] = 1
    return w

# ---- The lie of the hair ----
def lie(p, n):
    y, z, ax = p[..., 1], p[..., 2], np.abs(p[..., 0])
    leg = smooth(0.44, 0.34, z)[..., None]
    neck = (smooth(0.26, 0.38, y) * smooth(0.55, 0.66, z))[..., None]
    head = head_share(p)[..., None]
    d = np.zeros(p.shape) + [0, -1.0, -0.45]
    d[..., 0] += np.sign(p[..., 0]) * 0.1
    d = d * (1 - leg) + np.array([0, -0.18, -1.0]) * leg
    d = d * (1 - neck) + np.array([0, -0.62, -0.80]) * neck
    d = d * (1 - head) + np.array([0, -np.cos(ANGLE), -np.sin(ANGLE)]) * head
    ear = (smooth(0.052, 0.062, ax) * smooth(0.74, 0.77, z))[..., None]
    out = np.zeros(p.shape) + [0, -0.1, -0.3]
    out[..., 0] = np.sign(p[..., 0])
    d = d * (1 - ear) + out * ear
    d += (np.stack([clouds(p + k, 0.09, 2) for k in (3.0, 9.0, 15.0)], -1) - 0.5) * 0.7      # whorls
    d -= n * (d * n).sum(-1, keepdims=True)
    return d / (np.linalg.norm(d, axis=-1, keepdims=True) + 1e-6)

C = lambda *a: np.array(a, np.float32)
def mix(a, b, t):
    return a + (b - a) * np.asarray(t)[..., None]

def coat(p, kind):
    """Colour of the hair at a place in space (sRGB)."""
    y, z, ax = p[..., 1], p[..., 2], np.abs(p[..., 0])
    u, w = face(p)
    head = head_share(p)
    big, mid = clouds(p, 0.16, 3), clouds(p + 5, 0.045, 3)
    spine = smooth(0.030, 0.008, ax) * smooth(0.585, 0.62, z) * (1 - head)
    low = smooth(0.30, 0.10, z)
    stripe = head * smooth(0.007, 0.0, np.abs(ax - 0.0265 + (u - 0.09) * 0.10)) * smooth(-0.048, -0.030, w) * smooth(0.02, 0.05, u)
    muzzle = head * smooth(0.175, 0.205, u)
    ear = smooth(0.055, 0.075, ax) * smooth(0.74, 0.77, z)
    if kind == "white":
        c = mix(C(.80, .745, .655), C(.90, .865, .80), smooth(0.35, 0.65, big))
        c = mix(c, C(.66, .53, .39), 0.55 * smooth(0.50, 0.72, big) * smooth(0.40, 0.2, z) + 0.30 * low)
        c = mix(c, C(.60, .41, .26), np.clip(0.75 * head * smooth(0.52, 0.40, mid * 0.6 + big * 0.4) + 0.35 * ear, 0, 0.8))      # russet on the face
        c = mix(c, C(.70, .57, .43), 0.55 * spine)
        c = mix(c, C(.72, .62, .50), 0.6 * smooth(0.42, 0.34, z) * smooth(0.45, 0.6, mid))                                          # dusty belly
        c = mix(c, C(.50, .39, .33), 0.55 * muzzle)
    else:
        c = mix(C(.130, .108, .096), C(.225, .162, .118), smooth(0.40, 0.68, big))
        c = mix(c, C(.34, .225, .145), 0.6 * smooth(0.52, 0.72, mid) * smooth(0.45, 0.62, z) * (1 - head))                           # bleached by the sun
        c = mix(c, C(.50, .32, .185), np.clip(stripe * 0.9 + 0.55 * muzzle, 0, 1))
        c = mix(c, C(.44, .29, .18), 0.75 * low * smooth(0.0, 0.03, np.where(y > 0, y - 0.255, y + 0.36)))                           # tan shins
        c = mix(c, C(.40, .27, .18), 0.35 * ear)
    return c

def paint(got, kind):
    n = got["place"].shape[0]
    hit = got["hit"]
    p, nn = got["place"][hit], got["facing"][hit]
    nn /= np.linalg.norm(nn, axis=-1, keepdims=True) + 1e-6
    part, sky, edge = np.rint(got["part"][hit]).astype(int), got["open"][hit], got["edge"][hit]
    flow = lie(p, nn)
    head = head_share(p)
    fine = strands(p, flow, 0.0011, 0.014)
    lock = strands(p + (clouds(p, 0.02, 2)[..., None] - 0.5) * 0.004, flow, 0.0042, 0.045)
    tuft = strands(p + 3, flow, 0.013, 0.07, 9)
    c = coat(p, kind)
    lum = (0.72 + 0.56 * fine) * (0.80 + 0.40 * lock) * (0.90 + 0.2 * tuft)
    if kind == "white":
        c = c * (1 - (1 - np.clip(lum, 0.4, 1.12)) * 0.62)[:, None]
        c = mix(c, c * C(.88, .78, .66), smooth(0.5, 0.2, lock) * 0.45)                                # warm roots between the locks
    else:
        c = c * (0.35 + 0.75 * lum)[:, None] + (C(.10, .085, .075) * (smooth(0.62, 0.95, fine) * 0.55)[:, None])
    height = fine * 0.55 + lock * 0.9 + tuft * 0.8
    rough = 0.72 + 0.16 * (1 - fine)
    # Bare skin: nose, lips, rims of the eyes, inside of the ears.
    u, w = face(p)
    ax = np.abs(p[:, 0])
    skin = C(.20, .145, .135) if kind == "white" else C(.075, .06, .06)
    pores = clouds(p, 0.0016, 2)
    nose = head * smooth(0.212, 0.224, u + (clouds(p, 0.008, 2) - 0.5) * 0.01) * smooth(-0.060, -0.052, w)
    lips = head * smooth(0.0040, 0.0015, np.abs(w + 0.0585)) * smooth(0.14, 0.17, u)
    eye = np.linalg.norm(np.c_[(ax - EYE[0]) * 0.8, p[:, 1:] - EYE[1:]], axis=1)
    rim = smooth(0.0215, 0.0165, eye) * (part == 0) * head
    inner = np.where((part == 3) | (part == 4), smooth(0.25, 0.55, nn @ C(0, .93, .36)), 0) * smooth(0.035, 0.10, 0.17 - ax) * 0.75
    bare = np.clip(nose + lips * 0.8 + rim, 0, 1)
    c = mix(c, skin * (0.8 + 0.4 * pores)[:, None], bare)
    c = mix(c, C(.56, .36, .29) * (0.75 + 0.4 * fine)[:, None] if kind == "white" else C(.20, .13, .11) * (0.7 + 0.5 * fine)[:, None], inner)
    height = height * (1 - bare * 0.85) + pores * bare * 0.5
    rough = rough * (1 - bare) + (0.42 + 0.2 * pores) * bare
    # Horns: grey-brown, darker and cracked in the furrows, pale and worn at the tips.
    horn = (part == 1) | (part == 2)
    far = np.linalg.norm(p - POLL, axis=1)
    grainy = clouds(p * C(1, .35, .35), 0.006, 3)
    hc = mix(C(.27, .215, .165), C(.50, .42, .33), smooth(0.42, 0.62, edge) * 0.7 + 0.3 * smooth(0.4, 0.7, grainy))
    hc = mix(hc, C(.17, .14, .12), smooth(0.22, 0.33, far) * 0.75)
    hc *= (0.72 + 0.5 * grainy)[:, None] * (0.55 + 0.45 * smooth(0.02, 0.10, far))[:, None]
    # Hooves: dark horn, dust at the edge
    hoof = part >= 7
    fc = mix(C(.115, .095, .085), C(.42, .335, .25), smooth(0.020, 0.0, p[:, 2]) * 0.65 + 0.2 * grain(p, 0.003)) * (0.7 + 0.5 * grain(p * C(1, 1, 6), 0.012))[:, None]
    for m, col, r in ((horn, hc, 0.55), (hoof, fc, 0.66)):
        c = np.where(m[:, None], col, c)
        rough = np.where(m, r + 0.15 * grainy, rough)
        height = np.where(m, grainy * 1.3 + grain(p * C(1, 1, 3), 0.004) * 0.5, height)
    # Eyes: amber with the level slit of a goat.
    ball = (part == 5) | (part == 6)
    q = (p - EYE * np.stack([np.sign(p[:, 0]), np.ones(len(p)), np.ones(len(p))], 1)) / 0.0150
    slit = np.maximum(np.abs(q[:, 1] - 0.10) / 0.50, np.abs(q[:, 2]) / 0.17)
    iris = np.hypot(q[:, 1] - 0.10, q[:, 2])
    rays = grain(np.c_[np.arctan2(q[:, 2], q[:, 1]) * 9, iris * 2, p[:, 0] * 0], 0.5)
    ec = mix(C(.78, .55, .22), C(.50, .29, .10), smooth(0.25, 0.75, iris) * 0.8 + 0.35 * rays)
    ec = mix(ec, C(.06, .04, .03), smooth(0.70, 0.80, iris))
    ec = mix(ec, C(.012, .010, .012), smooth(1.10, 0.92, slit))
    c = np.where(ball[:, None], ec, c)
    rough, height = np.where(ball, 0.08, rough), np.where(ball, 0.0, height)
    c *= (0.62 + 0.38 * smooth(0.15, 0.85, sky))[:, None]
    # Back to pictures; empty points take the colour of the nearest painted one.
    from scipy.ndimage import distance_transform_edt
    near = distance_transform_edt(~hit, return_distances=False, return_indices=True)
    def back(a):
        full = np.zeros((n, n) + a.shape[1:], np.float32)
        full[hit] = a
        return full[near[0], near[1]]
    relief = kit.add_relief(got["relief"], back(height.astype(np.float32)), 1.25 * n / 2048 ** 1.0 * 1.0)
    return back(c), relief, np.dstack([back(sky), back(rough.astype(np.float32)), np.zeros((n, n))])

def loose_hair(kind, body, normals, ask):
    """Ribbons only where a short-haired goat is shaggy: beard, back line, breast, belly, haunches, tail."""
    y, z, ax = body[:, 1], body[:, 2], np.abs(body[:, 0])
    u, w = face(body)
    head = head_share(body)
    chin = head * (w < -0.058) * (u > 0.10) * (u < 0.185) * (ax < 0.016)
    spine = (ax < 0.020) * (normals[:, 2] > 0.6) * (y < 0.30) * (y > -0.40) * (z > 0.55)
    mane = (ax < 0.022) * (y > 0.25) * (y < 0.50) * (normals[:, 1] < -0.2) * (normals[:, 2] > 0) * (z > 0.6)
    breast = (y > 0.24) * (z > 0.36) * (z < 0.68) * (normals[:, 1] > 0.35) * (ax < 0.06) * (1 - head)
    belly = (z > 0.30) * (z < 0.42) * (normals[:, 2] < -0.45) * (y > -0.20) * (y < 0.24) * (ax < 0.10)
    haunch = (y < -0.36) * (z > 0.30) * (z < 0.62) * (normals[:, 1] < -0.45)
    tail = (y < -0.425) * (z > 0.61) * (ax < 0.04)
    elbow = (z > 0.28) * (z < 0.42) * (y > 0.16) * (y < 0.26) * (normals[:, 1] < -0.4)
    poll = head * (u < 0.05) * (w > -0.005) * (ax < 0.018)
    roots, norms, flows, lengths, widths = [], [], [], [], []
    def grow(mask, count, length, width, pull):
        chance = mask.astype(float)
        i = rng.choice(len(body), count, p=chance / chance.sum())
        roots.append(body[i])
        norms.append(normals[i])
        f = lie(body[i], normals[i])
        flows.append(f + np.array(pull) + rng.normal(0, 0.16, (count, 3)))
        lengths.append(length * rng.uniform(0.65, 1.25, count))
        widths.append(np.full(count, width))
    grow(chin, 60, 0.085, 0.017, (0, -0.35, -1.3))
    grow(spine, 420, 0.026, 0.014, (0, -0.3, 0.0))
    grow(mane, 200, 0.034, 0.017, (0, -0.2, 0.0))
    grow(breast, 60, 0.034, 0.011, (0, 0, -0.7))
    grow(belly, 300, 0.034, 0.014, (0, -0.2, -0.5))
    grow(haunch, 300, 0.034, 0.018, (0, -0.1, -0.7))
    grow(tail, 90, 0.050, 0.016, (0, -0.4, 0.3))
    grow(elbow, 70, 0.030, 0.016, (0, -0.3, -0.7))
    grow(poll, 50, 0.032, 0.015, (0, 0.9, 0.1))
    roots, norms, flows, lengths, widths = (np.concatenate(a) for a in (roots, norms, flows, lengths, widths))
    tint = coat(roots, kind) * rng.uniform(0.85, 1.1, (len(roots), 1))
    tint = np.clip(tint, 0, 1) ** 2.2                    # colours on points are linear
    o, r = kit.ribbons("Hair", roots, norms, flows, lengths, widths, rng, lift=0.34, segments=2, tint=tint)
    return o, ask(roots)[r]

def build(kind):
    kit.clear()
    high = kit.mesh("High", V, F, {"part": PART})
    low = []
    budget = {0: 9000, 1: 420, 2: 420, 3: 999, 4: 999, 5: 140, 6: 140, 7: 180, 8: 180, 9: 180, 10: 180}
    for k, count in budget.items():
        f = F[PART[F[:, 0]] == k]
        used, inv = np.unique(f, return_inverse=True)
        low.append(kit.thin(kit.mesh("p%d" % k, V[used], inv.reshape(-1, 3), {"part": np.full(len(used), k)}), count))
    body = kit.join(low, "Goat")
    v, part = kit.co(body), np.rint(kit.attribute(body, "part")).astype(int)
    importance = 1 + 0.6 * head_share(v)
    importance = np.where((part == 5) | (part == 6), 2.6, np.where(part >= 7, 1.1, np.where((part >= 1) & (part <= 4), 1.0, importance)))
    kit.unwrap(body, SIZE, importance)
    got = kit.bake_places(body, high, SIZE, 0.006)
    colour, relief, surface = paint(got, kind)
    name = "goat_" + kind
    kit.material(body, name, TMP, colour, relief, surface)
    skin = F[PART[F[:, 0]] == 0]
    ask = kit.heat(V[: skin.max() + 1], skin, BONES, HEAT)
    rig = kit.skeleton("Bones", BONES)
    kit.bind(body, rig, NAMES, weights(v, part, ask))
    hv = V[: skin.max() + 1]
    a, b, c = hv[skin[:, 0]], hv[skin[:, 1]], hv[skin[:, 2]]
    nor = np.zeros_like(hv)
    for k in range(3):
        np.add.at(nor, skin[:, k], np.cross(b - a, c - a))
    nor /= np.linalg.norm(nor, axis=1)[:, None] + 1e-9
    hair, w = loose_hair(kind, hv, nor, lambda q: weights(q, np.zeros(len(q), int), ask))
    kit.bind(hair, rig, NAMES, w)
    tuft = kit.tuft_picture((.80, .77, .74), (1, 1, 1), hairs=46, thick=2.4, shortest=0.3)
    kit.material(hair, name + "_hair", TMP, tuft, rough=0.8, alpha_cut=0.4, tint=True)
    print(kind, "triangles:", {o.name: sum(len(p.vertices) - 2 for p in o.data.polygons) for o in (body, hair)})
    import bpy
    bpy.data.objects.remove(high)
    kit.export(os.path.join(OUT, name + ".glb"), [rig, body, hair])

for kind in (("white", "dark") if WHICH == "both" else (WHICH,)):
    build(kind)
