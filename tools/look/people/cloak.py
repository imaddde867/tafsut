"""The cloak and hood of the approved pictures (docs/look): a straight, slim cone of heavy wool that falls from
narrow shoulders to the calf, and a deep pointed hood. Hung on the stand-in's own body by a cloth simulation.
"""
import math

import bpy
import numpy as np
from mathutils import Vector, noise

import bl

NU, NV = 96, 66
OPENING = .75                                              # radians left open in front


def _uv_grid(P, nu, nv):
    """Meters along the cloth, per corner, the way it was woven."""
    G = P.reshape(nv + 1, nu + 1, 3)
    u = np.concatenate([np.zeros((nv + 1, 1)), np.cumsum(np.linalg.norm(np.diff(G, axis=1), axis=2), 1)], 1)
    u = u - u[:, nu // 2:nu // 2 + 1]
    u = np.linspace(-1, 1, nu + 1)[None] * np.maximum(np.abs(u).max(1).mean(), .3) * np.ones((nv + 1, 1))
    v = -np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(G, axis=0), axis=2).mean(1))])
    return np.stack([u, np.repeat(v[:, None], nu + 1, 1)], -1).reshape(-1, 2)


def _faces(nu, nv):
    q = (np.arange(nv)[:, None] * (nu + 1) + np.arange(nu)[None]).ravel()
    return np.stack([q, q + 1, q + nu + 2, q + nu + 1], 1)


def _dummy(p, middle, around=40):
    """A smooth tailor's dummy around all the points: the outline of every slice, seen from the middle."""
    a = np.linspace(-np.pi, np.pi, around, endpoint=False)
    d = np.stack([np.cos(a), np.sin(a)], 1)
    zs = np.arange(p[:, 2].min(), p[:, 2].max() + .001, .025)
    r = np.zeros((len(zs), around))
    for i, z in enumerate(zs):
        q = p[np.abs(p[:, 2] - z) < .03][:, :2] - middle[:2]
        if len(q):
            r[i] = np.maximum((q @ d.T).max(0), .03)
    for _ in range(2):
        r = .5 * r + .25 * (np.roll(r, 1, 1) + np.roll(r, -1, 1))
        r[1:-1] = .5 * r[1:-1] + .25 * (r[2:] + r[:-2])
    v = np.stack([middle[0] + r * d[:, 0], middle[1] + r * d[:, 1], np.repeat(zs[:, None], around, 1)], -1).reshape(-1, 3)
    f = [(i * around + k, i * around + (k + 1) % around, (i + 1) * around + (k + 1) % around, (i + 1) * around + k) for i in range(len(zs) - 1) for k in range(around)]
    f += [tuple(range(around))[::-1], tuple(range(len(v) - around, len(v)))]
    return v, f


def cloak(solids, shoulder, scale, middle, frames=70):
    """solids: points of what it falls on. shoulder: height of the collar. Returns v, faces, uv, row, column."""
    v = []
    for j in range(NV + 1):
        t = j / NV
        s = min(1, t / .17)
        rx = .105 + (.27 - .105) * s ** .75 + .11 * max(0, t - .17)
        ry = .10 + (.215 - .10) * s ** .7 + .16 * max(0, t - .17)
        z = .02 - .13 * s ** 1.9 - 1.17 * max(0, t - .17) / .83
        for i in range(NU + 1):
            op = OPENING * (1 - .3 * s)
            a = math.pi / 2 + op / 2 + (2 * math.pi - op) * i / NU
            wv = 1 + .05 * t * math.sin(i * .93) + .03 * t * math.sin(i * .29 + 1)
            v.append((math.cos(a) * rx * wv * scale + middle[0], (-.01 + math.sin(a) * ry * wv) * scale + middle[1], z * scale + shoulder))
    v = np.array(v)
    f = _faces(NU, NV)
    body = bl.mesh("hang_on", *_dummy(np.concatenate(solids), np.array([*middle, 0])))
    body.modifiers.new("c", "COLLISION")
    body.collision.thickness_outer = .010
    body.collision.cloth_friction = 8
    o = bl.mesh("cloak_sim", v, [tuple(map(int, q)) for q in f])
    g = o.vertex_groups.new(name="pin")
    g.add(list(range((NU + 1) * 7)), 1, "REPLACE")
    m = o.modifiers.new("cl", "CLOTH")
    s = m.settings
    s.quality, s.mass, s.vertex_group_mass = 5, .18, "pin"
    s.tension_stiffness = s.compression_stiffness = 18
    s.bending_stiffness, s.air_damping = .25, 1.2
    m.collision_settings.collision_quality, m.collision_settings.distance_min = 3, .010
    m.collision_settings.use_self_collision = False
    m.point_cache.frame_end = frames
    scene = bpy.context.scene
    old = scene.gravity.copy()
    scene.gravity = (0, 0, -9.0)
    scene.frame_start, scene.frame_end = 1, frames
    for fr in range(1, frames + 1):
        scene.frame_set(fr)
    e = o.evaluated_get(bpy.context.evaluated_depsgraph_get())
    out = np.empty(len(v) * 3, np.float32)
    e.data.vertices.foreach_get("co", out)
    out = out.reshape(-1, 3).astype(float)
    scene.gravity = old
    for x in (o, body):
        bpy.data.objects.remove(x)
    row, col = np.divmod(np.arange(len(v)), NU + 1)
    return out, f, _uv_grid(v, NU, NV)[f.ravel()], row.astype(float), col / NU


