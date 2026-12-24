"""The player's stand-in: a hooded figure in a heavy blue cloak, nobody in particular.

  python hero.py MAKEHUMAN_DATA DRESSED_DIR GAME_DIR [--no-skin]      (after: dress.py ... wanderer)

Bones carry the names scripts/characters/body_rig.gd poses. The cloak hangs on a grid of its own bones,
Cloak_<column>_<row>, which scripts/characters/cloak.gd moves as a small cloth.
"""
import os
import sys

import bpy
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bl
import finish
import hair as H
import looks
import mh
import skin

COLUMNS, ROWS = 13, 7

B = [("Hips", None, ["root", "spine05", "pelvis"]), ("Chest", "Hips", ["spine04", "spine03", "spine02", "spine01", "breast.L", "breast.R", "clavicle", "shoulder01", "neck01"]),
     ("Head", "Chest", ["neck02", "neck03", "head"])]
for S in "LR":
    B += [("UpperArm" + S, "Chest", ["upperarm01." + S, "upperarm02." + S]), ("Forearm" + S, "UpperArm" + S, ["lowerarm01." + S, "lowerarm02." + S]),
          ("Hand" + S, "Forearm" + S, ["wrist." + S, "metacarpal"]), ("Fingers" + S, "Hand" + S, ["finger2", "finger3", "finger4", "finger5"]),
          ("Thumb" + S, "Hand" + S, ["finger1"]), ("Thigh" + S, "Hips", ["upperleg01." + S, "upperleg02." + S]),
          ("Shin" + S, "Thigh" + S, ["lowerleg01." + S, "lowerleg02." + S]), ("Foot" + S, "Shin" + S, ["foot." + S, "toe"])]
B += [("Palm" + S, "Hand" + S, []) for S in "LR"]                # the middle of the closed fist: the hilt goes there
B += [(f"Cloak_{c}_{r}", "Chest", []) for c in range(COLUMNS) for r in range(ROWS)]
finish.BONES = B
finish.BONE_ID = {n: i for i, (n, _, _) in enumerate(B)}


def merge(b):
    out = np.zeros((len(b.v), len(B)))
    for name in b.names:
        k = name
        while True:
            hit = None
            for i, (n, _, src) in enumerate(B):
                for s in src:
                    if k == s or (k.startswith(s) and "." not in s and s not in ("root", "head") and (n[-1] not in "LR" or n in ("Hips", "Chest", "Head") or k.endswith("." + n[-1]))):
                        hit = i
            if hit is not None:
                break
            k = b.base.bones[k]["parent"]
        out[:, hit] += b.base.w[:, b.at[name]]
    # one soft bend at the waist instead of a hinge
    z = b.head[b.at["spine04"]][2]
    s = skin.sm(z - .10, z + .10, b.v[:, 2]) - skin.sm(z - .001, z + .001, b.v[:, 2]) * 0
    both = out[:, 0] + out[:, 1]
    out[:, 1], out[:, 0] = both * s, both * (1 - s)
    return out


finish.merge_weights = merge


def grid(m, c):
    """Where each cloak bone sits: averages of the cloth around it."""
    v, row, col = c["v"], m.cloak_row, m.cloak_col
    first = 7.0
    rows = np.linspace(first, row.max(), ROWS)
    P = np.zeros((COLUMNS, ROWS, 3))
    for i, share in enumerate(np.linspace(0, 1, COLUMNS)):
        for j, r in enumerate(rows):
            w = np.exp(-((col - share) / .022) ** 2 - ((row - r) / 1.6) ** 2)
            P[i, j] = (v * w[:, None]).sum(0) / w.sum()
    return P, rows


def cloak_weights(m, v, c, near):
    P, rows = grid(m, c)
    for i in range(COLUMNS):
        for j in range(ROWS):
            t = P[i, j + 1] if j < ROWS - 1 else 2 * P[i, j] - P[i, j - 1]
            m.extra_bones[f"Cloak_{i}_{j}"] = (P[i, j], P[i, j] + (t - P[i, j]) * .6)
    w = np.zeros((len(v), len(B)))
    x = m.cloak_col * (COLUMNS - 1)
    y = np.interp(m.cloak_row, rows, np.arange(ROWS))
    i0, j0 = np.minimum(x.astype(int), COLUMNS - 2), np.minimum(y.astype(int), ROWS - 2)
    fx, fy = skin.sm(0, 1, x - i0), skin.sm(0, 1, y - j0)
    fx, fy = .5 * (fx + x - i0), .5 * (fy + y - j0)
    first = finish.BONE_ID["Cloak_0_0"]
    k = np.arange(len(v))
    for a, wa in ((0, 1 - fx), (1, fx)):
        for b_, wb in ((0, 1 - fy), (1, fy)):
            w[k, first + (i0 + a) * ROWS + j0 + b_] += wa * wb
    top = skin.sm(rows[0] - .5, 1.5, m.cloak_row)[:, None]            # the yoke rides on the chest
    w *= 1 - top
    w[:, finish.BONE_ID["Chest"]] += top[:, 0]
    return w


