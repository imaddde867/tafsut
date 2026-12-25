"""Hair and beards: painted strand pictures, and the strips of mesh that carry them."""
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy.spatial import cKDTree

RNG = np.random.default_rng(7)

# Strips in the picture: name -> (u0, u1, v_root, v_tip); v counts from the bottom, as glTF tools here want.
STRIPS = {f"curl{i}": (i / 8, (i + 1) / 8, .52, .98) for i in range(8)}
STRIPS |= {f"lock{i}": (i / 8, (i + 1) / 8, .14, .49) for i in range(4)}
STRIPS |= {f"beard{i}": (.5 + i / 8, .5 + (i + 1) / 8, .14, .49) for i in range(4)}
STRIPS |= {"lash": (0, .5, .02, .115), "wisp0": (.5, .75, .02, .125), "wisp1": (.75, 1, .02, .125)}


def atlas(path, size=1024):
    """Grey strands with alpha. The color comes from the mesh, so everybody shares this one picture."""
    K = 2
    S = size * K
    lum = Image.new("L", (S, S), 60)
    alpha = Image.new("L", (S, S), 0)
    dl, da = ImageDraw.Draw(lum), ImageDraw.Draw(alpha)

    def strand(pts, w0, w1, shade):
        n = len(pts) - 1
        for i in range(n):
            t = i / n
            w = max(1, round((w0 * (1 - t) + w1 * t) * K))
            s = int(np.clip(shade * (.62 + .5 * t), 0, 255))
            a, b = tuple(pts[i]), tuple(pts[i + 1])
            dl.line([a, b], fill=s, width=w + K)
            da.line([a, b], fill=255, width=w)

    for name, (u0, u1, v0, v1) in STRIPS.items():
        x0, x1, y0, y1 = u0 * S, u1 * S, (1 - v0) * S, (1 - v1) * S
        W, H = x1 - x0, y0 - y1
        t = np.linspace(0, 1, 22)
        if name.startswith("curl"):
            clumps = RNG.integers(3, 5)
            for c in range(clumps):
                cx = (c + .5) / clumps * .74 + .13
                turns, ph, amp = RNG.uniform(1.5, 2.8), RNG.uniform(0, 6.28), RNG.uniform(.05, .08)
                top = RNG.uniform(.72, .97)
                for k in range(34):
                    o = RNG.normal() * .032
                    x = cx + o * (1 - .55 * t) + amp * np.sin(ph + turns * 6.28 * t + o * 9) * t ** .6 + (.5 - cx) * .15 * t
                    y = t * top * RNG.uniform(.86, 1)
                    strand(np.stack([x0 + x * W, y0 - y * H], 1), 1.7, .8, RNG.uniform(95, 235))
        elif name.startswith("beard"):
            for k in range(95):
                a, l = RNG.uniform(.10, .90), RNG.uniform(.45, .97)
                ph = RNG.uniform(0, 6.28)
                x = a + (.5 - a) * .55 * t ** 1.3 + .035 * np.sin(ph + 9 * t) * t
                strand(np.stack([x0 + x * W, y0 - t * l * H], 1), 1.7, .8, RNG.uniform(90, 240))
        elif name.startswith("lock"):
            for k in range(120):
                a, l = RNG.uniform(.08, .92), RNG.uniform(.6, .98)
                ph = RNG.uniform(0, 1.2)
                x = a + (.5 - a) * .6 * t ** 2 + .05 * np.sin(ph + 5 * t) * t
                strand(np.stack([x0 + x * W, y0 - t * l * H], 1), 1.6, .8, RNG.uniform(90, 240))
        elif name.startswith("wisp"):
            for k in range(46):
                a, l = RNG.uniform(.06, .94), RNG.uniform(.4, .97)
                bend = RNG.uniform(-.10, .10)
                x = a + bend * t ** 2
                strand(np.stack([x0 + x * W, y0 - t * l * H], 1), 1.3, .7, RNG.uniform(90, 230))
        else:                                              # lashes: many short curved hairs side by side
            for k in range(74):
                a = (k + RNG.uniform(.2, .8)) / 74
                l = RNG.uniform(.6, .95) * (.55 + .45 * np.sin(np.pi * min(1, a * 1.05)))
                x = a + (a - .5) * .06 * t + RNG.normal() * .004 * t
                strand(np.stack([x0 + x * W, y0 - t * l * H], 1), 2.4, .8, 90)
            da.rectangle([x0, y0 - H * .10, x1, y0], fill=255)
    a = alpha.resize((size, size), Image.BOX)
    l = lum.filter(ImageFilter.GaussianBlur(1)).resize((size, size), Image.BOX)
    Image.merge("LA", (l, a)).convert("RGBA").save(path)


