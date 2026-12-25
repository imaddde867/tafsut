"""The giant, step 1 of 2: from the million-triangle sculpt to a body that can move.

Takes the weapon off his back, closes both hands around a shaft, places the joints and works out how
much every point follows every bone. Nothing is thinned out here.
    python giant_prep.py mino.npz out_folder
mino.npz holds the welded sculpt: V points, F triangles, l the number of the piece each point belongs to.
Minotaur sculpt: Gabor Kis-Juhasz, CC BY 4.0, https://sketchfab.com/3d-models/b7daaf8ad19045bb8f4faca4efd30841
"""
import os
import sys

import bpy
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components, dijkstra
from scipy.spatial import cKDTree

SRC, OUT = sys.argv[1], sys.argv[2]
os.makedirs(OUT, exist_ok=True)
SIZE = 2.75          # metres for the height of the sculpt with its weapon (0.885 of that is the horn tips)
MID = -0.018         # the body's middle in the sculpt's own numbers

# Pieces of the sculpt that are the weapon: head and shaft, tip, rings, rope, pins, wrapped cord.
WEAPON = [53, 230, 2, 3, 231, 232, 233, 45, 46, 56, 67, 71, 79, 81, 92, 94, 99, 104, 112, 113, 125, 129, 137, 140,
          145, 147, 157, 162, 166, 170, 183, 185, 201, 207, 213, 216, 219, 220, 221, 222, 223]
SKIN, HEAD, HORNS, PAULDRON, GREAVE = 0, 47, (43, 136), 4, 107
BAG, TABARD, SKIRT, WRAP, BRACER = 22, 42, 160, 1, (225, 227, 228, 235)

def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)

def turn(points, weight, centre, axis, angle):
    """Rotates points about an axis through centre, each by its own share of the angle."""
    axis = axis / np.linalg.norm(axis)
    q = points - centre
    a = (np.asarray(weight) * angle)[:, None]
    return centre + q * np.cos(a) + np.cross(axis, q) * np.sin(a) + axis * (q @ axis)[:, None] * (1 - np.cos(a))

d = np.load(SRC)
V, F, l = d["V"].astype(float), d["F"], d["l"]
low = V.min(0)
U = (V - low) / (V[:, 2].max() - low[2]) - [0.385 + MID, 0.24, 0]

# ---- Joints, read off front and side pictures. Blender axes: x his left, y backward, z up. ----
def both(x, y, z):
    return {"L": np.array([x, y, z]), "R": np.array([-x, y, z])}

J = {"Hips": np.array([0, 0.01, 0.353]), "Chest": np.array([0, 0.02, 0.47]), "Head": np.array([0, -0.025, 0.69])}
for name, side in (("UpperArm", both(0.153, 0.010, 0.625)), ("Forearm", both(0.243, 0.022, 0.475)),
                   ("Hand", both(0.291, -0.036, 0.388)), ("Thigh", both(0.066, 0.005, 0.345)),
                   ("Shin", both(0.066, -0.002, 0.185)), ("Foot", both(0.066, 0.018, 0.060))):
    for s in "LR":
        J[name + s] = side[s]

