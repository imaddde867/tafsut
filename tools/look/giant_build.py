"""The giant, step 2 of 2: thin the sculpt out, paint it, bake it, add hair and bones, write the game model.
    python giant_build.py prep_folder out.glb [texture size, default 2048] [bake samples]
Needs giant_prep.npz from giant_prep.py. Run with a small size first (512) to look at it quickly.
"""
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector, noise
from scipy.spatial import cKDTree

IN, OUT = sys.argv[1], sys.argv[2]
SIZE = int(sys.argv[3]) if len(sys.argv) > 3 else 2048
d = np.load(IN + "/giant_prep.npz")
V, F, l, W, BONES, K = d["V"].astype(float), d["F"], d["l"].astype(int), d["W"], [str(b) for b in d["bones"]], float(d["size"])
J = {k[2:]: d[k] for k in d.files if k.startswith("J_")}
rng = np.random.default_rng(7)
SKIN, HEAD, HORNS, PAULDRON, GREAVE = 0, 47, (43, 136), 4, 107
N_PIECES = l.max() + 1
CENTRE = np.array([V[l == i].mean(0) if (l == i).any() else [9, 9, 9] for i in range(N_PIECES)]) / K
COUNT = np.bincount(l, minlength=N_PIECES)
in_weapon = np.isin(l, d["weapon"])

def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)

# ---- The weapon, shorter so it is as long as the club it replaces ----
AX = np.array([0.28, 0.021, 0.373])
AX /= np.linalg.norm(AX)
C0 = np.array([0.130, 0.121, 0.651])
u = V[in_weapon] / K - C0
t = u @ AX
r = u - t[:, None] * AX
block = r[(np.linalg.norm(r, axis=1) > 0.08) & (t > 0.1) & (t < 0.25)].mean(0)
block /= np.linalg.norm(block)
third = np.cross(AX, block)
knots, scale = np.array([-0.60, -0.32, 0.09, 0.45]), (0.75, 0.57, 0.75)
marks = np.r_[0, np.cumsum(np.diff(knots) * scale)] * K
TIP = np.interp(t.max(), knots, marks)
along = np.interp(t, knots, marks) - (TIP - 1.0)       # the hand is 1 m behind the point of the spear
# Weapon space: +y (Godot's -z) toward the point, the hammer block hangs down (-z).
WV = np.c_[-(r @ third) * 0.92 * K, along, -(r @ block) * 0.92 * K]

# ---- Everything turns round: the sculpt looks along -y, the game along Blender's +y ----
V = V * [-1, -1, 1]
J = {k: v * [-1, -1, 1] for k, v in J.items()}
grip = {s: d["grip" + s] * [-1, -1, 1] for s in "LR"}

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene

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
        x = m.attributes.new(k, "FLOAT", "POINT")
        x.data.foreach_set("value", np.asarray(a, np.float32))
    o = bpy.data.objects.new(name, m)
    scene.collection.objects.link(o)
    if mat:
        m.materials.append(mat)
    return o

def part(name, keep, points=V, **extra):
    f = F[keep[F[:, 0]]]
    used, f = np.unique(f, return_inverse=True)
    return used, mesh(name, points[used], f.reshape(-1, 3), {"piece": l[used], **{k: v[used] for k, v in extra.items()}})

def co(o):
    a = np.empty(len(o.data.vertices) * 3, np.float32)
    o.data.vertices.foreach_get("co", a)
    return a.reshape(-1, 3)

def apply(o, kind, **kw):
    m = o.modifiers.new("m", kind)
    for k, v in kw.items():
        setattr(m, k, v)
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.modifier_apply(modifier=m.name)

def join(objects, name):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objects:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objects[0]
    bpy.ops.object.join()
    objects[0].name = objects[0].data.name = name
    return objects[0]

# ---- What each piece is made of ----
HIDE, HORN, CLOTH, LEATHER, BRONZE, IRON, STONE, WOOD, ROPE, LINEN = range(10)
made_of = np.full(N_PIECES, LEATHER)
for i in range(N_PIECES):
    x, y, z = CENTRE[i]
    if i in (SKIN, HEAD, 29): made_of[i] = HIDE
    elif i in HORNS: made_of[i] = HORN
    elif i in (22, 42, 160, 16): made_of[i] = CLOTH
    elif i in (1,): made_of[i] = LINEN
    elif i in (PAULDRON, GREAVE, 230, 2): made_of[i] = BRONZE
    elif i in (3, 84, 18): made_of[i] = ROPE
    elif 300 < COUNT[i] < 600 and z > 0.40: made_of[i] = IRON          # chain links
    elif COUNT[i] < 300 and z > 0.3: made_of[i] = IRON                 # pins and studs
stuff = made_of[l].astype(float)
raw = d["V"] / K
stuff[(l == 53)] = np.where((np.linalg.norm(r, axis=1) > 0.045)[np.cumsum(in_weapon)[l == 53] - 1], STONE, WOOD)

