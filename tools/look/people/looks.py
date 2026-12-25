"""What each person looks like beyond body and face: skin, hair, wool, and the things they carry."""
import numpy as np

import hair as H

DARK = (.012, .0085, .0065)
BROWN = (.022, .013, .008)


def wood_stick(m, path, radius, name="Stick", bone="Prop", color=(.30, .19, .11), sides=8):
    path = np.asarray(path, float)
    rng = np.random.default_rng(3)
    t = np.linspace(0, 1, 16)
    q = np.stack([np.interp(t, np.linspace(0, 1, len(path)), path[:, k]) for k in range(3)], 1)
    from scipy.ndimage import gaussian_filter1d
    q[1:-1] += gaussian_filter1d(rng.normal(size=(14, 3)), 1.5, axis=0) * radius * .9
    r = radius * (1 + .12 * rng.normal(size=16)) * np.interp(t, [0, .06, .95, 1], [.8, 1, .95, .7])
    v, f, uv, c = H.tube(q, r, sides, color=color, repeat=2.2, across=1.0)
    o = m.add(name, v, f, uv, "wood", bone=bone, color=c)
    o["grounded"] = bone == "Prop"


def staff(m):
    s = m.info["staff"]
    M = m.b
    # the staff passes through the closed hand
    a = grip(m, "R")
    foot = np.array([a[0] * .93 + s[0] * .07, a[1] * .8 + s[1] * .2 + .02, 0])
    top = a + (a - foot) * ((1.52 - a[2]) / a[2])
    wood_stick(m, [foot, top], .0135, "Staff")


def grip(m, s):
    """Middle of the closed fist."""
    b = m.b
    k = [b.world(f"finger{i}-2.{s}", M=m.M) for i in (2, 3, 4, 5)] + [b.world(f"finger{i}-1.{s}", M=m.M) for i in (2, 3, 4, 5)] + [b.world(f"finger{i}-3.{s}", True, m.M) for i in (2, 3, 4, 5)]
    return np.mean(k, 0) + [0, 0, m.up]


def bag(m):
    """A small leather bag on a strap from the right shoulder to the left hip."""
    c = m.cloth["tunic"]
    from finish import ribbon, slice_loop
    b = m.b
    sh, hip = b.world("clavicle.R", True, M=m.M), b.world("upperleg01.L", M=m.M)
    a = np.array([sh[0] * .55, 0, sh[2] + .03])
    z = np.array([-.17, .02, hip[2] + .10])
    n = np.cross(z - a, (0, 1, 0))
    n /= np.linalg.norm(n)
    keep = c["v"][c["faces"]].mean(1)
    f = c["faces"][(np.abs(keep[:, 0]) < .20)]
    loop, out = slice_loop(c["v"], f, (a + z) / 2, n, 40)
    v, ff, uv = ribbon(loop, out, .022, .004, up=n)
    m.add("Strap", v, ff, uv, "leather", m.near_weights(v, 20, .08), np.tile([.13, .07, .035], (len(v), 1)))
    low = loop[np.argmin(loop[:, 2])]
    pouch(m, low + [-.028, .01, -.066], (.030, .085, .085), "Hips", (.13, .07, .035))


