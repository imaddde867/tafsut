"""Clothes by cloth simulation in Blender: flat pieces of wool are dropped on a body that then moves into its pose.

The body goes from arms-out to its final pose over some frames, dragging the cloth with it, so the folds are
the ones the pose makes. Garments are cut like the real thing: rectangles with holes for head and arms.
"""
import os
import struct

import bpy
import numpy as np

import bl


def cache(path, frames):
    """Writes the positions of every frame in the .mdd format that Blender plays back."""
    with open(path, "wb") as f:
        f.write(struct.pack(">2i", len(frames), len(frames[0])))
        f.write(struct.pack(f">{len(frames)}f", *[i / 24.0 for i in range(len(frames))]))
        for v in frames:
            f.write(np.asarray(v, ">f4").tobytes())
    return path


class Mover:
    """A solid thing the cloth hangs on, with its own shape for every frame."""

    def __init__(self, name, frames, faces, thickness=.008, friction=12.0, folder="/tmp"):
        self.o = bl.mesh(name, frames[0], faces)
        path = cache(os.path.join(folder, name + ".mdd"), frames)
        c = self.o.modifiers.new("cache", "MESH_CACHE")
        c.cache_format = "MDD"
        c.filepath = path
        c.frame_start = 1
        c.forward_axis, c.up_axis = "POS_Y", "POS_Z"
        self.o.modifiers.new("hit", "COLLISION")
        k = self.o.collision
        k.thickness_outer = thickness
        k.thickness_inner = .03
        k.cloth_friction = friction
        k.damping = .6


def tunic(body=.62, sleeves=.92, length=1.0, flare=0.0, neck=.115, armhole=.22, step=.02, z=1.5, front=.19, back=.2,
          drop_front=.05, y0=0.0):
    """Woven to shape, like a T: front and back sewn at the shoulders, under the sleeves and down the sides.
    Returns verts, faces, uv (meters, per corner), row of each vertex."""
    nx = int(round(sleeves / step / 2)) * 2
    nz = int(round(length / step))
    hole = int(round(armhole / step))
    half = nx // 2
    bi = min(half, int(round(body / 2 / step)))            # columns from the middle to the side seam
    ids, v, faces, fuv = {}, [], [], []

    def put(side, i, j):
        c = abs(i - half)
        x0 = (i - half) * sleeves / nx
        seam = (j == 0 and abs(x0) >= neck - .001) or (c == bi and j >= hole) or (j == hole and c >= bi)
        key = ("s" if seam else side, i, j)
        if key not in ids:
            down = max(0.0, (j - hole) / max(1, nz - hole))
            x = x0 * (1 + flare * down)
            t = min(1.0, c / bi) if j >= hole or c <= bi else 1.0
            sgn = 0 if key[0] == "s" else (1 if side == "f" else -1)
            depth = (front if side == "f" else back) * (1 + flare * down)
            open_ = min(1, .35 + 1.2 * j / 8)
            dy = sgn * (depth * max(0.0, 1 - t ** 3) ** .5 * open_)
            if c > bi - 2 and j <= hole and sgn:           # the sleeve is a flat tube around the arm
                dy = sgn * max(abs(dy), .075 * np.sin(np.pi * min(1, (j + .5) / (hole + .5))) + .01)
            zz = z - length * j / nz
            if side == "f" and j < 5 and abs(x0) < neck:
                zz -= drop_front * (1 - (x0 / neck) ** 2) ** .5 * (1 - j / 5)
            ids[key] = len(v)
            v.append((x, y0 + dy, zz))
        return ids[key]

    for side in "fb":
        for j in range(nz):
            for i in range(nx):
                if j >= hole and min(abs(i - half), abs(i + 1 - half)) >= bi:
                    continue
                q = [put(side, i, j), put(side, i + 1, j), put(side, i + 1, j + 1), put(side, i, j + 1)]
                u = [((a - half) * sleeves / nx, -length * c / nz) for a, c in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))]
                if side == "b":                            # both sides must face out, or cloaks fall through them
                    u = [(a + 3.0, c) for a, c in u]
                    q, u = q[::-1], u[::-1]
                faces.append(q)
                fuv += u
    row = np.array([k[2] for k, _ in sorted(ids.items(), key=lambda t: t[1])])
    return np.array(v), faces, np.array(fuv), row