# ---- Close the hands ----
# Fingers are found by walking over the skin from the wrist: where the walked distance splits into
# separate islands, each island is a finger.
def close_hand(side, radius, tightness):
    global U
    s = 1.0 if side == "L" else -1.0
    ids = np.where((l == SKIN) & (s * U[:, 0] > 0.17) & (U[:, 2] < 0.44))[0]
    to = np.full(len(U), -1)
    to[ids] = np.arange(len(ids))
    f = to[F[(to[F] >= 0).all(1)]]
    P = U[ids].copy()
    e = np.r_[f[:, :2], f[:, 1:], f[:, [0, 2]]]
    w = np.linalg.norm(P[e[:, 0]] - P[e[:, 1]], axis=1)
    G = coo_matrix((np.r_[w, w], (np.r_[e[:, 0], e[:, 1]], np.r_[e[:, 1], e[:, 0]])), (len(P),) * 2).tocsr()
    D = dijkstra(G, indices=np.where(P[:, 2] > 0.425)[0], min_only=True)
    D[~np.isfinite(D)] = 0

    def islands(t):
        q = np.where(D > t)[0]
        k, c = connected_components(G[q][:, q], False)
        return [q[c == i] for i in range(k) if (c == i).sum() > 60]

    def line(island):   # middle line of a finger, and its tip
        t = D[island]
        cuts = np.linspace(t.min(), t.max() - 0.004, 9)
        mid = [P[island[(t >= a) & (t < a + 0.008)]].mean(0) for a in cuts]
        return np.array(mid)

    fingers = sorted(islands(0.372), key=lambda i: P[i][:, 1].mean())   # first finger is most forward (-y)
    assert len(fingers) == 4, len(fingers)
    thumb = min(islands(0.27), key=len)
    # Knuckles lie inside the hand, above the webs.
    knuckle = np.array([[-0.342, -0.123, 0.326], [-0.348, -0.100, 0.321], [-0.344, -0.076, 0.315], [-0.335, -0.052, 0.306]])
    knuckle[:, 0] *= -s
    lines = [np.vstack([knuckle[i], line(fingers[i])]) for i in range(4)]
    grip_axis = knuckle[0] - knuckle[3]
    grip_axis /= np.linalg.norm(grip_axis)          # along the shaft, toward the thumb side
    wrist = J["Hand" + side]
    along = knuckle.mean(0) - wrist
    along -= grip_axis * (along @ grip_axis)
    along /= np.linalg.norm(along)
    palm = np.cross(grip_axis, along)
    palm *= np.sign(palm[0] * -s)                   # the palms face the body
    bend = np.cross(along, palm)                    # turning about this takes the fingers toward the palm

    # Each point of the hand belongs to one finger, softly near the knuckles.
    owner = np.full(len(P), -1)
    for i, isl in enumerate(fingers):
        owner[isl] = i
    loose = (owner < 0) & (D > 0.20)
    owner[loose] = np.argmin(np.abs((P[loose] @ grip_axis)[:, None] - (knuckle @ grip_axis)[None]), axis=1)
    owner[np.isin(np.arange(len(P)), thumb)] = 9
    is_thumb = owner == 9
    # Ownership spreads a little over the skin, so the webs between fingers stretch instead of tearing.
    link = coo_matrix((np.ones(2 * len(e)), (np.r_[e[:, 0], e[:, 1]], np.r_[e[:, 1], e[:, 0]])), (len(P),) * 2).tocsr()
    link.data[:] = 1
    count = np.maximum(np.asarray(link.sum(1)).ravel(), 1)[:, None]
    alone = np.asarray(link.sum(1)) == 0
    def spread(x, times):
        for _ in range(times):
            x = np.where(alone, x, 0.5 * x + 0.5 * (link @ x) / count)
        return x
    own = np.zeros((len(P), 6))                     # four fingers, thumb, palm
    own[np.arange(len(P)), np.where(owner == 9, 4, np.where(owner < 0, 5, owner))] = 1
    own = spread(own, 26)
    new = P * own[:, 5:6]
    centres = []
    round_ = radius + 0.0105                        # shaft plus half a finger
    for i in range(4):
        c = lines[i]
        seg = np.r_[0, np.cumsum(np.linalg.norm(np.diff(c, axis=0), axis=1))]
        L = seg[-1]
        at = lambda t: np.array([np.interp(t * L, seg, c[:, k]) for k in range(3)])
        joints = [at(0), at(0.46), at(0.74), at(1.0)]
        # The angles that lay the three finger bones around a circle, less what the sculpt already bends.
        parts = [0.46 * L, 0.28 * L, 0.26 * L]
        want = [parts[0] / 2 / round_ + 0.16, (parts[0] + parts[1]) / 2 / round_, (parts[1] + parts[2]) / 2 / round_]
        dirs = [joints[k + 1] - joints[k] for k in range(3)]
        have = [np.arctan2(v @ palm, v @ along) for v in dirs]
        have = [have[0], have[1] - have[0], have[2] - have[1]]
        Q = P
        js = [j.copy() for j in joints]
        base = P
        for k in (2, 1, 0):                         # outermost joint first
            fwd = dirs[k] / np.linalg.norm(dirs[k])
            if k > 0:
                prev = dirs[k - 1] / np.linalg.norm(dirs[k - 1])
                fwd = (fwd + prev) / np.linalg.norm(fwd + prev)
            share = smooth(-0.0075, 0.0075, (base - joints[k]) @ fwd)
            ang = np.clip((want[k] - have[k]) * tightness, -0.3, 1.9)
            Q = turn(Q, share, joints[k], bend, ang)
            for n in range(k + 1, 4):
                js[n] = turn(js[n][None], [1.0], joints[k], bend, ang)[0]
        new += Q * own[:, i:i + 1]
        centres.append(js)
    # Middle of the circle the bent fingers make = middle of the shaft.
    ring = np.array(centres).reshape(-1, 3)
    a, b = ring @ along, ring @ palm
    sol = np.linalg.lstsq(np.c_[2 * a, 2 * b, np.ones(len(a))], a * a + b * b, rcond=None)[0]
    grip = along * sol[0] + palm * sol[1] + grip_axis * (ring @ grip_axis).mean()
    # Thumb: closes the other way round, over the first two fingers.
    c = line(thumb)
    base = c[0] + (c[0] - c[-1]) / np.linalg.norm(c[-1] - c[0]) * 0.030
    tip_dir = (c[-1] - c[0]) / np.linalg.norm(c[-1] - c[0])
    middle = c[3]
    new += P * own[:, 4:5]
    zone = is_thumb | ((D > 0.17) & (np.linalg.norm(np.cross(P - base, tip_dir), axis=1) < 0.017) & (P @ palm > base @ palm - 0.012))
    share0 = spread((zone * smooth(-0.004, 0.022, (P - base) @ tip_dir))[:, None], 26)[:, 0]
    share1 = spread((is_thumb * smooth(-0.006, 0.006, (P - middle) @ tip_dir))[:, None], 8)[:, 0]
    Q = turn(new, share1, middle, bend, -1.0 * tightness)
    Q = turn(Q, share0, base, bend, -0.45 * tightness)
    Q = turn(Q, share0, base, along, s * 0.10)
    # A light smoothing where the skin folded, blind to the parts that kept their shape.
    strain = np.zeros(len(P))
    moved = np.linalg.norm(Q[e[:, 0]] - Q[e[:, 1]], axis=1) / np.maximum(w, 1e-7)
    odd = np.maximum(moved, 1 / np.maximum(moved, 0.05)) - 1
    np.maximum.at(strain, e[:, 0], odd)
    np.maximum.at(strain, e[:, 1], odd)
    heal = spread(np.clip(strain - 0.8, 0, 1)[:, None], 4)
    for _ in range(9):
        Q = Q + np.clip(heal * 2, 0, 0.8) * ((link @ Q) / count - Q)
    new = Q
    U[ids] = new
    print(side, "grip", grip.round(3), "axis", grip_axis.round(3), "circle", np.sqrt(sol[2] + sol[0] ** 2 + sol[1] ** 2).round(4), "wanted", round(round_, 4))
    return grip, grip_axis, along, palm

