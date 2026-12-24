"""Turns the "Elephant" sculpt by salgueiro.emilio (CC BY 4.0, sketchfab.com/3d-models/b0aa6d2278c94e29abe44e93d972f3da)
into a walking game animal: lighter mesh, dusty wrinkled skin, bones.

    python elephant_build.py elephant.glb out_folder scratch_folder [picture size, default 1024]
The African elephants of ancient Morocco were small: he is brought to 2.45 m, and the tusks are shortened a little.
"""
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import beast_kit as kit
from beast_kit import clouds, cracks, grain, smooth

SRC, OUT, TMP = sys.argv[1], sys.argv[2], sys.argv[3]
SIZE = int(sys.argv[4]) if len(sys.argv) > 4 else 1024
C = lambda *a: np.array(a, np.float32)

def mix(a, b, t):
    return a + (b - a) * np.asarray(t)[..., None]

# All places below are in the sculpt's own frame (metres, he looks along -y); turn() brings them to ours (+y).
def turn(p):
    return np.array(p, float) * [-1, -1, 1] + [0, 0.18, 0]

def bones():
    b = {"Hips": ((0, .75, 1.72), (0, .20, 1.72), None), "Chest": ((0, .20, 1.72), (0, -.40, 1.72), "Hips"),
         "Neck": ((0, -.42, 1.75), (0, -.80, 1.85), "Chest"), "Head": ((0, -.80, 1.85), (0, -1.38, 1.62), "Neck")}
    trunk = [(-1.45, 1.55), (-1.66, 1.22), (-1.68, .90), (-1.62, .62), (-1.53, .42), (-1.34, .33)]
    tail = [(1.11, 1.80), (1.20, 1.41), (1.155, 1.07), (1.125, .72)]
    for name, chain, parent in (("Trunk", trunk, "Head"), ("Tail", tail, "Hips")):
        for i in range(len(chain) - 1):
            b[name + str(i + 1)] = ((0, *chain[i]), (0, *chain[i + 1]), parent)
            parent = name + str(i + 1)
    # The frame is turned round, so his left is x > 0 here.
    for s, x in (("L", 1), ("R", -1)):
        b["Ear" + s] = ((x * .34, -.92, 1.95), (x * .58, -.74, 1.85), "Head")
        b["EarTip" + s] = ((x * .58, -.74, 1.85), (x * .80, -.56, 1.70), "Ear" + s)
        fore = [(.33, -.27, 1.70), (.32, -.30, 1.08), (.28, -.42, .56), (.26, -.46, .24), (.26, -.56, .03)]
        hind = [(.32, .80, 1.62), (.33, .62, 1.05), (.26, .86, .56), (.24, .83, .24), (.24, .72, .03)]
        for tag, chain, root in (("F", fore, "Chest"), ("B", hind, "Hips")):
            parent = root
            for i, n in enumerate(("Upper", "Lower", "Cannon", "Foot")):
                b[n + tag + s] = tuple(tuple(np.array(chain[i + k]) * [x, 1, 1]) for k in (0, 1)) + (parent,)
                parent = n + tag + s
    return {k: (tuple(turn(h)), tuple(turn(t)), p) for k, (h, t, p) in b.items()}