def cape(centre, top, length, opening, width, neck=(.10, .095), shoulder=(.31, .20), flare=.16, step=.022, wave=.05, fall=.13, across=None, closed=None):
    """A sheet hung around the neck like a cone. opening: direction in degrees (90 is forward) of the gap,
    width: the gap's angle. Returns verts, faces, uv, row, column share 0..1."""
    nv = int(round(length / step))
    nu = across or int(round((2 * np.pi - np.radians(width)) * .36 / step))
    v, faces, fuv = [], [], []
    for j in range(nv + 1):
        t = j / nv
        s = min(1, t * length / .2)
        rx = neck[0] + (shoulder[0] - neck[0]) * s ** .75 + flare * max(0, t - .17)
        ry = neck[1] + (shoulder[1] - neck[1]) * s ** .7 + flare * 1.1 * max(0, t - .17)
        gap = np.radians(width)
        if closed is not None:                             # the edges meet at the throat
            k = min(1, t * length / .34)
            gap = np.radians(closed + (width - closed) * k * k * (3 - 2 * k))
        a0, span = np.radians(opening) + gap / 2, 2 * np.pi - gap
        z = top - fall * s ** 1.8 - max(0, t * length - .2)
        for i in range(nu + 1):
            a = a0 + span * i / nu
            w = 1 + wave * t * np.sin(i * .62) + wave * .6 * t * np.sin(i * .23 + 1)
            v.append((centre[0] + np.cos(a) * rx * w, centre[1] + np.sin(a) * ry * w, z))
    for j in range(nv):
        for i in range(nu):
            q = j * (nu + 1) + i
            faces.append((q, q + nu + 1, q + nu + 2, q + 1))
            fuv += [(i * step, -j * step), (i * step, -(j + 1) * step), ((i + 1) * step, -(j + 1) * step), ((i + 1) * step, -j * step)]
    r = np.repeat(np.arange(nv + 1), nu + 1)
    return np.array(v), faces, np.array(fuv), r, np.tile(np.linspace(0, 1, nu + 1), nv + 1)


def around(v, row, centre, worn, gap=.022, folds=0.0):
    """Widens a cape until it starts outside everything already worn, arms included."""
    v = v.copy()
    c = np.array(centre)
    d = worn[:, :2] - c
    a, r = np.arctan2(d[:, 1], d[:, 0]), np.hypot(*d.T)
    bins = np.linspace(-np.pi, np.pi, 73)
    k = np.clip(np.digitize(a, bins) - 1, 0, 71)
    need = np.zeros(72)
    for j in range(1, row.max() + 1):
        i = row == j
        z = v[i, 2].min()
        near = (worn[:, 2] > z - .035) & (worn[:, 2] < z + .16)
        now = np.zeros(72)
        np.maximum.at(now, k[near], r[near])
        for _ in range(3):                                 # cloth spans from one bump to the next
            now = np.maximum(now, .5 * (np.roll(now, 1) + np.roll(now, -1)))
        for _ in range(3):
            now = np.maximum(now, .5 * (np.roll(now, 2) + np.roll(now, -2)))
        need = np.maximum(now + gap * (now > 0), need * .96)
        q = v[i, :2] - c
        l = np.hypot(*q.T)
        want = np.interp(np.arctan2(q[:, 1], q[:, 0]), (bins[1:] + bins[:-1]) / 2, need, period=2 * np.pi)
        turn = np.arctan2(q[:, 1], q[:, 0])
        more = folds * min(1, j / 14) * (1.4 + np.sin(15 * turn) + .6 * np.sin(8 * turn + 1))      # cloth to spare hangs in folds
        v[i, :2] = c + q * ((np.maximum(l, want) + more) / l)[:, None]
    return v


def hood(head, chin, size=.135, deep=.05, reach=.16, step=.016):
    """A deep hood, open at the face and closed at the throat, whose lower part spreads over the shoulders.
    head: middle of the skull, chin: height of the chin. Returns verts, faces, uv, share from top 0 to hem 1."""
    nu = 66
    top = head[2] + size + .012
    rows = []
    # from the crown down the sides: angle over the skull, then the neck, then out over the shoulders
    for t in np.linspace(.12, 1, 9):
        q = t * np.pi * .52
        rows.append((np.sin(q) * size * .93, head[2] + np.cos(q) * (size + .012)))
    for z in np.linspace(rows[-1][1] - .02, chin - .045, 7):
        k = (z - chin) / (head[2] - chin)
        rows.append((size * (.90 + .05 * k), z))
    z0 = rows[-1][1]
    for t in np.linspace(.12, 1, max(6, int(reach / step))):
        rows.append((size * .9 + reach * t ** .75, z0 - .015 - .10 * t ** 1.7))
    v, faces, fuv = [(head[0], head[1] - .01, top)], [], []
    brow, throat = head[2] + size * .42, chin - .03
    for r, z in rows:
        h = np.interp(z, [throat - .02, throat + .02, chin + .03, head[2] - .01, brow - .02, brow], [.05, .20, .62, .80, .52, 0.0])
        for i in range(nu + 1):
            a = np.pi / 2 + h + (2 * np.pi - 2 * h) * i / nu
            near = np.exp(-((np.sin(a) - 1) / .55) ** 2)            # the brim reaches forward past the face
            over = np.exp(-((z - head[2]) / (size * .9)) ** 2)
            back = max(0, -np.sin(a)) ** 1.5 * np.exp(-((z - head[2] + .01) / .09) ** 2)
            v.append((head[0] + np.cos(a) * r, head[1] + np.sin(a) * r * 1.12 + deep * near * over - .028 * back, z))
    along = np.concatenate([[0], np.cumsum([np.hypot(r1 - r0, z1 - z0) for (r0, z0), (r1, z1) in zip([(0, top)] + rows, rows)])])
    for i in range(nu):
        faces.append((0, 1 + i, 2 + i))
        fuv += [(.4, 0), (i * .0135, -along[1]), ((i + 1) * .0135, -along[1])]
    for j in range(len(rows) - 1):
        for i in range(nu):
            q = 1 + j * (nu + 1) + i
            faces.append((q, q + nu + 1, q + nu + 2, q + 1))
            fuv += [(i * .0135, -along[j + 1]), (i * .0135, -along[j + 2]), ((i + 1) * .0135, -along[j + 2]), ((i + 1) * .0135, -along[j + 1])]
    # above the face the two front edges are one
    v = np.array(v)
    remap = np.arange(len(v))
    for j, (r, z) in enumerate(rows):
        if z >= brow:
            remap[1 + j * (nu + 1) + nu] = 1 + j * (nu + 1)
    used, inv = np.unique(remap, return_inverse=True)
    share = np.concatenate([[0], np.repeat(np.linspace(0, 1, len(rows)), nu + 1)])[used]
    return v[used], [tuple(int(inv[i]) for i in f) for f in faces], np.array(fuv), share