def pouch(m, at, size, bone, color):
    u, w = np.meshgrid(np.linspace(0, 2 * np.pi, 15)[:-1], np.linspace(.02, .98, 9))
    s = np.sin(np.pi * w.ravel()) ** .38
    pinch = 1 - .45 * np.exp(-((w.ravel() - .93) / .07) ** 2)
    v = np.stack([np.cos(u.ravel()) * s * size[0] * pinch, np.sin(u.ravel()) * s * size[1] * pinch, (w.ravel() - .5) * 2 * size[2]], 1)
    v[:, 0] *= 1 + .06 * np.sin(u.ravel() * 5 + w.ravel() * 6)
    v[:, 1] *= 1 + .10 * np.sin(u.ravel() * 7)
    v += at
    n = 14
    f = [(j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i) for j in range(8) for i in range(n)]
    uv = [((k % n + (1 if c in (1, 2) else 0)) / n, (k // n) / 8) for q in f for c, k in enumerate(q)]
    uv = [(((i + (c in (1, 2))) / n) * 1.0, (j + (c in (2, 3))) / 8 * .5) for j in range(8) for i in range(n) for c in range(4)]
    m.add("Pouch", v, f, uv, "leather", bone=bone, color=np.tile(color, (len(v), 1)))


def sandals(m):
    m.sandals()


def belt(**k):
    return lambda m: m.belt(**k)


def cloak_pin(m):
    """A bronze bow brooch where the two edges of the cloak meet."""
    c = m.cloth["cloak"]
    v = c["v"]
    top = v[v[:, 2] > v[:, 2].max() - .16]
    p = top[np.argmax(top[:, 1])]
    a = np.linspace(0, np.pi, 9)
    side = np.array([.8, 0, -.6])
    path = p + np.outer(-np.cos(a) * .030, side) + np.outer(np.sin(a) * .020 + .006, (0, 1, 0))
    V, F, U, C = H.tube(path, np.interp(np.linspace(0, 1, 9), [0, .5, 1], [.003, .0065, .003]), 7, color=(1, 1, 1))
    m.add("Brooch", V, F, U, "bronze", bone="Chest", color=C)
    V, F, U, C = H.tube(p + np.outer(np.linspace(-.036, .036, 4), side) + [0, .004, 0], .0018, 5, color=(1, 1, 1))
    m.add("Pin", V, F, U, "bronze", bone="Chest", color=C)


def headband(color=(.30, .06, .03), lift=.011, width=.024):
    def make(m, rng):
        from finish import ribbon, slice_loop
        T = m.head_turn
        a, _ = m.head_point(0, 100, 92)
        z, _ = m.head_point(0, -88, 52)
        up = np.cross(T @ np.array([1., 0, 0]), a - z)
        up /= np.linalg.norm(up)
        f = m.faces[m.island == "head"]
        loop, out = slice_loop(m.v, f, (a + z) / 2, up, 36)
        v, ff, uv = ribbon(loop + out * lift, out, width, .003, up=up)
        m.add("Headband", v, ff, uv, "band", bone="Head", color=np.tile(color, (len(v), 1)))
    return make


def bun(m, rng):
    p, n = m.head_point(0, -88, 58)
    c = p + n * .028
    T = m.head_turn
    pile = H.Pile()
    for k in range(3):
        a = np.linspace(0, 2 * np.pi * 1.35, 22) + k * 2.1
        r = .026 - .006 * k
        e1, e2 = T @ np.array([1., 0, 0]), np.cross(n, T @ np.array([1., 0, 0]))
        path = c + np.outer(np.cos(a) * r, e1) + np.outer(np.sin(a) * r, e2) + np.outer(np.linspace(-.012, .012, 22) + .010 * k, n)
        v, f, uv, col = H.tube(path, .0125, 7, color=m.hair_color(rng) * .9, repeat=6, across=.6)
        pile.add(v, f, uv, col)
    v, f, uv, col, _ = pile.done()
    m.add("Bun", v, f, uv, "hair_cap", bone="Head", color=col)


def braid(m, rng):
    p, n = m.head_point(0, -80, 14)
    T = m.b.world
    c = m.cloth["tunic"]["v"]
    sh = T("clavicle.R", True, M=m.M)
    pts = [p + n * .012, p + n * .022 + [.03, .0, -.05], np.array([sh[0] * .80, sh[1] - .055, sh[2] + .075]), np.array([sh[0] * .78, sh[1] + .045, sh[2] + .072]),
           np.array([sh[0] * .72, sh[1] + .12, sh[2] - .02]), np.array([sh[0] * .70, sh[1] + .13, sh[2] - .13]), np.array([sh[0] * .68, sh[1] + .11, sh[2] - .26])]
    pts = np.array(pts)
    t = np.linspace(0, len(pts) - 1, 60)
    from scipy.interpolate import CubicSpline
    path = CubicSpline(np.arange(len(pts)), pts)(t)
    path[14:] = m.push_out(path[14:], .016)
    from scipy.ndimage import gaussian_filter1d
    path = gaussian_filter1d(path, 2, axis=0, mode="nearest")
    pile = H.braid(path, .034, m.hair_color(rng) * .9, turns=10, steps=46)
    v, f, uv, col, _ = pile.done()
    w = m.near_weights(v, 20, .06)
    from finish import BONE_ID
    k = np.clip((p[2] - v[:, 2]) / .10, 0, 1)[:, None]
    head = np.zeros_like(w)
    head[:, BONE_ID["Head"]] = 1
    w[:, [BONE_ID[x + s] for x in ("UpperArm", "Clav") for s in "LR"]] *= .3
    w /= w.sum(1, keepdims=True)
    w = head * (1 - k) + w * k
    m.add("Braid", v, f, uv, "hair_cap", w, col)
    e = path[-1]
    d = path[-1] - path[-4]
    d /= np.linalg.norm(d)
    V, F, U, C = H.tube(e + np.outer(np.linspace(-.008, .008, 3), d), .0095, 8, color=(.30, .06, .03))
    m.add("Tie", V, F, U, "band", np.repeat(m.near_weights(e[None], 20, .06), len(V), 0), C)
    pile = H.Pile()
    for _ in range(9):
        side = np.cross(d, rng.normal(size=3))
        side /= np.linalg.norm(side)
        pile.add(*H.strip(e + d * .004, side, d, .06 * rng.uniform(.8, 1.1), .022, .12, f"lock{rng.integers(4)}", color=m.hair_color(rng), rng=rng))
    v, f, uv, col, n = pile.done()
    m.add("BraidEnd", v, f, uv, "hair", np.repeat(m.near_weights(e[None], 20, .06), len(v), 0), col)


def beads(m):
    """A cord with a few shells at the neck."""
    from finish import slice_loop
    n1 = m.b.world("neck01", M=m.M)
    n = np.array([0, -.62, 1.0])
    n /= np.linalg.norm(n)
    f = m.faces[(np.abs(m.v[m.faces].mean(1)[:, 0]) < .12)]
    loop, out = slice_loop(m.v, f, n1 + [0, .02, -.012], n, 40, within=.078)
    if loop is None:
        return
    p = loop + out * .003
    v, ff, uv, c = H.tube(np.concatenate([p, p[:1]]), .0016, 5, color=(.06, .035, .02))
    w = m.near_weights(v, 12, .04)
    m.add("Cord", v, ff, uv, "leather", w, c)
    pile, W = H.Pile(), []
    front = np.argsort(-p[:, 1])[:7]
    for k, i in enumerate(front):
        s = .0065 if k else .010
        u, t = np.meshgrid(np.linspace(0, 2 * np.pi, 8)[:-1], np.linspace(.05, .95, 5))
        q = np.stack([np.cos(u) * np.sin(np.pi * t) * s * .7, np.sin(u) * np.sin(np.pi * t) * s * .45, (t - .62) * 2 * s], -1).reshape(-1, 3) + p[i] + out[i] * .002 - [0, 0, .003]
        fs = [(j * 7 + a, j * 7 + (a + 1) % 7, (j + 1) * 7 + (a + 1) % 7, (j + 1) * 7 + a) for j in range(4) for a in range(7)]
        pile.add(q, fs, [(0, 0)] * (4 * len(fs)), [(.62, .54, .43)] * len(q))
        W.append(np.repeat(m.near_weights(p[i][None], 12, .04), len(q), 0))
    v, ff, uv, c, _ = pile.done()
    m.add("Shells", v, ff, uv, "clay", np.concatenate(W), c)


def jar(m):
    """Handmade jar: round belly, short neck, a little lopsided."""
    c = m.info["jar"] + [0, 0, m.up]
    prof = np.array([(0, -.145), (.055, -.143), (.085, -.120), (.122, -.06), (.134, 0), (.126, .055), (.098, .105), (.066, .132), (.058, .150), (.066, .172), (.074, .178), (.066, .176), (.052, .150), (.058, .125), (.05, .05), (0, .02)])
    n = 26
    a = np.linspace(0, 2 * np.pi, n, endpoint=False)
    rng = np.random.default_rng(5)
    v = []
    for i, (r, z) in enumerate(prof):
        w = 1 + .022 * np.sin(a * 2 + z * 9) + .012 * np.sin(a * 3 + 1 + z * 20)
        v += [np.array([np.cos(x) * r * k, np.sin(x) * r * k, z + .004 * np.sin(x + 1)]) for x, k in zip(a, w)]
    v = np.array(v)
    tilt = -.16
    R = np.array([[np.cos(tilt), 0, np.sin(tilt)], [0, 1, 0], [-np.sin(tilt), 0, np.cos(tilt)]])
    v = v @ R.T + c
    f = [(j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i) for j in range(len(prof) - 1) for i in range(n)]
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(prof, axis=0), axis=1))]
    uv = [((i + (k in (1, 2))) / n * 1.0, s[j + (k in (2, 3))] * 1.3) for j in range(len(prof) - 1) for i in range(n) for k in range(4)]
    m.add("Jar", v, f, uv, "clay", bone="Hips", color=np.tile([.50, .25, .14], (len(v), 1)))


