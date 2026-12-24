"""Shared tools for the animals: paint with nodes, bake, unwrap, bones, hair ribbons, export."""
import math
import os

import bpy
import numpy as np
from mathutils import Vector
from scipy.spatial import cKDTree

def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)

def clear():
    bpy.ops.wm.read_factory_settings(use_empty=True)

def mesh(name, v, f, attributes=None, mat=None):
    m = bpy.data.meshes.new(name)
    f = np.asarray(f, np.int32)
    m.vertices.add(len(v))
    m.vertices.foreach_set("co", np.asarray(v, np.float32).ravel())
    m.loops.add(f.size)
    m.loops.foreach_set("vertex_index", f.ravel())
    m.polygons.add(len(f))
    m.polygons.foreach_set("loop_start", np.arange(len(f)) * f.shape[1])
    m.polygons.foreach_set("use_smooth", np.ones(len(f), bool))
    m.update(calc_edges=True)
    for k, a in (attributes or {}).items():
        m.attributes.new(k, "FLOAT", "POINT").data.foreach_set("value", np.asarray(a, np.float32))
    o = bpy.data.objects.new(name, m)
    bpy.context.scene.collection.objects.link(o)
    if mat:
        m.materials.append(mat)
    return o

def co(o):
    a = np.empty(len(o.data.vertices) * 3, np.float32)
    o.data.vertices.foreach_get("co", a)
    return a.reshape(-1, 3)

def attribute(o, name):
    a = np.empty(len(o.data.vertices), np.float32)
    o.data.attributes[name].data.foreach_get("value", a)
    return a

def clean(o, near=1e-5):
    """Removes points on top of each other and faces without area; they make Blender's tools run forever."""
    import bmesh
    b = bmesh.new()
    b.from_mesh(o.data)
    bmesh.ops.remove_doubles(b, verts=b.verts, dist=near)
    bmesh.ops.dissolve_degenerate(b, dist=near, edges=b.edges)
    bmesh.ops.triangulate(b, faces=b.faces)
    b.to_mesh(o.data)
    b.free()
    return o

def thin(o, triangles):
    clean(o)
    have = len(o.data.polygons)
    if triangles < have:
        m = o.modifiers.new("thin", "DECIMATE")
        m.ratio = triangles / have
        bpy.context.view_layer.objects.active = o
        bpy.ops.object.modifier_apply(modifier=m.name)
    return o

def join(objects, name):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objects:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objects[0]
    if len(objects) > 1:
        bpy.ops.object.join()
    objects[0].name = objects[0].data.name = name
    return objects[0]

def unwrap(o, size, importance=None, angle=70):
    """Automatic seams. `importance` per point gives a part more of the picture."""
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.select_all(action="DESELECT")
    o.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(angle), island_margin=0.0, area_weight=0.2)
    bpy.ops.object.mode_set(mode="OBJECT")
    if importance is not None:
        n = len(o.data.loops)
        uv, vi = np.empty(n * 2, np.float32), np.empty(n, np.int32)
        layer = o.data.uv_layers.active
        layer.data.foreach_get("uv", uv)
        o.data.loops.foreach_get("vertex_index", vi)
        layer.data.foreach_set("uv", (uv.reshape(-1, 2) * importance[vi][:, None]).astype(np.float32).ravel())
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.pack_islands(margin=0.002, rotate=True, margin_method="FRACTION", shape_method="CONCAVE" if size >= 1024 else "AABB")
    bpy.ops.object.mode_set(mode="OBJECT")

