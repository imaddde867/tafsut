"""Shared helpers for build_village.py: shapes made of many small parts, baked shade, and a small glTF writer.

Units are metres, y is up, -z is the front. Every part is written with the name of its material; Godot swaps that
name for the shared material in assets/materials/look/village (see the .import files written by save()).
Vertex colour rgb multiplies the picture (0.5 = unchanged, so it can brighten too), alpha is shade for sky light.
"""
import json
import math
import os
import struct

import numpy as np

MATERIALS = "res://assets/materials/look/village/"


def rot(yaw=0.0, pitch=0.0, roll=0.0):
    """Turns about y, then x, then z. Yaw as in Godot."""
    cy, sy, cx, sx, cz, sz = math.cos(yaw), math.sin(yaw), math.cos(pitch), math.sin(pitch), math.cos(roll), math.sin(roll)
    return np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]]) @ np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]]) @ np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]])


def unit(a):
    a = np.asarray(a, float)
    return a / (np.linalg.norm(a, axis=-1, keepdims=True) + 1e-12)


def smooth(a, b, x):
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def _hash(i, j, k, seed):
    h = (i * 374761393 + j * 668265263 + k * 2147483647 + seed * 974711) & 0xffffffff
    h = ((h ^ (h >> 13)) * 1274126177) & 0xffffffff
    return ((h ^ (h >> 16)) & 0xffff) / 32767.5 - 1


def noise(p, scale=1.0, seed=0, octaves=3):
    """Smooth noise in space, about -1..1."""
    p = np.asarray(p, float) / scale
    out, amp = np.zeros(p.shape[:-1]), 1.0
    for o in range(octaves):
        q = p * 2 ** o + 17.3 * o
        i = np.floor(q).astype(np.int64)
        f = q - i
        f = f * f * f * (f * (f * 6 - 15) + 10)
        v = 0
        for a in (0, 1):
            for b in (0, 1):
                for c in (0, 1):
                    w = (f[..., 0] if a else 1 - f[..., 0]) * (f[..., 1] if b else 1 - f[..., 1]) * (f[..., 2] if c else 1 - f[..., 2])
                    v = v + w * _hash(i[..., 0] + a, i[..., 1] + b, i[..., 2] + c, seed + o * 31)
        out += v * amp
        amp *= 0.5
    return out * 1.15


def grid_faces(rows, cols, keep=None, flip=False):
    """Two triangles per cell of a rows x cols sheet of points. keep: which cells to draw."""
    i, j = np.meshgrid(np.arange(rows - 1), np.arange(cols - 1), indexing="ij")
    if keep is not None:
        i, j = i[keep], j[keep]
    a, b, c, d = i * cols + j, i * cols + j + 1, (i + 1) * cols + j + 1, (i + 1) * cols + j
    a, b, c, d = (q.ravel() for q in (a, b, c, d))
    f = np.concatenate([np.stack([a, b, c], 1), np.stack([a, c, d], 1)])
    return f[:, ::-1] if flip else f


def vertex_normals(v, f, weld=False):
    n = np.zeros_like(v)
    fn = np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]])
    if weld:   # points in the same place (a seam in a picture) share one normal
        _, idx = np.unique(np.round(v, 5), axis=0, return_inverse=True)
        idx = idx.ravel()
        m = np.zeros((idx.max() + 1, 3))
        for k in range(3):
            np.add.at(m, idx[f[:, k]], fn)
        return unit(m[idx])
    for k in range(3):
        np.add.at(n, f[:, k], fn)
    return unit(n)


