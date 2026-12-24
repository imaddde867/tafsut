"""The saddle quern and its rubbing stone, for the woman who grinds.

  python quern.py QUERN_SCAN.glb ROCKS_DIR OUT.glb
The lower stone is a scan of a real one: "Saddle Quern - Rothe House" by Kilkenny3D (CC0), made lighter.
The rubbing stone is a Poly Haven stone (CC0) squashed into a loaf. Nodes: Stone and Rubber, as the game expects.
"""
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bl
import finish

scan, rocks, out = sys.argv[1:4]
bl.clear()


def take(path):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    bpy.context.view_layer.update()
    new = [o for o in bpy.data.objects if o not in before]
    m = [o for o in new if o.type == "MESH"]
    for o in m:
        w = o.matrix_world.copy()
        o.parent = None
        o.data.transform(w)
        o.matrix_world = Matrix()
    for o in new:
        if o.type != "MESH":
            bpy.data.objects.remove(o)
    bpy.ops.object.select_all(action="DESELECT")
    for o in m:
        o.select_set(True)
    bpy.context.view_layer.objects.active = m[0]
    if len(m) > 1:
        bpy.ops.object.join()
    return m[0]


def lighter(o, tris):
    bpy.context.view_layer.objects.active = o
    w = o.modifiers.new("w", "WELD")
    w.merge_threshold = 1e-4 * max(o.dimensions)
    finish.apply(o)
    o.data.calc_loop_triangles()
    d = o.modifiers.new("d", "DECIMATE")
    d.ratio = tris / len(o.data.loop_triangles)
    finish.apply(o)


def put(o, v):
    o.data.vertices.foreach_set("co", v.astype(np.float32).ravel())
    o.data.update()


stone = take(scan)
lighter(stone, 5200)
v = bl.coords(stone)
# Lay its longest side along y (away from the woman) and its working face up.
c = (v.max(0) + v.min(0)) / 2
v -= c
flat = v[:, :2]
w, e = np.linalg.eigh(np.cov(flat.T))
long_ = e[:, 1]
a = np.arctan2(long_[0], long_[1])
r = np.array([[np.cos(a), -np.sin(a), 0], [np.sin(a), np.cos(a), 0], [0, 0, 1]])
v = v @ r.T
size = np.ptp(v, axis=0)
v *= .56 / size[1]
v[:, 0] *= .30 / np.ptp(v[:, 0])
low = v[:, 2].min()
v[:, 2] -= low
tip = np.radians(-5)                                        # it slopes away from her, so the flour runs forward
v = v @ np.array([[1, 0, 0], [0, np.cos(tip), -np.sin(tip)], [0, np.sin(tip), np.cos(tip)]]).T
v[:, 2] -= v[:, 2].min()
v[:, 2] = np.where(v[:, 2] > .10, .10 + (v[:, 2] - .10) * .35, v[:, 2])     # a face worn flat enough for the loaf to slide
v[:, 2] += .055 * np.clip(v[:, 2] / .06, 0, 1)                              # and a thicker stone, so her hands reach it
v[:, 1] -= .06
put(stone, v)
stone.name = "Stone"
print("quern", v.min(0), v.max(0))


def top_at(y, x=0.0, half=.03):
    k = (np.abs(v[:, 1] - y) < half) & (np.abs(v[:, 0] - x) < .05)
    return v[k][:, 2].max()


print("working face", [(round(y, 2), round(top_at(y), 3)) for y in np.linspace(-.24, .24, 9)])
rub = take(finish.find(os.path.join(rocks, "namaqualand_boulder_06"), ".gltf"))
lighter(rub, 700)
q = bl.coords(rub)
q -= (q.max(0) + q.min(0)) / 2
q = q / np.ptp(q, axis=0) * [.235, .105, .072]
bottom = q[:, 2] < -.018
q[bottom, 2] = -.018 + (q[bottom, 2] + .018) * .35              # worn flat underneath
put(rub, q)
HANDS = (-.080, .163)                                        # under her palms in the middle of the stroke (pose.grinder)
rub.location = (0, HANDS[0], HANDS[1] - q[:, 2].min())
rub.name = "Rubber"
print("rubber centre", tuple(rub.location), "top", rub.location.z + q[:, 2].max())
for o, name in ((stone, "quern_stone"), (rub, "rubber_stone")):
    m = o.data.materials[0]
    m.name = name
    o.data.validate()
    p = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    for i in m.node_tree.nodes:
        if i.type == "TEX_IMAGE" and i.image and i.image.size[0] > 1024:
            i.image.scale(1024 if name == "quern_stone" else 512, 1024 if name == "quern_stone" else 512)
    if name == "rubber_stone":                                  # the game gives it the material of the same name
        for i in list(m.node_tree.nodes):
            if i.type == "TEX_IMAGE":
                m.node_tree.nodes.remove(i)
    for l in list(m.node_tree.links):
        if l.to_socket.name in ("Roughness", "Metallic"):
            m.node_tree.links.remove(l)
    p.inputs["Roughness"].default_value = .9
    p.inputs["Metallic"].default_value = 0
# a little barley and flour on the stone
rng = np.random.default_rng(2)
V, F, C = [], [], []
for k in range(150):
    y = rng.normal(.10, .075) if k < 110 else rng.uniform(-.2, .3)
    x = rng.normal(0, .05) if k < 110 else rng.normal(0, .16)
    near = (np.abs(v[:, 1] - y) < .02) & (np.abs(v[:, 0] - x) < .02)
    h = v[near][:, 2].max() if near.any() else 0
    a, s = rng.random() * 6.28, rng.uniform(.8, 1.2)
    d, e_ = np.array([np.cos(a), np.sin(a), 0]) * .0036 * s, np.array([-np.sin(a), np.cos(a), 0]) * .0015 * s
    p = np.array([x, y, h + .0012])
    n = len(V)
    V += [p - d, p + e_, p + d, p - e_, p + [0, 0, .0018]]
    F += [(n, n + 1, n + 4), (n + 1, n + 2, n + 4), (n + 2, n + 3, n + 4), (n + 3, n, n + 4)]
g = bl.mesh("Grain", V, F, [(0, 0)] * (3 * len(F)), bl.flat("grain", (.52, .36, .15), .8))
bpy.ops.object.select_all(action="SELECT")
bpy.ops.export_scene.gltf(filepath=out, export_format="GLB", use_selection=True, export_yup=True, export_image_format="JPEG", export_jpeg_quality=85, export_animations=False)
print(os.path.getsize(out) // 1024, "KB")