# ---- Paint: one node material per stuff, writing colour, roughness and metal ----
class Nodes:
    def __init__(self, name):
        self.mat = bpy.data.materials.new(name)
        self.mat.use_nodes = True
        self.tree = self.mat.node_tree
        self.tree.nodes.clear()
        self.out = self.tree.nodes.new("ShaderNodeOutputMaterial")
        self.co = self.add("TexCoord").outputs["Object"]
        self.point = self.add("NewGeometry").outputs["Pointiness"]
    def add(self, kind, inputs={}, **kw):
        n = self.tree.nodes.new("ShaderNode" + kind)
        for k, v in kw.items(): setattr(n, k, v)
        for k, v in inputs.items(): self.put(n.inputs[k], v)
        return n
    def put(self, socket, v):
        if hasattr(v, "is_output"): self.tree.links.new(v, socket)
        elif hasattr(v, "__len__") and len(v) == 3 and len(socket.default_value) == 4: socket.default_value = (*v, 1)
        else: socket.default_value = v
    def noise(self, scale, detail=6, rough=0.6, where=None): return self.add("TexNoise", {"Vector": where or self.co, "Scale": scale, "Detail": detail, "Roughness": rough}).outputs[0]
    def cells(self, scale, feature="F1"): return self.add("TexVoronoi", {"Vector": self.co, "Scale": scale}, feature=feature).outputs[0]
    def ramp(self, f, stops):
        n = self.add("ValToRGB", {0: f})
        e = n.color_ramp.elements
        while len(e) < len(stops): e.new(0.5)
        for q, (p, c) in zip(e, stops): q.position, q.color = p, (*(c if hasattr(c, "__len__") else (c, c, c)), 1)
        return n.outputs[0]
    def mix(self, f, a, b, kind="MIX"): return self.add("MixRGB", {0: f, 1: a, 2: b}, blend_type=kind).outputs[0]
    def math(self, op, a, b=0.0): return self.add("Math", {0: a, 1: b}, operation=op).outputs[0]
    def stretched(self, scale): return self.add("Mapping", {0: self.co, "Scale": scale}).outputs[0]
    def attr(self, name): return self.add("Attribute", attribute_name=name).outputs["Fac"]
    def picture(self, path, scale, data=False):
        n = self.add("TexImage", {"Vector": self.stretched((scale,) * 3)}, projection="BOX", projection_blend=0.35)
        n.image = bpy.data.images.load(path, check_existing=True)
        if data: n.image.colorspace_settings.name = "Non-Color"
        return n.outputs[0]

