"""Paints skin: color, small relief and gloss, in the packed unwrapping of atlas.py.

Everything is placed by landmarks on the neutral MakeHuman head (millimeters from the head joint, x to the
person's right, y forward, z up), which every face shares, so one set of lips, brows and wrinkles fits all.
"""
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage
from scipy.spatial import cKDTree


def sm(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def srgb(c):
    c = np.asarray(c, float) / 255
    return np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)


def to_srgb(c):
    c = np.clip(c, 0, 1)
    return np.where(c <= .0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - .055)


def hair_edge(p, hairline=94.0):
    """Above 0 where hair grows on the head, in mm from the hairline. p: neutral head, mm."""
    behind = np.interp(p[:, 1], [-90, -60, -30, 0, 22, 45, 70, 96], [-30, -22, 8, 34, 40, 72, 84, hairline])
    ear = sm(66, 71, np.abs(p[:, 0])) * sm(-16, -6, p[:, 2]) * sm(46, 38, p[:, 2]) * sm(-24, -14, p[:, 1]) * sm(26, 16, p[:, 1])
    return (p[:, 2] - behind) * (1 - ear) - 30 * ear


def beard_zone(p, top=0.0):
    """1 where a full beard grows."""
    ax, y, z = np.abs(p[:, 0]), p[:, 1], p[:, 2]
    up_ = np.interp(y, [15, 30, 50, 75, 92, 100], [12, 0, -14, -20, -14 + top, -13 + top])
    zone = sm(3, -5, z - up_) * sm(-108, -88, z + .35 * (y - 40)) * sm(6, 18, y) * (1 - .8 * np.exp(-((ax / 7) ** 2 + ((z + 46) / 4) ** 2)))
    lip = sm(0, 1.6, np.interp(ax, [0, 4, 9, 16, 24], [-25.5, -23.6, -24.8, -28.5, -32.8]) - z) * sm(0, 2.2, z - np.interp(ax, [0, 8, 15, 21, 24.5], [-41.2, -40.6, -38.6, -35.5, -33.4])) * sm(26, 22.5, ax)
    zone *= 1 - .9 * sm(22, 26, ax) * sm(40, 34, ax) * sm(-8, -2, z)
    return zone * (1 - lip) * sm(100, 85, ax)


class Noise:
    def __init__(self, seed):
        self.g = np.random.default_rng(seed).random((48, 48, 48)).astype(np.float32)

    def __call__(self, p, size, octaves=1):
        """0..1, features about `size` mm across."""
        out, amp, tot = 0, 1, 0
        for o in range(octaves):
            q = (p / size * 2 ** o + 13.7 * o) % 48
            out = out + amp * ndimage.map_coordinates(self.g, q.T, order=1, mode="grid-wrap")
            tot += amp
            amp *= .55
        return out / tot


def mirrored(lines):
    return lines + [[(-q[0], *q[1:]) for q in l] for l in lines]