def bake_places(low, high, size, reach, threads=3):
    """For every point of the picture: where it lies on the sculpt, which way the skin faces there,
    which part it is, how open it is to the sky, and the relief. Painting then happens in numpy."""
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.render.threads_mode, scene.render.threads = "FIXED", threads
    scene.cycles.use_denoising = False
    b = scene.render.bake
    b.use_selected_to_active, b.cage_extrusion, b.max_ray_distance = True, reach, reach * 2.2
    b.margin, b.use_clear = max(4, size // 128), True
    m = bpy.data.materials.new("ask")
    m.use_nodes = True
    t = m.node_tree
    out = next(n for n in t.nodes if n.type == "OUTPUT_MATERIAL")
    emit, geo = t.nodes.new("ShaderNodeEmission"), t.nodes.new("ShaderNodeNewGeometry")
    diffuse = t.nodes.new("ShaderNodeBsdfDiffuse")
    def shifted(socket, scale, add):
        a = t.nodes.new("ShaderNodeVectorMath")
        a.operation = "MULTIPLY_ADD"
        t.links.new(socket, a.inputs[0])
        a.inputs[1].default_value, a.inputs[2].default_value = (scale,) * 3, (add,) * 3
        return a.outputs[0]
    part = t.nodes.new("ShaderNodeAttribute")
    part.attribute_name = "part"
    ways = {"place": shifted(geo.outputs["Position"], 1.0, 8.0), "facing": shifted(geo.outputs["True Normal"], 0.5, 0.5),
            "part": part.outputs["Fac"], "edge": geo.outputs["Pointiness"]}
    high.data.materials.clear()
    high.data.materials.append(m)
    target = bpy.data.materials.new("target")
    target.use_nodes = True
    node = target.node_tree.nodes.new("ShaderNodeTexImage")
    target.node_tree.nodes.active = node
    low.data.materials.clear()
    low.data.materials.append(target)
    got = {}
    for what in ("place", "facing", "part", "edge", "relief", "open"):
        img = bpy.data.images.new(what, size, size, alpha=False, float_buffer=True)
        img.colorspace_settings.name = "Non-Color"
        node.image = img
        if what in ways:
            t.links.new(ways[what], emit.inputs[0])
            t.links.new(emit.outputs[0], out.inputs[0])
        else:
            t.links.new(diffuse.outputs[0], out.inputs[0])
        bpy.ops.object.select_all(action="DESELECT")
        high.select_set(True)
        low.select_set(True)
        bpy.context.view_layer.objects.active = low
        scene.cycles.samples = {"relief": 6, "open": 24}.get(what, 1)
        bpy.ops.object.bake(type={"relief": "NORMAL", "open": "AO"}.get(what, "EMIT"))
        a = np.empty(size * size * 4, np.float32)
        img.pixels.foreach_get(a)
        got[what] = a.reshape(size, size, 4)[..., :3].copy()
        bpy.data.images.remove(img)
    hit = got["place"].min(-1) > 1.0
    got["place"] -= 8.0
    got["facing"] = got["facing"] * 2 - 1
    got["part"], got["edge"], got["open"] = got["part"][..., 0], got["edge"][..., 0], got["open"][..., 0]
    got["hit"] = hit
    return got

# ---- Noise and hair painted in space, so seams of the unwrapping never show ----
def _hash(i):
    i = i.astype(np.int64)
    h = (i[..., 0] * 73856093) ^ (i[..., 1] * 19349663) ^ (i[..., 2] * 83492791)
    h = (h ^ (h >> 13)) * 1274126177
    return ((h ^ (h >> 16)) & 0xFFFF).astype(np.float32) / 65535.0

def grain(p, cell):
    """Smooth random values in space, 0 to 1."""
    q = p / cell
    i = np.floor(q)
    f = (q - i).astype(np.float32)
    f = f * f * (3 - 2 * f)
    out = 0.0
    for c in range(8):
        o = np.array([c & 1, (c >> 1) & 1, (c >> 2) & 1])
        w = np.prod(np.where(o, f, 1 - f), axis=-1)
        out = out + w * _hash(i + o)
    return out

def clouds(p, cell, octaves=4):
    s, a, t = 0.0, 1.0, 0.0
    for k in range(octaves):
        s, t = s + a * grain(p + 17.3 * k, cell / 2 ** k), t + a
        a *= 0.55
    return s / t

def strands(p, flow, cell, length, steps=11):
    """Noise smeared along the lie of the hair."""
    s = 0.0
    for k in range(steps):
        s = s + grain(p + flow * ((k / (steps - 1) - 0.5) * length), cell)
    s = s / steps
    return np.clip((s - 0.5) * math.sqrt(steps) * 0.85 + 0.5, 0, 1)

def add_relief(relief, height, strength):
    """Presses a height picture (in points of the picture) into a baked relief."""
    gx = np.zeros_like(height)
    gy = np.zeros_like(height)
    gx[:, 1:-1] = (height[:, 2:] - height[:, :-2]) * 0.5
    gy[1:-1] = (height[2:] - height[:-2]) * 0.5
    n = relief * 2 - 1
    n[..., 0] -= gx * strength
    n[..., 1] -= gy * strength
    n /= np.linalg.norm(n, axis=-1, keepdims=True) + 1e-9
    return n * 0.5 + 0.5

def picture(a, path, quality=92):
    from PIL import Image
    a = np.asarray(a)[::-1]
    im = Image.fromarray((np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8))
    im.save(path, **({"quality": quality, "subsampling": 0} if path.endswith("jpg") else {}))
    img = bpy.data.images.load(path, check_existing=False)
    img.name = os.path.basename(path).rsplit(".", 1)[0]
    return img

def material(o, name, folder, colour, relief=None, surface=None, rough=0.8, alpha_cut=None, tint=False):
    """glTF material. `surface` packs open sky, roughness, metal. `alpha_cut` reads the colour's alpha."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.use_backface_culling = True
    n, links = m.node_tree.nodes, m.node_tree.links
    p = next(x for x in n if x.type == "BSDF_PRINCIPLED")
    p.inputs["Roughness"].default_value = rough
    def tex(a, tag, data, q, ext="jpg"):
        t = n.new("ShaderNodeTexImage")
        t.image = picture(a, "%s/%s_%s.%s" % (folder, name, tag, ext), q)
        if data: t.image.colorspace_settings.name = "Non-Color"
        return t
    c = tex(colour, "colour", False, 92, "png" if alpha_cut else "jpg")
    if tint:
        v = n.new("ShaderNodeVertexColor")
        v.layer_name = "Color"
        x = n.new("ShaderNodeMix")
        x.data_type, x.blend_type = "RGBA", "MULTIPLY"
        x.inputs[0].default_value = 1.0
        links.new(c.outputs[0], x.inputs[6])
        links.new(v.outputs[0], x.inputs[7])
        links.new(x.outputs[2], p.inputs["Base Color"])
    else:
        links.new(c.outputs[0], p.inputs["Base Color"])
    if alpha_cut:
        cut = n.new("ShaderNodeMath")
        cut.operation = "GREATER_THAN"
        cut.inputs[1].default_value = alpha_cut
        links.new(c.outputs[1], cut.inputs[0])
        links.new(cut.outputs[0], p.inputs["Alpha"])
    if relief is not None:
        nm = n.new("ShaderNodeNormalMap")
        links.new(tex(relief, "relief", True, 90).outputs[0], nm.inputs["Color"])
        links.new(nm.outputs[0], p.inputs["Normal"])
    if surface is not None:
        s = n.new("ShaderNodeSeparateColor")
        links.new(tex(surface, "surface", True, 86).outputs[0], s.inputs[0])
        links.new(s.outputs[1], p.inputs["Roughness"])
        links.new(s.outputs[2], p.inputs["Metallic"])
        g = bpy.data.node_groups.get("glTF Material Output") or bpy.data.node_groups.new("glTF Material Output", "ShaderNodeTree")
        if not g.interface.items_tree: g.interface.new_socket("Occlusion", in_out="INPUT", socket_type="NodeSocketFloat")
        gn = n.new("ShaderNodeGroup")
        gn.node_tree = g
        links.new(s.outputs[0], gn.inputs[0])
    o.data.materials.clear()
    o.data.materials.append(m)

# ---- Bones ----
def skeleton(name, bones):
    """bones: name -> (head, tail, parent)."""
    arm = bpy.data.armatures.new(name)
    rig = bpy.data.objects.new(name, arm)
    bpy.context.scene.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    for b, (head, tail, parent) in bones.items():
        e = arm.edit_bones.new(b)
        e.head, e.tail = head, tail
        if parent: e.parent = arm.edit_bones[parent]
    bpy.ops.object.mode_set(mode="OBJECT")
    return rig

def heat(points, faces, bones, names, triangles=12000):
    """How much each point follows each bone, by letting warmth flow from the bones into the body.
    Returns a function that answers for any points."""
    o = thin(mesh("warm", np.asarray(points) * 10, faces), triangles)
    rig = skeleton("warmth", {b: (np.array(bones[b][0]) * 10, np.array(bones[b][1]) * 10, None) for b in names})
    bpy.ops.object.select_all(action="DESELECT")
    o.select_set(True)
    rig.select_set(True)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.parent_set(type="ARMATURE_AUTO")
    groups = [g.name for g in o.vertex_groups]
    pv = co(o) / 10
    pw = np.zeros((len(pv), len(names)))
    for v in o.data.vertices:
        for g in v.groups:
            pw[v.index, names.index(groups[g.group])] = g.weight
    good = pw.sum(1) > 0.01
    print("points without a bone:", int((~good).sum()), "of", len(good))
    tree = cKDTree(pv[good])
    bpy.data.objects.remove(o)
    bpy.data.objects.remove(rig)
    def ask(q):
        d, i = tree.query(q, 5)
        near = 1 / (d + 0.002) ** 2
        w = (pw[good][i] * near[..., None]).sum(1)
        return w / w.sum(1, keepdims=True)
    return ask

def bind(o, rig, names, weights):
    order = np.argsort(-weights, axis=1)[:, :4]
    top = np.take_along_axis(weights, order, 1)
    top = np.where(top < 0.01, 0, top)
    top /= top.sum(1, keepdims=True)
    groups = [o.vertex_groups.new(name=b) for b in names]
    for i in range(len(order)):
        for b, w in zip(order[i], top[i]):
            if w > 0: groups[b].add([i], float(w), "REPLACE")
    o.parent = rig
    o.modifiers.new("Bones", "ARMATURE").object = rig

# ---- Hair ribbons ----
def ribbons(name, roots, normals, flow, length, width, rng, lift=0.5, segments=2, tiles=4, tint=None):
    """Short bent strips with a tuft painted on each. Every input has one row per ribbon."""
    verts, faces, uvs, nor, cols, root = [], [], [], [], [], []
    for i in range(len(roots)):
        n0, f0 = normals[i], flow[i] / (np.linalg.norm(flow[i]) + 1e-9)
        side = np.cross(f0, n0)
        side = side / (np.linalg.norm(side) + 1e-9) + n0 * rng.normal(0, 0.35)
        side /= np.linalg.norm(side)
        at, base, tile = roots[i] - n0 * length[i] * 0.05, len(verts), rng.integers(0, tiles)
        for s in range(segments + 1):
            q = s / segments
            half = width[i] * 0.5 * (1 + 0.2 * q)
            verts += [at - side * half, at + side * half]
            uvs += [(tile / tiles + 0.004, 1 - q), ((tile + 1) / tiles - 0.004, 1 - q)]
            nor += [n0 - side * 0.1, n0 + side * 0.1]
            root += [i, i]
            if tint is not None: cols += [tint[i], tint[i]]
            g = n0 * (lift * (1 - q) + 0.06) + f0 * (0.6 + 0.6 * q)
            at = at + g / np.linalg.norm(g) * length[i] / segments
        for s in range(segments):
            a = base + s * 2
            quad = [a, a + 1, a + 3, a + 2]
            faces.append(quad)
    # Every strip twice, once for each side: a game engine turns the light around on the back of a
    # two-sided strip, which shows as grey scales on a pale coat.
    count = len(verts)
    verts, uvs, nor, cols, root = verts * 2, uvs * 2, nor * 2, cols * 2, root * 2
    faces += [[k + count for k in f[::-1]] for f in faces]
    o = mesh(name, np.array(verts), np.array(faces))
    vi = np.empty(len(o.data.loops), np.int32)
    o.data.loops.foreach_get("vertex_index", vi)
    o.data.uv_layers.new(name="UVMap").data.foreach_set("uv", np.array(uvs, np.float32)[vi].ravel())
    nor = np.array(nor)
    o.data.normals_split_custom_set_from_vertices((nor / np.linalg.norm(nor, axis=1)[:, None]).tolist())
    if tint is not None:
        c = np.c_[np.array(cols), np.ones(len(cols))].astype(np.float32)
        o.data.color_attributes.new("Color", "FLOAT_COLOR", "POINT").data.foreach_set("color", c.ravel())
    return o, np.array(root)

def tuft_picture(dark, light, w=512, h=256, tiles=4, hairs=120, seed=3, thick=3.4, shortest=0.55):
    """Four tufts side by side, roots at the top, as an array with alpha (bottom row first)."""
    from PIL import Image, ImageDraw
    s = 2
    im = Image.new("RGBA", (w * s, h * s), (0, 0, 0, 0))
    dr = ImageDraw.Draw(im)
    r = np.random.default_rng(seed)
    cw = w * s / tiles
    dark, light = np.array(dark) * 255, np.array(light) * 255
    for t in range(tiles):
        for i in range(hairs):
            x0 = cw * (t + 0.5 + r.normal(0, 0.15))
            ln = h * s * (shortest + (0.97 - shortest) * r.random())
            bend, clump = r.normal(0, 0.10) * cw, cw * (t + 0.5 + (r.integers(0, 4) - 1.5) * 0.11)
            col = dark + (light - dark) * (0.25 + 0.75 * i / hairs) * r.uniform(0.6, 1.0)
            last = None
            for q in np.linspace(0, 1, 12):
                p = (float(np.clip(x0 + (clump - x0) * q * 0.75 + bend * q * q, cw * t + 5, cw * (t + 1) - 5)), q * ln)
                if last:
                    dr.line([last, p], fill=(*(col * (0.80 + 0.25 * q)).clip(0, 255).astype(int), 255), width=max(1, int((thick * (1 - q) ** 0.7 + 0.8) * s * 0.55)))
                last = p
    a = np.asarray(im.resize((w, h), Image.LANCZOS)).astype(float) / 255
    mean = (a[..., :3] * a[..., 3:]).sum((0, 1)) / a[..., 3].sum()
    a = np.dstack([np.where(a[..., 3:] > 0.03, a[..., :3], mean), np.clip(a[..., 3] * 1.35, 0, 1)])
    return a[::-1]

def export(path, objects):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objects:
        for a in ("part", "piece"):
            if o.type == "MESH" and a in o.data.attributes: o.data.attributes.remove(o.data.attributes[a])
        o.hide_render = False
        o.select_set(True)
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True, export_animations=False, export_tangents=False,
            export_image_format="AUTO", export_jpeg_quality=90, export_yup=True, export_attributes=False)
    print("wrote", path, os.path.getsize(path) // 1000, "kB")

def cracks(p, cell, seed=1):
    """Distance to the nearest line of a net like dry skin: 0 on a line, about 1 in the middle of a scale."""
    i = np.floor(p / cell).astype(np.int64)
    cells = np.unique((i[:, None, :] + np.stack(np.meshgrid(*[[-1, 0, 1]] * 3, indexing="ij"), -1).reshape(1, 27, 3)).reshape(-1, 3), axis=0) if len(p) < 40000 else None
    if cells is None:
        filled = np.unique(i, axis=0)
        near = np.stack(np.meshgrid(*[[-1, 0, 1]] * 3, indexing="ij"), -1).reshape(27, 3)
        cells = np.unique((filled[:, None] + near[None]).reshape(-1, 3), axis=0)
    seeds = (cells + np.stack([_hash(cells + seed * 100 + k * 1000) for k in range(3)], -1)) * cell
    d, _ = cKDTree(seeds).query(p, 2, workers=2)
    return np.clip((d[:, 1] - d[:, 0]) / cell * 1.6, 0, 1).astype(np.float32)