def paints():
    P = {}
    # Old bull hide: dark along the back, warmer on chest and belly, worn grey on the ridges.
    n = Nodes("hide")
    up = n.attr("dark")
    base = n.ramp(n.noise(2.6, 8, 0.65), [(0.32, (0.078, 0.050, 0.036)), (0.5, (0.150, 0.098, 0.068)), (0.68, (0.225, 0.155, 0.108))])
    base = n.mix(n.math("MULTIPLY", up, 0.86), base, (0.030, 0.021, 0.016))
    blotch = n.ramp(n.noise(5.5, 10, 0.72), [(0.50, 0), (0.62, 0.6)])
    base = n.mix(blotch, base, (0.050, 0.036, 0.028))
    base = n.mix(n.ramp(n.noise(48, 5, 0.7), [(0.45, 0), (0.75, 0.16)]), base, (0.30, 0.22, 0.165))
    base = n.mix(n.ramp(n.point, [(0.40, 0.85), (0.495, 0.0)]), base, (0.022, 0.013, 0.010))
    base = n.mix(n.ramp(n.point, [(0.515, 0), (0.60, 0.65)]), base, (0.36, 0.265, 0.19))
    base = n.mix(n.attr("nose"), base, (0.055, 0.026, 0.022))
    base = n.mix(n.attr("eye"), base, (0.42, 0.13, 0.015))
    base = n.mix(n.attr("pupil"), base, (0.004, 0.003, 0.003))
    pores = n.math("ADD", n.math("MULTIPLY", n.cells(330, "DISTANCE_TO_EDGE"), 1.0), n.math("ADD", n.math("MULTIPLY", n.noise(95, 7, 0.65), 0.9), n.math("MULTIPLY", n.noise(22, 8, 0.6), 1.6)))
    rough = n.mix(n.attr("wet"), n.ramp(n.noise(9, 6), [(0.3, 0.50), (0.7, 0.78)]), (0.16,) * 3)
    P[HIDE] = (n, base, rough, 0.0, pores, 0.0034)
    n = Nodes("horn")
    rings = n.noise(1, 4, 0.5, n.stretched((14, 14, 60)))
    tip = n.attr("tip")
    c = n.mix(tip, (0.30, 0.225, 0.145), (0.028, 0.020, 0.016))
    c = n.mix(n.ramp(rings, [(0.4, 0.55), (0.6, 0)]), c, (0.07, 0.045, 0.028))
    c = n.mix(n.ramp(n.point, [(0.40, 0.8), (0.5, 0)]), c, (0.03, 0.02, 0.014))
    P[HORN] = (n, c, n.ramp(n.noise(20), [(0.3, 0.32), (0.7, 0.6)]), 0.0, n.math("ADD", rings, n.math("MULTIPLY", n.noise(70, 5), 0.4)), 0.004)
    # Coarse wool, once madder red, now dusty at the hem.
    n = Nodes("cloth")
    weave = n.math("ADD", n.add("TexWave", {"Vector": n.stretched((1, 1, 1)), "Scale": 190, "Distortion": 1.4, "Detail": 2}, bands_direction="Z").outputs[1], n.add("TexWave", {"Vector": n.stretched((1, 0.35, 0.0)), "Scale": 190, "Distortion": 1.4, "Detail": 2}, bands_direction="DIAGONAL").outputs[1])
    c = n.ramp(n.noise(4.5, 9, 0.7), [(0.3, (0.110, 0.015, 0.010)), (0.5, (0.160, 0.024, 0.015)), (0.7, (0.205, 0.040, 0.025))])
    c = n.mix(n.math("MULTIPLY", weave, 0.22), c, (0.05, 0.012, 0.010))
    c = n.mix(n.ramp(n.math("ADD", n.attr("hem"), n.math("MULTIPLY", n.math("SUBTRACT", n.noise(9, 8, 0.7), 0.5), 0.9)), [(0.60, 0), (1.15, 0.40)]), c, (0.15, 0.085, 0.050))
    c = n.mix(n.ramp(n.point, [(0.40, 0.75), (0.5, 0)]), c, (0.02, 0.006, 0.005))
    c = n.mix(n.ramp(n.point, [(0.52, 0), (0.62, 0.5)]), c, (0.33, 0.13, 0.085))
    P[CLOTH] = (n, c, 0.93, 0.0, n.math("ADD", weave, n.noise(30, 6)), 0.0022)
    n = Nodes("leather")
    c = n.ramp(n.noise(7, 9, 0.7), [(0.3, (0.030, 0.016, 0.010)), (0.55, (0.085, 0.043, 0.023)), (0.75, (0.15, 0.085, 0.048))])
    c = n.mix(n.ramp(n.point, [(0.40, 0.85), (0.495, 0)]), c, (0.012, 0.007, 0.005))
    c = n.mix(n.ramp(n.point, [(0.515, 0), (0.60, 0.7)]), c, (0.27, 0.165, 0.095))
    P[LEATHER] = (n, c, n.ramp(n.noise(24), [(0.3, 0.48), (0.7, 0.74)]), 0.0, n.math("ADD", n.cells(220), n.noise(60, 8)), 0.0022)
    # Bronze that has been outside for years: brown skin, green in the hollows, bright where it rubs.
    n = Nodes("bronze")
    old = n.ramp(n.noise(5, 10, 0.72), [(0.35, (0.10, 0.062, 0.032)), (0.6, (0.21, 0.125, 0.055)), (0.75, (0.33, 0.20, 0.085))])
    green = n.ramp(n.math("ADD", n.noise(8, 10, 0.75), n.math("MULTIPLY", n.math("SUBTRACT", 0.5, n.point), 4.0)), [(0.56, 0), (0.72, 0.85)])
    c = n.mix(green, old, (0.070, 0.105, 0.080))
    rub = n.ramp(n.math("ADD", n.point, n.math("MULTIPLY", n.math("SUBTRACT", n.noise(40, 6), 0.5), 0.05)), [(0.515, 0), (0.57, 0.9)])
    c = n.mix(rub, c, (0.62, 0.40, 0.19))
    c = n.mix(n.ramp(n.point, [(0.40, 0.8), (0.48, 0)]), c, (0.018, 0.016, 0.012))
    dents = n.math("ADD", n.math("MULTIPLY", n.cells(16), 1.5), n.math("ADD", n.noise(34, 9, 0.7), n.math("MULTIPLY", n.cells(55), 0.5)))
    P[BRONZE] = (n, c, n.mix(rub, n.ramp(n.noise(12), [(0.3, 0.42), (0.7, 0.70)]), (0.30,) * 3), n.mix(green, (0.85,) * 3, (0.15,) * 3), dents, 0.0035)
    n = Nodes("iron")
    c = n.ramp(n.noise(26, 9, 0.75), [(0.35, (0.045, 0.038, 0.034)), (0.55, (0.095, 0.078, 0.066)), (0.7, (0.17, 0.082, 0.042))])
    c = n.mix(n.ramp(n.point, [(0.52, 0), (0.60, 0.8)]), c, (0.42, 0.37, 0.31))
    P[IRON] = (n, c, n.ramp(n.noise(30), [(0.3, 0.42), (0.7, 0.8)]), 0.7, n.noise(60, 8, 0.7), 0.002)
    n = Nodes("stone")
    R = "/tmp/src/ph/a/worn_rock_natural_01/"
    c = n.mix(0.5, n.picture(R + "diff.jpg", 1.6), n.ramp(n.noise(6, 9, 0.7), [(0.3, (0.13, 0.115, 0.095)), (0.7, (0.36, 0.32, 0.26))]))
    c = n.mix(n.ramp(n.point, [(0.42, 0.8), (0.5, 0)]), c, (0.045, 0.036, 0.028))
    c = n.mix(n.ramp(n.point, [(0.52, 0), (0.60, 0.7)]), c, (0.50, 0.45, 0.37))
    P[STONE] = (n, c, 0.88, 0.0, n.math("ADD", n.math("MULTIPLY", n.picture(R + "disp.jpg", 1.6, True), 2.5), n.noise(50, 9, 0.7)), 0.005)
    n = Nodes("wood")
    grain = n.noise(1, 8, 0.6, n.stretched((40, 3, 40)))
    c = n.ramp(grain, [(0.35, (0.040, 0.023, 0.013)), (0.65, (0.15, 0.088, 0.048))])
    c = n.mix(n.ramp(n.point, [(0.52, 0), (0.62, 0.6)]), c, (0.28, 0.18, 0.11))
    P[WOOD] = (n, c, 0.7, 0.0, grain, 0.004)
    n = Nodes("rope")
    c = n.ramp(n.noise(30, 8, 0.7), [(0.3, (0.10, 0.068, 0.040)), (0.7, (0.27, 0.195, 0.115))])
    P[ROPE] = (n, c, 0.9, 0.0, n.noise(90, 5), 0.002)
    n = Nodes("linen")
    c = n.ramp(n.noise(8, 9, 0.7), [(0.3, (0.10, 0.020, 0.013)), (0.55, (0.165, 0.036, 0.022)), (0.75, (0.21, 0.065, 0.042))])
    c = n.mix(n.ramp(n.point, [(0.42, 0.85), (0.5, 0)]), c, (0.025, 0.010, 0.008))
    P[LINEN] = (n, c, 0.92, 0.0, n.math("ADD", n.noise(220, 3), n.noise(50, 7)), 0.002)
    return P

