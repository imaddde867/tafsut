"""Human bodies from the MakeHuman base mesh (CC0), worked out with plain numbers.

Loads base.obj, mixes the shape targets, and poses the result with MakeHuman's own rig and weights.
Everything comes out in meters, z up, facing +y, which the glTF exporter turns into Godot's -z.
"""
import json
import os

import numpy as np
from scipy.spatial.transform import Rotation as R

TO_US = np.array([[-1, 0, 0], [0, 0, 1], [0, 1, 0]]) * 0.1


class Base:
    def __init__(self, data):
        self.data = data
        v, vt, self.faces, self.face_uv, self.group = [], [], [], [], []
        g = ""
        for line in open(os.path.join(data, "3dobjs/base.obj")):
            p = line.split()
            if not p:
                continue
            if p[0] == "v":
                v.append([float(x) for x in p[1:4]])
            elif p[0] == "vt":
                vt.append([float(x) for x in p[1:3]])
            elif p[0] == "g":
                g = p[1]
            elif p[0] == "f":
                q = [x.split("/") for x in p[1:]]
                self.faces.append([int(x[0]) - 1 for x in q])
                self.face_uv.append([int(x[1]) - 1 for x in q])
                self.group.append(g)
        self.v = np.array(v)
        self.vt = np.array(vt)
        self.faces = np.array(self.faces)
        self.face_uv = np.array(self.face_uv)
        self.group = np.array(self.group)
        self.targets = {}
        rig = json.load(open(os.path.join(data, "rigs/default.mhskel")))
        self.joints = rig["joints"]
        self.bones = rig["bones"]
        order, done = [], set()
        while len(order) < len(self.bones):
            for n, b in self.bones.items():
                if n not in done and (b["parent"] is None or b["parent"] in done):
                    order.append(n)
                    done.add(n)
        self.order = order
        w = json.load(open(os.path.join(data, "rigs/default_weights.mhw")))["weights"]
        self.w = np.zeros((len(self.v), len(order)), np.float32)
        for i, n in enumerate(order):
            for vi, x in w.get(n, []):
                self.w[int(vi), i] = x
        self.w /= np.maximum(self.w.sum(1, keepdims=True), 1e-6)

    def target(self, name):
        if name not in self.targets:
            idx, d = [], []
            for line in open(os.path.join(self.data, "targets", name + ".target")):
                if line.startswith("#"):
                    continue
                p = line.split()
                if len(p) == 4:
                    idx.append(int(p[0]))
                    d.append([float(x) for x in p[1:]])
            self.targets[name] = (np.array(idx, int), np.array(d).reshape(-1, 3))
        return self.targets[name]

    def shape(self, male=1.0, age=25.0, muscle=0.5, weight=0.5, height=0.5, ideal=0.5, race=None, details=None):
        """age in years; muscle, weight, height, ideal from 0 to 1; race {african, asian, caucasian} shares."""
        race = race or {"caucasian": 1.0}
        v = self.v.copy()

        def add(name, x):
            if abs(x) > 1e-4:
                idx, d = self.target(name)
                v[idx] += d * x

        knots = [("baby", 1.0), ("child", 10.0), ("young", 25.0), ("old", 90.0)]
        ages = {}
        for (a, x0), (b, x1) in zip(knots, knots[1:]):
            if x0 <= age <= x1:
                t = (age - x0) / (x1 - x0)
                ages = {a: 1 - t, b: t}

        def three(x, name):
            lo, hi = max(0.0, 1 - 2 * x), max(0.0, 2 * x - 1)
            return {"min" + name: lo, "average" + name: 1 - lo - hi, "max" + name: hi}

        for sex, s in (("male", male), ("female", 1 - male)):
            for a, wa in ages.items():
                for r, wr in race.items():
                    add(f"macrodetails/{r}-{sex}-{a}", s * wa * wr)
                for m, wm in three(muscle, "muscle").items():
                    for w, ww in three(weight, "weight").items():
                        k = s * wa * wm * ww
                        add(f"macrodetails/universal-{sex}-{a}-{m}-{w}", k)
                        add(f"macrodetails/height/{sex}-{a}-{m}-{w}-" + ("maxheight" if height > .5 else "minheight"), k * abs(2 * height - 1))
                        add(f"macrodetails/proportions/{sex}-{a}-{m}-{w}-" + ("idealproportions" if ideal > .5 else "uncommonproportions"), k * abs(2 * ideal - 1))
        for name, x in (details or {}).items():
            d, n = name.rsplit("/", 1)
            for n in ([n.replace("lr-", "l-"), n.replace("lr-", "r-")] if n.startswith("lr-") else
                      [n.replace("-lr-", "-left-"), n.replace("-lr-", "-right-")] if "-lr-" in n else [n]):
                add(f"{d}/{n}", x)
        return v


