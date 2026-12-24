"""Barley, reeds and a third dwarf grass made of plain blades, and the two scanned cliffs brought down to a weight a game can carry.

  python tools/look/build_small.py <project folder> <folder with the Poly Haven downloads namaqualand_cliff_01 and _02>"""
import os
import shutil
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from meshio import write_glb

ROOT, SRC = sys.argv[1], sys.argv[2]
OUT = ROOT + "/assets/models/valley/nature/"


def blade(rng, base, turn, length, width, droop, parts, red=0.0, start=0.0):
    """One ribbon that rises from base and bends over. -> v, n, c, f"""
    t = np.linspace(0, 1, parts + 1)
    out = np.array([np.cos(turn), 0, np.sin(turn)])
    side = np.array([-np.sin(turn), 0, np.cos(turn)])
    angle = start + droop * t ** 1.5
    step = length / parts
    mid = np.zeros((parts + 1, 3))
    for i in range(1, parts + 1):
        a = (angle[i] + angle[i - 1]) / 2
        mid[i] = mid[i - 1] + (out * np.sin(a) + np.array([0, 1, 0]) * np.cos(a)) * step
    mid += base
    w = width * np.clip(1.05 - t ** 2.2, 0.04, 1)[:, None] * 0.5
    v = np.concatenate([mid - side * w, mid + side * w])
    n = np.stack([out * np.cos(a) - np.array([0, 1, 0]) * np.sin(a) for a in angle])
    n = -np.concatenate([n + side * -.3, n + side * .3])
    n /= np.linalg.norm(n, axis=1, keepdims=True)
    k = parts + 1
    f = np.concatenate([[[i, i + 1, i + k], [i + 1, i + k + 1, i + k]] for i in range(parts)])
    return v, n, np.tile([red, 0, 0], (2 * k, 1)), f


def ear(top, along, length, width, red=1.0):
    """A slim spindle: an ear of barley, or the plume of a reed."""
    along = along / np.linalg.norm(along)
    x = np.cross(along, [0.3, 0.1, 0.9])
    x /= np.linalg.norm(x)
    y = np.cross(along, x)
    v, n = [top], [-along]
    for t, r in ((.25, 1), (.7, .75)):
        for a in np.arange(4) * np.pi / 2:
            d = x * np.cos(a) + y * np.sin(a)
            v.append(top + along * length * t + d * width * r * .5)
            n.append(d)
    v.append(top + along * length)
    n.append(along)
    f = []
    for i in range(4):
        j = (i + 1) % 4
        f += [[0, 1 + j, 1 + i], [1 + i, 1 + j, 5 + i], [1 + j, 5 + j, 5 + i], [5 + i, 5 + j, 9]]
    return np.array(v), np.array(n), np.tile([red, 0, 0], (10, 1)), np.array(f)


def join(parts):
    v, n, c, f, k = [], [], [], [], 0
    for a, b, d, e in parts:
        v.append(a), n.append(b), c.append(d), f.append(e + k)
        k += len(a)
    return dict(v=np.concatenate(v), n=np.concatenate(n), c=np.concatenate(c), f=np.concatenate(f))


def barley(seed, stalks):
    rng = np.random.default_rng(seed)
    parts = []
    for _ in range(stalks):
        base = np.array([rng.normal(0, .07), 0, rng.normal(0, .07)])
        turn, h = rng.uniform(0, 6.28), rng.uniform(.62, .84)
        s = blade(rng, base, turn, h, .007, rng.uniform(.2, .55), 3)
        parts.append(s)
        top, below = (s[0][3] + s[0][7]) / 2, (s[0][2] + s[0][6]) / 2
        d = top - below
        parts.append(ear(top, d + np.array([0, -.10, 0]), .095, .017))
        for q in range(4):      # the beard
            a = d / np.linalg.norm(d) + rng.normal(0, .22, 3)
            tip = top + a * rng.uniform(.15, .2)
            m = top + d / np.linalg.norm(d) * .05
            sd = np.array([.0012, 0, .0012])
            parts.append((np.array([m - sd, m + sd, tip]), np.tile([0, 1., 0], (3, 1)), np.tile([.8, 0, 0], (3, 1)), np.array([[0, 1, 2]])))
        for q in range(2):
            parts.append(blade(rng, base + (top - base) * rng.uniform(.15, .55), rng.uniform(0, 6.28), rng.uniform(.16, .27), .010, 1.7, 3, start=.4))
    return join(parts)