class Shape:
    """A pile of triangles, sorted by material."""

    def __init__(self):
        self.parts = {}

    def add(self, mat, v, f, uv, n=None, c=0.5, uv2=None, blocks=True, weld=False, shade=1.0):
        """blocks: this part throws baked shade on others. shade: how strongly baked shade darkens it."""
        v, f = np.asarray(v, float).reshape(-1, 3), np.asarray(f, int).reshape(-1, 3)
        if n is None:
            n = vertex_normals(v, f, weld)
        c = np.asarray(c, float)
        if c.ndim == 0:
            c = np.full((len(v), 3), float(c))
        elif c.ndim == 1 and c.shape[0] == 3 and len(v) != 3:
            c = np.tile(c, (len(v), 1))
        elif c.ndim == 1:
            c = np.repeat(c[:, None], 3, 1)
        self.parts.setdefault(mat, []).append(dict(v=v, f=f, uv=np.asarray(uv, float).reshape(-1, 2), n=np.broadcast_to(n, v.shape).astype(float), c=c.reshape(-1, 3).astype(float),
                                                   uv2=np.zeros((len(v), 2)) if uv2 is None else np.asarray(uv2, float).reshape(-1, 2),
                                                   blocks=blocks, shade=np.full(len(v), float(shade)), ao=np.ones(len(v))))

    def merge(self, other, m=np.eye(3), at=(0, 0, 0), tint=1.0):
        for mat, ps in other.parts.items():
            for p in ps:
                q = dict(p)
                q["v"] = p["v"] @ np.asarray(m).T + np.asarray(at, float)
                q["n"] = unit(p["n"] @ np.linalg.inv(m))
                q["c"] = p["c"] * tint
                if np.linalg.det(m) < 0:
                    q["f"] = p["f"][:, ::-1]
                self.parts.setdefault(mat, []).append(q)

    # --- Simple bodies --------------------------------------------------------------------

    def tube(self, mat, pts, radii, sides=7, c=0.5, tile=0.6, caps=True, wobble=0.0, seed=0, blocks=True, uv0=None, turns=1, cut=None):
        """A bent pole. tile: metres of picture along it. wobble: how knotty. cut: colour of the sawn ends."""
        pts = np.asarray(pts, float)
        m = len(pts)
        radii = np.broadcast_to(np.asarray(radii, float), (m,)).copy()
        t = unit(np.gradient(pts, axis=0))
        ref = np.array([0, 1.0, 0]) if abs(t[0, 1]) < 0.9 else np.array([1.0, 0, 0])
        a = np.empty((m, 3))
        for i in range(m):          # carry the frame along so the pole never twists
            ref = unit(ref - t[i] * (ref @ t[i]))
            a[i] = ref
        b = np.cross(t, a)
        w = np.linspace(0, 2 * np.pi, sides + 1)
        r = radii[:, None] * np.ones(sides + 1)
        if wobble:
            q = np.stack(np.broadcast_arrays(np.cos(w)[None], np.sin(w)[None], np.arange(m)[:, None] * 0.35), -1)
            r = r * (1 + wobble * noise(q + seed * 3.7, 0.9, seed, 2))
        dirs = np.cos(w)[None, :, None] * a[:, None] + np.sin(w)[None, :, None] * b[:, None]
        v = pts[:, None] + dirs * r[..., None]
        s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))])
        u0, v0 = uv0 if uv0 is not None else (seed * 0.37 % 1, seed * 0.61 % 1)
        if mat == "rope":       # the picture of a cord goes round once
            tile, across = 0.06 * radii.max() / 0.012, 1.0
        else:
            across = max(round(2 * math.pi * radii.max() / tile * turns, 2), 0.12)
        uv = np.stack(np.broadcast_arrays(u0 + w[None] / (2 * np.pi) * across, v0 + s[:, None] / tile), -1)
        cc = np.asarray(c, float)
        if cc.ndim == 2 and len(cc) == m:
            cc = np.repeat(cc, sides + 1, 0)
        elif cc.ndim == 1 and len(cc) == m and m != 3:
            cc = np.repeat(cc, sides + 1)
        f = grid_faces(m, sides + 1)
        n = vertex_normals(v.reshape(-1, 3), f)
        n = n.reshape(m, sides + 1, 3)
        n[:, 0] = n[:, -1] = unit(n[:, 0] + n[:, -1])
        self.add(mat, v, f, uv, n.reshape(-1, 3), cc, blocks=blocks)
        if caps:
            for end, i in ((0, 0), (1, m - 1)):
                if radii[i] < 0.004:
                    continue
                cv = np.concatenate([v[i, :-1], pts[i][None]])
                k = np.arange(sides)
                fa = np.stack([k, (k + 1) % sides, np.full(sides, sides)], 1)
                if end == 0:
                    fa = fa[:, ::-1]
                n = -t[0] if end == 0 else t[-1]
                cuv = np.concatenate([np.stack([np.cos(w[:-1]), np.sin(w[:-1])], 1) * 0.02, [[0, 0]]]) + [u0, v0]
                tone = 0.9 if cc.ndim == 0 else 1.0
                ce = (np.full((sides + 1, 3), float(cc)) if cc.ndim == 0 else np.tile(np.broadcast_to(cc[-1] if cc.ndim == 2 else cc, (3,)) if cc.ndim > 1 or len(cc) == 3 else [cc[-1]] * 3, (sides + 1, 1))) * tone
                if cut is not None:
                    ce = np.tile(np.asarray(cut, float), (sides + 1, 1)) * np.concatenate([np.full(sides, 0.8), [1.0]])[:, None]
                self.add(mat, cv, fa, cuv, n, ce, blocks=False)

    def lathe(self, mat, prof, sides=32, c=None, uv_size=(0.6, 0.6), dent=0.0, seed=0, at=(0, 0, 0), m=np.eye(3), squash=1.0, close=True):
        """Turns a profile [(radius, height)...] round the y axis, from the foot up and over the lip."""
        prof = np.asarray(prof, float)
        w = np.linspace(0, 2 * np.pi, sides + 1)
        R = prof[:, 0][:, None] * np.ones(sides + 1)
        P = np.stack([np.sin(w)[None] * R, prof[:, 1][:, None] * np.ones(sides + 1), np.cos(w)[None] * R * squash], -1)
        if dent:   # made by hand: never quite round, never quite level
            k = noise(P * 1.0, max(prof[:, 0].max() * 1.3, 0.02), seed, 2)
            P[..., [0, 2]] *= (1 + dent * k)[..., None]
            P[..., 1] += dent * 0.35 * prof[:, 0].max() * noise(P + 9, prof[:, 0].max() * 1.6, seed + 5, 1)
        s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(prof, axis=0), axis=1))])
        around = max(1, round(2 * math.pi * prof[:, 0].max() / uv_size[0]))
        uv = np.stack(np.broadcast_arrays(w[None] / (2 * np.pi) * around, -s[:, None] / uv_size[1]), -1)
        f = grid_faces(len(prof), sides + 1)
        v = P.reshape(-1, 3)
        n = vertex_normals(v, f).reshape(len(prof), sides + 1, 3)
        n[:, 0] = n[:, -1] = unit(n[:, 0] + n[:, -1])
        for i in (0, -1):
            if prof[i, 0] < 1e-4:
                n[i] = [0, -1 if i == 0 else np.sign(n[i, :, 1].sum() or 1), 0]
        cc = 0.5 if c is None else (c(P) if callable(c) else c)
        cc = np.asarray(cc, float)
        self.add(mat, v @ np.asarray(m).T + np.asarray(at, float), f, uv, n.reshape(-1, 3) @ np.asarray(m).T, cc.reshape(-1, 3) if cc.ndim == 3 else (cc.ravel() if cc.ndim == 2 else cc))

    def box(self, mat, size, at=(0, 0, 0), m=np.eye(3), c=0.5, tile=1.0, round_=0.0, seed=0, n=1):
        """A block; round_ > 0 gives soft uneven edges."""
        size = np.asarray(size, float)
        k = 2 + n * 2 if round_ else 2
        t = np.linspace(-1, 1, k)
        for ax in range(3):
            for s in (-1, 1):
                a, b = np.meshgrid(t, t, indexing="ij")
                p = np.empty((k, k, 3))
                p[..., ax], p[..., (ax + 1) % 3], p[..., (ax + 2) % 3] = s, a, b
                q = p * size / 2
                if round_:
                    inner = size / 2 - round_
                    core = np.clip(q, -inner, inner)
                    q = core + unit(q - core + p * 1e-6) * round_
                    q = q + noise(q + seed * 7.7, 0.25, seed, 2)[..., None] * p * round_ * 0.5
                uv = np.stack([a * size[(ax + 1) % 3], b * size[(ax + 2) % 3]], -1) / 2 / tile + seed * 0.31
                f = grid_faces(k, k, flip=s < 0)
                vv = q.reshape(-1, 3)
                nn = unit(q - np.clip(q, -(size / 2 - round_), size / 2 - round_)).reshape(-1, 3) if round_ else np.eye(3)[ax] * s
                self.add(mat, vv @ np.asarray(m).T + np.asarray(at, float), f, uv, np.broadcast_to(nn, vv.shape) @ np.asarray(m).T, c)

    def card(self, mat, base, down, out, width, length, cell, c0=0.5, c1=0.5, rows=3, droop=0.0, normal=None, blocks=False, cup=0.0, flex=0.0):
        """A cut-out picture hanging from base in the direction down, facing out. cell: (u0, v0, u1, v1), v0 = top."""
        down, out = unit(down), np.asarray(out, float)
        side = unit(np.cross(down, out))
        out = unit(np.cross(side, down))
        cols = 3 if cup else 2
        t = np.linspace(0, 1, rows)[:, None, None]
        s = np.linspace(-0.5, 0.5, cols)[None, :, None]
        p = np.asarray(base, float) + side * s * width + down * t * length + out * (t ** 2 * droop - cup * (s * 2) ** 2 * 0.25)
        u = np.broadcast_to((s + 0.5) * (cell[2] - cell[0]) + cell[0], (rows, cols, 1))
        v = np.broadcast_to(t * (cell[3] - cell[1]) + cell[1], (rows, cols, 1))
        col = np.asarray(c0, float) * (1 - t) + np.asarray(c1, float) * t
        col = np.broadcast_to(col, (rows, cols, 3))
        nn = np.broadcast_to(unit(out if normal is None else normal), (rows * cols, 3))
        self.add(mat, p, grid_faces(rows, cols, flip=True), np.concatenate([u, v], -1), nn, col.reshape(-1, 3),
                 uv2=np.broadcast_to(np.concatenate([t * flex, t * 0], -1), (rows, cols, 2)), blocks=blocks)

    def strip(self, mat, pts, normals, side, width, cell, colors, flex=0.0):
        """A cut-out picture bent along a line of points."""
        pts, normals = np.asarray(pts, float), unit(normals)
        m = len(pts)
        s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))])
        t = s / s[-1]
        side = unit(side)
        p = np.stack([pts - side * width / 2, pts + side * width / 2], 1)
        uv = np.stack([np.tile([cell[0], cell[2]], (m, 1)), np.tile((cell[1] + (cell[3] - cell[1]) * t)[:, None], (1, 2))], -1)
        self.add(mat, p, grid_faces(m, 2, flip=True), uv, np.repeat(normals, 2, 0), np.repeat(np.asarray(colors, float), 2, 0), uv2=np.repeat(np.stack([t ** 2 * flex, 0 * t], 1), 2, 0), blocks=False)

    # --- Baked shade ------------------------------------------------------------------------

    def bake(self, reach=1.6, rays=40, ground=True, into_color=0.45, seed=0, floor=0.12, indoors=None):
        """Looks out from every point: what is close and in the way makes it darker."""
        from embreex import rtcore_scene as rtcs
        from embreex.mesh_construction import TriangleMesh
        tris = [p["v"][p["f"]] for ps in self.parts.values() for p in ps if p["blocks"]]
        if ground:
            g = 60.0
            tris.append(np.array([[[-g, 0, -g], [g, 0, g], [g, 0, -g]], [[-g, 0, -g], [-g, 0, g], [g, 0, g]]]))
        scene = rtcs.EmbreeScene()
        TriangleMesh(scene, np.concatenate(tris).astype(np.float32))
        rng = np.random.default_rng(seed)
        z = (np.arange(rays) + 0.5) / rays
        ph = np.arange(rays) * 2.39996
        local = np.stack([np.cos(ph) * np.sqrt(z), np.sin(ph) * np.sqrt(z), np.sqrt(1 - z)], 1)
        for ps in self.parts.values():
            for p in ps:
                v, n = p["v"], p["n"]
                o = v + n * 0.012
                o[:, 1] = np.maximum(o[:, 1], 0.01) if ground else o[:, 1]
                h = np.where(np.abs(n[:, :1]) > 0.8, [[0, 1.0, 0]], [[1.0, 0, 0]])
                a = unit(np.cross(n, h))
                b = np.cross(n, a)
                turn = rng.uniform(0, 6.28, len(v))
                ca, sa = np.cos(turn)[:, None], np.sin(turn)[:, None]
                a, b = a * ca + b * sa, b * ca - a * sa
                d = local[None, :, :1] * a[:, None] + local[None, :, 1:2] * b[:, None] + local[None, :, 2:] * n[:, None]
                oo = np.repeat(o, rays, 0).astype(np.float32)
                dist = scene.run(oo, d.reshape(-1, 3).astype(np.float32), query="DISTANCE").reshape(-1, rays)
                hit = np.where(dist < reach, 1 - (np.minimum(dist, reach) / reach) ** 2, 0)
                p["ao"] = np.clip(1 - hit.mean(1), floor, 1)
                if indoors is not None:     # the sky sends almost nothing in through a door
                    p["ao"] = np.where(indoors(v), p["ao"] * 0.30, p["ao"])
        for ps in self.parts.values():
            for p in ps:
                k = 1 - into_color * p["shade"] * (1 - p["ao"])
                p["c"] = p["c"] * k[:, None]

    def triangles(self):
        return sum(len(p["f"]) for ps in self.parts.values() for p in ps)

    def flatten(self, mat):
        ps, out, base = self.parts[mat], {}, 0
        fs = []
        for p in ps:
            fs.append(p["f"] + base)
            base += len(p["v"])
        for k in ("v", "n", "uv", "uv2", "c", "ao"):
            out[k] = np.concatenate([p[k] for p in ps])
        f = np.concatenate(fs)
        if mat not in ("straw", "thorn", "fringe"):       # their normals follow the roof, not the card
            v = out["v"][f]       # turn round any face that looks away from its own normal, or it would be lit from behind
            away = (np.cross(v[:, 1] - v[:, 0], v[:, 2] - v[:, 0]) * out["n"][f].mean(1)).sum(1) < 0
            f = np.where(away[:, None], f[:, ::-1], f)
        out["f"] = f
        return out