def hood_weights(m, v, c, near):
    """The hood turns with the head, its lower part lies on the shoulders."""
    chin = m.b.world("jaw", True, m.M)[2]
    k = skin.sm(chin - .05, chin + .04, v[:, 2])
    w = np.zeros((len(v), len(B)))
    w[:, finish.BONE_ID["Head"]] = k
    w[:, finish.BONE_ID["Chest"]] = 1 - k
    return w


def tunic_weights(m, v, c, near):
    """Below the hips the skirt listens to both legs, more to the nearer one."""
    w = near.copy()
    I = finish.BONE_ID
    hip = m.b.world("upperleg01.L", M=m.M)[2]
    k = skin.sm(hip + .06, hip - .12, v[:, 2])
    side = skin.sm(-.11, .11, v[:, 0])
    legs = np.zeros_like(w)
    t = skin.sm(hip + .05, hip - .26, v[:, 2]) * .94
    legs[:, I["Hips"]] = 1 - t
    legs[:, I["ThighR"]] = t * side
    legs[:, I["ThighL"]] = t * (1 - side)
    return w * (1 - k)[:, None] + legs * k[:, None]


def wrap(m, name, faces, a, b, rows, bones, pitch=.052, thick=.0035, points=22, material="wool_hero_wraps", color=None):
    """A long strip of cloth wound around a limb from a to b."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    d = (b - a) / np.linalg.norm(b - a)
    L = np.linalg.norm(b - a)
    V, F, UV, C = [], [], [], []
    for j in range(rows + 1):
        s = j / rows * L
        ring, out = finish.slice_loop(m.v, faces, a + d * s, d, points, within=.12)
        q = (s / pitch + np.arange(points) / points) % 1
        lift = thick * (1.1 + 1.15 * q) * skin.sm(0, .012, s) ** .5
        V.append(ring + out * lift[:, None])
        light = .62 + .38 * skin.sm(.0, .22, q)
        C.append(np.stack([light, np.full(points, .25), .5 + .3 * np.sin(np.floor(s / pitch + np.arange(points) / points) * 2.4), np.zeros(points)], 1))
    n = points
    for j in range(rows):
        for i in range(n):
            t = (i + 1) % n
            F.append((j * n + i, j * n + t, (j + 1) * n + t, (j + 1) * n + i))
            r = .32 / n
            UV += [(i * r, j / rows * L + i * pitch / n), ((i + 1) * r, j / rows * L + (i + 1) * pitch / n), ((i + 1) * r, (j + 1) / rows * L + (i + 1) * pitch / n), (i * r, (j + 1) / rows * L + i * pitch / n)]
    V = np.concatenate(V)
    c = V[:n].mean(0)
    q = V[list(F[0])]
    if np.dot(np.cross(q[1] - q[0], q[2] - q[0]), q.mean(0) - c) < 0:
        F = [f[::-1] for f in F]
        UV = [x for i in range(0, len(UV), 4) for x in UV[i:i + 4][::-1]]
    w = m.near_weights(V, 8, .02)
    keep = [finish.BONE_ID[x] for x in bones]
    z = np.zeros_like(w)
    z[:, keep] = w[:, keep] + 1e-5
    m.add(name, V, F, UV, material, z / z.sum(1, keepdims=True), np.concatenate(C), uv2=np.full((len(UV), 2), .3))


def limb_faces(m, bones, least=.6):
    k = m.w[:, [finish.BONE_ID[x] for x in bones]].sum(1)
    return m.faces[(k[m.faces] > least).all(1)]


def shoes(m):
    for S in "LR":
        ank = m.b.world("foot." + S, M=m.M)
        f = limb_faces(m, ["Foot" + S, "Shin" + S], .5)
        f = f[m.v[f].mean(1)[:, 2] < ank[2] + .055]
        used, inv = np.unique(f, return_inverse=True)
        o = bl.mesh("shoe", m.v[used], inv.reshape(f.shape))
        import bmesh
        bm = bmesh.new()
        bm.from_mesh(o.data)
        bmesh.ops.holes_fill(bm, edges=[e for e in bm.edges if e.is_boundary], sides=0)
        bm.to_mesh(o.data)
        bm.free()
        for kind, k in (("DISPLACE", dict(strength=.0075, mid_level=0)), ("REMESH", dict(mode="VOXEL", voxel_size=.0075)), ("SMOOTH", dict(factor=.5, iterations=14)),
                        ("DECIMATE", dict(ratio=.22))):
            x = o.modifiers.new(kind, kind)
            for a, b in k.items():
                setattr(x, a, b)
            finish.apply(o)
        v = bl.coords(o)
        faces = [tuple(p.vertices) for p in o.data.polygons]
        bpy.data.objects.remove(o)
        low = m.v[used][:, 2].min()
        v[:, 2] = np.maximum(v[:, 2], low - .001)
        uv = [((v[i][0] + v[i][2]) * 3.5, v[i][1] * 3.5) for q in faces for i in q]
        n = np.repeat(np.array([[.105, .06, .035]]), len(v), 0) * (.7 + .3 * skin.sm(low, low + .05, v[:, 2]))[:, None]
        m.add("Shoe" + S, v, faces, uv, "leather", m.near_weights(v, 6, .015), n)
        # thongs over the instep
        toe = m.b.world("toe3-1." + S, M=m.M)
        fwd = toe - ank
        fwd[2] = 0
        L = np.linalg.norm(fwd)
        fwd /= L
        tri = np.array([(q[0], q[1], q[2], q[2]) if len(q) == 3 else q[:4] for q in faces])
        pile, W = H.Pile(), []
        for along, up_, tilt in ((.70, 0, .35), (.42, .0, .75), (.12, .02, 1.6)):
            nn = fwd + np.array([0, 0, tilt])
            nn /= np.linalg.norm(nn)
            loop, out = finish.slice_loop(v, tri, ank + fwd * L * along + [0, 0, up_ - .01], nn, 20, within=.10)
            if loop is None:
                continue
            a, b, uu = finish.ribbon(loop, out, .011, .003, up=nn)
            a[:, 2] = np.maximum(a[:, 2], low - .002)
            pile.add(a, b, uu, np.tile([.06, .034, .02], (len(a), 1)))
            W.append(m.near_weights(a, 6, .015))
        a, b, uu, cc, _ = pile.done()
        m.add("Thongs" + S, a, b, uu, "leather", np.concatenate(W), cc)
    m.sandals(sole=.011, color=(.055, .033, .02), straps=False)


def wraps(m):
    for S in "LR":
        ank, knee = m.b.world("foot." + S, M=m.M), m.b.world("lowerleg01." + S, M=m.M)
        wrap(m, "Wrap" + S, limb_faces(m, ["Foot" + S, "Shin" + S, "Thigh" + S], .5), ank + (knee - ank) * .03, ank + (knee - ank) * .86, 34, ["Shin" + S])
        el, wr = m.b.world("lowerarm01." + S, M=m.M), m.b.world("wrist." + S, M=m.M)
        wrap(m, "Cuff" + S, limb_faces(m, ["Forearm" + S, "UpperArm" + S, "Hand" + S], .5), wr + (el - wr) * .06, wr + (el - wr) * .72, 22, ["Forearm" + S], pitch=.034, thick=.003, points=16)


def sword(m):
    """A plain one-handed iron sword. Origin at the grip, blade along +y here, which is -z in the game."""
    def loft(sections):
        """sections: (y, half width z, half thickness x, shape power)"""
        n = 12
        v, f, uv = [], [], []
        for y, w, t, p in sections:
            for k in range(n):
                a = 2 * np.pi * k / n
                c, s = np.cos(a), np.sin(a)
                q = (abs(c) ** p + abs(s) ** p) ** (-1 / p)
                v.append((s * q * t, y, c * q * w))
        for i in range(len(sections) - 1):
            for k in range(n):
                f.append((i * n + k, i * n + (k + 1) % n, (i + 1) * n + (k + 1) % n, (i + 1) * n + k))
                uv += [(k / n * .6, sections[i][0] * 4), ((k + 1) / n * .6, sections[i][0] * 4), ((k + 1) / n * .6, sections[i + 1][0] * 4), (k / n * .6, sections[i + 1][0] * 4)]
        f += [tuple(range(n))[::-1], tuple(range((len(sections) - 1) * n, len(sections) * n))]
        uv += [(.1, .1)] * (2 * n)
        v = np.array(v)
        q = v[list(f[0])]
        if np.dot(np.cross(q[1] - q[0], q[2] - q[0]), q.mean(0) - [0, q[:, 1].mean(), 0]) < 0:
            f = [t[::-1] for t in f]
        return v, f, uv
    parts = []
    blade = [(.070, .0225, .0042, 1.15)] + [(y, w, t, 1.15) for y, w, t in ((.10, .0225, .0042), (.30, .0205, .0040), (.50, .0215, .0036), (.62, .0225, .0032), (.70, .0195, .0028), (.76, .0125, .0022), (.80, .0055, .0014), (.82, .0006, .0004))]
    parts.append((loft(blade), "iron", (1, 1, 1)))
    parts.append((loft([(.052, .010, .009, 2.4), (.055, .034, .011, 2.6), (.066, .037, .0115, 2.6), (.072, .026, .008, 2.4)]), "bronze", (1, 1, 1)))
    g = [(y, .0125 + .0022 * np.sin((y + .06) * 46) ** 2 + .001 * ((i % 2) * 2 - 1), .0095 + .0015 * np.sin((y + .06) * 46) ** 2 + .0008 * ((i % 2) * 2 - 1), 2.1) for i, y in enumerate(np.linspace(-.055, .053, 19))]
    parts.append((loft(g), "leather", (.09, .05, .03)))
    parts.append((loft([(-.058, .010, .009, 2), (-.062, .021, .014, 2.2), (-.076, .025, .016, 2.2), (-.088, .018, .012, 2.2), (-.092, .004, .003, 2)]), "bronze", (1, 1, 1)))
    objects = []
    for (v, f, uv), mat, color in parts:
        o = bl.mesh("Weapon", v, f, uv, m.material(mat))
        c = np.ones((len(v), 4), np.float32)
        c[:, :3] = color
        o.data.color_attributes.new("Color", "FLOAT_COLOR", "POINT").data.foreach_set("color", c.ravel())
        x = o.modifiers.new("e", "EDGE_SPLIT")
        x.split_angle = np.radians(38)
        finish.apply(o)
        objects.append(o)
    bpy.ops.object.select_all(action="DESELECT")
    for o in objects:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objects[0]
    bpy.ops.object.join()
    objects[0].name = "Weapon"
    m.loose.append(objects[0])


def hip(m):
    a, b = m.b.world("upperleg01.L", M=m.M), m.b.world("upperleg01.R", M=m.M)
    return (a + b) / 2 + [0, 0, .02]


looks.LOOK["wanderer"] = dict(seed=83, eye="eye_dark", influences=8, thin=.86,
    skin=dict(tone=(150, 108, 82), red=.4, age=30, hair=(24, 17, 13), beard=.25, stubble=.6, grime=.5),
    skin_size=1024, dark_face=.22,
    cover=lambda mm: ((mm[:, 1] < 55) & (mm[:, 2] > -60)) | ((mm[:, 2] < -140) & (mm[:, 2] > -955) & (np.abs(mm[:, 0]) < 200)),
    tips={"Hips": "spine04"},
    joints={"Hips": lambda m: hip(m), "Chest": lambda m: hip(m) + [0, 0, .08], "Head": lambda m: m.b.world("neck02", M=m.M)},
    cloth=dict(tunic=dict(wool="wool_hero_tunic", smooth=30, tris=5600, dust=.6, weights=tunic_weights),
               cloak=dict(wool="wool_hero_cloak", tris=9000, dust=.32, weights=cloak_weights),
               hood=dict(wool="wool_hero_cloak", tris=3400, dust=.1, weights=hood_weights)),
    extra=[looks.cloak_pin, lambda m: m.belt(color=(.10, .055, .03), knot=True, tail=.16), wraps, shoes, sword])

if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    base = mh.Base(args[0])
    m = finish.Maker(base, "wanderer", args[1], args[2])
    z = np.load(os.path.join(args[1], "wanderer_worn.npz"), allow_pickle=True)
    m.cloak_row, m.cloak_col = z["cloak/row"].astype(float), z["cloak/col"]
    m.body()
    if "--no-skin" not in sys.argv:
        m.paint()
    m.clothes()
    for step in m.look["extra"]:
        step(m)
    for S in "LR":
        g = looks.grip(m, S)
        m.extra_bones["Palm" + S] = (g, g + [0, .02, 0])
    m.export()
    b = m.b
    w = lambda n: b.world(n, M=m.M) + [0, 0, m.up]
    d = lambda p, q: round(float(np.linalg.norm(w(p) - w(q))), 3)
    h = hip(m) + [0, 0, m.up]
    print("hip_height", round(h[2], 3), "hip_width", round(abs(w("upperleg01.R")[0]), 3), "shoulder", (w("upperarm01.R") - h - [0, 0, .08]).round(3),
          "neck", (w("neck02") - h - [0, 0, .08]).round(3), "arm", d("upperarm01.R", "lowerarm01.R"), d("lowerarm01.R", "wrist.R"),
          "leg", d("upperleg01.R", "lowerleg01.R"), d("lowerleg01.R", "foot.R"), "ankle", round(w("foot.R")[2], 3), "hand", d("wrist.R", "finger3-1.R"))
