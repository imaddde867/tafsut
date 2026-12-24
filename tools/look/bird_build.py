"""Birds built feather by feather, wings spread: black kite, crag martin, house sparrow. Made from scratch for this game.

    python bird_build.py out_folder scratch_folder [kite martin sparrow]
Sizes and wing shapes follow the real species. Every flight feather is a small bent blade, so the outline of
the spread wing is real shape and not a cut-out picture. Axes: x to the side, y toward the beak, z up.
"""
import os
import sys

import bpy
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import beast_kit as kit
from beast_kit import grain, smooth

OUT, TMP = sys.argv[1], sys.argv[2]
rng = np.random.default_rng(4)
C = lambda *a: np.array(a, float)
unit = lambda v: v / (np.linalg.norm(v) + 1e-9)

BIRDS = {
    # Lengths in metres. body: (y, half width, half height, middle z). primaries: lengths from the wingtip inward.
    "kite": dict(
        body=[(.262, .005, .006, .010), (.250, .016, .016, .014), (.225, .025, .026, .018), (.190, .029, .030, .016), (.150, .036, .037, .008),
              (.090, .052, .053, -.002), (.010, .056, .056, -.006), (-.070, .046, .044, -.004), (-.140, .031, .028, .000), (-.200, .018, .014, .003), (-.235, .006, .004, .004)],
        wing=[(.040, .085, .020), (.200, .050, .044), (.395, .140, .040), (.530, .115, .030)],
        primaries=[.26, .335, .375, .385, .365, .325, .285, .255, .235, .225], fan=(4, 78), secondaries=13, second=.205, blade=.040, notch=.55, arm=.105,
        tail=[.215, .222, .230, .240, .254, .272], spread=24, tail_blade=.062, tail_at=-.190, beak=(.035, .010, True),
        colours=dict(back=(.235, .165, .110), belly=(.47, .31, .20), head=(.50, .43, .35), cover=(.40, .285, .185), quill=(.15, .118, .096), pale=(.74, .66, .56), tail=(.42, .265, .160), beak=(.06, .055, .055)), window=.75),
    "martin": dict(        # Eurasian crag martin: lives in these mountains, plain brown
        body=[(.070, .002, .002, .002), (.064, .007, .006, .003), (.052, .0115, .0105, .004), (.036, .0130, .0125, .003), (.015, .0165, .0165, .000), (-.012, .0160, .0155, -.001), (-.038, .0105, .0095, .000), (-.058, .004, .003, .001)],
        wing=[(.013, .026, .006), (.040, .018, .010), (.072, .040, .009), (.094, .028, .007)],
        primaries=[.095, .098, .094, .086, .077, .068, .060, .053, .048], fan=(18, 72), secondaries=8, second=.042, blade=.0115, notch=.1, arm=.026,
        tail=[.050, .050, .051, .052, .053, .054], spread=15, tail_blade=.0115, tail_at=-.048, beak=(.005, .0022, False),
        colours=dict(back=(.33, .27, .22), belly=(.56, .47, .38), head=(.34, .28, .23), cover=(.33, .27, .22), quill=(.20, .165, .14), pale=(.38, .33, .28), tail=(.24, .20, .17), beak=(.05, .045, .04)), window=.2),
    "sparrow": dict(
        leg=(-.004, -.014, .030, .0009),
        body=[(.066, .003, .003, .004), (.060, .0085, .0085, .005), (.050, .0125, .0125, .006), (.036, .0130, .0135, .005), (.016, .0185, .0190, .000), (-.010, .0190, .0195, -.002), (-.036, .0125, .0115, .000), (-.056, .005, .004, .002)],
        wing=[(.014, .024, .007), (.036, .012, .012), (.062, .026, .011), (.078, .018, .009)],
        primaries=[.050, .056, .057, .055, .052, .048, .045, .042, .040], fan=(20, 74), secondaries=8, second=.040, blade=.0115, notch=.15, arm=.027,
        tail=[.054, .054, .054, .055, .056, .056], spread=10, tail_blade=.0095, tail_at=-.046, beak=(.010, .0052, False),
        colours=dict(back=(.42, .265, .15), belly=(.60, .54, .46), head=(.37, .29, .23), cover=(.43, .27, .15), quill=(.19, .145, .11), pale=(.45, .37, .28), tail=(.23, .175, .135), beak=(.16, .13, .10)), window=.1),
}