def save(path, shapes, res_dir, lods=False, places=None, uv2_mats=("daub", "straw", "thorn", "fringe")):
    """Writes {node name: Shape} as one .glb without pictures, and the .import file that names the shared materials."""
    blob, views, acc, meshes, nodes, mats = bytearray(), [], [], [], [], []

    def put(a, target, ctype, kind, norm=False):
        while len(blob) % 4:
            blob.append(0)
        views.append({"buffer": 0, "byteOffset": len(blob), "byteLength": a.nbytes, "target": target})
        blob.extend(a.tobytes())
        d = {"bufferView": len(views) - 1, "componentType": ctype, "count": len(a), "type": kind}
        if norm:
            d["normalized"] = True
        if kind == "VEC3" and ctype == 5126:
            d["min"], d["max"] = [float(x) for x in a.min(0)], [float(x) for x in a.max(0)]
        acc.append(d)
        return len(acc) - 1

    total = 0
    for name, shape in shapes.items():
        prims = []
        for mat in shape.parts:
            q = shape.flatten(mat)
            total += len(q["f"])
            if mat not in mats:
                mats.append(mat)
            col = np.concatenate([q["c"], q["ao"][:, None]], 1)
            at = {"POSITION": put(q["v"].astype("<f4"), 34962, 5126, "VEC3"), "NORMAL": put(q["n"].astype("<f4"), 34962, 5126, "VEC3"),
                  "TEXCOORD_0": put(q["uv"].astype("<f4"), 34962, 5126, "VEC2"),
                  "COLOR_0": put((np.clip(col, 0, 1) * 255 + 0.5).astype("u1"), 34962, 5121, "VEC4", True)}
            if mat in uv2_mats:
                at["TEXCOORD_1"] = put(q["uv2"].astype("<f4"), 34962, 5126, "VEC2")
            prims.append({"attributes": at, "indices": put(q["f"].astype("<u4").ravel(), 34963, 5125, "SCALAR"), "material": mats.index(mat)})
        meshes.append({"name": name, "primitives": prims})
        nodes.append({"name": name, "mesh": len(meshes) - 1})
        if places and name in places:
            nodes[-1]["translation"] = list(places[name])
    while len(blob) % 4:
        blob.append(0)
    doc = {"asset": {"version": "2.0", "generator": "tafsut tools/look"}, "scene": 0, "scenes": [{"nodes": list(range(len(nodes)))}], "nodes": nodes, "meshes": meshes,
           "materials": [{"name": m, "pbrMetallicRoughness": {"metallicFactor": 0, "roughnessFactor": 0.9}} for m in mats],
           "accessors": acc, "bufferViews": views, "buffers": [{"byteLength": len(blob)}]}
    js = json.dumps(doc, separators=(",", ":")).encode()
    js += b" " * (-len(js) % 4)
    with open(path, "wb") as fh:
        fh.write(struct.pack("<4sII", b"glTF", 2, 12 + 8 + len(js) + 8 + len(blob)))
        fh.write(struct.pack("<II", len(js), 0x4E4F534A) + js)
        fh.write(struct.pack("<II", len(blob), 0x004E4942) + blob)
    subs = ",\n".join('"%s": {\n"use_external/enabled": true,\n"use_external/fallback_path": "%s%s.tres",\n"use_external/path": "%s%s.tres"\n}' % (m, MATERIALS, m, MATERIALS, m) for m in mats)
    keep = ""
    if os.path.exists(path + ".import"):       # keep Godot's own id for the file
        keep = "".join(l for l in open(path + ".import") if l.startswith("uid="))
    with open(path + ".import", "w", newline="\n") as fh:
        fh.write('[remap]\n\nimporter="scene"\nimporter_version=1\ntype="PackedScene"\n%s\n[deps]\n\nsource_file="%s"\n\n[params]\n\nmeshes/generate_lods=%s\nmeshes/ensure_tangents=true\n'
                 '_subresources={\n"materials": {\n%s\n}\n}\n' % (keep, res_dir + os.path.basename(path), "true" if lods else "false", subs))
    print("%-26s %6d triangles %5d KB  %s" % (os.path.basename(path), total, os.path.getsize(path) // 1024, " ".join(mats)), flush=True)


# --- Scanned stones and branches ------------------------------------------------------------------

def scans(folder, names, triangles, cache):
    """Poly Haven models, thinned to a few hundred triangles each. Returns [(v, f, uv, n)], centred, y up."""
    if os.path.exists(cache):
        d = np.load(cache)
        return [tuple(d["%d_%s" % (i, k)] for k in "vfun") for i in range(int(d["count"]))]
    import bpy
    out = []
    for name in names:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.import_scene.gltf(filepath=os.path.join(folder, name, name + ".gltf"))
        for o in sorted((o for o in bpy.data.objects if o.type == "MESH"), key=lambda o: o.name):
            count = sum(len(p.vertices) - 2 for p in o.data.polygons)
            weld = o.modifiers.new("w", "WELD")      # the scans are split along seams; keep the outline together
            weld.merge_threshold = 1e-5
            dec = o.modifiers.new("d", "DECIMATE")
            dec.ratio = min(1.0, triangles / count)
            tri = o.modifiers.new("t", "TRIANGULATE")
            me = o.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
            L = len(me.loops)
            co, vi, uv, no = np.empty(len(me.vertices) * 3), np.empty(L, int), np.empty(L * 2), np.empty(len(me.vertices) * 3)
            me.vertices.foreach_get("co", co); me.loops.foreach_get("vertex_index", vi); me.uv_layers.active.data.foreach_get("uv", uv)
            me.vertices.foreach_get("normal", no)
            co, uv, no = co.reshape(-1, 3), uv.reshape(-1, 2), no.reshape(-1, 3)
            key, first, inv = np.unique(np.concatenate([vi[:, None], np.round(uv * 8192).astype(int)], 1), axis=0, return_index=True, return_inverse=True)
            v, n, uvs = co[vi[first]], no[vi[first]], uv[first]
            v, n = v[:, [0, 2, 1]] * [1, 1, -1], n[:, [0, 2, 1]] * [1, 1, -1]
            v = v - (v.min(0) + v.max(0)) / 2
            out.append((v, inv.reshape(-1, 3), np.stack([uvs[:, 0], 1 - uvs[:, 1]], 1), n))
    np.savez(cache, count=len(out), **{"%d_%s" % (i, k): a for i, q in enumerate(out) for k, a in zip("vfun", q)})
    return out
