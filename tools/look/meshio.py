"""Small helpers for the look scripts: read a glTF with Blender into plain arrays, and write arrays as a .glb.
Colours, normals and texture coordinates go in exactly as given; materials are added in Godot by shaders."""
import json
import struct

import numpy as np


def write_glb(path, meshes):
    """meshes: {name: [dict(v, n, uv, c, f), ...]} in Godot axes, one dict per surface. uv and c may be missing."""
    blob, views, accs, out = bytearray(), [], [], []

    def put(a, target, kind, comp, norm=False, bounds=False):
        while len(blob) % 4:
            blob.append(0)
        views.append({"buffer": 0, "byteOffset": len(blob), "byteLength": a.nbytes, "target": target})
        blob.extend(a.tobytes())
        acc = {"bufferView": len(views) - 1, "componentType": comp, "count": len(a) if a.ndim > 1 else a.size, "type": kind}
        if norm:
            acc["normalized"] = True
        if bounds:
            acc["min"], acc["max"] = a.min(0).tolist(), a.max(0).tolist()
        accs.append(acc)
        return len(accs) - 1

    names, count = [], 0
    for name, surfaces in meshes.items():
        prims = []
        for s in surfaces:
            at = {"POSITION": put(np.asarray(s["v"], np.float32), 34962, "VEC3", 5126, bounds=True),
                  "NORMAL": put(np.asarray(s["n"], np.float32), 34962, "VEC3", 5126)}
            if s.get("uv") is not None:
                at["TEXCOORD_0"] = put(np.asarray(s["uv"], np.float32), 34962, "VEC2", 5126)
            if s.get("c") is not None:
                c = np.clip(np.asarray(s["c"], np.float32), 0, 1)
                c = np.concatenate([c, np.ones((len(c), 4 - c.shape[1]), np.float32)], 1)
                at["COLOR_0"] = put((c * 255 + .5).astype(np.uint8), 34962, "VEC4", 5121, True)
            prims.append({"attributes": at, "indices": put(np.asarray(s["f"], np.uint32).ravel(), 34963, "SCALAR", 5125), "material": len(prims)})
            count = max(count, len(prims))
        out.append({"name": name, "primitives": prims})
        names.append(name)
    while len(blob) % 4:
        blob.append(0)
    doc = {"asset": {"version": "2.0"}, "scene": 0, "scenes": [{"nodes": list(range(len(out)))}],
           "nodes": [{"name": n, "mesh": i} for i, n in enumerate(names)], "meshes": out,
           "materials": [{"name": "m%d" % i, "doubleSided": True} for i in range(count)],
           "accessors": accs, "bufferViews": views, "buffers": [{"byteLength": len(blob)}]}
    text = json.dumps(doc, separators=(",", ":")).encode()
    text += b" " * (-len(text) % 4)
    with open(path, "wb") as fh:
        fh.write(struct.pack("<4sII", b"glTF", 2, 28 + len(text) + len(blob)))
        fh.write(struct.pack("<I4s", len(text), b"JSON") + text + struct.pack("<I4s", len(blob), b"BIN\0") + bytes(blob))


def read_gltf(path):
    """-> [dict(name, v, n, uv, f, parts, materials)] in Godot axes. Corners are split, so uv and n fit v."""
    import bpy
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=path)
    bpy.context.view_layer.update()
    res = []
    for o in sorted((o for o in bpy.data.objects if o.type == "MESH"), key=lambda o: o.name):
        me = o.data
        me.calc_loop_triangles()
        nl, nt = len(me.loops), len(me.loop_triangles)
        get = lambda seq, key, n, t=np.float32: (lambda a: (seq.foreach_get(key, a), a)[1])(np.empty(n, t))
        vi = get(me.loops, "vertex_index", nl, np.int32)
        co = get(me.vertices, "co", len(me.vertices) * 3).reshape(-1, 3)
        nn = get(me.corner_normals, "vector", nl * 3).reshape(-1, 3)
        uv = get(me.uv_layers.active.data, "uv", nl * 2).reshape(-1, 2).copy()
        uv[:, 1] = 1 - uv[:, 1]
        f = get(me.loop_triangles, "loops", nt * 3, np.int32).reshape(-1, 3)
        part = get(me.loop_triangles, "material_index", nt, np.int32)
        m = np.array(o.matrix_world)
        co = co @ m[:3, :3].T + m[:3, 3]
        nn = nn @ np.linalg.inv(m[:3, :3])
        nn /= np.linalg.norm(nn, axis=1, keepdims=True) + 1e-9
        turn = lambda a: np.stack([a[:, 0], a[:, 2], -a[:, 1]], 1)
        res.append(dict(name=o.name, v=turn(co)[vi], n=turn(nn), uv=uv, f=f, parts=part, weld=vi, materials=[s.name for s in me.materials]))
    return res


def compact(s):
    """Drops unused corners and merges equal ones."""
    keys = [k for k in ("v", "n", "uv", "c") if s.get(k) is not None]
    table = np.concatenate([np.round(np.asarray(s[k], np.float32)[s["f"].ravel()], 4) for k in keys], 1)
    _, first, inv = np.unique(table, axis=0, return_index=True, return_inverse=True)
    pick = s["f"].ravel()[first]
    return {**{k: np.asarray(s[k])[pick] for k in keys}, "f": inv.reshape(-1, 3)}