PAINT = paints()

def show(what):
    """Turns every paint into a light of one plain value, or into a bumped surface for the relief."""
    for n, colour, rough, metal, relief, depth in PAINT.values():
        if what == "normal":
            b = n.add("BsdfDiffuse", {"Normal": n.add("Bump", {"Height": relief, "Strength": 0.9, "Distance": depth}).outputs[0]})
        elif what == "ao":
            b = n.add("BsdfDiffuse")
        else:
            v = {"colour": colour, "rough": rough, "metal": metal}[what]
            b = n.add("Emission")
            if hasattr(v, "is_output") or hasattr(v, "__len__"): n.put(b.inputs[0], v)
            else: b.inputs[0].default_value = (v, v, v, 1)
        n.tree.links.new(b.outputs[0], n.out.inputs[0])

# ---- Painted hints on the sculpt: where it is dark, wet, dusty ----
x, y, z = (V / K).T
# Points of the eyes were read off a close picture of the head.
eye_at = np.array([[0.0405, 0.1370, 0.7385], [-0.0405, 0.1370, 0.7385]])
if os.path.exists(IN + "/eyes.npy"): eye_at = np.load(IN + "/eyes.npy")
eye_d = np.minimum(*[np.linalg.norm(V / K - e, axis=1) for e in eye_at])
is_head = l == HEAD
hint = {
    "stuff": stuff,
    "dark": np.clip(smooth(0.02, -0.07, y) * 0.75 * smooth(0.45, 0.6, z) + smooth(0.66, 0.76, z) * 0.55 + smooth(0.30, 0.18, z) * 0.6 + smooth(0.40, 0.33, z) * (np.abs(x) > 0.2) * 0.45, 0, 1),
    "nose": np.where(is_head, smooth(0.172, 0.192, y) * smooth(0.72, 0.69, z), 0),
    "wet": np.where(is_head, np.maximum(smooth(0.180, 0.196, y) * smooth(0.71, 0.69, z) * 0.7, smooth(0.0085, 0.0065, eye_d)), 0),
    "eye": np.where(is_head, smooth(0.0072, 0.0058, eye_d), 0),
    "pupil": np.where(is_head, smooth(0.0030, 0.0022, eye_d), 0),
    "tip": np.where(np.isin(l, HORNS), smooth(0.79, 0.87, z), 0),
    "hem": smooth(0.34, 0.10, z),
}
def paint(o):
    a = np.empty(len(o.data.vertices), np.float32)
    o.data.attributes["stuff"].data.foreach_get("value", a)
    f = np.empty(len(o.data.polygons) * 3, np.int32)
    o.data.loops.foreach_get("vertex_index", f)
    s = a[f.reshape(-1, 3)[:, 0]].astype(int)
    kinds = np.unique(s)
    o.data.materials.clear()
    for k in kinds: o.data.materials.append(PAINT[k][0].mat)
    o.data.polygons.foreach_set("material_index", np.searchsorted(kinds, s).astype(np.int32))

# ---- Thin the sculpt out ----
full = F.shape[0]
def budget(i):
    if i == SKIN: return 58799
    if i == HEAD: return 22400
    if i in HORNS: return 3080
    if i == PAULDRON: return 7279
    if i == GREAVE: return 14559
    if i == 42: return 12880
    if i == 22: return 8400
    if i == 160: return 5040
    if i == 1: return 7279
    if i == 29: return 6160
    if i in (225, 227): return 3639
    if i == 53: return 7279
    if i == 230: return 1400
    if i == 2: return 7279
    if i == 3: return 1959
    if made_of[i] == IRON: return 150
    if i in d["weapon"]: return 308
    return max(120, int(COUNT[i] * 2 * 0.25))

def thin(points, keep_mask, i):
    keep = keep_mask & (l == i)
    used, o = part("p%d" % i, keep, points)
    want = budget(i)
    have = len(o.data.polygons)
    if want < have:
        apply(o, "DECIMATE", ratio=want / have)
    return o

