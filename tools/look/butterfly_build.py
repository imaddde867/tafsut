"""Takes a straight picture of one wing of a scanned butterfly and makes a light one that can flap.

    python butterfly_build.py scan.glb out.glb scratch_folder white|admiral
Scans: "Pieris brassicae" by wattinstitution (CC BY 4.0, sketchfab.com/3d-models/e24e0ecb38ae4a58aabaa78b2a53777d) and
"Vanessa Atalanta" by Jean-Christophe Sekinger (CC BY 4.0, sketchfab.com/3d-models/7f0597c6f53b43beb263ec477a1d30fc).
"""
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import beast_kit as kit

SRC, OUT, TMP, KIND = sys.argv[1:5]
# Which points belong to the wing, the way out from the body, the way to the head, the side to look from.
PICK = {"white": (lambda p: p[:, 0] < -0.35, (-1, 0, 0), (0, 1, 0), -1, None, 0.031),
        "admiral": (lambda p: p[:, 1] > 0.022, (0, 1, 0), (-1, 0, 0), 1, "Object_6", 0.030)}[KIND]
wing_of, out, head, side, only, reach = PICK
kit.clear()
bpy.ops.import_scene.gltf(filepath=SRC)
P = []
for o in list(bpy.data.objects):
    if o.type != "MESH": continue
    o.data.transform(o.matrix_world)
    o.parent, o.matrix_world = None, Matrix()
    if only and not o.name.startswith(only):
        o.hide_render = True
        continue
    v = kit.co(o)
    P.append(v[wing_of(v)])
    for m in o.data.materials:                     # plain colour, no light
        t = m.node_tree
        img = next(n for n in t.nodes if n.type == "TEX_IMAGE")
        e = t.nodes.new("ShaderNodeEmission")
        t.links.new(img.outputs[0], e.inputs[0])
        t.links.new(e.outputs[0], next(n for n in t.nodes if n.type == "OUTPUT_MATERIAL").inputs[0])
P = np.concatenate(P)
mid = P.mean(0)
normal = np.linalg.svd((P - mid)[:: max(1, len(P) // 5000)], full_matrices=False)[2][2]
if normal[2] * side < 0: normal = -normal
right = np.array(out, float) - normal * (np.array(out) @ normal)
right /= np.linalg.norm(right)
up = np.array(head, float) - normal * (np.array(head) @ normal)
up -= right * (up @ right)
up /= np.linalg.norm(up)
a, b = (P - mid) @ right, (P - mid) @ up
wide, high = np.ptp(a), np.ptp(b)
box = max(wide, high) * 1.03
centre = mid + right * (a.min() + wide / 2) + up * (b.min() + high / 2)
flip = np.cross(right, up) @ normal < 0            # seen from the other side: mirror the picture afterwards
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
bpy.context.scene.collection.objects.link(cam)
r = -right if flip else right
size = np.abs(P - mid).max()
m = np.eye(4)
m[:3, 0], m[:3, 1], m[:3, 2], m[:3, 3] = r, up, np.cross(r, up), centre + np.cross(r, up) * size * 4
cam.matrix_world = Matrix(m.tolist())
cam.data.type, cam.data.ortho_scale, cam.data.clip_end = "ORTHO", box, size * 20
s = bpy.context.scene
s.camera = cam
s.render.engine, s.cycles.samples, s.render.film_transparent = "CYCLES", 8, True
s.render.resolution_x = s.render.resolution_y = 256
s.render.threads_mode, s.render.threads = "FIXED", 2
s.view_settings.view_transform = "Standard"
s.render.image_settings.file_format, s.render.image_settings.color_mode = "PNG", "RGBA"
s.render.filepath = os.path.join(TMP, KIND + "_wing.png")
bpy.ops.render.render(write_still=True)
from PIL import Image
pic = np.asarray(Image.open(s.render.filepath)).astype(float) / 255
if flip: pic = pic[:, ::-1]
if KIND == "white": pic[..., :3] = np.clip(pic[..., :3] * 1.12, 0, 1)
edge = int(256 * {"white": .095, "admiral": .035}[KIND])
pic[:, :edge, 3] = 0                               # body, label and the other wing
solid = pic[..., 3:] > 0.5
from scipy.ndimage import distance_transform_edt
near = distance_transform_edt(~solid[..., 0], return_distances=False, return_indices=True)
pic = np.dstack([pic[near[0], near[1], :3], pic[..., 3]])[::-1]

kit.clear()
scale = reach / (wide / box)                        # metres for the whole picture
low = edge / 256
objects = []
for sx, name in ((-1, "WingL"), (1, "WingR")):
    n = 5
    v, uv = [], []
    for i in range(n):
        for j in range(n):
            x, y = i / (n - 1), j / (n - 1)
            v.append((sx * ((x - low) * scale + 0.0012), (y - 0.5) * scale + 0.004, 0.0025 * np.sin(np.pi * x) - 0.0015 * (y - .5) ** 2 * 4 * x))
            uv.append((x, y))
    f = [[i * n + j, (i + 1) * n + j, (i + 1) * n + j + 1, i * n + j + 1] for i in range(n - 1) for j in range(n - 1)]
    o = kit.mesh(name, np.array(v), np.array(f if sx > 0 else [q[::-1] for q in f]))
    vi = np.empty(len(o.data.loops), np.int32)
    o.data.loops.foreach_get("vertex_index", vi)
    o.data.uv_layers.new(name="UVMap").data.foreach_set("uv", np.array(uv, np.float32)[vi].ravel())
    kit.material(o, "butterfly_" + KIND, TMP, pic, rough=0.75, alpha_cut=0.45)
    o.data.materials[0].use_backface_culling = False
    objects.append(o)
objects[1].data.materials[0] = objects[0].data.materials[0]
rows = [(-.013, .0002), (-.010, .0013), (-.003, .0017), (.002, .0023), (.006, .0021), (.008, .0010), (.010, .0014), (.0118, .0003)]
v = [(np.cos(w) * q, y, np.sin(w) * q) for y, q in rows for w in np.linspace(0, 2 * np.pi, 6, endpoint=False)]
f = [[i * 6 + j, i * 6 + (j + 1) % 6, (i + 1) * 6 + (j + 1) % 6, (i + 1) * 6 + j] for i in range(len(rows) - 1) for j in range(6)]
for sx in (-1, 1):                                   # feelers
    k = len(v)
    v += [(sx * .0005, .011, .001), (sx * .0009, .011, .001), (sx * .0062, .022, .004), (sx * .0056, .0222, .004)]
    f += [[k, k + 1, k + 2, k + 3]]
body = kit.mesh("Body", np.array(v), np.array([q[::-1] for q in f]))
m = bpy.data.materials.new("butterfly_body")
m.use_nodes = True
p = next(x for x in m.node_tree.nodes if x.type == "BSDF_PRINCIPLED")
p.inputs["Base Color"].default_value, p.inputs["Roughness"].default_value = (.03, .025, .02, 1), .9
body.data.materials.append(m)
kit.export(OUT, objects + [body])
