"""Builds every model and texture of Tamza's threshing floor (scenes/levels/tamza_floor.tscn).

Everything is generated here: no downloaded assets, so the repo stays free of licence questions.
Run from the project folder:
  "C:/Program Files/Blender Foundation/Blender 5.3/blender.exe" -b --factory-startup \
      --python tools/blender/build_tamza_site.py
Optionally add  -- cliff terrain  to rebuild only some parts.

Coordinates in this file are GODOT coordinates (x right, y up, -z north), 1 unit = 1 m.
Angles ("bearing"): 0 = north (the cave), 90 = east (the valley), 180 = south (the path in).

Vertex colors carry data for assets/shaders/stone.gdshader:
  R = random tint per stone, G = darkening (soil, contact shadow), B = wind weight for plants.
"""
import math
import os
import sys

import bpy
import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
MODELS = os.path.join(ROOT, "assets", "models", "tamza_floor")
TEXTURES = os.path.join(ROOT, "assets", "textures")
os.makedirs(MODELS, exist_ok=True)
FLOOR_R = 11.6     # paved radius
WALL_R = 12.3      # center line of the low ring wall
LEDGE_HALF = 27.0  # bearing half-width of the rock ledge under the cave (no ring wall there)
PIER_R = 16.2
GATE = (180.0, 6.5)  # bearing and half-width of the gate gap

# Outward-facing: the camera only collides with the front of a triangle.
BOX_FACES = [[4, 5, 1, 0], [5, 6, 2, 1], [6, 7, 3, 2], [7, 4, 0, 3], [7, 6, 5, 4]]

ONLY = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []


# --- Noise ----------------------------------------------------------------------------------

def _hash(ix, iy, iz, seed):
    h = (ix.astype(np.int64) * 374761393 + iy.astype(np.int64) * 668265263
         + iz.astype(np.int64) * 2147483647 + seed * 974634777) & 0xFFFFFFFF
    h = ((h ^ (h >> 13)) * 1274126177) & 0xFFFFFFFF
    h = ((h ^ (h >> 16)) * 2246822519) & 0xFFFFFFFF
    return ((h ^ (h >> 15)) & 0xFFFFFF) / float(0xFFFFFF)


def vnoise(p, seed=0):
    """Smooth value noise in -1..1. p: (..., 3)."""
    i = np.floor(p)
    f = p - i
    f = f * f * f * (f * (f * 6 - 15) + 10)
    ix, iy, iz = i[..., 0], i[..., 1], i[..., 2]
    out = 0.0
    for dx in (0, 1):
        wx = f[..., 0] if dx else 1 - f[..., 0]
        for dy in (0, 1):
            wy = f[..., 1] if dy else 1 - f[..., 1]
            for dz in (0, 1):
                wz = f[..., 2] if dz else 1 - f[..., 2]
                out = out + wx * wy * wz * _hash(ix + dx, iy + dy, iz + dz, seed)
    return out * 2 - 1


def fbm(p, octaves=4, seed=0):
    out, amp, total = 0.0, 1.0, 0.0
    for o in range(octaves):
        out = out + amp * vnoise(p * (2.03 ** o), seed + o * 17)
        total += amp
        amp *= 0.5
    return out / total


def ridged(p, octaves=5, seed=0):
    out, amp, total = 0.0, 1.0, 0.0
    for o in range(octaves):
        out = out + amp * (1 - np.abs(vnoise(p * (2.03 ** o), seed + o * 17))) ** 2
        total += amp
        amp *= 0.5
    return out / total


def smooth(a, b, x):
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def polar(bearing, r):
    a = np.radians(bearing)
    return np.sin(a) * r, -np.cos(a) * r


def ang_diff(a, b):
    return (np.asarray(a, float) - b + 180) % 360 - 180


# --- Mesh building --------------------------------------------------------------------------

class Builder:
    """Collects many small pieces into one mesh."""

    def __init__(self):
        self.v, self.f, self.c, self.n = [], [], [], 0
        self.normals = []

    def add(self, verts, faces, color=(0.5, 1.0, 0.0), normals=None):
        verts = np.asarray(verts, float)
        self.v.append(verts)
        self.f.extend([tuple(int(i) + self.n for i in face) for face in faces])
        col = np.asarray(color, float)
        self.c.append(np.broadcast_to(col, (len(verts), 3)) if col.ndim == 1 else col)
        self.normals.append(np.zeros((len(verts), 3)) if normals is None else np.asarray(normals, float))
        self.n += len(verts)

    def grid(self, pts, color, flip=False):
        """pts: (rows, cols, 3) sheet."""
        rows, cols = pts.shape[:2]
        idx = np.arange(rows * cols).reshape(rows, cols)
        a, b, c, d = idx[:-1, :-1], idx[:-1, 1:], idx[1:, 1:], idx[1:, :-1]
        q = np.stack([a, b, c, d] if not flip else [a, d, c, b], -1).reshape(-1, 4)
        self.add(pts.reshape(-1, 3), q, color.reshape(-1, 3) if np.ndim(color) == 3 else color)

    def obj(self, name, material, sharp_deg=None, custom_normals=False):
        v = np.concatenate(self.v)
        c = np.concatenate(self.c)
        vb = np.stack([v[:, 0], -v[:, 2], v[:, 1]], 1)  # Godot -> Blender axes
        me = bpy.data.meshes.new(name)
        me.from_pydata(vb.tolist(), [], self.f)
        me.validate()
        attr = me.color_attributes.new("Color", "FLOAT_COLOR", "POINT")
        attr.data.foreach_set("color", np.concatenate([c, np.ones((len(c), 1))], 1).astype(np.float32).ravel())
        me.color_attributes.active_color = attr
        me.color_attributes.render_color_index = 0
        if custom_normals:
            n = np.concatenate(self.normals)
            me.shade_smooth()
            me.normals_split_custom_set_from_vertices(np.stack([n[:, 0], -n[:, 2], n[:, 1]], 1).tolist())
        elif sharp_deg is None:
            me.shade_flat()
        else:
            me.shade_smooth()
            me.set_sharp_from_angle(angle=math.radians(sharp_deg))
        if material:
            m = bpy.data.materials.get(material) or bpy.data.materials.new(material)
            me.materials.append(m)
        o = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(o)
        print("MESH", name, "verts", len(v), "faces", len(self.f))
        return o