def volume(path, size=64, mm=28.0):
    """A block of hair that repeats in every direction, as 8 x 8 slices: red is curls, green wavy strands hanging
    down, blue how light each strand is. Shells of mesh cut through it, which gives short hair and beards depth."""
    rng = np.random.default_rng(3)
    g = (np.arange(size) + .5) / size * mm
    z, y, x = np.meshgrid(g, g, g, indexing="ij")
    q = np.stack([x, y, z], -1).reshape(-1, 3)

    def field(lines, thick):
        pts = np.concatenate(lines) % mm
        d, i = cKDTree(pts, boxsize=mm).query(q)
        owner = np.repeat(np.arange(len(lines)), [len(l) for l in lines])[i]
        return np.clip(1 - d / thick, 0, 1), rng.uniform(.35, 1, len(lines))[owner]
    curls, falls = [], []
    for _ in range(150):
        r, turns = rng.uniform(1.8, 3.8), rng.uniform(.9, 1.8)
        t = np.linspace(0, turns * 2 * np.pi, 60)
        a = np.linalg.qr(rng.normal(size=(3, 3)))[0]
        curls.append(rng.random(3) * mm + np.stack([np.cos(t) * r, np.sin(t) * r, t * rng.uniform(.3, .6)], 1) @ a)
    for _ in range(190):
        t = np.linspace(0, 1, 90, endpoint=False)
        k = rng.integers(1, 4, 2)
        falls.append(rng.random(3) * [mm, mm, 0] + np.stack([1.3 * np.sin(2 * np.pi * k[0] * t + rng.random() * 6), 1.3 * np.sin(2 * np.pi * k[1] * t + rng.random() * 6), t * mm], 1))
    a, la = field(curls, 1.5)
    b, lb = field(falls, 1.4)
    v = (np.stack([a, b, np.where(a > b, la, lb)], -1).reshape(size, size, size, 3) * 255).astype(np.uint8)
    Image.fromarray(v.reshape(8, 8, size, size, 3).transpose(0, 2, 1, 3, 4).reshape(8 * size, 8 * size, 3)).save(path)


def dense(path, size=512):
    """Combed hair with no gaps, repeating both ways, for caps and braids: strands run along v."""
    im = np.zeros((size, size), np.float32)
    x = np.arange(size)
    y = np.arange(size)
    for f, amp in ((7, .16), (19, .22), (53, .24), (117, .20), (190, .12)):
        g = RNG.random(f)
        wob = 6 * np.sin(2 * np.pi * (y / size + RNG.random())) + 3 * np.sin(2 * np.pi * (2 * y / size + RNG.random()))
        for j in range(size):
            u = ((x + wob[j] * 1.0) / size * f) % f
            i = u.astype(int)
            t = u - i
            t = t * t * (3 - 2 * t)
            im[j] += amp * (g[i % f] * (1 - t) + g[(i + 1) % f] * t)
    im = (im - im.min()) / (im.max() - im.min())
    im = np.clip((im - .15) / .75, 0, 1) ** 1.2
    Image.fromarray((40 + im * 200).astype(np.uint8)).save(path, quality=90)