def reed(seed, stalks):
    rng = np.random.default_rng(seed)
    parts = []
    for _ in range(stalks):
        base = np.array([rng.normal(0, .22), 0, rng.normal(0, .22)])
        turn, h = rng.uniform(0, 6.28), rng.uniform(1.35, 2.3)
        s = blade(rng, base, turn, h, .013, rng.uniform(.05, .22), 4)
        parts.append(s)
        top, below = (s[0][4] + s[0][9]) / 2, (s[0][3] + s[0][8]) / 2
        if rng.random() < .6:   # the brown head of a bulrush
            parts.append(ear(top - (top - below) * .4, top - below, .17, .03))
        for q in range(5):
            t = rng.uniform(.12, .85)
            parts.append(blade(rng, base + (top - base) * t, rng.uniform(0, 6.28), rng.uniform(.4, .75), .022, rng.uniform(1.0, 2.0), 4, start=.25))
    return join(parts)


def cliff(i, target):
    import bpy
    name = "namaqualand_cliff_0%d" % (i + 1)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath="%s/%s/%s.gltf" % (SRC, name, name))
    o = [o for o in bpy.data.objects if o.type == "MESH"][0]
    bpy.context.view_layer.objects.active = o
    m = o.modifiers.new("d", "DECIMATE")
    m.ratio = target / len(o.data.polygons)
    bpy.ops.object.modifier_apply(modifier="d")
    me = o.data
    co = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", co)
    W = np.array(o.matrix_world)
    co = co.reshape(-1, 3) @ W[:3, :3].T + W[:3, 3]
    me.calc_loop_triangles()
    tri = np.empty(len(me.loop_triangles) * 3, np.int32)
    me.loop_triangles.foreach_get("loops", tri)
    li = np.empty(len(me.loops), np.int32)
    me.loops.foreach_get("vertex_index", li)
    uv = np.empty(len(me.loops) * 2, np.float32)
    me.uv_layers[0].data.foreach_get("uv", uv)
    n = np.empty(len(me.loops) * 3, np.float32)
    me.corner_normals.foreach_get("vector", n)
    key = np.concatenate([co[li], n.reshape(-1, 3) @ W[:3, :3].T, uv.reshape(-1, 2)], 1).astype(np.float32)
    u, inv = np.unique(key.round(4), axis=0, return_inverse=True)
    g = lambda a: np.stack([a[:, 0], a[:, 2], -a[:, 1]], 1)     # Blender's z is up
    write_glb(OUT + "cliff_%d.glb" % i, {"Cliff": [dict(v=g(u[:, :3]), n=g(u[:, 3:6]), uv=np.stack([u[:, 6], 1 - u[:, 7]], 1), f=inv.ravel()[tri].reshape(-1, 3))]})
    print(name, len(tri) // 3, g(u[:, :3]).min(0), g(u[:, :3]).max(0))
    size = "%dk" % (i + 1)
    for part, ours in (("diff", "albedo"), ("nor_gl", "normal")):
        shutil.copyfile("%s/%s/textures/%s_%s_%s.jpg" % (SRC, name, name, part, size), "%s/assets/textures/look/cliff_%d_%s.jpg" % (ROOT, i, ours))


for k in range(2):
    write_glb(OUT + "barley_%d.glb" % k, {"Barley": [barley(k, 6)]})
    write_glb(OUT + "reed_%d.glb" % k, {"Reed": [reed(20 + k, 5)]})
cliff(0, 20000)
cliff(1, 34000)