GRIP = {}
for side in "RL":
    GRIP[side] = close_hand(side, 0.0150, 1.0)

# ---- How much every point follows every bone ----
mid = {"Hips": "Chest", "Chest": "Head"}
def ends():
    e = {"Hips": J["Chest"], "Chest": J["Head"], "Head": np.array([0, -0.10, 0.79])}
    for s in "LR":
        e.update({"UpperArm" + s: J["Forearm" + s], "Forearm" + s: J["Hand" + s], "Hand" + s: GRIP[s][0],
                  "Thigh" + s: J["Shin" + s], "Shin" + s: J["Foot" + s], "Foot" + s: J["Foot" + s] + [0, -0.10, -0.045]})
    return e
END = ends()
MAIN = list(END)

def mesh(name, v, f):
    m = bpy.data.meshes.new(name)
    m.from_pydata(v.tolist(), [], f.tolist())
    o = bpy.data.objects.new(name, m)
    bpy.context.scene.collection.objects.link(o)
    return o

bpy.ops.wm.read_factory_settings(use_empty=True)
pick = np.isin(l, (SKIN, HEAD))
f = F[pick[F[:, 0]]]
used, f = np.unique(f, return_inverse=True)
o = mesh("skin", U[used] * 10, f.reshape(-1, 3))
mod = o.modifiers.new("d", "DECIMATE")
mod.ratio = 0.06
bpy.context.view_layer.objects.active = o
o.select_set(True)
bpy.ops.object.modifier_apply(modifier="d")
arm = bpy.data.armatures.new("a")
ao = bpy.data.objects.new("a", arm)
bpy.context.scene.collection.objects.link(ao)
bpy.context.view_layer.objects.active = ao
bpy.ops.object.mode_set(mode="EDIT")
for b in MAIN:
    e = arm.edit_bones.new(b)
    e.head, e.tail = J[b] * 10, END[b] * 10