def export(name):
    path = os.path.join(MODELS, name + ".glb")
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", export_yup=True, export_apply=False,
                              export_vertex_color="ACTIVE", export_all_vertex_colors=False,
                              export_materials="EXPORT", export_animations=False, export_texcoords=False)
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    print("WROTE", name, os.path.getsize(path) // 1024, "KB")


# A chiselled block: unit box with bevelled, jittered corners. 24 verts, very cheap, reads as cut stone.
def block_variants(rng, count=24, bevel=0.13, jitter=0.12):
    out = []
    for _ in range(count):
        v, idx = [], {}
        for sx in (-1, 1):
            for sy in (-1, 1):
                for sz in (-1, 1):
                    j = rng.uniform(-jitter, jitter, 3) * 0.5
                    b = bevel * rng.uniform(0.6, 1.5)
                    for ax in range(3):
                        s = np.array([sx, sy, sz]) * 0.5
                        p = s.copy()
                        for k in range(3):
                            if k != ax:
                                p[k] -= np.sign(p[k]) * b
                        idx[(sx, sy, sz, ax)] = len(v)
                        v.append(p + j)
        faces = []
        for ax in range(3):
            u, w = [(1, 2), (2, 0), (0, 1)][ax]
            for s in (-1, 1):
                ring = []
                for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                    k = [0, 0, 0]
                    k[ax], k[u], k[w] = s, a, b
                    ring.append(idx[(k[0], k[1], k[2], ax)])
                faces.append(ring if s > 0 else ring[::-1])
        for ax in range(3):  # edge bevels, along axis ax
            u, w = [(1, 2), (2, 0), (0, 1)][ax]
            for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                def g(t, face_ax):
                    k = [0, 0, 0]
                    k[ax], k[u], k[w] = t, a, b
                    return idx[(k[0], k[1], k[2], face_ax)]
                q = [g(-1, u), g(1, u), g(1, w), g(-1, w)]
                faces.append(q if a * b < 0 else q[::-1])
        for sx in (-1, 1):
            for sy in (-1, 1):
                for sz in (-1, 1):
                    t = [idx[(sx, sy, sz, 0)], idx[(sx, sy, sz, 1)], idx[(sx, sy, sz, 2)]]
                    faces.append(t if sx * sy * sz > 0 else t[::-1])
        v = np.array(v)
        # Make sure every face points outward.
        fixed = []
        for f in faces:
            p = v[f]
            n = np.cross(p[1] - p[0], p[2] - p[0])
            fixed.append(f if np.dot(n, p.mean(0)) > 0 else f[::-1])
        out.append((v, fixed))
    return out


def rot(yaw=0.0, pitch=0.0, roll=0.0):
    cy, sy, cp, sp, cr, sr = math.cos(yaw), math.sin(yaw), math.cos(pitch), math.sin(pitch), math.cos(roll), math.sin(roll)
    ry = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])
    rx = np.array([[1, 0, 0], [0, cp, -sp], [0, sp, cp]])
    rz = np.array([[cr, -sr, 0], [sr, cr, 0], [0, 0, 1]])
    return ry @ rx @ rz


def ico(sub=3):
    import bmesh
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=1.0)
    v = np.array([x.co[:] for x in bm.verts])
    f = [[x.index for x in face.verts] for face in bm.faces]
    bm.free()
    return v, f


ICO3 = ico(3)

def rock_variants(rng, count=18, boxy=True):
    """Crisp split-rock blocks: a cube cut by random planes, edges lightly bevelled. Unit sized."""
    import bmesh
    from mathutils import Vector
    out = []
    for _ in range(count):
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1.0)
        for i in range(9):
            n = rng.normal(size=3)
            if boxy and i < 5:  # mostly near-vertical faces, slightly off square, like jointed limestone
                a = rng.integers(4) * math.pi / 2 + rng.normal(0, 0.3)
                n = np.array([math.cos(a), rng.normal(0, 0.16), math.sin(a)])
            n /= np.linalg.norm(n)
            h = rng.uniform(0.38, 0.47) if boxy and i < 5 else rng.uniform(0.5, 0.64)
            geom = bm.verts[:] + bm.edges[:] + bm.faces[:]
            cut = bmesh.ops.bisect_plane(bm, geom=geom, plane_co=Vector(n * h), plane_no=Vector(n), clear_outer=True)
            edges = [e for e in cut["geom_cut"] if isinstance(e, bmesh.types.BMEdge)]
            if edges:
                bmesh.ops.contextual_create(bm, geom=edges)
        bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=0.02)
        bmesh.ops.bevel(bm, geom=bm.edges[:], offset=0.022, segments=1, affect="EDGES", clamp_overlap=True)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
        bm.verts.index_update()
        out.append((np.array([v.co[:] for v in bm.verts]), [[v.index for v in f.verts] for f in bm.faces]))
        bm.free()
    return out


# --- Ground height outside the floor --------------------------------------------------------

def ground_height(x, z):
    r = np.hypot(x, z)
    b = np.degrees(np.arctan2(x, -z))
    p = np.stack([x, np.zeros_like(x), z], -1)
    out = np.maximum(r - 13.2, 0.0)
    # West rises, east falls into the valley, south goes gently down along the path.
    west = smooth(75, 20, np.abs(ang_diff(b, -95)))
    east = smooth(95, 35, np.abs(ang_diff(b, 88)))
    south = smooth(75, 20, np.abs(ang_diff(b, 180)))
    north = smooth(85, 45, np.abs(ang_diff(b, -5)))
    h = west * 0.32 * np.maximum(out - 7.0, 0) + west * 0.03 * out
    h = h - east * (0.06 * out + 0.03 * np.minimum(out, 25) ** 2 * smooth(2, 9, out) + 0.55 * np.maximum(out - 25, 0))
    h = h - south * (0.16 * out + 0.10 * np.maximum(out - 12, 0))
    h = h + north * 0.25 * np.maximum(out - 3, 0)
    rough = smooth(0.0, 5.0, out)
    h = h + rough * (fbm(p * 0.16, 4, 5) * 1.0 + fbm(p * 0.7, 3, 9) * 0.22) * (1 + out * 0.02)
    path = smooth(9, 3.5, np.abs(ang_diff(b, 180) * r * math.pi / 180)) * smooth(0, 3, out)
    h = h - path * rough * 0.25
    return h + smooth(12.6, 12.0, r) * -0.06


def build_terrain():
    b = Builder()
    rr = np.concatenate([np.linspace(0, 10, 6), np.linspace(11, 24, 40), 24 + np.cumsum(np.linspace(0.45, 7.5, 44))])
    bb = np.linspace(0, 360, 289)
    R, B = np.meshgrid(rr, bb, indexing="ij")
    x, z = polar(B, R)
    x[:, -1], z[:, -1] = x[:, 0], z[:, 0]
    y = ground_height(x, z)
    col = np.stack([np.full_like(x, 0.5), 1 - 0.45 * smooth(1.2, 0, np.abs(R - WALL_R)), np.zeros_like(x)], -1)
    b.grid(np.stack([x, y, z], -1), col)
    b.obj("Terrain", "ground", sharp_deg=180)
    # Coarse copy outside the floor, for the camera to bump into. The fighting floor itself is a flat box.
    c = Builder()
    rr = np.array([13.4, 14.5, 16, 18, 21, 25, 30, 38])
    R, B = np.meshgrid(rr, np.linspace(0, 360, 73), indexing="ij")
    x, z = polar(B, R)
    c.grid(np.stack([x, ground_height(x, z), z], -1), (0.5, 1, 0))
    c.obj("TerrainCollision-colonly", None)
    export("terrain")