class Skin:
    def __init__(self, raster, neutral, head, hand_mask, foot_mask, seed=1):
        self.r = raster
        self.p = raster.sample((neutral - head) * 1000)   # mm
        self.v = (neutral - head) * 1000
        self.rng = np.random.default_rng(seed)
        self.noise = Noise(seed)
        self.hand = raster.sample(hand_mask.astype(float))
        self.foot = raster.sample(foot_mask.astype(float))
        self.head = sm(-150, -110, self.p[:, 2]) * (1 - self.hand) * sm(160, 110, np.abs(self.p[:, 0]))
        S = raster.size
        # How the surface moves from one pixel to the next, to draw hairs along a direction in space.
        P = np.zeros((S, S, 3), np.float32)
        P[raster.on] = self.p
        P = P[raster.near[0], raster.near[1]]
        self.dx = (np.roll(P, -1, 1) - np.roll(P, 1, 1)) / 2
        self.dy = (np.roll(P, -1, 0) - np.roll(P, 1, 0)) / 2
        self.P = P
        self.yx = np.argwhere(raster.on)
        self.front = np.where((self.p[:, 1] > 20) & (np.abs(self.p[:, 0]) < 80) & (self.p[:, 2] > -90))[0]
        self.tree = cKDTree(self.p[self.front][:, [0, 2]])

    # --- relief lines -------------------------------------------------------------------
    def lines(self, lines, width, wobble=.3):
        """Soft grooves along polylines given as (x, z) or (x, y, z) points in mm. 1 in the middle, 0 away."""
        pts, amp = [], []
        for l in lines:
            l = np.array(l, float)
            if l.shape[1] == 2:
                i = self.tree.query(l)[1]
                l = np.stack([l[:, 0], self.p[self.front[i], 1], l[:, 1]], 1)
            t = np.linspace(0, len(l) - 1, 160)
            q = np.stack([np.interp(t, np.arange(len(l)), l[:, k]) for k in range(3)], 1)
            q = ndimage.gaussian_filter1d(q, 6, axis=0, mode="nearest")
            q += ndimage.gaussian_filter1d(self.rng.normal(size=q.shape), 5, axis=0) * wobble * 3
            pts.append(q)
            amp.append(np.sin(np.linspace(.12, .95, 160) * np.pi) ** .6)
        pts, amp = np.concatenate(pts), np.concatenate(amp)
        # snap to the skin
        tr = cKDTree(self.p[::3])
        pts = self.p[::3][tr.query(pts)[1]]
        d, i = cKDTree(pts).query(self.p, distance_upper_bound=width * 3)
        ok = np.isfinite(d)
        out = np.zeros(len(self.p))
        out[ok] = np.exp(-(d[ok] / width) ** 2) * amp[i[ok]]
        return out

    # --- hairs --------------------------------------------------------------------------
    def strokes(self, chance, count, direction, length, width=1.0, curl=.25, fade=True):
        """Hairs drawn along the surface. chance: per pixel; direction(points) gives vectors in space (mm)."""
        S, K = self.r.size, 2
        c = np.cumsum(chance)
        if c[-1] <= 0:
            return np.zeros(len(self.p))
        pick = np.searchsorted(c, self.rng.random(count) * c[-1])
        pos = self.yx[pick].astype(float) + self.rng.random((count, 2))
        L = length * self.rng.uniform(.6, 1.2, count)
        turn = self.rng.normal(size=count) * curl
        im = Image.new("L", (S * K, S * K), 0)
        d = ImageDraw.Draw(im)
        steps = 5
        track = [pos.copy()]
        for s in range(steps):
            iy, ix = np.clip(pos[:, 0], 0, S - 1).astype(int), np.clip(pos[:, 1], 0, S - 1).astype(int)
            a, b, p = self.dx[iy, ix], self.dy[iy, ix], self.P[iy, ix]
            v = direction(p)
            v = v / (np.linalg.norm(v, axis=1, keepdims=True) + 1e-6)
            aa, bb, ab = (a * a).sum(1), (b * b).sum(1), (a * b).sum(1)
            av, bv = (a * v).sum(1), (b * v).sum(1)
            det = aa * bb - ab * ab + 1e-9
            q = np.stack([(aa * bv - ab * av) / det, (bb * av - ab * bv) / det], 1)   # pixels per mm, (y, x)
            n = np.linalg.norm(q, axis=1, keepdims=True)
            q = q / (n + 1e-6) * np.minimum(n, 6)
            ang = turn * (s + 1) / steps
            q = np.stack([q[:, 0] * np.cos(ang) + q[:, 1] * np.sin(ang), -q[:, 0] * np.sin(ang) + q[:, 1] * np.cos(ang)], 1)
            pos = pos + q * (L / steps)[:, None]
            track.append(pos.copy())
        track = np.array(track)
        shade = self.rng.integers(120, 255, count)
        for i in range(count):
            t = track[:, i, ::-1] * K
            if np.abs(np.diff(t, axis=0)).max() > 60:
                continue
            for s in range(steps):
                f = 1 - .75 * s / steps if fade else 1
                d.line([tuple(t[s]), tuple(t[s + 1])], fill=int(shade[i] * f), width=max(1, round(width * K * (1 - .5 * s / steps))))
        a = np.asarray(im.resize((S, S), Image.BOX), np.float32) / 255
        return a[self.r.on]

    # --- the painting -------------------------------------------------------------------
    def paint(self, tone=(172, 122, 92), red=.5, age=30, male=True, hair=(28, 20, 16), brow=1.0, beard=0.0, stubble=0.0,
              scalp=1.0, hairline=94.0, freckles=.2, grime=.35, ao=None, lips=None, beard_top=0.0):
        p, N = self.p, self.noise
        ax, y, z = np.abs(p[:, 0]), p[:, 1], p[:, 2]
        old = sm(40, 75, age)
        mid = sm(25, 50, age)
        base = srgb(tone)
        head = self.head
        face = head * sm(35, 70, y)
        blob = lambda c, r: np.exp(-(((ax - c[0]) / r[0]) ** 2 + ((y - c[1]) / r[1]) ** 2 + ((z - c[2]) / r[2]) ** 2))
        cheeks = blob((38, 88, 2), (17, 22, 17))
        nose = blob((0, 118, 0), (13, 16, 12))
        ears = head * sm(66, 71, ax) * sm(-16, -6, z) * sm(46, 38, z) * sm(-24, -14, y) * sm(26, 16, y)
        chin = blob((0, 98, -58), (16, 14, 12))
        sockets = blob((29, 92, 33), (17, 16, 12))
        under = blob((29, 98, 20), (14, 14, 6))
        ridge = blob((28, 100, 53), (24, 14, 7))
        # Lips: between the painted outlines, above and below the mouth line.
        top = np.interp(ax, [0, 4, 9, 16, 24], [-25.5, -23.6, -24.8, -28.5, -32.8])
        bot = np.interp(ax, [0, 8, 15, 21, 24.5], [-41.2, -40.6, -38.6, -35.5, -33.4])
        lip = sm(.0, 1.6, top - z) * sm(.0, 2.2, z - bot) * sm(25, 22.5, ax) * sm(80, 88, y)
        mouth_line = np.exp(-((z + 31.6 + .035 * ax) / 1.0) ** 2) * sm(26, 22, ax) * sm(84, 92, y)

        big, med, fine = N(p, 38, 3), N(p, 9, 3), N(p, 1.6, 2)
        # Blood shows where skin is thin; the forehead is more yellow; sun has darkened what faces it.
        blood = red * (.55 * cheeks + .75 * nose + .8 * ears + .25 * chin + .35 * sockets) + .22 * (med - .5) + .1 * (big - .5)
        knuckles = self.hand * sm(.5, .62, N(p, 6, 2)) * .25
        blood = blood + knuckles + .35 * self.foot * sm(.45, .7, big)
        dark = .16 * (big - .5) + .10 * (med - .5) + .05 * (fine - .5) + .10 * under * (1 + old) + .08 * sockets + .05 * ridge
        c = base[None] * np.exp(-(blood[:, None] * np.array([-.05, .36, .40]))) * np.exp(-dark[:, None] * np.array([1.4, 1.8, 2.1]))
        lipc = srgb(lips) if lips is not None else base * np.array([.82, .52, .50])
        lipc = lipc * (1 + .25 * (N(p * [3, 1, .6], 2.2, 2) - .5))[:, None]
        c = c * (1 - .8 * lip[:, None]) + lipc * .8 * lip[:, None]
        c *= (1 - .55 * mouth_line)[:, None]
        # Spots.
        sp = N(p, 2.6, 1) * .6 + N(p + 50, 7, 1) * .4
        spots = sm(.74, .80, sp) * freckles * face * (1 - lip)
        spots += old * sm(.70, .76, N(p + 90, 5, 2)) * .28 * np.maximum(face, self.hand)
        c *= np.exp(-spots[:, None] * np.array([.5, .8, 1.0]))
        moles = np.zeros(len(p))
        for _ in range(4):
            m = self.front[self.rng.integers(len(self.front))]
            moles = np.maximum(moles, sm(1.0, .4, np.linalg.norm(p - p[m], axis=1)))
        c *= (1 - .55 * moles)[:, None]

        # Relief, in millimeters.
        h = .035 * (N(p, 1.0, 1) - .5) + .03 * (N(p, 2.4, 2) - .5)
        pore = sm(.66, .82, N(p + 31, .9, 1)) * (.3 + cheeks + 1.2 * nose + .5 * chin) * face
        h -= .06 * pore
        h -= .10 * lip * sm(.45, .75, N(p * [1, .3, .18], .75, 1))      # lines down the lips
        creases = np.zeros(len(p))

        def groove(lines, width, depth, dark_=1.0):
            nonlocal h, creases
            if depth <= 0:
                return
            g = self.lines(lines, width)
            wide = self.lines(lines, width * 3.2)
            h = h - depth * (g + .55 * wide)
            creases = np.maximum(creases, g * min(1, depth * 3) * dark_)
        groove([[(-36, 66), (-15, 63.5), (0, 65), (15, 63.5), (36, 66)], [(-38, 76), (-14, 73), (12, 73), (38, 76)],
                [(-34, 86), (0, 83), (34, 86)]], .9, .05 + .10 * mid + .12 * old)
        groove(mirrored([[(5.5, 100, 46), (6.5, 100, 53), (5, 100, 62)]]), .8, .04 + .10 * mid + .10 * old)
        groove(mirrored([[(47, 80, 35), (54, 72, 40), (60, 60, 46)], [(48, 80, 31), (56, 70, 31), (62, 58, 32)],
                         [(47, 80, 27), (54, 72, 22), (60, 62, 18)]]), .7, .04 + .09 * mid + .12 * old)
        groove(mirrored([[(17, 104, 27), (27, 104, 19), (40, 96, 20)], [(19, 104, 22), (28, 104, 13), (40, 96, 14)]]), .8, .04 + .07 * mid + .11 * old)
        groove(mirrored([[(17, 6), (23, -6), (29, -20), (32, -32)]]), 1.3, .08 + .10 * mid + .14 * old)
        groove(mirrored([[(26, -36), (29, -46), (29, -56)]]), 1.0, .05 * mid + .14 * old)
        if old > 0:
            up = [[(x, -23), (x * 1.06, -17)] for x in np.linspace(-17, 17, 9)] + [[(x, -42), (x * 1.05, -48)] for x in np.linspace(-14, 14, 7)]
            groove(up, .5, .10 * old)
            ch = [[(34 + 5 * i, 86 - 7 * i, 8 - 2 * i), (38 + 5 * i, 78 - 7 * i, -14), (38 + 4 * i, 68 - 6 * i, -40)] for i in range(4)]
            groove(mirrored(ch), .8, .09 * old)
            web = 1 - np.abs(2 * N(p * [1, 1, 1.6], 4.2, 2) - 1)
            h -= .07 * old * sm(.86, .99, web) * np.maximum(face, .8 * self.hand)
        neck = sm(-55, -70, z) * head
        for k in (-92, -112):
            h -= neck * np.exp(-((z - k + 9 * (y / 60) + 3 * (N(p, 14) - .5)) / 1.0) ** 2) * (.10 + .25 * old)
        # Eyelid crease and lash line are in the shape itself; only color them.
        c *= (1 - .35 * creases)[:, None]
        rim = np.exp(-(((ax - 29) / 15.5) ** 4)) * np.exp(-((np.abs(z - (32.5 + 0)) - 4.3) / 1.5) ** 2) * sm(84, 90, y)
        c = c * (1 - .28 * rim[:, None])

        # Dust and work: hands, feet and shins.
        limb = sm(-1050, -1250, z) * (1 - self.hand)
        g_ = grime * (np.maximum(self.foot, limb) * (.35 + .9 * sm(.35, .7, big)) + .5 * self.hand * sm(.45, .8, med) + .12 * face * sm(.5, .8, big))
        c = c * (1 - .55 * g_[:, None]) + srgb((134, 106, 76)) * .55 * g_[:, None]
        rough = .52 + .10 * (med - .5) - .13 * nose - .06 * (face * sm(60, 66, z) * sm(92, 80, z)) - .16 * lip + .22 * g_ + .06 * old

        # Hair that lies on the skin.
        hc = srgb(hair)
        edge = hair_edge(p, hairline) + 7 * (N(p, 7, 2) - .5)
        cap = head * sm(-3, 9, edge) * scalp
        crown = np.array([0, -25, 143.])
        if scalp > 0:
            down = lambda q: (q - crown) * np.array([1, 1, 1]) + np.array([0, 25, -10]) * sm(40, 80, q[:, 1])[:, None]
            st = self.strokes(cap * (.4 + sm(9, -2, edge)), 26000, down, 7, 1.0, .5)
            a = np.clip(cap ** 1.3 * .86 + st * .8, 0, .97)
            c = c * (1 - a[:, None]) + hc * (.8 + .5 * st[:, None]) * a[:, None]
            h += .05 * st
        if brow > 0:
            lo = np.interp(ax, [8, 14, 24, 36, 48, 55], [47.5, 47.5, 51, 54.5, 51, 46])
            hi = np.interp(ax, [8, 14, 24, 36, 48, 55], [52.5, 56.5, 60, 61, 55, 48])
            band = sm(-.6, 1.4, z - lo) * sm(-.6, 2.2, hi - z) * sm(8, 13, ax) * sm(56, 49, ax) * sm(70, 80, y)

            def flow(q):
                s = np.sign(q[:, 0])
                k = sm(12, 34, np.abs(q[:, 0]))
                return np.stack([s * (.45 + .6 * k), -.35 * k, .95 - 1.25 * k], 1)
            st = self.strokes(band, int(5200 * brow), flow, 6.5, .9, .3)
            a = np.clip(st * 1.25 + band * .30 * brow, 0, .96)
            c = c * (1 - a[:, None]) + hc * a[:, None]
            h += .08 * st
        if male and (beard > 0 or stubble > 0):
            zone = head * beard_zone(p + np.array([0, 0, 1]) * (5 * (N(p, 6, 2) - .5))[:, None], beard_top)
            st = self.strokes(zone, int(24000 * max(beard, stubble * .8)), lambda q: np.stack([.25 * np.sign(q[:, 0]), 0 * q[:, 0] + .1, 0 * q[:, 0] - 1], 1),
                              2.2 + 5 * beard, .8, .35)
            a = np.clip(st * (.55 + .4 * beard) + zone * (.16 * stubble + .62 * beard), 0, .95)
            tint = hc * .85 + srgb((60, 62, 70)) * .15
            c = c * (1 - a[:, None]) + tint * a[:, None]
            h += .05 * st
        if ao is not None:
            o = np.clip(self.r.sample(ao), 0, 1)
            shade = .30 + .70 * sm(0, .62, o)
            c *= shade[:, None] ** np.array([.85, 1.05, 1.1])
        nails = 0

        r = self.r
        H = r.image(h.astype(np.float32))
        col = r.image(c.astype(np.float32))
        sx = np.linalg.norm(r.image(self.dx[r.on]), axis=2) + .02     # mm per pixel
        sy = np.linalg.norm(r.image(self.dy[r.on]), axis=2) + .02
        gx = np.clip((np.roll(H, -1, 1) - np.roll(H, 1, 1)) / 2 / sx, -1.2, 1.2)
        gy = np.clip((np.roll(H, -1, 0) - np.roll(H, 1, 0)) / 2 / sy, -1.2, 1.2)
        n = np.stack([-gx, gy, np.ones_like(gx)], -1)
        n /= np.linalg.norm(n, axis=2, keepdims=True)
        thin = r.image((np.clip(ears + .2 * nose + .15 * face + .5 * self.hand, 0, 1) * (1 - cap)).astype(np.float32))
        ro = r.image(np.clip(rough + .25 * np.clip(cap, 0, 1), .2, 1).astype(np.float32))
        return ((to_srgb(col) * 255 + .5).astype(np.uint8), ((n * .5 + .5) * 255 + .5).astype(np.uint8),
                (np.stack([ro, thin, 0 * ro], -1) * 255 + .5).astype(np.uint8))