bpy.ops.object.mode_set(mode="OBJECT")
o.select_set(True)
ao.select_set(True)
bpy.context.view_layer.objects.active = ao
bpy.ops.object.parent_set(type="ARMATURE_AUTO")
names = [g.name for g in o.vertex_groups]
pv = np.array([v.co[:] for v in o.data.vertices]) / 10
pw = np.zeros((len(pv), len(MAIN)))
for v in o.data.vertices:
    for g in v.groups:
        pw[v.index, MAIN.index(names[g.group])] = g.weight
print("points with no bone:", (pw.sum(1) < 0.01).sum())
good = pw.sum(1) > 0.01
tree = cKDTree(pv[good])
dist, idx = tree.query(U, 6)
near = 1 / (dist + 0.002) ** 2
W = (pw[good][idx] * near[..., None]).sum(1)
W /= W.sum(1, keepdims=True)

BONES = MAIN + ["Mid" + b for b in ("Chest", "Head", "UpperArmL", "UpperArmR", "ForearmL", "ForearmR", "ThighL", "ThighR", "ShinL", "ShinR")] \
        + ["TwistL", "TwistR", "ClothF", "ClothF2", "ClothB", "ClothB2", "ClothL", "ClothR"]
W = np.hstack([W, np.zeros((len(W), len(BONES) - len(MAIN)))])
at = {b: i for i, b in enumerate(BONES)}
CENTRE = np.array([U[l == i].mean(0) for i in range(l.max() + 1)])

# Hands are one block each: a fist does not stretch.
for s in "LR":
    axis = J["Hand" + s] - J["Forearm" + s]
    t = ((U - J["Forearm" + s]) @ axis) / (axis @ axis)
    zone = (U[:, 0] * (1 if s == "L" else -1) > 0.19) & (U[:, 2] < 0.47)
    h = np.where(zone, smooth(0.90, 1.18, t), 0)[:, None]
    row = np.zeros(len(BONES))
    row[at["Hand" + s]] = 1
    W = W * (1 - h) + row * h
    W[~zone, at["Hand" + s]] = 0
    # The lower half of the forearm turns with the hand, more and more toward the wrist.
    share = smooth(0.25, 1.05, t)
    moved = W[:, at["Forearm" + s]] * share
    W[:, at["Forearm" + s]] -= moved
    W[:, at["Twist" + s]] += moved
W /= W.sum(1, keepdims=True)

