"""Dresses one person: poses the body, drops the clothes on it, saves the result for finish.py.

  python dress.py MAKEHUMAN_DATA OUT_DIR person [person ...]
"""
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bl
import drape
import mh
import pose
from cast import D


def smooth(t):
    t = np.clip(t, 0, 1)
    return t * t * (3 - 2 * t)


def quads(faces, uv):
    """All faces as rows of four, with their corners' uv; a triangle repeats its last corner."""
    f4, u4, k = [], [], 0
    for f in faces:
        q, u = list(f), list(uv[k:k + len(f)])
        k += len(f)
        f4.append(q + [q[-1]] * (4 - len(q)))
        u4 += u + [u[-1]] * (4 - len(u))
    return np.array(f4), np.array(u4)


class Dresser:
    def __init__(self, base, who, out, frames=120, start=12, move=50):
        bl.clear()
        self.base, self.who, self.out, self.frames = base, who, out, frames
        b = self.b = mh.Body(base, **D[who])
        rest = b.copy_pose()
        pose.arms_out(b)
        spread = b.copy_pose()
        b.local, b.shift = [r for r in rest[0]], rest[1]
        self.info = getattr(pose, who)(b)
        end = b.copy_pose()
        self.faces = base.faces[base.group == "body"]
        # hands and toes only slow the cloth down
        w = base.w[:, [i for i, n in enumerate(b.names) if n.startswith(("finger", "toe", "eye", "tongue", "oris"))]].sum(1)
        self.hit = self.faces[w[self.faces].max(1) < .5]
        track = []
        for i in range(1, frames + 1):
            track.append(b.skin(*b.blend(spread, end, smooth((i - start) / move))))
        self.first, self.last, self.track = track[0], track[-1], track
        drape.Mover("body", track, self.hit, folder=out)
        g = 3.0
        drape.Mover("ground", [np.array([[-g, -g, 0], [g, -g, 0], [g, g, 0], [-g, g, 0]], float)] * 2, [(0, 1, 2, 3)], folder=out)
        self.pieces = {}
        near = np.abs(np.abs(self.first[:, 0]) - .12 * b.height / 1.72) < .03
        near &= (self.first[:, 2] > b.height * .7) & (self.first[:, 2] < self.first[:, 2].max() - .235 * b.height / 1.72) & (np.abs(self.first[:, 1]) < .2)
        self.shoulder = np.percentile(self.first[near][:, 2], 99)
        self.waist = b.head[b.at["spine04"]][2] + .01

    def block(self, name, v, faces):
        drape.Mover(name, [np.asarray(v, float)] * 2, faces, folder=self.out)

    def add(self, name, v, faces, uv, solid=True, frames=None, **k):
        t = time.time()
        o = bl.mesh(name, v, faces, uv)
        import bpy
        hidden = []
        track = drape.simulate(o, frames or self.frames, **k)
        f4, u4 = quads(faces, uv)
        self.pieces[name] = dict(v=track[-1], faces=f4, uv=u4)
        bpy.data.objects.remove(o)
        if solid:
            drape.Mover(name + "_hit", track, faces, thickness=.006, folder=self.out)
        print(self.who, name, len(v), "points", round(time.time() - t), "s", flush=True)
        return track[-1]

    def ride(self, v, ids, settle=10, off=.008):
        """Where the points ids of a garment go when they are sewn to the skin right under them."""
        tri = np.concatenate([self.faces[:, [0, 1, 2]], self.faces[:, [0, 2, 3]]])
        near = np.linalg.norm(self.first[tri].mean(1)[:, None] - v[ids][None], axis=2).argmin(0)
        t = tri[near]

        def spot(body):
            a, b, c = (body[t[:, k]] for k in range(3))
            n = np.cross(b - a, c - a)
            return (a + b + c) / 3 + n / np.linalg.norm(n, axis=1, keepdims=True) * off
        out = []
        for i, body in enumerate(self.track):
            k = smooth(i / settle)
            p = np.array(v)
            p[ids] = v[ids] * (1 - k) + spot(body) * k
            out.append(p)
        return out

    def tunic(self, name="tunic", belt=None, belt_at=0.0, shrink=.40, sim=None, hold=False, **cut):
        v, f, uv, row = drape.tunic(z=self.shoulder + .025, **cut)
        if hold:                                           # keeps the shoulder seams on somebody who bends far over
            ids = np.where((row == 0) & (np.abs(v[:, 0]) < cut["neck"] + .07))[0]
            pin = np.zeros(len(v))
            pin[ids] = 1
            sim = dict(sim or {}, pin=pin, carried=(os.path.join(self.out, name + "_ride.mdd"), self.ride(v, ids)))
        zz = self.shoulder + .025 - row * cut.get("step", .02)
        g = None
        if belt:
            g = np.exp(-((zz - self.waist - belt_at) / belt) ** 2)
            g[g < .1] = 0
        return self.add(name, v, f, uv, belt=g, belt_shrink=shrink if belt else 0, **(sim or {}))

    def freeze(self):
        """From here on everything already worn stands still in its last frame, so cloaks settle quickly."""
        import bpy
        for o in list(bpy.context.scene.objects):
            bpy.data.objects.remove(o)
        drape.Mover("body_still", [self.last] * 2, self.hit, folder=self.out)
        g = 3.0
        drape.Mover("ground_still", [np.array([[-g, -g, 0], [g, -g, 0], [g, g, 0], [-g, g, 0]], float)] * 2, [(0, 1, 2, 3)], folder=self.out)
        for n, p in self.pieces.items():
            drape.Mover(n + "_still", [p["v"]] * 2, p["faces"], thickness=.008, folder=self.out)

    def worn(self):
        return np.concatenate([self.last] + [p["v"] for p in self.pieces.values()])

    def save(self):
        d = dict(body=self.last, names=np.array(list(self.pieces)))
        for n, p in self.pieces.items():
            for k, x in p.items():
                d[n + "/" + k] = x
        np.savez_compressed(os.path.join(self.out, self.who + "_worn.npz"), **d)