# --- Paved floor ----------------------------------------------------------------------------

def build_paving():
    rng = np.random.default_rng(11)
    b = Builder()

    def slab(poly, top, tint):
        poly = np.asarray(poly, float)
        n = len(poly)
        cen = poly.mean(0)
        size = np.mean(np.linalg.norm(poly - cen, axis=1))
        inner = cen + (poly - cen) * (1 - min(0.035 / size, 0.2))
        tilt = rng.normal(0, 0.006, 2)
        ty = top + (inner - cen) @ tilt
        v = np.concatenate([np.stack([poly[:, 0], np.full(n, -0.1), poly[:, 1]], 1),
                            np.stack([poly[:, 0], ty - 0.022, poly[:, 1]], 1),
                            np.stack([inner[:, 0], ty, inner[:, 1]], 1)])
        f = [list(range(2 * n, 3 * n))]
        for i in range(n):
            j = (i + 1) % n
            f += [[i, j, n + j, n + i], [n + i, n + j, 2 * n + j, 2 * n + i]]
        fixed = []
        mid = np.array([cen[0], -0.2, cen[1]])
        for q in f:
            p = v[q]
            nn = np.cross(p, np.roll(p, -1, 0)).sum(0)  # whole-polygon normal: slab edges can be slightly concave
            fixed.append(q if np.dot(nn, p.mean(0) - mid) > 0 else q[::-1])
        g = np.concatenate([np.full(2 * n, 0.45), np.full(n, 1.0)])
        b.add(v, fixed, np.stack([np.full(3 * n, tint), g, np.zeros(3 * n)], 1))

    # Center stone, then rings of slabs fanning outward.
    a = np.linspace(0, 2 * math.pi, 13)[:-1]
    slab(np.stack([np.cos(a), np.sin(a)], 1) * (0.72 + rng.uniform(-0.02, 0.02, (12, 1))), 0.012, 0.75)
    r = 0.76
    while r < FLOOR_R - 0.2:
        w = min(rng.uniform(0.85, 1.35), FLOOR_R - r)
        if FLOOR_R - (r + w) < 0.5:
            w = FLOOR_R - r
        n = max(6, int(round(2 * math.pi * (r + w / 2) / rng.uniform(1.15, 1.6))))
        cuts = (np.arange(n) + rng.uniform(-0.22, 0.22, n)) / n * 2 * math.pi + rng.uniform(0, 6.28)
        for i in range(n):
            if r > 5 and rng.random() < 0.045 * (r / 6):
                continue  # missing slab: packed earth shows through
            a0, a1 = cuts[i], cuts[(i + 1) % n] + (2 * math.pi if i == n - 1 else 0)
            gap = 0.022
            r0, r1 = r + gap, r + w - gap
            pts = []
            for rad, seq in ((r0, np.linspace(a0, a1, 3)), (r1, np.linspace(a1, a0, 4))):
                for k, t in enumerate(seq):
                    e = gap / rad * (1 if t < (a0 + a1) / 2 else -1) if k in (0, len(seq) - 1) else 0
                    q = rad + rng.uniform(-0.03, 0.03)
                    pts.append((math.cos(t + e) * q, math.sin(t + e) * q))
            slab(pts, rng.uniform(-0.014, 0.01), rng.random())
        r += w
    b.obj("Paving", "paving")
    export("paving")


# --- Dry stone walls ------------------------------------------------------------------------

def lay_courses(b, rng, variants, point, length, height, thickness, course=0.27, stone=0.5, layers=2, skip=None):
    """Lays irregular courses of stone. point(s) -> (x, z, yaw); height(s) -> top of the wall there."""
    y = 0.0
    row = 0
    while y < 14:
        h = course * rng.uniform(0.82, 1.2)
        s = -rng.uniform(0, stone)
        any_laid = False
        while s < length:
            w = stone * rng.uniform(0.6, 1.5)
            mid = min(max(s + w / 2, 0.0), length)
            x, z, yaw, base = point(mid, y)
            top = height(mid)
            s += w
            if y + h * 0.5 > top + rng.uniform(-0.12, 0.1) or (skip and skip(mid, y + h / 2)):
                continue
            any_laid = True
            t = thickness / layers
            for k in range(layers):
                v, f = variants[rng.integers(len(variants))]
                off = (k - (layers - 1) / 2) * t + rng.uniform(-0.035, 0.035)
                sz = np.array([w * 1.02, h * 1.05, t * rng.uniform(1.0, 1.15)])
                m = rot(yaw + rng.normal(0, 0.035), rng.normal(0, 0.03), rng.normal(0, 0.03))
                c = np.array([x + math.sin(yaw) * off, base + y + h / 2, z + math.cos(yaw) * off])
                b.add((v * sz) @ m.T + c, f, (rng.random(), 0.62 + 0.38 * min((y + h / 2) / 0.7, 1.0), 0))
        y += h
        row += 1
        if not any_laid and row > 2:
            break


def scatter_rubble(b, rng, spots, variants, lo=0.15, hi=0.45):
    for x, z in spots:
        s = rng.uniform(lo, hi)
        v, f = variants[rng.integers(len(variants))]
        sz = np.array([s * rng.uniform(0.9, 1.6), s * rng.uniform(0.5, 0.9), s])
        y = float(ground_height(np.array([x]), np.array([z]))[0])
        b.add((v * sz) @ rot(rng.uniform(0, 6.28), rng.normal(0, 0.2), rng.normal(0, 0.2)).T
              + np.array([x, y + sz[1] * 0.32, z]), f, (rng.random(), 0.8, 0))


def ring_top(bearing):
    h = 0.98 + 0.12 * math.sin(math.radians(bearing * 3 + 40)) + 0.07 * math.sin(math.radians(bearing * 11))
    for gap, half, low in ((64, 9, 0.38), (118, 6, 0.5), (232, 8, 0.42)):  # collapsed stretches
        d = abs(float(ang_diff(bearing, gap)))
        h = min(h, low + max(d - half, 0) * 0.09)
    return h