def seat(rock):
    def make(m):
        m.rock_seat(rock)
    return make


def hide(m):
    """The skin he is sewing: a stiff folded piece across his lap and between his hands, with an awl."""
    w = m.info["work"] + [0, 0, m.up]
    k = m.b.world
    n = 15
    x, y = np.meshgrid(np.linspace(-1, 1, n), np.linspace(-1, 1, n))
    a = np.arctan2(y, x)
    r = np.minimum(1, np.hypot(x, y))
    rim = .85 + .13 * np.sin(a * 3 + .6) + .07 * np.sin(a * 7)
    px, py = x * rim * .20, y * rim * .15
    top = w[2] - .015
    lap = max(k("lowerleg01.L", M=m.M)[2], k("lowerleg01.R", M=m.M)[2]) + m.up
    z = top - .02 * np.cos(px * 26) - np.clip(np.hypot(px * .8, py) - .045, 0, 1) * 1.05 + .008 * np.sin(px * 60 + py * 40)
    v = np.stack([w[0] + px, w[1] + .02 + py, z], -1).reshape(-1, 3)
    f = np.array([(j * n + i, j * n + i + 1, (j + 1) * n + i + 1, (j + 1) * n + i) for j in range(n - 1) for i in range(n - 1)])
    uv = [((v[q][0]) * 4, v[q][1] * 4) for t in f for q in t]
    o = m.add("Hide", v, f, uv, "leather", bone="HandL", color=np.tile([.30, .17, .09], (len(v), 1)))
    g = grip(m, "R")
    tip = w + [.025, .02, .01]
    V, F, U, C = H.tube(np.array([g + (g - tip) * .35, g, tip]), [.006, .005, .0012], 7, color=(.55, .47, .36))
    m.add("Awl", V, F, U, "clay", bone="HandR", color=C)