# Helper bones that turn halfway sit where two bones meet, so elbows and shoulders keep their bulk.
for up, low_ in [("Hips", "Chest"), ("Chest", "Head")] + [p for s in "LR" for p in (("Chest", "UpperArm" + s), ("UpperArm" + s, "Forearm" + s), ("Hips", "Thigh" + s), ("Thigh" + s, "Shin" + s))]:
    a, b = W[:, at[up]].copy(), W[:, at[low_]].copy()
    h = 2 * np.minimum(a, b) * smooth(0.0, 0.3, a + b)
    W[:, at[up]] = a - h / 2
    W[:, at[low_]] = b - h / 2
    W[:, at["Mid" + low_]] += h

def only(points, **kw):
    W[points] = 0
    for b, v in kw.items():
        W[points, at[b]] = v

# Loose pieces: each chain link, buckle and stud moves as one stiff thing.
for i in range(l.max() + 1):
    m = l == i
    if i in WEAPON or i in (SKIN, HEAD, TABARD, SKIRT, BAG, GREAVE, 32, 31, WRAP, 173, 84, 16):
        continue
    W[m] = W[m].mean(0)
for i in HORNS:
    only(l == i, Head=1.0)
for i in np.where((CENTRE[:, 1] < -0.10) & (CENTRE[:, 2] > 0.64))[0]:      # nose ring
    only(l == i, Head=1.0)
only(l == PAULDRON, MidUpperArmR=1.0)
# The metal leg: thigh plate, shin and boot, each stiff, meeting in short soft bands.
m = np.where(l == GREAVE)[0]
z = U[m, 2]
W[m] = 0
knee, foot = smooth(0.17, 0.21, z), 1 - smooth(0.052, 0.074, z)
W[m, at["ThighL"]] = knee * (1 - foot)
W[m, at["ShinL"]] = (1 - knee) * (1 - foot)
W[m, at["FootL"]] = foot
# Cloth hangs from the belt on its own bones.
def hang(points, first, second=None, top=0.35, soft=0.05, fold=0.23, root="Hips"):
    z = U[points, 2]
    own = 1 - smooth(top - soft, top, z)
    W[points] *= 0
    W[points, at[root]] = 1 - own
    if second:
        lower = 1 - smooth(fold - 0.05, fold + 0.05, z)
        W[points, at[first]] = own * (1 - lower)
        W[points, at[second]] = own * lower
    else:
        W[points, at[first]] = own
t = l == TABARD
only(t, Hips=1.0)
hang(np.where(t & (U[:, 1] < -0.02) & (np.abs(U[:, 0]) < 0.075))[0], "ClothF", "ClothF2", 0.345, 0.05)
hang(np.where(t & (U[:, 1] > 0.045))[0], "ClothB", "ClothB2", 0.42, 0.05, 0.27)
hang(np.where(l == SKIRT)[0], "ClothL", None, 0.41, 0.06)
bag = np.isin(l, [i for i in range(len(CENTRE)) if CENTRE[i, 0] < -0.105 and 0.24 < CENTRE[i, 2] < 0.40 and i not in WEAPON and i not in BRACER and CENTRE[i, 0] > -0.2]) | (l == BAG)
hang(np.where(bag)[0], "ClothR", None, 0.42, 0.06)
W[W < 0.01] = 0
W /= W.sum(1, keepdims=True)

for k in J:
    J[k] = J[k] * SIZE
out = {"V": (U * SIZE).astype(np.float32), "F": F.astype(np.int32), "l": l.astype(np.int16), "W": W.astype(np.float32),
       "bones": np.array(BONES), "weapon": np.array(WEAPON), "size": SIZE}
for k, v in J.items():
    out["J_" + k] = v
for s in "LR":
    out["grip" + s] = np.array([GRIP[s][0] * SIZE, GRIP[s][1], GRIP[s][2], GRIP[s][3]])
np.savez(OUT + "/giant_prep.npz", **out)
for a, b in (("UpperArmL", "ForearmL"), ("ForearmL", "HandL"), ("ThighL", "ShinL"), ("ShinL", "FootL")):
    print(a, "length", round(float(np.linalg.norm(J[a] - J[b])), 3))