def unwrap(o, extra):
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.select_all(action="DESELECT")
    o.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(72), island_margin=0.0, area_weight=0.2, correct_aspect=True, scale_to_bounds=False)
    bpy.ops.object.mode_set(mode="OBJECT")
    # Faces and hands are looked at more, so they get more of the picture.
    n = len(o.data.loops)
    uv = np.empty(n * 2, np.float32)
    layer = o.data.uv_layers.active
    layer.data.foreach_get("uv", uv)
    vi = np.empty(n, np.int32)
    o.data.loops.foreach_get("vertex_index", vi)
    uv = uv.reshape(-1, 2) * extra[vi][:, None]
    # keep islands whole: use one factor for a whole island by piece
    layer.data.foreach_set("uv", uv.astype(np.float32).ravel())
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.pack_islands(margin=0.0018, rotate=True, margin_method="FRACTION", shape_method="CONCAVE" if SIZE >= 1024 else "AABB")
    bpy.ops.object.mode_set(mode="OBJECT")

def hidden(o, covers):
    """Faces that lie under armour and can never be seen."""
    from mathutils.bvhtree import BVHTree
    dg = bpy.context.evaluated_depsgraph_get()
    trees = [BVHTree.FromObject(c, dg) for c in covers]
    dirs = [Vector(q).normalized() for q in rng.normal(size=(20, 3))]
    gone = []
    for p in o.data.polygons:
        if p.center.z > 0.56 * K and p.center.x < 0 or p.center.z < 0.3 * K:
            see = 0
            for q in dirs:
                if q.dot(p.normal) < 0.15: continue
                at = p.center + p.normal * 0.002
                if not any(b.ray_cast(at, q, 0.2)[0] for b in trees): see += 1
            if see == 0: gone.append(p.index)
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bm.faces.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[bm.faces[i] for i in gone], context="FACES")
    bm.to_mesh(o.data)
    bm.free()
    print("hidden faces removed", len(gone), "of", len(gone) + len(o.data.polygons))