def sheet(size, centre, step=.02, turn=0.0, sag=0.0):
    """A flat cloth lying in the air. sag bends its sides down a little so it starts falling the right way."""
    nx, ny = (int(round(s / step)) for s in size)
    x, y = np.meshgrid(np.linspace(-size[0] / 2, size[0] / 2, nx + 1), np.linspace(-size[1] / 2, size[1] / 2, ny + 1))
    c, s = np.cos(turn), np.sin(turn)
    p = np.stack([x.ravel(), y.ravel()], 1)
    z = centre[2] - sag * (np.abs(p[:, 0]) / (size[0] / 2)) ** 2 - sag * .6 * (np.abs(p[:, 1]) / (size[1] / 2)) ** 2
    v = np.stack([centre[0] + p[:, 0] * c - p[:, 1] * s, centre[1] + p[:, 0] * s + p[:, 1] * c, z], 1)
    faces, fuv = [], []
    for j in range(ny):
        for i in range(nx):
            q = j * (nx + 1) + i
            f = (q, q + 1, q + nx + 2, q + nx + 1)
            faces.append(f)
            fuv += [tuple(p[k]) for k in f]
    return v, faces, np.array(fuv), p


def simulate(o, frames, pin=None, belt=None, mass=.35, bend=.6, stiff=12.0, quality=7, self_hit=True, thickness=.006,
             shrink=.0, belt_shrink=.0, damping=5.0, air=1.0, gravity=(0, 0, -9.81), pin_stiffness=1.0, carried=None):
    """Runs the cloth and freezes the last frame into the mesh. Returns the coordinates of every frame."""
    s = bpy.context.scene
    s.gravity = gravity
    if carried is not None:                                # pinned points ride along these positions
        path = cache(carried[0], carried[1])
        k = o.modifiers.new("ride", "MESH_CACHE")
        k.cache_format, k.filepath, k.frame_start = "MDD", path, 1
        k.forward_axis, k.up_axis = "POS_Y", "POS_Z"
    m = o.modifiers.new("cloth", "CLOTH")
    c = m.settings
    c.quality = quality
    c.mass = mass
    c.tension_stiffness = c.compression_stiffness = stiff
    c.shear_stiffness = stiff * .4
    c.bending_stiffness = bend
    c.tension_damping = c.compression_damping = damping
    c.shear_damping = damping
    c.air_damping = air
    if pin is not None:
        g = o.vertex_groups.new(name="pin")
        for i, w in enumerate(pin):
            if w > 0:
                g.add([i], float(w), "REPLACE")
        c.vertex_group_mass = "pin"
        c.pin_stiffness = pin_stiffness
    if belt is not None:
        g = o.vertex_groups.new(name="belt")
        for i, w in enumerate(belt):
            if w > 0:
                g.add([i], float(w), "REPLACE")
        c.vertex_group_shrink = "belt"
        c.shrink_min, c.shrink_max = shrink, belt_shrink
    h = m.collision_settings
    h.collision_quality = 3
    h.distance_min = thickness
    h.use_self_collision = self_hit
    h.self_distance_min = thickness * .8
    h.self_friction = 8
    m.point_cache.frame_start = 1
    m.point_cache.frame_end = frames
    track = []
    for f in range(1, frames + 1):
        s.frame_set(f)
        track.append(bl.coords(o, True))
    v = track[-1]
    o.modifiers.clear()
    o.data.vertices.foreach_set("co", v.astype(np.float32).ravel())
    o.data.update()
    return track
