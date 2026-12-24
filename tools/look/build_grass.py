"""Builds the tufts of wild grass: thin dry blades, a few with loose seed heads.
Run from the project folder: python tools/look/build_grass.py

A blade is stored as its middle line. assets/shaders/look/grass.gdshader gives it its width, so far
blades never get thinner than a pixel (thin things flicker). Per vertex:
  colour = which way the blade is wide (0-1 for -1..1), uv = (half width in meters, with a sign; 0 at the root to 1 at the tip,
  above 1 on seed heads)."""
import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from meshio import write_glb  # noqa: E402

OUT = "assets/models/valley/nature/"
WIND = np.array([0.97, 0.0, -0.24])
rng = np.random.default_rng(12)


class Tuft:
    def __init__(self):
        self.v, self.n, self.uv, self.c, self.f = [], [], [], [], []

    def strip(self, points, widths, side, along):
        """A ribbon along the points; a width of 0 closes it in one point."""
        points = np.asarray(points)
        rows = []
        for k, (p, w, s) in enumerate(zip(points, widths, along)):
            d = points[min(k + 1, len(points) - 1)] - points[max(k - 1, 0)]
            n = np.cross(side, d)
            n /= np.linalg.norm(n) + 1e-9
            n *= 1 if n[1] >= 0 else -1
            row = []
            for sign in ((0,) if w == 0 else (-1, 1)):
                row.append(len(self.v))
                self.v.append(p); self.n.append(n); self.uv.append((sign * w, s)); self.c.append(side * 0.5 + 0.5)
            rows.append(row)
        for a, b in zip(rows, rows[1:]):
            if len(a) == 2:
                self.f.append((a[0], a[1], b[-1]))
            if len(b) == 2:
                self.f.append((a[0], b[1], b[0]))

    def blade(self, x, z, height, width, lean, points, droop):
        t = rng.uniform(0, 2 * math.pi)
        s = np.linspace(0, 1, points)
        line = np.stack([x + lean[0] * s * s, height * s * (1 - droop * s), z + lean[2] * s * s], 1)
        w = width * (1 - s ** 2.2)
        w[-1] = 0
        self.strip(line, w, np.array([math.cos(t), 0, math.sin(t)]), s)
        return line[-1]

    def head(self, p, d, length, count):
        for k in range(count):
            s = k / count
            c = p + np.array([d[0] * length * s * 0.7, -length * 0.3 * s * s, d[2] * length * s * 0.7])
            u = d + rng.normal(0, 0.5, 3) + np.array([0, rng.uniform(-0.5, 0.4), 0])
            u *= length * 0.32 * (1.1 - s) / np.linalg.norm(u)
            side = np.cross(u, [0, 1, 0.3])
            side /= np.linalg.norm(side)
            self.strip([c, c + u * 0.5, c + u], [0, length * 0.045, 0], side, [1.3, 1.3, 1.3])

    def write(self, name):
        a = dict(v=np.array(self.v), n=np.array(self.n), uv=np.array(self.uv), c=np.array(self.c), f=np.array(self.f))
        write_glb(OUT + name + ".glb", {name: [a]})
        print(name, len(self.v), "points", len(self.f), "triangles")


def tuft(name, blades, height, radius, width, points, heads=0, head_count=7):
    t = Tuft()
    for i in range(blades):
        a, r = rng.uniform(0, 2 * math.pi), radius * rng.random() ** 0.6
        h = height * rng.uniform(0.45, 1.1)
        d = WIND + rng.normal(0, 0.36, 3) * [1, 0, 1]
        end = t.blade(r * math.cos(a), r * math.sin(a), h, width * rng.uniform(0.6, 1.3), d * rng.uniform(0.35, 0.85) * h, points, 0.22)
        if i < heads:
            t.head(end, d / np.linalg.norm(d), 0.12, head_count)
    t.write(name)


if __name__ == "__main__":
    for k, (height, heads) in enumerate([(0.76, 0), (0.92, 2), (0.68, 0)]):
        tuft("grass_%d_near" % k, 38, height, 0.26, 0.0034, 4, heads, 6)
        tuft("grass_%d_light" % k, 19, height, 0.26, 0.0058, 3)
    tuft("grass_far", 16, 0.74, 0.40, 0.013, 3)
    tuft("grass_sparse", 18, 0.74, 0.9, 0.03, 2)
    tuft("grass_short_near", 26, 0.27, 0.22, 0.0032, 4)
    tuft("grass_short_light", 13, 0.27, 0.22, 0.0055, 3)