images = {}
def bake(low, high, name, size, reach):
    """Paints the low model's pictures from the high one: colour, relief, and occlusion/roughness/metal."""
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.render.threads_mode = "FIXED"
    scene.render.threads = 3
    b = scene.render.bake
    b.use_selected_to_active = True
    b.cage_extrusion = reach
    b.max_ray_distance = reach * 2.2
    b.margin = max(4, size // 128)
    b.use_clear = True
    got = {}
    target = bpy.data.materials.new(name)
    target.use_nodes = True
    node = target.node_tree.nodes.new("ShaderNodeTexImage")
    target.node_tree.nodes.active = node
    low.data.materials.clear()
    low.data.materials.append(target)
    low.data.polygons.foreach_set("material_index", np.zeros(len(low.data.polygons), np.int32))
    for what in ("colour", "normal", "rough", "metal", "ao"):
        full = size
        if what in ("rough", "metal", "ao"): size = full // 2
        img = bpy.data.images.new(name + "_" + what, size, size, alpha=False, float_buffer=(what != "colour"))
        img.colorspace_settings.name = "sRGB" if what == "colour" else "Non-Color"
        node.image = img
        show(what)
        bpy.ops.object.select_all(action="DESELECT")
        for h in high: h.select_set(True)
        low.select_set(True)
        bpy.context.view_layer.objects.active = low
        scene.cycles.samples = {"colour": 3, "normal": 6, "ao": 24}.get(what, 1)
        scene.cycles.use_denoising = False
        bpy.ops.object.bake(type={"normal": "NORMAL", "ao": "AO"}.get(what, "EMIT"))
        a = np.empty(size * size * 4, np.float32)
        img.pixels.foreach_get(a)
        got[what] = a.reshape(size, size, 4)[..., :3].copy()
        size = full
        print("baked", name, what, flush=True)
    ao = got["ao"][..., :1]
    wide = np.repeat(np.repeat(ao, 2, 0), 2, 1)
    # Hollows also darken the colour a little: grime, and shadow that small screens lose.
    colour = got["colour"] * (0.45 + 0.55 * np.clip(wide * 1.25, 0, 1))
    orm = np.concatenate([np.clip(ao * 1.1, 0, 1), got["rough"][..., :1], got["metal"][..., :1]], -1)
    return colour, got["normal"], orm

def save(a, path, quality):
    from PIL import Image
    Image.fromarray((np.clip(a[::-1], 0, 1) * 255 + 0.5).astype(np.uint8)).save(path, quality=quality, subsampling=0)
    img = bpy.data.images.load(path, check_existing=False)
    img.name = os.path.basename(path).rsplit(".", 1)[0]
    return img

def finish(low, name, maps):
    colour, normal, orm = maps
    # The bake was linear for the colour picture's float buffer, and already in screen colours for 8 bits.
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    n = m.node_tree.nodes
    p = n["Principled BSDF"]
    def tex(a, tag, data, q):
        t = n.new("ShaderNodeTexImage")
        t.image = save(a, "%s/%s_%s.jpg" % (IN, name, tag), q)
        if data: t.image.colorspace_settings.name = "Non-Color"
        return t
    c = tex(colour, "colour", False, 92)
    m.node_tree.links.new(c.outputs[0], p.inputs["Base Color"])
    nm = n.new("ShaderNodeNormalMap")
    m.node_tree.links.new(tex(normal, "relief", True, 92).outputs[0], nm.inputs["Color"])
    m.node_tree.links.new(nm.outputs[0], p.inputs["Normal"])
    s = n.new("ShaderNodeSeparateColor")
    m.node_tree.links.new(tex(orm, "surface", True, 88).outputs[0], s.inputs[0])
    m.node_tree.links.new(s.outputs[1], p.inputs["Roughness"])
    m.node_tree.links.new(s.outputs[2], p.inputs["Metallic"])
    g = bpy.data.node_groups.get("glTF Material Output") or bpy.data.node_groups.new("glTF Material Output", "ShaderNodeTree")
    if not g.interface.items_tree: g.interface.new_socket("Occlusion", in_out="INPUT", socket_type="NodeSocketFloat")
    gn = n.new("ShaderNodeGroup")
    gn.node_tree = g
    m.node_tree.links.new(s.outputs[0], gn.inputs[0])
    low.data.materials.clear()
    low.data.materials.append(m)

show("colour")
body = ~in_weapon
fleshy = np.isin(l, (SKIN, HEAD) + HORNS)
all_points = V.copy()
W_points = V.copy()
W_points[in_weapon] = WV
weapon_ids = set(int(i) for i in d["weapon"])
pieces = [i for i in range(N_PIECES) if COUNT[i] > 12]

low_a = [thin(V, body, i) for i in (SKIN, HEAD) + HORNS]
low_b = [thin(V, body, i) for i in pieces if i not in weapon_ids and i not in (SKIN, HEAD) + HORNS]
low_w = [thin(W_points, in_weapon, i) for i in pieces if i in weapon_ids]
hidden(low_a[0], [o for o in low_b if o.name in ("p%d" % PAULDRON, "p%d" % GREAVE)])
A, B, C = join(low_a, "Hide"), join(low_b, "Gear"), join(low_w, "Weapon")
def pieces_of(o):
    a = np.empty(len(o.data.vertices), np.float32)
    o.data.attributes["piece"].data.foreach_get("value", a)
    return a.round().astype(int)
def extra(o):
    return np.where(pieces_of(o) == HEAD, 1.55, 1.0)
for o in (A, B, C):
    unwrap(o, extra(o))
    print(o.name, "triangles", len(o.data.polygons))

highs = {}
for name, keep, pts in (("A", body & fleshy, V), ("B", body & ~fleshy, V), ("C", in_weapon, W_points)):
    used, h = part("high" + name, keep, pts, **hint)
    paint(h)
    highs[name] = h
def only_high(k):
    for n, h in highs.items(): h.hide_render = n != k
bpy.context.view_layer.update()
for o in (A, B, C): o.hide_render = True
for o, k, size, reach in ((A, "A", SIZE, 0.012), (B, "B", SIZE, 0.010), (C, "C", SIZE // 2, 0.010)):
    only_high(k)
    o.hide_render = False
    maps = bake(o, [highs[k]], o.name, size, reach)
    finish(o, "giant_" + o.name.lower(), maps)
    o.hide_render = True
for h in highs.values(): bpy.data.objects.remove(h)

# ---- Hair: bent ribbons painted with strands, thick over neck, shoulders and back, thin on the legs ----
def hair_picture(path, w=1024, h=512, tufts=4):
    """Four tufts side by side; roots at the top. Light strands over dark ones."""
    from PIL import Image, ImageDraw
    s = 2
    im = Image.new("RGBA", (w * s, h * s), (40, 28, 20, 0))
    dr = ImageDraw.Draw(im)
    r2 = np.random.default_rng(3)
    cw = w * s / tufts
    for t_ in range(tufts):
        n = 190
        for i in range(n):
            f = i / n
            x0 = cw * (t_ + 0.5 + r2.normal(0, 0.15))
            ln = h * s * (0.55 + 0.42 * r2.random()) * (1 if t_ % 2 else 0.9)
            bend = r2.normal(0, 0.10) * cw
            clump = cw * (t_ + 0.5 + (r2.integers(0, 4) - 1.5) * 0.11)
            tone = 0.35 + 0.65 * f * r2.uniform(0.6, 1.0)
            col = np.array([84, 55, 35]) * tone + np.array([9, 6, 4])
            prev = None
            for q in np.linspace(0, 1, 14):
                x_ = np.clip(x0 + (clump - x0) * q * 0.75 + bend * q * q, cw * t_ + 6, cw * (t_ + 1) - 6)
                p_ = (x_, q * ln)
                if prev:
                    wd = max(1, int((3.6 * (1 - q) ** 0.7 + 0.8) * s * 0.55))
                    dr.line([prev, p_], fill=(*(col * (0.55 + 0.6 * q)).clip(0, 255).astype(int), 255), width=wd)
                prev = p_
    im = im.resize((w, h), Image.LANCZOS)
    a = np.asarray(im).astype(float)
    # Fill the colour under the empty parts so edges do not go pale.
    mean = (a[..., :3] * a[..., 3:]).sum((0, 1)) / a[..., 3].sum()
    a[..., :3] = np.where(a[..., 3:] > 8, a[..., :3], mean)
    a[..., 3] = np.clip(a[..., 3] * 1.35, 0, 255)
    Image.fromarray(a.astype(np.uint8)).save(path)

def hair():
    bare = np.where(l == SKIN)[0]
    q = V[bare] / K
    x, y, z = q.T
    back = smooth(0.05, -0.05, y)
    tri = F[(l[F[:, 0]] == SKIN)]
    nrm = np.zeros_like(V)
    fn = np.cross(V[tri[:, 1]] - V[tri[:, 0]], V[tri[:, 2]] - V[tri[:, 0]])
    for k in range(3): np.add.at(nrm, tri[:, k], fn)
    nrm /= np.linalg.norm(nrm, axis=1)[:, None] + 1e-12
    area = np.zeros(len(V))
    for k in range(3): np.add.at(area, tri[:, k], np.linalg.norm(fn, axis=1))
    upper = smooth(0.52, 0.62, z)
    mane = smooth(0.645, 0.70, z) * (np.abs(x) < 0.17)
    left = (x < -0.10) * smooth(0.55, 0.60, z) * (x > -0.24)           # the bare shoulder
    dens = np.maximum.reduce([upper * back * 0.9 * (np.abs(x) < 0.20), mane * 1.5, left * 1.1])
    dens = np.maximum(dens, np.where((z < 0.165) & (x > 0.03) & (z > 0.06), 0.55, 0))        # the bare shin
    dens = np.maximum(dens, np.where((z > 0.45) & (np.abs(x) > 0.17) & (z < 0.60) & (y < 0.0) & (x < 0), 0.35, 0))
    # not under the armour or the straps, and not across the face
    cover = cKDTree(V[np.isin(l, (PAULDRON, GREAVE, 173, 32, 31))])
    dd = cover.query(V[bare], distance_upper_bound=0.09)[0]
    under = (x > 0.10) & (z > 0.55)
    dens = np.where(under | (dd < 0.012), 0, dens)
    p = dens * area[bare]
    N = 9000
    pick = rng.choice(bare, N, replace=False, p=p / p.sum())
    pick = pick[np.argsort(V[pick][:, 2])]
    verts, faces, uvs, nor, root = [], [], [], [], []
    S = 5
    for i, v_ in enumerate(pick):
        p0, n0 = V[v_], nrm[v_]
        zz = p0[2] / K
        wob = np.array(noise.noise_vector(Vector(p0 * 2.1))) * 0.8
        ln = (0.085 + 0.085 * rng.random()) * (0.55 if zz < 0.3 else (0.7 if zz < 0.5 else 1.0)) * (1.25 if zz > 0.66 else 1)
        wd = ln * (0.13 + 0.07 * rng.random())
        flow = np.array([0, -0.30, -1.0]) + wob * 0.55 + rng.normal(0, 0.16, 3)
        if zz > 0.66: flow = flow + np.array([np.sign(p0[0]) * 0.55, 0.0, 0.1])
        side = np.cross(flow, n0)
        side /= np.linalg.norm(side) + 1e-9
        side = side * math.cos(0) + n0 * rng.normal(0, 0.35)
        side /= np.linalg.norm(side)
        at, base = p0 - n0 * 0.006, len(verts)
        tile = rng.integers(0, 4)
        for s_ in range(S):
            q_ = s_ / (S - 1)
            half = wd * 0.5 * (1.0 + 0.25 * q_)
            verts += [at - side * half, at + side * half]
            uvs += [(tile / 4 + 0.004, 1 - q_), ((tile + 1) / 4 - 0.004, 1 - q_)]
            soft = n0 + np.array([0, 0, 0.25])
            soft /= np.linalg.norm(soft)
            nor += [soft - side * 0.25, soft + side * 0.25]
            root += [v_, v_]
            g_ = n0 * (0.62 * (1 - q_) + 0.10) + flow / np.linalg.norm(flow) * (0.55 + 0.75 * q_)
            at = at + g_ / np.linalg.norm(g_) * ln / (S - 1)
        for s_ in range(S - 1):
            a_ = base + s_ * 2
            quad = [a_, a_ + 1, a_ + 3, a_ + 2]
            c_ = np.cross(np.subtract(verts[a_ + 1], verts[a_]), np.subtract(verts[a_ + 3], verts[a_]))
            faces.append(quad if c_ @ n0 > 0 else quad[::-1])
    o = mesh("Hair", np.array(verts), np.array(faces))
    layer = o.data.uv_layers.new(name="UVMap")
    vi = np.empty(len(o.data.loops), np.int32)
    o.data.loops.foreach_get("vertex_index", vi)
    layer.data.foreach_set("uv", np.array(uvs, np.float32)[vi].ravel())
    nor = np.array(nor)
    nor /= np.linalg.norm(nor, axis=1)[:, None]
    o.data.normals_split_custom_set_from_vertices(nor.tolist())
    path = IN + "/giant_hair.png"
    hair_picture(path)
    m = bpy.data.materials.new("giant_hair")
    m.use_nodes = True
    n = m.node_tree.nodes
    p_ = n["Principled BSDF"]
    t_ = n.new("ShaderNodeTexImage")
    t_.image = bpy.data.images.load(path)
    m.node_tree.links.new(t_.outputs[0], p_.inputs["Base Color"])
    cut = n.new("ShaderNodeMath")
    cut.operation = "GREATER_THAN"
    cut.inputs[1].default_value = 0.35
    m.node_tree.links.new(t_.outputs[1], cut.inputs[0])
    m.node_tree.links.new(cut.outputs[0], p_.inputs["Alpha"])
    p_.inputs["Roughness"].default_value = 0.72
    m.use_backface_culling = False
    o.data.materials.append(m)
    return o, W[np.array(root)]

H, HW = hair()
print("Hair triangles", len(H.data.polygons) * 2)

# ---- Bones ----
arm = bpy.data.armatures.new("Bones")
rig = bpy.data.objects.new("Giant", arm)
scene.collection.objects.link(rig)
bpy.context.view_layer.objects.active = rig
bpy.ops.object.mode_set(mode="EDIT")
up = np.array([0, 0, 0.12])
def bone(name, head, tail, parent=None):
    e = arm.edit_bones.new(name)
    e.head, e.tail = head, tail
    if parent: e.parent = arm.edit_bones[parent]
    return e
bone("Hips", J["Hips"], J["Hips"] + up)
bone("MidChest", J["Chest"], J["Chest"] + up, "Hips")
bone("Chest", J["Chest"], J["Chest"] + up, "Hips")
bone("MidHead", J["Head"], J["Head"] + up, "Chest")
bone("Head", J["Head"], J["Head"] + up, "Chest")
for s in "LR":
    bone("MidUpperArm" + s, J["UpperArm" + s], J["Forearm" + s], "Chest")
    bone("UpperArm" + s, J["UpperArm" + s], J["Forearm" + s], "Chest")
    bone("MidForearm" + s, J["Forearm" + s], J["Hand" + s], "UpperArm" + s)
    bone("Forearm" + s, J["Forearm" + s], J["Hand" + s], "UpperArm" + s)
    bone("Twist" + s, J["Forearm" + s], J["Hand" + s], "Forearm" + s)
    bone("Hand" + s, J["Hand" + s], grip[s][0], "Forearm" + s)
    e = bone("Grip" + s, grip[s][0], grip[s][0] + grip[s][1] * 0.12, "Hand" + s)
    e.align_roll(Vector(grip[s][2]))
    bone("MidThigh" + s, J["Thigh" + s], J["Shin" + s], "Hips")
    bone("Thigh" + s, J["Thigh" + s], J["Shin" + s], "Hips")
    bone("MidShin" + s, J["Shin" + s], J["Foot" + s], "Thigh" + s)
    bone("Shin" + s, J["Shin" + s], J["Foot" + s], "Thigh" + s)
    bone("Foot" + s, J["Foot" + s], J["Foot" + s] + [0, 0.15, -0.05], "Shin" + s)
def hang(name, at_, length, parent):
    p_ = np.array(at_) * K
    bone(name, p_, p_ - np.array([0, 0, length]), parent)
hang("ClothF", (0.0, 0.085, 0.335), 0.30, "Hips")
hang("ClothF2", (0.0, 0.080, 0.225), 0.30, "ClothF")
hang("ClothB", (0.0, -0.075, 0.41), 0.36, "Hips")
hang("ClothB2", (0.0, -0.080, 0.27), 0.30, "ClothB")
hang("ClothL", (-0.095, 0.0, 0.40), 0.45, "Hips")
hang("ClothR", (0.105, 0.0, 0.40), 0.40, "Hips")
bpy.ops.object.mode_set(mode="OBJECT")

def skin(o, weights):
    order = np.argsort(-weights, axis=1)[:, :4]
    top = np.take_along_axis(weights, order, 1)
    top /= top.sum(1, keepdims=True)
    groups = [o.vertex_groups.new(name=b) for b in BONES]
    for i in range(len(order)):
        for b, w in zip(order[i], top[i]):
            if w > 0.004: groups[b].add([i], float(w), "REPLACE")
    o.parent = rig
    m = o.modifiers.new("Bones", "ARMATURE")
    m.object = rig

trees = {}
for o in (A, B):
    p, k = co(o), pieces_of(o)
    w = np.zeros((len(p), len(BONES)))
    for i in np.unique(k):
        ids = np.where(l == i)[0]
        w[k == i] = W[ids[cKDTree(V[ids]).query(p[k == i])[1]]]
    skin(o, w)
skin(H, HW)
for o in (A, B, C, H):
    for a in ("piece",):
        if a in o.data.attributes: o.data.attributes.remove(o.data.attributes[a])
bpy.ops.object.select_all(action="DESELECT")
for o in (A, B, C, H, rig):
    o.hide_render = False
    o.select_set(True)
bpy.ops.export_scene.gltf(filepath=OUT, export_format="GLB", use_selection=True, export_animations=False, export_tangents=True,
        export_image_format="AUTO", export_jpeg_quality=88, export_yup=True, export_apply=False, export_attributes=False)
bpy.ops.wm.save_as_mainfile(filepath=IN + "/giant.blend")
print("wrote", OUT, os.path.getsize(OUT) // 1000, "kB")
for a, b in (("Hips", "Chest"), ("Chest", "Head"), ("Chest", "UpperArmR"), ("Hips", "ThighR"), ("HandR", "FootR")):
    print(a, "->", b, "Godot", (np.round([(J[b] - J[a])[0], (J[b] - J[a])[2], -(J[b] - J[a])[1]], 3)))
print("ankle", J["FootR"][2], "hips", J["Hips"][2], "hand to grip", np.linalg.norm(J["HandR"] - grip["R"][0]))