def boots(path):
    """The tall laced boots of the approved figure, taken out of its walking pose. Left and right: v, faces, uv."""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    new = [o for o in bpy.data.objects if o not in before]
    o = [x for x in new if x.type == "MESH"][0]
    v = np.array([o.matrix_world @ x.co for x in o.data.vertices])
    f = np.array([p.vertices[:] for p in o.data.polygons])
    uv = np.array([x.uv for x in o.data.uv_layers[0].data])[np.array([p.loop_indices[:] for p in o.data.polygons])]
    for x in new:
        bpy.data.objects.remove(x)
    for x in list(bpy.data.materials):                     # or the game's own "boots" becomes "boots.001"
        if not x.users or x.name.startswith("boots"):
            bpy.data.materials.remove(x)
    out = {}
    for side, s, turn in (("R", 1, .20), ("L", -1, -.20)):
        pick = (v[f][:, :, 2] < .62).all(1) & (v[f][:, :, 0] * s > 0).all(1)
        used, inv = np.unique(f[pick], return_inverse=True)
        q = v[used] - [0, 0, .95]
        c, n = np.cos(turn), np.sin(turn)
        q = np.stack([q[:, 0], q[:, 1] * c - q[:, 2] * n, q[:, 1] * n + q[:, 2] * c + .95], 1)
        out[side] = (q, inv.reshape(-1, 3), uv[pick].reshape(-1, 2))
    return out


def hood(at, scale, n=80, K=50):
    """A deep pointed burnous hood around a point inside the head."""
    sm = lambda a, b, x: min(1, max(0, (x - a) / (b - a))) ** 2 * (3 - 2 * min(1, max(0, (x - a) / (b - a))))
    v = []
    for j in range(K + 1):
        t = j / K
        an = t * math.pi * .97
        for i in range(n + 1):
            op = 1.40 * (1 - .25 * t) * sm(0, .34, t)
            a = math.pi / 2 + op / 2 + (2 * math.pi - op) * i / n
            r = math.sin(an) ** .6
            spread = sm(.62, 1, t)
            z = .185 * math.cos(an) - (.06 * (t - .8) / .2 if t >= .8 else 0)
            rr = .150 * r + spread * .125
            fo = 1 + .05 * spread * math.sin(a * 8) + .02 * math.sin(a * 5 + t * 9)
            back = max(0, -math.sin(a))
            tip = (1 - sm(0, .55, t)) * back ** 1.5
            p = [math.cos(a) * rr * .97 * fo, math.sin(a) * rr * 1.08 * fo - .085 * tip, z + .035 * (1 - sm(0, .4, t)) - .05 * tip]
            w = noise.noise(Vector((p[0] * 7, p[1] * 7, (p[2] + 1.665) * 9))) * .018
            v.append((p[0] + w, p[1], p[2] + w * .6))
    v = np.array(v)
    f = _faces(n, K)
    uv = _uv_grid(v, n, K)[f.ravel()]
    return v * scale + at, f, uv