def seat_block(top, half=.17, y=-.16):
    """Stand-in for the stone somebody sits on."""
    x = half
    v = [(sx * x * (1 if z else 1.15), y + sy * x * .8 * (1 if z else 1.15), z) for z in (0, top) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    return np.array(v), [(4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]


def ball(centre, turn, size, n=16):
    a, t = np.meshgrid(np.arange(n) * 2 * np.pi / n, np.linspace(.06, np.pi - .06, 9))
    v = centre + (np.stack([np.cos(a) * np.sin(t), np.sin(a) * np.sin(t), np.cos(t)], -1).reshape(-1, 3) * size) @ turn.T
    return v, [(j * n + i, (j + 1) * n + i, (j + 1) * n + (i + 1) % n, j * n + (i + 1) % n) for j in range(8) for i in range(n)]


def shepherd(d):
    d.tunic(neck=.098, body=.66, sleeves=.98, length=1.02, flare=.12, belt=.018, shrink=.44, armhole=.21)


def watcher(d):
    d.tunic(neck=.098, body=.64, sleeves=.96, length=1.0, flare=.10, belt=.018, shrink=.42, armhole=.21)
    d.freeze()
    top = d.shoulder + .035
    v, f, uv, row, col = drape.cape((0, .015), top, 1.16, 62, 52, closed=9, neck=(.108, .098), shoulder=(.33, .27), flare=.22, step=.022)
    v = drape.around(v, row, (0, .015), d.worn())
    pin = np.where(row == 0, 1.0, np.where(row == 1, .6, 0)) * 1.0
    d.add("cloak", v, f, uv, frames=70, pin=pin, mass=.6, bend=2.5, stiff=16, self_hit=True, solid=False)


def elder(d):
    d.block("seat", *seat_block(d.info["seat"]))
    d.tunic(neck=.090, body=.72, sleeves=1.10, length=1.14, flare=.10, armhole=.21, hold=True, sim=dict(bend=.8))
    d.freeze()
    h = d.b.world("head", True)
    T = d.b.matrices()[d.b.at["head"]][:3, :3]
    d.block("guard", *ball(d.b.world("head") + T @ np.array([0, .115, .035]), T, (.088, .085, .115)))   # keeps the cloth out of her face
    v, f, uv, p = drape.sheet((1.16, .90), (h[0], h[1] - .365, h[2] + .035), step=.018, sag=.10)
    pin = np.where((np.abs(p[:, 0]) < .045) & (np.abs(p[:, 1] - .37) < .05), 1.0, 0)
    d.add("shawl", v, f, uv, frames=80, pin=pin, mass=.4, bend=.6, stiff=10, solid=False)


def grinder(d):
    d.tunic(hold=True, neck=.088, body=.68, sleeves=.98, length=1.06, flare=.12, belt=.02, belt_at=.03, shrink=.40, armhole=.21, sim=dict(bend=.7))


def jar_woman(d):
    d.tunic(neck=.090, body=.66, sleeves=.96, length=1.26, flare=.14, belt=.02, belt_at=.04, shrink=.42, armhole=.21, sim=dict(bend=.6))


def mender(d):
    d.block("seat", *seat_block(d.info["seat"]))
    d.tunic(neck=.098, body=.74, sleeves=1.02, length=1.10, flare=.08, belt=.018, shrink=.32, armhole=.23, sim=dict(bend=.8))


def child(d):
    d.tunic(neck=.085, body=.54, sleeves=.76, length=.80, flare=.14, armhole=.18, step=.018, front=.16, back=.17)


def round_off(v, faces, times, where=None):
    """Softens a cloth a little, open edges left alone."""
    e = {}
    for q in faces:
        for i in range(len(q)):
            k = tuple(sorted((q[i], q[(i + 1) % len(q)])))
            e[k] = e.get(k, 0) + 1
    k = np.array(list(e))
    free = np.ones(len(v), bool)
    free[np.unique([a for a, c in e.items() if c == 1])] = False
    if where is not None:
        free &= where
    v = v.copy()
    for _ in range(times):
        total, n = np.zeros_like(v), np.zeros(len(v))
        for a, b in ((0, 1), (1, 0)):
            np.add.at(total, k[:, a], v[k[:, b]])
            np.add.at(n, k[:, a], 1)
        v[free] = .4 * v[free] + .6 * (total / n[:, None])[free]
    return v


def wanderer(d):
    d.tunic(neck=.090, body=.58, sleeves=.82, length=1.00, flare=.16, belt=.02, shrink=.40, armhole=.19)
    d.freeze()
    top = d.shoulder + .035
    v, f, uv, row, col = drape.cape((0, .01), top, 1.34, 90, 50, closed=10, neck=(.106, .095), shoulder=(.265, .19), flare=.12, step=.021, wave=.12)
    v = drape.around(v, row, (0, .01), d.worn(), gap=.014, folds=.030)
    pin = np.where(row == 0, 1.0, np.where(row == 1, .5, 0))
    d.add("cloak", v, f, uv, frames=80, pin=pin, mass=.6, bend=1.6, stiff=16)
    d.pieces["cloak"] |= dict(row=row, col=col)
    h = d.b.world("head") * .45 + d.b.world("head", True) * .55
    chin = d.b.world("jaw", True)[2]
    v, f, uv, share = drape.hood(h + [0, .006, .004], chin, size=.122, deep=.080, reach=.085)
    e = {}
    for q in f:
        for i in range(len(q)):
            k = tuple(sorted((q[i], q[(i + 1) % len(q)])))
            e[k] = e.get(k, 0) + 1
    brim = np.zeros(len(v), bool)
    brim[np.unique([k for k, c in e.items() if c == 1])] = True
    brim &= (v[:, 2] > chin + .01) & (share < .8)
    pin = np.where(brim, .85, np.where(share < .22, .45, 0))                 # a wire of stiff hem holds the opening forward
    d.add("hood", v, f, uv, frames=40, pin=pin, mass=.40, bend=6.0, stiff=20, solid=False)
    d.pieces["hood"]["v"] = round_off(d.pieces["hood"]["v"], f, 10, share < .32)
    hem = [k for k, c in e.items() if c == 1]
    v = d.pieces["hood"]["v"]
    for _ in range(8):                                     # no corners along the opening
        total, n = np.zeros_like(v), np.zeros(len(v))
        for a, b in hem:
            total[a] += v[b]
            total[b] += v[a]
            n[[a, b]] += 1
        two = n == 2
        v[two] = .5 * v[two] + .5 * total[two] / 2
    d.pieces["hood"]["v"] = round_off(v, f, 3, share > .3)


if __name__ == "__main__":
    data, out = sys.argv[1:3]
    os.makedirs(out, exist_ok=True)
    base = mh.Base(data)
    for who in sys.argv[3:]:
        d = Dresser(base, who, out)
        globals()[who](d)
        d.save()