def reed(m):
    g = grip(m, "R")
    wood_stick(m, [g + [-.01, -.14, .13], g, g + [.03, .30, -.30]], .0055, "Reed", "HandR", (.42, .33, .17), 6)


LOOK = {}

LOOK["shepherd"] = dict(seed=11, eye="eye_dark",
    skin=dict(tone=(176, 130, 100), red=.5, age=38, hair=(24, 17, 13), beard=.45, stubble=.6, grime=.45, lips=(146, 96, 80)),
    hair=dict(style="curly", dark=DARK, length=.046, count=330, line=96),
    beard=dict(length=.022),
    cloth=dict(tunic=dict(wool="wool_shepherd", dust=.8)),
    extra=[belt(), sandals, bag, staff])

LOOK["watcher"] = dict(seed=23, eye="eye_hazel",
    skin=dict(tone=(150, 107, 80), red=.45, age=52, hair=(38, 32, 28), beard=.5, stubble=.7, grime=.4, freckles=.3, lips=(124, 84, 72)),
    hair=dict(style="curly", dark=DARK, light=(.30, .28, .26), grey=.25, length=.032, count=330, line=100, curl=.6),
    beard=dict(length=.036, grey=.42),
    cloth=dict(tunic=dict(wool="wool_watcher", dust=.6, tris=3400), cloak=dict(wool="wool_watcher_cloak", dust=.7, tris=4400, no_arms=.75, sway=1.0, smooth=24)),
    extra=[belt(), sandals, cloak_pin])