def build_ring_wall():
    rng = np.random.default_rng(5)
    var = block_variants(rng)
    b = Builder()
    start, end = LEDGE_HALF - 3, 360 - LEDGE_HALF + 3
    for a0, a1 in ((start, GATE[0] - GATE[1]), (GATE[0] + GATE[1], end)):
        length = math.radians(a1 - a0) * WALL_R

        def point(s, _y, a0=a0):
            a = a0 + math.degrees(s / WALL_R)
            x, z = polar(a, WALL_R)
            return x, z, -math.radians(a), 0.0

        lay_courses(b, rng, var, point, length, lambda s, a0=a0: ring_top(a0 + math.degrees(s / WALL_R)), 0.62)
    # Gate posts: two taller piers on the path, set back so the camera never bumps into them.
    for side in (-1, 1):
        cx, cz = polar(GATE[0] + side * 6.2, PIER_R)

        def pier(s, y, cx=cx, cz=cz):
            k, t = int(s // 0.8), s % 0.8 - 0.4
            a = k * math.pi / 2
            sh = 0.33 * (1 - y * 0.05)
            return cx + math.sin(a) * sh + math.cos(a) * t, cz + math.cos(a) * sh - math.sin(a) * t, a, -0.7
        lay_courses(b, rng, var, pier, 3.19, lambda s, side=side: 3.5 if side < 0 else 2.5, 0.4, layers=1)
    spots = []
    for gap, half in ((64, 13), (118, 9), (232, 11)):
        for _ in range(26):
            spots.append(polar(gap + rng.normal(0, half * 0.6), rng.uniform(12.9, 15.0)))
    for _ in range(70):
        spots.append(polar(rng.uniform(35, 325), 12.95 + abs(rng.normal(0, 1.2))))
    scatter_rubble(b, rng, spots, var)
    # The gate is choked with fallen blocks: a visible reason you cannot walk back out.
    for _ in range(46):
        a = GATE[0] + rng.uniform(-GATE[1], GATE[1])
        x, z = polar(a, WALL_R + rng.normal(0.25, 0.4))
        s = rng.uniform(0.4, 0.95)
        v, f = var[rng.integers(len(var))]
        sz = np.array([s * 1.35, s * 0.7, s])
        b.add((v * sz) @ rot(rng.uniform(0, 6.28), rng.normal(0, 0.3), rng.normal(0, 0.3)).T
              + np.array([x, rng.uniform(0.1, 0.8), z]), f, (rng.random(), 0.8, 0))
    b.obj("RingWall", "wall_stone")

    # Camera collision: a plain band as tall as the wall really is, so the camera can look over it.
    c = Builder()
    bb = np.linspace(start, end, 97)
    tops = np.array([1.0 if abs(float(ang_diff(a, GATE[0]))) < GATE[1] else ring_top(a) for a in bb])
    prof = []
    for r, k in ((WALL_R - 0.32, 0), (WALL_R - 0.32, 1), (WALL_R + 0.32, 1), (WALL_R + 0.32, 0)):
        x, z = polar(bb, r)
        prof.append(np.stack([x, tops * k, z], -1))
    c.grid(np.array(prof), (0.5, 1, 0))
    c.obj("RingWallCollision-colonly", None)
    export("ring_wall")


# --- Cliff, ledge and cave ------------------------------------------------------------------

CAVE_B, CAVE_W, CAVE_H, LEDGE_Y = -3.0, 3.0, 5.4, 1.05


def cliff_top(B):
    """Height of the skyline at each bearing: tallest over the cave, sinking into the slopes at both ends."""
    B = np.asarray(B, float)
    q = np.stack([B, B * 0, B * 0], -1)
    edge = smooth(-80, -46, B) * smooth(68, 34, B)
    return -3.0 + edge * (12.6 + 2.4 * smooth(28, 5, np.abs(B + 5)) + 2.2 * vnoise(q * 0.06, 21) + 1.0 * vnoise(q * 0.21, 23))


def cliff_base(B):
    edge = smooth(-80, -46, B) * smooth(68, 34, B)
    return 17.8 + 5.5 * (1 - edge) + 1.3 * np.sin(np.radians(np.asarray(B, float) * 4.3 + 30))


def cliff_sheet(bb, vv):
    """Backing rock behind the blocks, with the cave tunnel pushed into it."""
    B, V = np.meshgrid(bb, vv, indexing="ij")
    top = np.maximum(cliff_top(B) - 1.3, -5.0)
    y = -6.0 + V * (top + 6.0)
    r = cliff_base(B) + 1.7 + np.maximum(y, 0) * 0.3
    x, z = polar(B, r)
    p = np.stack([x, y, z], -1)
    r = r + fbm(p * 0.35, 4, 31) * 1.0 + V ** 8 * 9
    cx, _ = polar(CAVE_B, 18.0)
    dx = (x - cx) / (CAVE_W + 0.4 * vnoise(p * 0.8, 61))
    dy = (y - LEDGE_Y) / (CAVE_H + 0.5 * vnoise(p * 0.7, 66))
    d = np.sqrt(np.abs(dx) ** 2.2 + np.clip(dy, 0, 9) ** 2.2)
    inside = smooth(1.12, 0.84, d) * (y > LEDGE_Y - 1.2)
    r = r + inside * 9.0
    x, z = polar(B, r)
    xs = x * (1 - inside) + (cx + (x - cx) * 0.72) * inside  # a straight tunnel, not a widening wedge
    return np.stack([xs, y, z], -1), 1 - 0.93 * inside


def build_cliff():
    rng = np.random.default_rng(3)
    b = Builder()
    pts, shade = cliff_sheet(np.linspace(-88, 78, 300), np.linspace(0, 1, 90))
    b.grid(pts, np.stack([0.5 + 0.5 * vnoise(pts * 0.25, 90), shade * 0.85, 0 * shade], -1), flip=True)
    b.obj("CliffCore", "cliff", sharp_deg=48)

    rocks = rock_variants(rng)
    s = Builder()

    def rock(x, y, z, size, yaw, tilt=0.06, dark_to=None):
        v, f = rocks[rng.integers(len(rocks))]
        v = (v * np.asarray(size)) @ rot(yaw + rng.integers(2) * math.pi, rng.normal(0, tilt), rng.normal(0, tilt)).T
        v = v + np.array([x, y, z])
        g = np.ones(len(v)) if dark_to is None else 0.5 + 0.5 * smooth(dark_to, dark_to + 1.0, v[:, 1])
        s.add(v, f, np.stack([np.full(len(v), rng.random()), g, np.zeros(len(v))], 1))

    # Beds of jointed limestone: each bed has its own thickness and steps back from the one below.
    y, bed = -1.6, 0
    while y < 15:
        th = rng.uniform(1.1, 2.5)
        setback = max(y, 0) * 0.3 + rng.uniform(-0.45, 0.45)
        B = -84.0 + rng.uniform(0, 6)
        while B < 74:
            w = rng.uniform(1.8, 4.6)
            r = float(cliff_base(B)) + setback
            half = math.degrees(w / 2 / r)
            c = B + half
            B += 2 * half * 0.9
            if y + th * 0.6 > float(np.min(cliff_top(np.array([c - half, c, c + half])))) + rng.normal(0, 0.4):
                continue
            x, z = polar(c, r + 0.7 + rng.normal(0, 0.38))
            cx, _ = polar(CAVE_B, 18.0)
            if ((abs(x - cx) - w * 0.36) / CAVE_W) ** 2 * (abs(x - cx) > w * 0.36) + (max(y + th * 0.1 - LEDGE_Y, 0) / CAVE_H) ** 2 < 1.0 and y + th > LEDGE_Y:
                continue  # leave the cave mouth open
            rock(x, y + th / 2, z, (w * 1.2, th * 1.22, rng.uniform(2.6, 3.6)), -math.radians(c) + rng.normal(0, 0.21), 0.085)
        y += th * 0.93
        bed += 1
    # Heavy stones framing the mouth.
    cx, _ = polar(CAVE_B, 18.0)
    for dx, yy, size in ((-3.9, 2.2, (2.0, 2.6, 2.4)), (-3.75, 4.5, (1.9, 2.4, 2.3)), (3.8, 2.3, (1.9, 2.7, 2.4)),
                         (3.7, 4.6, (2.1, 2.3, 2.4)), (-2.2, 7.1, (3.0, 1.9, 2.9)), (1.4, 7.35, (4.6, 1.9, 3.1))):
        rock(cx + dx, yy, -17.0, size, rng.normal(0, 0.15), 0.08)
    for dx, yy, size in ((-3.7, 2.0, (2.6, 3.4, 3.4)), (-3.6, 5.0, (2.4, 3.2, 3.4)), (-0.2, 7.9, (5.2, 2.6, 3.6)),
                         (3.8, 6.6, (3.4, 2.8, 3.4)), (3.9, 3.0, (2.4, 4.4, 3.4)), (-3.4, 7.6, (3.4, 2.6, 3.4))):
        rock(cx + dx, yy, -19.0, size, rng.normal(0, 0.1), 0.03)  # second row, closes the gaps behind them
    # Scree and fallen boulders at the foot of the cliff.
    for _ in range(120):
        c = rng.uniform(-72, 58)
        if abs(c) < LEDGE_HALF - 3:
            continue
        x, z = polar(c, float(cliff_base(c)) - abs(rng.normal(0, 1.4)) - 0.2)
        if math.hypot(x, z) < 13.4:
            continue
        k = rng.uniform(0.25, 1.1)
        g = float(ground_height(np.array([x]), np.array([z]))[0])
        rock(x, g + k * 0.22, z, (k * 1.4, k * 0.9, k * 1.1), rng.uniform(0, 6.28), 0.3, g - 0.2)
    for bearing, r, size in ((-34, 16.4, (2.2, 1.9, 1.8)), (-30, 17.2, (3.0, 2.8, 2.6)), (29, 16.0, (1.8, 1.5, 1.6)),
                             (33, 17.2, (3.2, 3.2, 2.7)), (41, 17.4, (2.4, 2.0, 2.6)), (-42, 16.8, (2.2, 1.7, 2.0)),
                             (54, 15.8, (1.6, 1.2, 1.5)), (76, 17.5, (2.6, 1.6, 2.2)), (101, 16.0, (1.5, 1.0, 1.4)),
                             (128, 19.0, (3.0, 2.2, 2.4)), (160, 17.5, (1.8, 1.3, 1.5)), (203, 18.5, (2.6, 2.0, 2.2)),
                             (216, 15.6, (1.4, 1.0, 1.3)), (9.5, 16.4, (1.1, 0.9, 1.0)), (-26, 16.2, (1.2, 1.0, 1.1))):
        x, z = polar(bearing, r)
        base = LEDGE_Y if abs(bearing) < LEDGE_HALF else float(ground_height(np.array([x]), np.array([z]))[0])
        rock(x, base + size[1] * 0.32, z, size, rng.uniform(0, 6.28), 0.15, base - 0.2)

    # The ledge under the cave, where the ring wall gives way: big set blocks with rock floor behind.
    c = -LEDGE_HALF - 2.0
    while c < LEDGE_HALF + 2.0:
        w = rng.uniform(1.5, 2.7)
        half = math.degrees(w / 2 / 12.9)
        h = rng.uniform(0.95, 1.12)
        x, z = polar(c + half, 13.05 + rng.uniform(-0.03, 0.1))
        rock(x, h / 2 - 0.1, z, (w * 1.16, h * 1.16, 2.0), -math.radians(c + half), 0.02, -0.25)
        c += 2 * half
    e = Builder()
    BB, RR = np.meshgrid(np.linspace(-LEDGE_HALF - 4, LEDGE_HALF + 4, 90), np.linspace(12.9, 27, 40), indexing="ij")
    x, z = polar(BB, RR)
    fade = smooth(LEDGE_HALF + 4, LEDGE_HALF - 1, np.abs(BB))
    y = -0.4 + fade * (LEDGE_Y + 0.33) + 0.08 * vnoise(np.stack([x, 0 * x, z], -1) * 0.8, 15)
    dark = 1 - 0.6 * smooth(17.5, 21, RR)
    e.grid(np.stack([x, y, z], -1), np.stack([0 * x + 0.5, dark, 0 * x], -1), flip=True)
    e.obj("Ledge", "cliff", sharp_deg=60)
    s.obj("CliffBlocks", "cliff")

    c = Builder()
    c.v, c.f, c.c, c.normals, c.n = list(s.v), list(s.f), list(s.c), list(s.normals), s.n  # the blocks themselves
    bb = np.linspace(-LEDGE_HALF - 3, LEDGE_HALF + 3, 24)
    prof = []
    for r, y in ((12.1, -0.2), (12.1, 1.03), (22, 1.03)):
        x, z = polar(bb, r)
        prof.append(np.stack([x, np.full_like(x, y), z], -1))
    c.grid(np.array(prof), (0.5, 1, 0))
    c.obj("CliffCollision-colonly", None)
    export("cliff")


# --- Ruined granary -------------------------------------------------------------------------

def build_granary():
    """A small fortified store: tapered square tower of coursed stone laced with timber, half fallen in."""
    rng = np.random.default_rng(8)
    var = block_variants(rng, bevel=0.1, jitter=0.09)
    b, wood = Builder(), Builder()
    W, TAPER, H = 6.4, 0.055, 9.6
    base = 0.0

    def ruin(side, t):  # top of the wall, t = 0..1 along a side. Sides: 0 +z, 1 +x, 2 -z, 3 -x
        u = (side + t) / 4 * 2 * math.pi
        broken = 0.5 + 0.5 * math.cos(u - 1.9)   # the corner toward the arena has fallen
        return H - 5.6 * broken ** 1.6 + 0.35 * math.sin(u * 7) + 0.25 * math.sin(u * 13)

    def skip(s, y):
        side, t = int(s // W) % 4, (s % W) / W
        off = (t - 0.5) * W
        if side in (0, 1):
            if abs(off) < 0.62 and y < 2.05 and side == 1:
                return True   # doorway facing the arena
            for wx, wy in ((-1.7, 3.5), (1.7, 3.5), (0.0, 4.9), (-1.7, 6.3), (1.7, 6.3)):
                if abs(off - wx) < 0.24 and abs(y - wy) < 0.36:
                    return True  # narrow vents
        return False

    def point(s, y):
        side, t = int(s // W) % 4, (s % W) / W
        half = W / 2 - y * TAPER
        a = side * math.pi / 2
        o = (t - 0.5) * 2 * half
        return math.sin(a) * half + math.cos(a) * o, math.cos(a) * half - math.sin(a) * o, a, base

    lay_courses(b, rng, var, point, W * 4 - 0.01, lambda s: ruin(int(s // W) % 4, (s % W) / W), 0.6,
                course=0.25, stone=0.46, layers=2, skip=skip)

    def beam(p0, p1, th):
        p0, p1 = np.array(p0, float), np.array(p1, float)
        d = p1 - p0
        L = np.linalg.norm(d)
        yaw, pitch = math.atan2(d[0], d[2]), -math.asin(d[1] / L)
        v, f = var[rng.integers(len(var))]
        wood.add((v * np.array([th, th * 0.85, L])) @ rot(yaw, pitch).T + (p0 + p1) / 2, f, (rng.random(), 0.9, 0))

    for y in (2.2, 4.25, 6.9):  # timber lacing courses
        half = W / 2 - y * TAPER + 0.33
        for side in range(4):
            a = side * math.pi / 2
            n, t = np.array([math.sin(a), 0, math.cos(a)]), np.array([math.cos(a), 0, -math.sin(a)])
            for i in range(8):
                t0, t1 = i / 8, (i + 1) / 8
                if y > ruin(side, (t0 + t1) / 2) - 0.2:
                    continue
                c = n * half + np.array([0, y, 0])
                beam(c + t * (t0 * 2 - 1) * half, c + t * (t1 * 2 - 1) * half, 0.17)
    beam((3.45, 2.2, -1.0), (3.45, 2.2, 1.0), 0.26)  # lintel
    for i in range(6):  # roof beams, snapped off toward the open corner
        x = -2.3 + i * 0.85
        beam((x, 4.6, -2.9), (x + rng.normal(0, 0.1), 4.6 - 0.45 * i * rng.random(), -0.4 + 2.8 * rng.random()), 0.2)
    for _ in range(5):
        x, z = rng.uniform(3.4, 4.2), rng.uniform(1.5, 5.0)
        beam((x, 0.15, z), (x + rng.uniform(-1.8, 0.4), rng.uniform(0.2, 1.3), z + rng.uniform(-1.5, 1.5)), 0.19)

    # Fallen stone spilling from the open corner.
    for _ in range(330):
        a, d = rng.normal(0.8, 0.6), abs(rng.normal(0, 1.7))
        x, z = 2.6 + math.cos(a) * d, 2.6 + math.sin(a) * d
        if x > 5.0:
            continue  # never spill onto the fighting floor
        s = rng.uniform(0.2, 0.6)
        v, f = var[rng.integers(len(var))]
        y = max(1.7 - d * 0.62, 0) * rng.uniform(0.3, 1.0)
        b.add((v * np.array([s * 1.4, s * 0.7, s])) @ rot(rng.uniform(0, 6.28), rng.normal(0, 0.35), rng.normal(0, 0.35)).T
              + np.array([x, y + s * 0.2, z]), f, (rng.random(), 0.8, 0))

    # A dark lining so no daylight leaks between the stones.
    lin = Builder()
    for side in range(4):
        a = side * math.pi / 2
        for i in range(24):
            t0, t1 = i / 24, (i + 1) / 24
            if skip((side + (t0 + t1) / 2) * W, 1.0):
                continue
            top = ruin(side, (t0 + t1) / 2) - 0.45
            q = []
            for t, y in ((t0, -0.3), (t1, -0.3), (t1, top), (t0, top)):
                h = W / 2 - max(y, 0) * TAPER
                o = (t - 0.5) * 2 * h
                q.append((math.sin(a) * h + math.cos(a) * o, y, math.cos(a) * h - math.sin(a) * o))
            lin.add(q, [[0, 1, 2, 3], [3, 2, 1, 0]], (0.3, 0.25, 0))
    b.obj("GranaryStone", "granary_stone")
    wood.obj("GranaryWood", "wood")
    lin.obj("GranaryLining", "granary_stone")

    c = Builder()
    half = W / 2 + 0.3
    v = [(sx * half, y, sz * half) for y in (-0.5, 9.0) for sx, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    c.add(v, BOX_FACES)
    c.obj("GranaryCollision-colonly", None)
    export("granary")


# --- Juniper --------------------------------------------------------------------------------

def tube(b, pts, radii, sides=9, tint=0.5, twist=0.0, lobes=0.0):
    pts = np.asarray(pts, float)
    rows = []
    for i, p in enumerate(pts):
        d = pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]
        d /= np.linalg.norm(d)
        u = np.cross(d, [0.31, 0.12, 0.94])
        u /= np.linalg.norm(u)
        w = np.cross(d, u)
        a = np.linspace(0, 2 * math.pi, sides + 1)
        r = radii[i] * (1 + lobes * np.sin(a * 3 + i * twist))
        rows.append(p + (np.cos(a) * r)[:, None] * u + (np.sin(a) * r)[:, None] * w)
    b.grid(np.array(rows), (tint, 1.0, 0.0), flip=True)


def build_juniper():
    rng = np.random.default_rng(21)
    trunk, leaves = Builder(), Builder()
    tips = []

    def limb(p, d, length, r, depth):
        n = 9
        pts, rad = [p], [r]
        for i in range(n):
            d = d + rng.normal(0, 0.17, 3) + np.array([0.05, 0.03 if depth else 0.0, 0.0])
            d /= np.linalg.norm(d)
            p = p + d * length / n
            pts.append(p)
            rad.append(r * (1 - 0.72 * (i + 1) / n))
            if depth < 2 and i >= 3 and rng.random() < (0.62 if depth == 0 else 0.45):
                side = rng.normal(size=3) * np.array([1, 0.35, 1])
                nd = d * 0.45 + side / np.linalg.norm(side) + np.array([0, 0.28, 0])
                limb(p, nd / np.linalg.norm(nd), length * rng.uniform(0.42, 0.62), rad[-1] * 0.72, depth + 1)
        tube(trunk, pts, rad, 11 if depth == 0 else 7, 0.5, twist=0.45, lobes=0.16 if depth == 0 else 0.05)
        tips.append((p, depth))
        if depth:
            tips.append((pts[-3], depth))

    limb(np.array([0, -0.4, 0.0]), np.array([0.28, 1.0, 0.1]) / 1.05, 4.6, 0.52, 0)
    limb(np.array([0.1, 0.5, 0.0]), np.array([-0.55, 0.8, 0.25]), 3.4, 0.3, 0)
    for a in range(5):  # roots gripping the slope
        t = a * 1.25 + 0.3
        tube(trunk, [(math.cos(t) * k * 0.45, 0.32 - 0.13 * k * k, math.sin(t) * k * 0.45) for k in range(4)], [0.24, 0.17, 0.11, 0.05], 7)

    for p, depth in tips:
        if rng.random() < 0.12:
            continue  # a few bare, dead ends
        size = rng.uniform(0.55, 1.0) * (1.15 if depth < 2 else 0.85)
        for _ in range(int(560 * size)):
            d = rng.normal(size=3)
            d /= np.linalg.norm(d)
            q = p + d * np.array([1.25, 0.62, 1.25]) * size * rng.uniform(0.55, 1.0) + np.array([0, 0.12, 0])
            out = d * 0.8 + rng.normal(0, 0.45, 3) + np.array([0, 0.45, 0])
            out /= np.linalg.norm(out)
            s = np.cross(out, rng.normal(size=3))
            s /= np.linalg.norm(s)
            L, w = rng.uniform(0.12, 0.24), rng.uniform(0.022, 0.042)
            n = d * 0.8 + np.array([0, 0.45, 0])
            shade = 0.45 + 0.55 * float(np.clip((q[1] - p[1]) / size * 0.8 + 0.55, 0, 1))
            leaves.add([q, q + out * L * 0.5 + s * w, q + out * L, q + out * L * 0.5 - s * w], [[0, 1, 2, 3]],
                       (rng.random(), shade, 0.35), np.tile(n / np.linalg.norm(n), (4, 1)))
    trunk.obj("JuniperTrunk", "bark", sharp_deg=50)
    leaves.obj("JuniperLeaves", "foliage", custom_normals=True)
    export("juniper")


# --- Grass ----------------------------------------------------------------------------------

def build_grass():
    rng = np.random.default_rng(31)
    b = Builder()

    def tuft(x, z, scale, n):
        y = float(ground_height(np.array([x]), np.array([z]))[0])
        tint = rng.random()
        for _ in range(n):
            a = rng.uniform(0, 6.28)
            lean = rng.uniform(0.15, 0.75)
            h, w = scale * rng.uniform(0.55, 1.15), rng.uniform(0.010, 0.019) * (1 + scale)
            o = np.array([x, y - 0.02, z]) + np.array([math.cos(a), 0, math.sin(a)]) * rng.uniform(0, 0.09)
            d = np.array([math.cos(a) * lean, 1, math.sin(a) * lean])
            s = np.array([-math.sin(a), 0, math.cos(a)]) * w
            m = o + d * h * 0.55
            t = o + np.array([d[0] * 1.5, 0.93, d[2] * 1.5]) * h
            col = [(tint, 0.45, 0), (tint, 0.45, 0), (tint, 0.8, 0.45), (tint, 0.8, 0.45), (tint, 1.0, 1.0)]
            nrm = np.tile(np.array([d[0] * 0.4, 1, d[2] * 0.4]) / math.hypot(1, 0.4 * lean), (5, 1))
            b.add([o - s, o + s, m + s * 0.7, m - s * 0.7, t], [[0, 1, 2, 3], [3, 2, 4]], col, nrm)

    for _ in range(620):  # sheltered strip inside the foot of the wall: short, never hides feet mid-fight
        tuft(*polar(rng.uniform(30, 330), rng.uniform(11.55, 11.98)), rng.uniform(0.1, 0.26), 7)
    count = 0
    while count < 2300:
        bearing, r = rng.uniform(40, 322), 12.8 + abs(rng.normal(0, 7.5))
        x, z = polar(bearing, r)
        if vnoise(np.array([[x * 0.35, 0.0, z * 0.35]]), 70)[0] < -0.12:
            continue
        if abs(x) < 1.6 and z > 13:
            continue  # the path in stays bare
        tuft(x, z, rng.uniform(0.2, 0.52), 9)
        count += 1
    b.obj("Grass", "grass", custom_normals=True)
    export("grass")


# --- Props ----------------------------------------------------------------------------------

def lathe(b, profile, sides=28, tint=0.5):
    a = np.linspace(0, 2 * math.pi, sides + 1)
    rows = [np.stack([np.cos(a) * r, np.full_like(a, y), np.sin(a) * r], 1) for r, y in profile]
    b.grid(np.array(rows), (tint, 1.0, 0), flip=True)


def build_props():
    rng = np.random.default_rng(44)
    # Storage jar, 1.15 m: big enough to read at a distance.
    b = Builder()
    lathe(b, [(0.0, 0.0), (0.2, 0.0), (0.24, 0.05), (0.36, 0.28), (0.43, 0.52), (0.42, 0.72), (0.33, 0.9), (0.21, 1.0),
              (0.185, 1.06), (0.23, 1.13), (0.25, 1.15), (0.215, 1.14), (0.16, 1.05), (0.17, 0.95), (0.0, 0.6)], tint=0.5)
    for s in (-1, 1):
        tube(b, [(s * 0.2, 1.05, 0), (s * 0.36, 1.05, 0), (s * 0.43, 0.94, 0), (s * 0.4, 0.78, 0)], [0.03, 0.035, 0.035, 0.03], 7)
    b.obj("Jar", "clay", sharp_deg=50)
    export("jar")

    # An oversized hand mill: two stones and a peg, as wide as a person is tall.
    b, w = Builder(), Builder()
    lathe(b, [(0.0, 0.0), (0.95, 0.0), (1.0, 0.06), (0.99, 0.26), (0.93, 0.33), (0.0, 0.33)], 36, 0.35)
    lathe(b, [(0.72, 0.33), (0.79, 0.36), (0.81, 0.55), (0.75, 0.62), (0.2, 0.68), (0.13, 0.62), (0.12, 0.4)], 36, 0.8)
    tube(w, [(0.55, 0.55, 0.1), (0.56, 0.8, 0.1), (0.55, 1.02, 0.12)], [0.055, 0.05, 0.055], 9)
    b.obj("MillStone", "wall_stone", sharp_deg=35)
    w.obj("MillPeg", "wood", sharp_deg=60)
    export("hand_mill")

    # Bones: a ribcage, scattered long bones, and a horned ram skull.
    b = Builder()
    for i in range(7):
        s0 = 0.62 + 0.3 * math.sin((i + 1) / 8 * math.pi)
        for side in (-1, 1):
            if (i, side) in ((1, 1), (5, -1)):
                continue
            a = np.linspace(0.1, 2.35, 9)
            tube(b, np.stack([side * np.sin(a) * s0 * 0.62, 0.05 + (1 - (1 - np.cos(a)) / 2) * s0, i * 0.24 + a * 0.05], 1),
                 np.linspace(0.04, 0.016, 9), 6, rng.random())
    tube(b, [(0.02 * math.sin(i), 0.66 + 0.28 * math.sin((i + 1) / 10 * math.pi), -0.25 + i * 0.24) for i in range(9)],
         [0.05, 0.065, 0.055, 0.07, 0.055, 0.07, 0.055, 0.06, 0.03], 7)
    for _ in range(7):
        x, z, a, L = rng.uniform(-1.6, 1.6), rng.uniform(-0.9, 2.6), rng.uniform(0, 6.28), rng.uniform(0.3, 0.55)
        d = np.array([math.cos(a), 0, math.sin(a)])
        o = np.array([x, 0.05, z])
        tube(b, [o + d * L * t for t in (0, 0.08, 0.2, 0.8, 0.92, 1.0)], [0.03, 0.06, 0.028, 0.026, 0.055, 0.03], 7, rng.random())
    b.obj("Bones", "bone", sharp_deg=70)
    export("bones")

    b = Builder()
    d, f = ICO3
    v = d * np.array([0.13, 0.13, 0.17])
    v[:, 2] += 0.02
    front = smooth(-0.02, -0.15, d[:, 2] * 0.17)
    v = v * np.stack([1 - 0.45 * front, 1 - 0.35 * front, 1 + 1.1 * front], 1)
    v[:, 1] -= 0.05 * front
    for sx in (-1, 1):  # eye sockets
        e = np.linalg.norm(v - np.array([sx * 0.115, 0.03, -0.09]), axis=1)
        v = v - np.array([sx * 0.055, 0, 0]) * smooth(0.065, 0.02, e)[:, None]
    g = np.ones(len(v))
    for sx in (-1, 1):
        g *= 1 - 0.8 * smooth(0.075, 0.03, np.linalg.norm(v - np.array([sx * 0.085, 0.03, -0.09]), axis=1))
    b.add(v, f, np.stack([np.full(len(v), 0.6), g, 0 * g], 1))
    for sx in (-1, 1):
        t = np.linspace(0, 1, 18)
        a = t * 4.6 - 0.5
        rr = 0.2 * (1 - 0.35 * t)
        tube(b, np.stack([sx * (0.07 + 0.26 * t), 0.06 + np.sin(a + 1.0) * rr - 0.06, 0.16 - np.cos(a + 1.0) * rr], 1),
             0.055 * (1 - 0.85 * t) * (1 + 0.1 * np.sin(np.arange(18) * 2.2)), 9, 0.2)
    b.obj("RamSkull", "bone", sharp_deg=70)
    export("ram_skull")


# --- Distant mountains ----------------------------------------------------------------------

def build_mountains():
    b = Builder()
    rr = 95 * (1100 / 95) ** np.linspace(0, 1, 170)
    R, B = np.meshgrid(rr, np.linspace(0, 360, 481), indexing="ij")
    x, z = polar(B, R)
    x[:, -1], z[:, -1] = x[:, 0], z[:, 0]
    p = np.stack([x, 0 * x, z], -1)
    warp = np.stack([fbm(p * 0.004, 3, 240), 0 * x, fbm(p * 0.004, 3, 241)], -1) * 60
    ridge = 0.72 * ridged((p + warp) * 0.0031, 2, 201) + 0.28 * ridged((p + warp) * 0.013, 4, 203)
    broad = 0.5 + 0.5 * fbm(p * 0.0016, 2, 222)
    # Peaks grow with distance; the valley opens to the east so the view there stays deep.
    grow = smooth(150, 640, R) * (0.55 + 0.75 * broad)
    valley = smooth(48, 10, np.abs(ang_diff(B, 92))) * smooth(760, 300, R)
    y = -72 + grow * (ridge ** 1.35) * 235 * (1 - 0.72 * valley) + fbm(p * 0.02, 4, 230) * 9 * smooth(95, 200, R)
    b.grid(np.stack([x, y, z], -1), (0.5, 1, 0))
    b.obj("Mountains", "mountain", sharp_deg=180)
    export("mountains")


# --- Textures -------------------------------------------------------------------------------

def save_png(name, rgb):
    h, w = rgb.shape[:2]
    img = bpy.data.images.new(name, w, h, alpha=False, float_buffer=False)
    img.colorspace_settings.name = "Non-Color"
    px = np.ones((h, w, 4), np.float32)
    px[..., :3] = np.clip(rgb, 0, 1)
    img.pixels.foreach_set(px.ravel())
    img.filepath_raw = os.path.join(TEXTURES, name + ".png")
    img.file_format = "PNG"
    img.save()
    print("WROTE", name)


def build_textures():
    """One tileable detail map shared by all stone. R = broad mottling, G = cracks, B = grain. Plus its normal map."""
    n = 1024
    rng = np.random.default_rng(2)
    fx, fy = np.meshgrid(np.fft.fftfreq(n) * n, np.fft.fftfreq(n) * n)
    freq = np.hypot(fx, fy)
    freq[0, 0] = 1

    def spectral(power, lo, hi):
        s = np.fft.fft2(rng.normal(size=(n, n))) * freq ** -power * (freq >= lo) * (freq <= hi)
        a = np.real(np.fft.ifft2(s))
        return (a - a.mean()) / (a.std() * 5) + 0.5  # FFT noise tiles by construction

    broad, grain = spectral(1.6, 2, 200), spectral(0.7, 24, 420)
    wx, wy = (spectral(1.7, 2, 60) - 0.5) * 0.16, (spectral(1.7, 2, 60) - 0.5) * 0.16
    u, v = np.meshgrid((np.arange(n) + 0.5) / n, (np.arange(n) + 0.5) / n)
    cells = 7
    jit = rng.random((cells, cells, 2))
    gx, gy = (u + wx) * cells, (v + wy) * cells
    d1, d2 = np.full((n, n), 9.0), np.full((n, n), 9.0)
    for ox in (-1, 0, 1):
        for oy in (-1, 0, 1):
            cx, cy = np.floor(gx).astype(int) + ox, np.floor(gy).astype(int) + oy
            j = jit[cy % cells, cx % cells]
            d = np.hypot(cx + j[..., 0] - gx, cy + j[..., 1] - gy)
            d2 = np.where(d < d1, d1, np.minimum(d2, d))
            d1 = np.minimum(d1, d)
    crack = smooth(0.0, 0.07, d2 - d1)
    crack = 1 - (1 - crack) * smooth(0.42, 0.62, broad)  # cracks come and go
    save_png("stone_detail", np.stack([broad, crack, grain], -1))
    height = broad * 1.0 + crack * 0.14 + grain * 0.05
    dx = (np.roll(height, -1, 1) - np.roll(height, 1, 1)) * 26
    dy = (np.roll(height, -1, 0) - np.roll(height, 1, 0)) * 26
    nn = np.stack([-dx, -dy, np.ones_like(dx)], -1)
    nn /= np.linalg.norm(nn, axis=-1, keepdims=True)
    save_png("stone_normal", nn * 0.5 + 0.5)


if __name__ != "__main__":
    ONLY = ["(imported as a library: build nothing)"]
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)
PARTS = {"textures": build_textures, "terrain": build_terrain, "paving": build_paving, "ring_wall": build_ring_wall,
         "cliff": build_cliff, "granary": build_granary, "juniper": build_juniper, "grass": build_grass,
         "props": build_props, "mountains": build_mountains}
for part, fn in PARTS.items():
    if not ONLY or part in ONLY:
        fn()
print("BUILD OK")