def strip(root, normal, flow, length, width, lift, name, curl=0.0, segs=3, droop=0.0, color=(1, 1, 1), rng=RNG, twist=0.0):
    """One curved strip. Returns verts, faces (quads), uv per corner, normals, colors."""
    n = normal / np.linalg.norm(normal)
    f = flow - n * np.dot(flow, n)
    f = f / (np.linalg.norm(f) + 1e-9)
    side = np.cross(n, f)
    ct, st = np.cos(twist), np.sin(twist)
    side = side * ct + n * st
    u0, u1, v0, v1 = STRIPS[name]
    v, uv = [], []
    p = root.copy()
    d = n * lift + f * (1 - lift)
    d /= np.linalg.norm(d)
    for s in range(segs + 1):
        t = s / segs
        w = width * (.85 + .3 * np.sin(np.pi * t))
        v += [p - side * w / 2, p + side * w / 2]
        uv += [(u0, v0 + (v1 - v0) * t), (u1, v0 + (v1 - v0) * t)]
        d = d + (f * .55 - n * curl) / segs + np.array([0, 0, -droop / segs])
        d /= np.linalg.norm(d)
        p = p + d * length / segs
    faces = [(2 * s, 2 * s + 1, 2 * s + 3, 2 * s + 2) for s in range(segs)]
    fuv = [uv[i] for q in faces for i in q]
    c = [tuple(np.array(color) * (.62 + .38 * (i // 2) / segs)) for i in range(len(v))]
    return np.array(v), faces, fuv, c


class Pile:
    """Collects many strips into one mesh."""

    def __init__(self):
        self.v, self.f, self.uv, self.c, self.n = [], [], [], [], 0
        self.normal = []

    def add(self, v, faces, fuv, color, normal=None):
        self.v.append(np.asarray(v, float))
        self.f += [tuple(i + self.n for i in q) for q in faces]
        self.uv += list(fuv)
        self.c += list(color)
        self.normal.append(np.tile(normal, (len(v), 1)) if normal is not None and np.ndim(normal) == 1 else normal if normal is not None else np.zeros((len(v), 3)))
        self.n += len(v)

    def done(self):
        return np.concatenate(self.v), self.f, np.array(self.uv), np.array(self.c), np.concatenate(self.normal)


def tube(path, radius, sides=6, flat=1.0, up=(0, 0, 1), color=(1, 1, 1), repeat=8.0, across=1.0):
    """A tube along points, for braids, sticks, straps. Texture runs along it."""
    path = np.asarray(path, float)
    n = len(path)
    r = np.broadcast_to(np.asarray(radius, float), (n,))
    d = np.gradient(path, axis=0)
    d /= np.linalg.norm(d, axis=1, keepdims=True) + 1e-9
    a = np.cross(d[0], up)
    a = a / (np.linalg.norm(a) + 1e-9) if np.linalg.norm(a) > .05 else np.array([1., 0, 0])
    v, along = [], np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))])
    for i in range(n):
        a = a - d[i] * np.dot(a, d[i])
        a /= np.linalg.norm(a)
        b = np.cross(d[i], a)
        for s in range(sides):
            q = 2 * np.pi * s / sides
            v.append(path[i] + a * np.cos(q) * r[i] + b * np.sin(q) * r[i] * flat)
    faces, fuv = [], []
    for i in range(n - 1):
        for s in range(sides):
            t = (s + 1) % sides
            faces.append((i * sides + s, i * sides + t, (i + 1) * sides + t, (i + 1) * sides + s))
            fuv += [(s / sides * across, along[i] * repeat), ((s + 1) / sides * across, along[i] * repeat),
                    ((s + 1) / sides * across, along[i + 1] * repeat), (s / sides * across, along[i + 1] * repeat)]
    for e, k in ((0, -1), (n - 1, 1)):
        ring = [e * sides + s for s in range(sides)]
        faces.append(tuple(ring if k > 0 else ring[::-1]))
        fuv += [(.5, .5)] * sides
    return np.array(v), faces, fuv, [tuple(color)] * len(v)


def braid(path, width, color, turns=9.0, steps=44, sides=6):
    """Three strands woven around a line. width is the whole braid's."""
    path = np.asarray(path, float)
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))])
    t = np.linspace(0, s[-1], steps)
    p = np.stack([np.interp(t, s, path[:, k]) for k in range(3)], 1)
    d = np.gradient(p, axis=0)
    d /= np.linalg.norm(d, axis=1, keepdims=True)
    a = np.cross(d, (0, 0, 1.0)) + np.cross(d, (0, 1.0, 0)) * .02
    a /= np.linalg.norm(a, axis=1, keepdims=True)
    b = np.cross(d, a)
    size = width * np.interp(t / s[-1], [0, .08, .8, 1], [.8, 1, .8, .5])
    pile = Pile()
    for k in range(3):
        ph = 2 * np.pi * (turns * t / s[-1] / 2 + k / 3)
        q = p + a * (np.sin(ph) * size * .30)[:, None] + b * (np.sin(2 * ph) * size * .16)[:, None]
        v, f, uv, c = tube(q, size * .27, sides, .85, color=color, repeat=5.0, across=.5)
        pile.add(v, f, uv, c)
    return pile