def pictures(size=1024):
    """One grey picture for all birds. Left half: a flight feather from quill (top) to tip. Right half: body plumage."""
    y, x = np.mgrid[0:size, 0:size] / size
    g = np.zeros((size, size))
    h = np.zeros((size, size))
    q = y[:, : size // 2]
    a = x[:, : size // 2] * 4 - 1                          # -1 to 1 across the feather
    barb = np.stack([a * 0 + 1, (q * 2.0 + np.abs(a) * 0.35) * 40, a * 1.3], -1)
    lines = grain(barb * [1, 3.2, 0.6], 1.0) * 0.6 + grain(barb * [1, .5, 0.4], 1.0) * 0.4
    split = smooth(0.80, 0.9, grain(barb * [1, .16, .1] + 5, 1.0)) * smooth(0.2, 0.9, np.abs(a))
    shaft = smooth(0.055, 0.02, np.abs(a))
    g[:, : size // 2] = np.clip(0.72 + 0.34 * lines - 0.30 * split, 0, 1.05) * (1 - 0.10 * smooth(0.55, 1, np.abs(a))) * (1 - shaft) + 0.60 * shaft
    h[:, : size // 2] = lines * 1.2 + shaft * 5
    # Small feathers like roof tiles, the picture repeats.
    u, v = (x[:, size // 2:] - 0.5) * 2, y[:, size // 2:]
    n, m = 26, 30
    tone, rise = np.full(u.shape, 0.6), np.zeros(u.shape)
    for row in range(m + 3, -3, -1):                       # further back first: a feather covers the root of the one behind it
        if True:
            cu = u * n + 0.5 * (row % 2)
            col = np.floor(cu)
            du = (cu - col - 0.5) * 2
            dv = v * m - row
            inside = (dv > -0.2) & (dv < 2.1 - 1.0 * du ** 2 * 0.9)
            r = kit._hash(np.stack([col % n, col * 0 + row % m, col * 0 + 3], -1))
            tip = (2.1 - 0.9 * du ** 2 - dv)
            fine = grain(np.stack([cu * 9 + du * dv * 2, dv * 1.4 + row * 7, col * 3], -1), 1.0)
            t = 0.70 + 0.16 * r + 0.24 * fine - 0.08 * smooth(1.0, 0.0, dv) + 0.07 * smooth(0.45, 0.05, tip) - 0.10 * smooth(0.06, 0.0, np.abs(du))
            tone, rise = np.where(inside, t, tone), np.where(inside, dv * 0.8 + fine * 1.6, rise)
    g[:, size // 2:], h[:, size // 2:] = np.clip(tone, 0, 1.05), rise
    relief = kit.add_relief(np.zeros((size, size, 3)) + [.5, .5, 1], h, 0.45)
    return np.repeat(g[..., None], 3, 2), relief

class Bird:
    def __init__(self):
        self.v, self.f, self.uv, self.c, self.w = [], [], [], [], []
    def add(self, points, faces, uvs, colours, bones):
        n = len(self.v)
        self.v += [np.array(p, float) for p in points]
        self.f += [[i + n for i in f] for f in faces]
        self.uv += list(uvs)
        self.c += [np.clip(np.array(c, float), 0, 1) for c in colours]
        self.w += bones

    def feather(self, root, direction, up, length, width, c0, c1, bones, notch=0.0, curve=0.0, inner=1.0, blunt=0.0):
        """A blade: narrow at the quill, widest past the middle, rounded tip; `notch` makes the long fingers of a
        soaring bird. `inner` = side of the broad vane, which is toward the body."""
        d = unit(np.array(direction, float))
        side = unit(np.cross(d, up)) * inner
        up = np.cross(d, side) * -inner
        ts = [0, .12, .30, .48, .62, .76, .88, .96, 1.0]
        ws = [.30, .72, .95, 1.0, 1.0 - .42 * notch, .92 - .45 * notch, .72 - .30 * notch, .42 - .15 * notch, .06]
        ws = [w + (1.0 - w) * blunt * f for w, f in zip(ws, [0, 0, 0, 0, 1, 1, 1, .85, .75])]
        p, uv, c, b = [], [], [], []
        at = np.array(root, float)
        for i, (t, w) in enumerate(zip(ts, ws)):
            if i:
                at = at + (d + up * (curve * t) ) * length * (t - ts[i - 1])
            lead, trail = width * w * (.34 if notch < .9 else .3), width * w * .66
            tint = c0 + (c1 - c0) * smooth(0.0, 0.8, t)
            for s, k, dz in ((-lead, 0.33 - .33 * w, -.10), (0, .33, .06), (trail, .33 + .67 * w, -.10)):
                p.append(at + side * s + up * dz * width * w)
                uv.append((0.004 + 0.492 * k, t * .98 + .01))
                c.append(tint * (0.93 + 0.12 * (k > .3)))
                b.append(bones)
        f = [[i * 3 + j, i * 3 + j + 1, i * 3 + j + 4, i * 3 + j + 3] for i in range(len(ts) - 1) for j in (0, 1)]
        self.add(p, f if inner > 0 else [q[::-1] for q in f], uv, c, b)

def build(kind, look):
    s = BIRDS[kind]
    col = {k: C(*v) for k, v in s["colours"].items()}
    kit.clear()
    b = Bird()
    scale = s["body"][0][0]
    # Body
    around = 16
    ys = np.linspace(s["body"][0][0], s["body"][-1][0], 22)
    prof = np.array(s["body"])[::-1]
    p, uv, c = [], [], []
    for i, y in enumerate(ys):
        rx, rz, mz = (np.interp(y, prof[:, 0], prof[:, k]) for k in (1, 2, 3))
        for j in range(around + 1):
            a = 2 * np.pi * j / around
            top = -np.cos(a)
            p.append((np.sin(a) * rx, y, mz + top * rz))
            uv.append((0.502 + 0.494 * (j / around), (i / 21) * 1.0))
            t = col["belly"] + (col["back"] - col["belly"]) * smooth(-0.25, 0.35, top)
            t = t + (col["head"] - t) * smooth(0.55, 0.72, y / scale)
            if kind == "sparrow":                          # black bib, chestnut stripe behind the eye, grey crown
                t = t + (C(.07, .06, .055) - t) * smooth(.62, .70, y / scale) * smooth(-.35, -.6, top)
                t = t + (C(.46, .24, .12) - t) * smooth(.40, .55, y / scale) * smooth(.95, .75, y / scale) * smooth(.75, .5, abs(top - .35) * 2)
            if kind == "kite":                             # dark patch behind the eye, streaked breast
                t = t * (1 - .45 * smooth(.72, .80, y / scale) * smooth(.95, .88, y / scale) * smooth(.45, .1, abs(top - .1)))
            c.append(t * (0.86 + .14 * smooth(-1, .5, top)))
    f = [[i * (around + 1) + j, i * (around + 1) + j + 1, (i + 1) * (around + 1) + j + 1, (i + 1) * (around + 1) + j] for i in range(21) for j in range(around)]
    b.add(p, f, uv, c, [{"Head": float(smooth(.48, .72, q[1] / scale)), "Hips": 1 - float(smooth(.48, .72, q[1] / scale))} for q in p])
    # Beak and eyes
    long, thick, hook = s["beak"]
    tip = C(0, s["body"][1][0], s["body"][1][3])
    p, c = [], []
    for i, t in enumerate(np.linspace(0, 1, 6)):
        for j in range(8):
            a = 2 * np.pi * j / 8
            r = thick * (1 - t) ** .7 + 1e-4
            p.append(tip + [np.sin(a) * r * .8, t * long * (1 - (.18 * t if hook else 0)), np.cos(a) * r - (thick * 1.5 * t ** 2.4 if hook else thick * .3 * t)])
            c.append(col["beak"] if not (hook and i == 0) else C(.55, .43, .10))
    f = [[i * 8 + j, i * 8 + (j + 1) % 8, (i + 1) * 8 + (j + 1) % 8, (i + 1) * 8 + j] for i in range(5) for j in range(8)]
    b.add(p, [q[::-1] for q in f], [(.25, .5)] * len(p), c, [{"Head": 1.0}] * len(p))
    e = np.array(s["body"][2])
    for sx in (-1, 1):
        r = e[1] * .24
        centre = C(sx * e[1] * .86, e[0] + r * .2, e[3] + e[2] * .30)
        p = [centre + r * C(np.sin(u) * np.cos(w), np.sin(u) * np.sin(w), np.cos(u)) for u in np.linspace(0, np.pi, 6) for w in np.linspace(0, 2 * np.pi, 8, endpoint=False)]
        f = [[i * 8 + j, (i + 1) * 8 + j, (i + 1) * 8 + (j + 1) % 8, i * 8 + (j + 1) % 8] for i in range(5) for j in range(8)]
        b.add(p, f, [(.25, .5)] * len(p), [C(.02, .015, .01)] * len(p), [{"Head": 1.0}] * len(p))
    # Tail: outer feathers under the inner ones; the kite's outer ones are longest, which makes the fork.
    n = len(s["tail"])
    for i, long in reversed(list(enumerate(s["tail"]))):
        for sx in (-1, 1):
            a = np.radians(s["spread"] * (i + .35) / n)
            root = C(sx * (i + .4) * s["tail_blade"] * .13, s["tail_at"], .002 - i * s["tail_blade"] * .012 + (s["tail_blade"] * .01 if sx > 0 else 0))
            b.feather(root, (sx * np.sin(a), -np.cos(a), -.02), (0, 0, 1), long, s["tail_blade"], col["tail"], col["tail"] * .72, {"Tail": 1.0}, curve=-.04, inner=-sx, blunt=.9)
    # Wings
    W = np.array(s["wing"], float)
    for side, sx in (("R", 1), ("L", -1)):
        m = C(sx, 1, 1)
        w = W * m
        n = len(s["primaries"])
        for i, long in enumerate(s["primaries"]):          # 0 is the outermost
            t = 1 - i / (n - 1)
            a = np.radians(s["fan"][0] + (s["fan"][1] - s["fan"][0]) * (i / (n - 1)) ** .85)
            root = w[2] + (w[3] - w[2]) * t + C(0, -.0, -i * s["blade"] * .012)
            base = col["quill"] + (col["pale"] - col["quill"]) * s["window"] * smooth(-.1, .5, i / (n - 1)) * smooth(1.25, .8, i / (n - 1))
            b.feather(root, (sx * np.cos(a), -np.sin(a), .03 * t), (0, 0, 1), long, s["blade"] * (1.05 if i else .85), base, col["quill"], {"Hand" + side: 1.0},
                      notch=s["notch"] * smooth(.65, .2, i / (n - 1)), curve=.10 * t, inner=sx)
            tint = col["cover"] * .62 + col["quill"] * .3
            b.feather(root + C(0, 0, s["blade"] * .14), (sx * np.cos(a), -np.sin(a), 0), (0, 0, 1), long * .40, s["blade"] * 1.0, tint, tint * .8, {"Hand" + side: 1.0}, curve=-.05, inner=sx)
        n = s["secondaries"]
        for i in range(n):
            t = (i + .5) / n                                # from the wrist to the body
            root = w[2] + (w[1] - w[2]) * min(t / .72, 1) if t < .72 else w[1] + (w[0] - w[1]) * (t - .72) / .28 * .9
            root = root + C(0, 0, -.012 * s["blade"] * (10 + i))
            a = np.radians(s["fan"][1] + (98 - s["fan"][1]) * min(t * 1.6, 1))
            long = s["second"] * (1.08 - .16 * t + .05 * rng.normal())
            on = {"Fore" + side: 1.0} if t < .60 else {"Fore" + side: .45, "Arm" + side: .55} if t < .74 else {"Arm" + side: .75, "Hips": .25}
            if t < .1: on = {"Fore" + side: .6, "Hand" + side: .4}
            b.feather(root, (sx * np.cos(a), -np.sin(a), -.03), (0, 0, 1), long, s["blade"] * 1.12, col["quill"] * 1.1, col["quill"] * .95, on, curve=-.10, inner=sx)
            for over, share in ((1, .62), (-1, .55)):      # a row of shorter feathers over and under their roots
                tint = col["cover"] * (.80 + .1 * rng.random()) if over > 0 else col["cover"] * .7
                b.feather(root + C(0, 0, over * s["blade"] * .16), (sx * np.cos(a), -np.sin(a), -.05 * over), (0, 0, 1), long * share, s["blade"] * 1.15, tint, tint * .85, on, curve=-.12 * over, inner=sx)
        # The arm with its small feathers: an airfoil that thins out over the flight feathers.
        path = np.concatenate([[C(0, W[0][1] - .1 * s["arm"], W[0][2] * .8)], W, [W[3] + (W[3] - W[2]) * .55 + C(0, -.35 * s["arm"], 0)]])
        chord = np.array([1.25, 1.35, 1.35, 1.15, .75, .12]) * s["arm"]
        thick = np.array([.20, .19, .16, .13, .08, .02]) * s["arm"]
        front = np.array([.28, .24, .16, .16, .12, .02]) * s["arm"]
        owner = [("Hips", 1.0), ("Arm" + side, .7), ("Fore" + side, .5), ("Hand" + side, .5), ("Hand" + side, 1.0), ("Hand" + side, 1.0)]
        before = ["Hips", "Hips", "Arm" + side, "Fore" + side, "Hand" + side, "Hand" + side]
        cut = [(0.0, 0.0), (.05, .55), (.18, .95), (.42, .80), (.72, .42), (1.0, .06), (.78, -.18), (.45, -.42), (.18, -.55), (.05, -.38)]
        rows, k = 31, len(cut)
        p, uv, c, bo = [], [], [], []
        for i in range(rows):
            q = i / (rows - 1) * (len(path) - 1)
            i0 = min(int(q), len(path) - 2)
            t = q - i0
            soft = smooth(0, 1, t) * .5 + t * .5
            ip = lambda a: a[i0] + (a[i0 + 1] - a[i0]) * soft
            around4 = [path[max(i0 - 1, 0)], path[i0], path[i0 + 1], path[min(i0 + 2, len(path) - 1)]]
            bent = .5 * (2 * around4[1] + (around4[2] - around4[0]) * t + (2 * around4[0] - 5 * around4[1] + 4 * around4[2] - around4[3]) * t * t + (3 * around4[1] - around4[0] - 3 * around4[2] + around4[3]) * t ** 3)
            at, ch, th, fr = bent, ip(chord), ip(thick), ip(front)
            for j in range(k + 1):
                cy, cz = cut[j % k]
                p.append((at + C(0, fr - cy * ch, cz * th)) * m)
                uv.append((0.502 + .494 * (q / (len(path) - 1)), (j / k)))
                over = j <= 5
                t2 = col["cover"] * (1.0 - .25 * (cy < .2)) if over else col["cover"] * .9 + col["pale"] * .12
                t2 = t2 + (col["quill"] * 1.25 - t2) * smooth(.55, .95, q / (len(path) - 1))
                c.append(t2)
                h = {}
                h[owner[i0][0]] = h.get(owner[i0][0], 0) + owner[i0][1] * (1 - soft)
                h[before[i0]] = h.get(before[i0], 0) + (1 - owner[i0][1]) * (1 - soft)
                h[owner[i0 + 1][0]] = h.get(owner[i0 + 1][0], 0) + owner[i0 + 1][1] * soft
                h[before[i0 + 1]] = h.get(before[i0 + 1], 0) + (1 - owner[i0 + 1][1]) * soft
                bo.append(h)
        f = [[i * (k + 1) + j, i * (k + 1) + j + 1, (i + 1) * (k + 1) + j + 1, (i + 1) * (k + 1) + j] for i in range(rows - 1) for j in range(k)]
        b.add(p, [q[::-1] for q in f] if sx > 0 else f, uv, c, bo)
    if "leg" in s:                                      # two thin legs with three toes
        y0, z0, long, r = s["leg"]
        # Closed wings, only shown while the bird stands: long feathers along the flank, shorter ones over them.
        for sx in (-1, 1):
            for row, (n, tint, first, last, wide_f) in enumerate(((7, "quill", .064, .036, .0105), (6, "cover", .034, .026, .0115), (5, "cover", .020, .016, .0110))):
                for i in range(n):
                    t = i / (n - 1)
                    root = C(sx * (.0150 + .0026 * row + .0022 * np.sin(np.pi * t)), .026 - .008 * row * 0 - .012 * t, .0125 - .017 * t)
                    c0 = col[tint] * (1.25 if row == 0 else .92 + .12 * rng.random())
                    b.feather(root, (-sx * (.06 + .10 * (1 - t)), -1, .06 + .10 * t), (sx, .1, .35 - .5 * t), first + (last - first) * t, wide_f, c0, c0 * (1.45 if row == 0 else 1.1) , {"Fold": 1.0}, curve=-.02, inner=sx)
        for sx in (-1, 1):
            hip, knee, foot = C(sx * r * 5, y0, z0), C(sx * r * 6, y0 - long * .10, z0 - long * .45), C(sx * r * 6, y0 + long * .12, z0 - long)
            toes = [foot + C(sx * k * long * .16, long * (.34 if k else .40), 0) for k in (-1, 0, 1)] + [foot + C(0, -long * .28, 0)]
            for a, e, ra in [(hip, knee, r * 2.2), (knee, foot, r)] + [(foot, t, r * .8) for t in toes]:
                d = unit(e - a)
                u1 = unit(np.cross(d, C(.3, .5, .8)))
                u2 = np.cross(d, u1)
                p = [q + (u1 * np.cos(w) + u2 * np.sin(w)) * rr for q, rr in ((a, ra), (e, ra * .6)) for w in np.linspace(0, 2 * np.pi, 5, endpoint=False)]
                b.add(p, [[j, (j + 1) % 5, 5 + (j + 1) % 5, 5 + j] for j in range(5)], [(.25, .5)] * 10, [C(.42, .29, .22)] * 10, [{"Legs": 1.0}] * 10)
    tri = [t for q in b.f for t in ((q[0], q[1], q[2]), (q[0], q[2], q[3]))]
    o = kit.mesh("Bird", np.array(b.v), np.array(tri))
    vi = np.empty(len(o.data.loops), np.int32)
    o.data.loops.foreach_get("vertex_index", vi)
    o.data.uv_layers.new(name="UVMap").data.foreach_set("uv", np.array(b.uv, np.float32)[vi].ravel())
    o.data.color_attributes.new("Color", "FLOAT_COLOR", "POINT").data.foreach_set("color", (np.c_[np.array(b.c) ** 2.2, np.ones(len(b.c))]).astype(np.float32).ravel())
    # The sculpt has no thickness in the feathers: they must be seen from both sides.
    kit.material(o, "bird", TMP, look[0], look[1], rough=.82, tint=True)
    o.data.materials[0].use_backface_culling = False
    B = {"Hips": ((0, W[0][1] - .02, 0), (0, W[0][1], 0), None), "Head": ((0, scale * .55, .005), (0, scale * .9, .01), "Hips"), "Tail": ((0, s["tail_at"] * .8, 0), (0, s["tail_at"] * 1.6, 0), "Hips")}
    if "leg" in s:
        B["Legs"] = ((0, s["leg"][0], s["leg"][1]), (0, s["leg"][0], s["leg"][1] - .01), "Hips")
        B["Fold"] = ((0, .01, 0), (0, 0, 0), "Hips")
    for side, sx in (("L", -1), ("R", 1)):
        w = W * C(sx, 1, 1)
        for i, (name, parent) in enumerate((("Arm", None), ("Fore", "Arm"), ("Hand", "Fore"))):
            B[name + side] = (tuple(w[i]), tuple(w[i + 1]), parent + side if parent else "Hips")
    names = list(B)
    weights = np.array([[h.get(k, 0.0) for k in names] for h in b.w])
    rig = kit.skeleton("Bones", B)
    kit.bind(o, rig, names, weights / weights.sum(1, keepdims=True))
    v = np.array(b.v)
    print(kind, "triangles", len(tri), "span %.2f length %.2f" % (np.ptp(v[:, 0]), np.ptp(v[:, 1])))
    kit.export(os.path.join(OUT, kind + ".glb"), [rig, o])

look = pictures(1024)
for kind in (sys.argv[3:] or list(BIRDS)):
    build(kind, look)
