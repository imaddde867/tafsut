"""Small helpers around Blender: clean scene, meshes from arrays, quick preview pictures."""
import math

import bpy
import numpy as np
from mathutils import Vector


def clear():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def mesh(name, v, faces, uv=None, material=None, smooth=True):
    """faces: one array (n,k), or a list of index lists. uv: one pair per loop."""
    faces = [tuple(int(i) for i in f) for f in faces]
    if any(f[-1] == f[-2] for f in faces):              # rows of four where triangles repeat their last corner
        if uv is not None:
            k = np.concatenate([[True] * (len(f) - 1) + [f[-1] != f[-2]] for f in faces])
            uv = np.asarray(uv).reshape(-1, 2)[k]
        faces = [f[:-1] if f[-1] == f[-2] else f for f in faces]
    m = bpy.data.meshes.new(name)
    m.from_pydata([tuple(map(float, p)) for p in v], [], faces)
    if uv is not None:
        m.uv_layers.new(name="UVMap").data.foreach_set("uv", np.asarray(uv, np.float32).ravel())
    m.polygons.foreach_set("use_smooth", [smooth] * len(m.polygons))
    o = bpy.data.objects.new(name, m)
    bpy.context.scene.collection.objects.link(o)
    if material:
        m.materials.append(material)
    m.update()
    return o


def coords(o, evaluated=False):
    if evaluated:
        e = o.evaluated_get(bpy.context.evaluated_depsgraph_get())
        m = e.to_mesh()
    else:
        m = o.data
    a = np.empty(len(m.vertices) * 3, np.float32)
    m.vertices.foreach_get("co", a)
    if evaluated:
        e.to_mesh_clear()
    return a.reshape(-1, 3).astype(float)


def flat(name, color, rough=.8):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    p = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    p.inputs["Base Color"].default_value = (*color, 1)
    p.inputs["Roughness"].default_value = rough
    return m


def preview(out, frm, at, lens=50, size=(700, 700), samples=12, sun=(-.5, .6, .8)):
    s = bpy.context.scene
    s.render.engine = "CYCLES"
    s.cycles.samples = samples
    s.cycles.use_denoising = True
    s.render.resolution_x, s.render.resolution_y = size
    s.view_settings.view_transform = "AgX"
    if not s.world:
        w = bpy.data.worlds.new("w")
        s.world = w
        w.use_nodes = True
        b = w.node_tree.nodes["Background"]
        b.inputs[0].default_value = (.5, .55, .6, 1)
        b.inputs[1].default_value = .6
        light = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
        light.data.energy = 3.5
        light.data.angle = .05
        s.collection.objects.link(light)
        light.rotation_euler = Vector(sun).to_track_quat("Z", "Y").to_euler()
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    cam.data.lens = lens
    cam.data.clip_start = .01
    s.collection.objects.link(cam)
    s.camera = cam
    cam.location = frm
    cam.rotation_euler = (Vector(at) - Vector(frm)).to_track_quat("-Z", "Y").to_euler()
    s.render.filepath = out
    s.render.image_settings.file_format = "PNG" if out.endswith("png") else "JPEG"
    bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(cam)