def paint(got):
    n, hit = got["hit"].shape[0], got["hit"]
    p, sky, edge, part = got["place"][hit], got["open"][hit], got["edge"][hit], np.rint(got["part"][hit]).astype(int)
    up = got["facing"][hit][:, 2]
    ax, y, z = np.abs(p[:, 0]), p[:, 1], p[:, 2]
    trunk = smooth(1.52, 1.66, y) * smooth(1.75, 1.45, z)
    ear = smooth(0.42, 0.55, ax) * smooth(0.55, 0.65, y) * smooth(1.25, 1.35, z)
    shake = np.stack([clouds(p + k, 0.10, 2) for k in (1.0, 5.0, 9.0)], -1) * 0.06
    # Skin folds run around legs and trunk and hang down on the flanks.
    wide = cracks((p + shake) * C(1, 1, 1.9), 0.085)
    small = cracks((p + shake * 0.5) * C(1, 1, 1.5), 0.030, 2)
    rings = cracks((p + shake * 0.3) * C(.35, .35, 3.0), 0.055, 3)
    fold = np.minimum(smooth(0, 0.45, wide) * 0.24 + 0.76, 1) * (0.72 + 0.28 * smooth(0, 0.4, small))
    fold = mix(fold[:, None], (0.62 + 0.38 * smooth(0, 0.4, rings))[:, None], np.clip(trunk + 0.4 * smooth(0.9, 0.5, z), 0, 1))[:, 0]
    fold = mix(fold[:, None], (0.86 + 0.14 * smooth(0, 0.4, small))[:, None], ear * 0.8)[:, 0]
    big, mid = clouds(p, 0.55, 3), clouds(p + 7, 0.12, 3)
    c = mix(C(.36, .325, .295), C(.45, .405, .36), smooth(0.35, 0.65, big))
    c = mix(c, C(.60, .46, .34), np.clip(0.75 * smooth(0.1, 0.9, up) * smooth(0.30, 0.62, mid) + 0.45 * smooth(0.55, 0.1, z) + 0.25 * smooth(0.5, 0.75, big), 0, 0.85))   # dust he threw on his back
    c = mix(c, C(.58, .43, .37), 0.45 * ear * smooth(0.45, 0.70, mid) + 0.30 * trunk * smooth(0.55, 0.75, mid))                                        # pale spots
    c *= (0.42 + 0.58 * fold)[:, None] * (0.45 + 0.55 * smooth(0.1, 0.9, sky))[:, None] * (0.8 + 0.4 * smooth(0.42, 0.58, edge))[:, None]
    c *= (0.90 + 0.2 * grain(p, 0.012))[:, None]
    height = smooth(0, 0.5, wide) * 0.75 + smooth(0, 0.45, small) * 1.0 + smooth(0, 0.4, rings) * trunk * 1.8
    rough = 0.86 - 0.1 * (1 - fold)
    tusk, eye = part == 1, part == 2
    streak = clouds(p * C(1, .2, .6), 0.02, 3)
    ivory = mix(C(.80, .71, .55), C(.52, .40, .26), smooth(0.35, 0.75, streak) * 0.6 + 0.4 * smooth(1.75, 1.6, y))
    for m, col, r in ((tusk, ivory * (0.6 + 0.4 * sky)[:, None], 0.42), (eye, C(.10, .055, .03) * np.ones((len(p), 1)), 0.10)):
        c, rough, height = np.where(m[:, None], col, c), np.where(m, r, rough), np.where(m, 0, height)
    from scipy.ndimage import distance_transform_edt
    near = distance_transform_edt(~hit, return_distances=False, return_indices=True)
    def back(a):
        full = np.zeros((n, n) + a.shape[1:], np.float32)
        full[hit] = a
        return full[near[0], near[1]]
    return back(c), kit.add_relief(got["relief"], back(height.astype(np.float32)), 0.55), np.dstack([back(sky), back(rough.astype(np.float32)), np.zeros((n, n))])

kit.clear()
bpy.ops.import_scene.gltf(filepath=SRC)
kinds = {"Object_2": 1, "Object_3": 2, "Object_4": 0, "Object_5": 0}
V, F, P = [], [], []
for o in list(bpy.data.objects):
    if o.type != "MESH": continue
    m = o.data
    m.transform(o.matrix_world)
    v = kit.co(o) / 290
    m.calc_loop_triangles()
    f = np.empty(len(m.loop_triangles) * 3, np.int32)
    m.loop_triangles.foreach_get("vertices", f)
    F.append(f.reshape(-1, 3) + sum(map(len, V)))
    V.append(v), P.append(np.full(len(v), kinds[o.name.split(".")[0]]))
kit.clear()
V, F, P = np.concatenate(V), np.concatenate(F), np.concatenate(P)
t = P == 1                       # tusks: a smaller, straighter animal than today's bush elephants
V[t, 1] = -1.46 + (V[t, 1] + 1.46) * 0.72
V[t, 0] *= 1 - 0.25 * np.clip((-V[t, 1] - 1.5) / 0.7, 0, 1)
V = turn(V)
high = kit.clean(kit.mesh("High", V, F, {"part": P}), 1e-4)
low = []
for k, count in {0: 15000, 1: 500, 2: 200}.items():
    f = F[P[F[:, 0]] == k]
    used, inv = np.unique(f, return_inverse=True)
    o = kit.clean(kit.mesh("p%d" % k, V[used], inv.reshape(-1, 3), {"part": np.full(len(used), k)}), 1e-4)
    if k == 0:
        whole = kit.co(o).copy()
        tri = np.array([p.vertices[:] for p in o.data.polygons])
    low.append(kit.thin(o, count))
body = kit.join(low, "Elephant")
v, part = kit.co(body), np.rint(kit.attribute(body, "part")).astype(int)
kit.unwrap(body, SIZE, 1 + 0.35 * smooth(0.8, 1.1, v[:, 1]))
got = kit.bake_places(body, high, SIZE, 0.03)
colour, relief, surface = paint(got)
kit.material(body, "elephant", TMP, colour, relief, surface)
B = bones()
names = list(B)
w = kit.heat(whole, tri, B, names, 9000)(v)
w[part > 0] = 0
w[part > 0, names.index("Head")] = 1
rig = kit.skeleton("Bones", B)
kit.bind(body, rig, names, w)
bpy.data.objects.remove(high)
print("triangles", sum(len(p.vertices) - 2 for p in body.data.polygons), "size", v.min(0).round(2), v.max(0).round(2))
kit.export(os.path.join(OUT, "elephant.glb"), [rig, body])