LOOK["elder"] = dict(seed=37, eye="eye_old",
    skin=dict(tone=(184, 143, 113), red=.55, age=72, hair=(176, 170, 162), brow=.45, freckles=.4, grime=.25, lips=(158, 112, 98), hairline=92),
    hair=dict(style="back", dark=(.30, .285, .265), light=(.52, .50, .47), grey=.5, line=92, lift=.005, cap=.8),
    cloth=dict(tunic=dict(wool="wool_elder", dust=.6, tris=6200), shawl=dict(wool="wool_elder_shawl", dust=.3, tris=4800, head=True, smooth=8)),
    extra=[seat("namaqualand_boulder_04")])

LOOK["grinder"] = dict(seed=41, eye="eye_dark",
    skin=dict(tone=(184, 138, 107), red=.6, age=38, hair=(22, 16, 13), brow=.75, freckles=.45, grime=.3, lips=(168, 104, 88)),
    hair=dict(style="back", dark=DARK, line=94, lift=.010, more=[bun, headband((.055, .075, .13))]),
    cloth=dict(tunic=dict(wool="wool_grinder", dust=.6, tris=6000)),
    extra=[belt(color=(.40, .30, .18), material="band", soft=True, height=.034), beads])

LOOK["jar_woman"] = dict(seed=53, eye="eye_dark",
    skin=dict(tone=(168, 121, 92), red=.55, age=25, hair=(20, 14, 11), brow=.8, freckles=.1, grime=.2, lips=(154, 90, 78)),
    hair=dict(style="back", dark=DARK, line=94, lift=.010, more=[braid, headband((.17, .035, .022))]),
    cloth=dict(tunic=dict(wool="wool_jar_woman", dust=.5, tris=6000)),
    extra=[belt(color=(.20, .042, .026), material="band", soft=True, height=.034), beads, jar])

LOOK["mender"] = dict(seed=67, eye="eye_hazel",
    skin=dict(tone=(186, 142, 113), red=.7, age=64, hair=(120, 114, 108), beard=.35, stubble=.5, brow=1.0, freckles=.5, grime=.4, scalp=.12, lips=(156, 108, 94), hairline=104),
    hair=dict(style="bald", dark=(.09, .08, .07), light=(.42, .40, .38), grey=.75, length=.030, count=170, bald=1, gap=.0075),
    beard=dict(length=.062, grey=.8, mess=.28),
    cloth=dict(tunic=dict(wool="wool_mender", dust=.7, tris=6000)),
    extra=[belt(knot=False), sandals, hide, seat("namaqualand_boulder_05")])

LOOK["child"] = dict(seed=71, eye="eye_dark",
    skin=dict(tone=(182, 136, 105), red=.6, age=9, hair=(26, 18, 13), brow=.6, freckles=.1, grime=.55, lips=(172, 112, 96), hairline=92),
    hair=dict(style="curly", dark=BROWN, length=.055, count=330, line=92, mess=.8, stand=(.3, .65)),
    cloth=dict(tunic=dict(wool="wool_child", dust=1.0, tris=4600)),
    extra=[reed])