class Body:
    """One person: shaped vertices, joints, and a pose made of small steps."""

    def __init__(self, base, tall=None, **shape):
        self.base = base
        raw = base.shape(**shape)
        body = np.unique(base.faces[base.group == "body"])
        raw[:, 1] -= raw[body, 1].min()
        self.v = raw @ TO_US.T
        self.scale = tall / self.v[body, 2].max() if tall else 1.0
        self.v *= self.scale
        self.height = self.v[body, 2].max()
        self.names = base.order
        self.at = {n: i for i, n in enumerate(self.names)}
        self.parent = [self.at.get(base.bones[n]["parent"], -1) for n in self.names]
        self.head = np.array([self.v[base.joints[base.bones[n]["head"]]].mean(0) for n in self.names])
        self.tail = np.array([self.v[base.joints[base.bones[n]["tail"]]].mean(0) for n in self.names])
        self.local = [R.identity() for _ in self.names]   # turn of each bone against its parent, in world axes at rest
        self.shift = np.zeros(3)

    def copy_pose(self):
        return [r for r in self.local], self.shift.copy()

    def matrices(self, local=None, shift=None):
        local = self.local if local is None else local
        shift = self.shift if shift is None else shift
        M = np.zeros((len(self.names), 4, 4))
        for i, p in enumerate(self.parent):
            m = np.eye(4)
            m[:3, :3] = local[i].as_matrix()
            m[:3, 3] = self.head[i] - m[:3, :3] @ self.head[i]
            if p < 0:
                m[:3, 3] += shift
                M[i] = m
            else:
                M[i] = M[p] @ m
        return M

    def world(self, name, tail=False, M=None):
        i = self.at[name]
        M = self.matrices() if M is None else M
        q = self.tail[i] if tail else self.head[i]
        return M[i][:3, :3] @ q + M[i][:3, 3]

    def turn(self, name, axis, deg):
        """Turn a bone around an axis given in the world at rest (x right, y forward, z up)."""
        i = self.at[name]
        self.local[i] = R.from_rotvec(np.radians(deg) * np.array(axis, float) / np.linalg.norm(axis)) * self.local[i]

    def turn_world(self, name, rot):
        """Apply a turn in posed world space around the bone's head."""
        i = self.at[name]
        M = self.matrices()
        p = self.parent[i]
        P = R.from_matrix(M[p][:3, :3]) if p >= 0 else R.identity()
        self.local[i] = P.inv() * rot * P * self.local[i]

    def aim(self, name, tip, direction):
        """Swing a bone so the line from its head to the joint `tip` points along direction."""
        M = self.matrices()
        a = self.world(name, M=M)
        b = self.world(tip, M=M) if tip in self.at else self.world(name, True, M)
        self.turn_world(name, between(b - a, direction))

    def ik(self, a, b, c, target, pole):
        """Two-part limb a-b-c reaches the target, bending toward pole. Returns how far it misses."""
        M = self.matrices()
        A, B, C = self.world(a, M=M), self.world(b, M=M), self.world(c, M=M)
        l1, l2 = np.linalg.norm(B - A), np.linalg.norm(C - B)
        to = np.array(target, float) - A
        d = np.clip(np.linalg.norm(to), abs(l1 - l2) + .01, (l1 + l2) * .998)
        u = to / np.linalg.norm(to)
        side = np.array(pole, float) - u * np.dot(pole, u)
        side /= np.linalg.norm(side)
        x = np.clip((l1 * l1 + d * d - l2 * l2) / (2 * l1 * d), -1, 1)
        J = A + u * l1 * x + side * l1 * np.sqrt(1 - x * x)
        self.aim(a, b, J - A)
        self.aim(b, c, A + u * d - J)
        return np.linalg.norm(self.world(c) - target)

    def skin(self, local=None, shift=None, v=None):
        M = self.matrices(local, shift)
        v = self.v if v is None else v
        T = np.tensordot(self.base.w, M, (1, 0))
        out = np.einsum("nij,nj->ni", T[:, :3, :3], v) + T[:, :3, 3]
        none = self.base.w.sum(1) < .5
        out[none] = v[none]
        return out

    def blend(self, a, b, t):
        """A pose between two poses."""
        out = []
        for x, y in zip(a[0], b[0]):
            out.append(R.from_rotvec((y * x.inv()).as_rotvec() * t) * x)
        return out, a[1] * (1 - t) + b[1] * t


def between(a, b):
    a, b = a / np.linalg.norm(a), b / np.linalg.norm(b)
    c = np.cross(a, b)
    s, k = np.linalg.norm(c), np.dot(a, b)
    if s < 1e-8:
        return R.identity()
    return R.from_rotvec(c / s * np.arctan2(s, k))
