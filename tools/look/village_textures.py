"""Makes the textures the village shares: straw, thorn and mat cut-outs, daub with straw in it, weaves, pottery.
Run:  python village_textures.py SOURCES OUT [name ...]
  SOURCES  folder with Poly Haven textures as SOURCES/tex/<name>/{diff,nor,rough,disp}.jpg (see village_sources.py)
  OUT      assets/textures/look
Needs Blender as a python module (bpy), numpy, scipy and pillow.

Straw, twigs and ears are modelled as real little stalks and photographed from straight above, once for colour,
once for normals and once for shade. That is why the cards look like stalks and not like a pattern.
"""
import math
import os
import sys
import tempfile

import bpy
import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter, map_coordinates

SRC, OUT = sys.argv[1], sys.argv[2]
ONLY = sys.argv[3:]
TMP = tempfile.mkdtemp()


def srgb(c):
    c = np.clip(c, 0, 1)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - 0.055)


def linear(c):
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def hexc(h):
    return linear(np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)]) / 255)


def save(name, a, quality=90):
    a = (np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8)
    path = os.path.join(OUT, name)
    Image.fromarray(a).save(path, **({"quality": quality, "subsampling": 0} if name.endswith("jpg") else {"optimize": True}))
    print("wrote", path, os.path.getsize(path) // 1024, "KB")


def load(name, kind, size=None):
    im = Image.open(os.path.join(SRC, "tex", name, kind + ".jpg"))
    if size:
        im = im.resize((size, size) if isinstance(size, int) else size, Image.LANCZOS)
    a = np.asarray(im, float)
    return a / (65535 if a.max() > 300 else 255)


def noise(shape, scale, rng, octaves=4):
    """Smooth noise that repeats at the edges, about -1..1."""
    out = np.zeros(shape)
    for o in range(octaves):
        n = gaussian_filter(rng.normal(size=shape), [scale * shape[0] / 2 ** o, scale * shape[1] / 2 ** o], mode="wrap")
        out += n / n.std() * 0.5 ** o
    return out / 1.6


def normal_from_height(h, strength):
    """h in pixels of height."""
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * 0.5 * strength
    dy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * 0.5 * strength
    n = np.stack([-dx, dy, np.ones_like(h)], -1)
    return n / np.linalg.norm(n, axis=-1, keepdims=True) * 0.5 + 0.5


# --- Little stalks, photographed ------------------------------------------------------------

class Stalks:
    def __init__(self):
        self.v, self.f, self.c, self.n = [], [], [], 0

    def tube(self, pts, radii, color, sides=5):
        pts, radii = np.asarray(pts, float), np.asarray(radii, float)
        t = np.gradient(pts, axis=0)
        t /= np.linalg.norm(t, axis=1, keepdims=True) + 1e-12
        up = np.where(np.abs(t[:, 2:3]) > 0.9, [[1.0, 0, 0]], [[0, 0, 1.0]])
        a = np.cross(t, up)
        a /= np.linalg.norm(a, axis=1, keepdims=True) + 1e-12
        b = np.cross(t, a)
        w = np.linspace(0, 2 * np.pi, sides, endpoint=False)
        ring = pts[:, None] + (np.cos(w)[None, :, None] * a[:, None] + np.sin(w)[None, :, None] * b[:, None]) * radii[:, None, None]
        m = len(pts)
        i, j = np.meshgrid(np.arange(m - 1), np.arange(sides), indexing="ij")
        k = (j + 1) % sides
        self.f.append(np.stack([i * sides + j, i * sides + k, (i + 1) * sides + k, (i + 1) * sides + j], -1).reshape(-1, 4) + self.n)
        self.v.append(ring.reshape(-1, 3))
        color = np.asarray(color, float)
        color = np.broadcast_to(color, (m, 3)) if color.ndim == 1 else color
        self.c.append(np.repeat(color, sides, 0))
        self.n += m * sides

    def mesh(self):
        v, f, c = np.concatenate(self.v), np.concatenate(self.f), np.concatenate(self.c)
        me = bpy.data.meshes.new("stalks")
        me.vertices.add(len(v))
        me.vertices.foreach_set("co", v.ravel())
        me.loops.add(f.size)
        me.loops.foreach_set("vertex_index", f.ravel())
        me.polygons.add(len(f))
        me.polygons.foreach_set("loop_start", np.arange(len(f)) * 4)
        me.polygons.foreach_set("use_smooth", np.ones(len(f), bool))
        me.update(calc_edges=True)
        att = me.color_attributes.new("col", "FLOAT_COLOR", "POINT")
        att.data.foreach_set("color", np.concatenate([c, np.ones((len(c), 1))], 1).ravel())
        return me


def photograph(stalks, width, height, px):
    """Looks straight down at x 0..width, y 0..height. Returns color with shade (linear), normal (0..1), alpha."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    ob = bpy.data.objects.new("stalks", stalks.mesh())
    sc.collection.objects.link(ob)
    mat = bpy.data.materials.new("m")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out, em = nt.nodes.new("ShaderNodeOutputMaterial"), nt.nodes.new("ShaderNodeEmission")
    nt.links.new(em.outputs[0], out.inputs[0])
    col = nt.nodes.new("ShaderNodeAttribute")
    col.attribute_name = "col"
    geo, ao = nt.nodes.new("ShaderNodeNewGeometry"), nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.inputs["Distance"].default_value = 0.03
    half = nt.nodes.new("ShaderNodeVectorMath")
    half.operation = "MULTIPLY_ADD"
    half.inputs[1].default_value = half.inputs[2].default_value = (0.5, 0.5, 0.5)
    nt.links.new(geo.outputs["Normal"], half.inputs[0])
    ob.data.materials.append(mat)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = max(width, height)
    cam.location = (width / 2, height / 2, 5)
    sc.collection.objects.link(cam)
    sc.camera = cam
    sc.world = bpy.data.worlds.new("w")
    r = sc.render
    r.engine = "CYCLES"
    r.resolution_x, r.resolution_y, r.resolution_percentage = int(width * px), int(height * px), 100
    r.film_transparent = True
    r.image_settings.file_format = "OPEN_EXR"
    r.image_settings.color_mode = "RGBA"
    r.image_settings.color_depth = "32"
    sc.cycles.use_denoising = False
    sc.view_settings.view_transform = "Raw"
    res = []
    for what, socket, spp in (("color", col.outputs["Color"], 24), ("normal", half.outputs[0], 24), ("shade", ao.outputs["AO"], 48)):
        for l in list(em.inputs[0].links):
            nt.links.remove(l)
        nt.links.new(socket, em.inputs[0])
        sc.cycles.samples = spp
        r.filepath = os.path.join(TMP, what + ".exr")
        bpy.ops.render.render(write_still=True)
        im = bpy.data.images.load(r.filepath)
        im.colorspace_settings.name = "Non-Color"
        a = np.empty(im.size[0] * im.size[1] * 4, np.float32)
        im.pixels.foreach_get(a)
        res.append(a.reshape(im.size[1], im.size[0], 4)[::-1])
        bpy.data.images.remove(im)
    alpha = res[0][..., 3]
    safe = np.maximum(alpha, 1e-3)[..., None]
    return res[0][..., :3] / safe, res[1][..., :3] / safe, res[2][..., 0] / safe[..., 0], alpha


def bleed(img, alpha):
    """Spreads the colour outward under the see-through parts, so no dark rim shows at a distance."""
    out, w = img * (alpha[..., None] > 0.5), (alpha > 0.5).astype(float)
    acc, wacc = out.copy(), w.copy()
    for s in (1, 2, 4, 8, 16, 40):
        g = gaussian_filter(out, [s, s, 0])
        gw = gaussian_filter(w, s)
        fill = (wacc < 1e-3) & (gw > 1e-4)
        acc[fill] = g[fill] / gw[fill][:, None]
        wacc[fill] = 1
    mean = out.sum((0, 1)) / max(w.sum(), 1)
    acc[wacc < 1e-3] = mean
    return np.where((alpha > 0.5)[..., None], img, acc)


STRAW = [hexc(h) for h in ("#c2a878", "#ad9264", "#d3c099", "#937c58", "#8c816f", "#a49682", "#6b5944")]


def straw(st, rng, x, y0, y1, spread=0.03, r=(0.0011, 0.0023), z=0.0, bend=0.02, colors=STRAW, p=None):
    """One stalk from y1 (hidden top) down to y0 (loose end)."""
    m = 7
    t = np.linspace(0, 1, m)
    lean = rng.normal(0, spread)
    pts = np.stack([x + lean * t ** 1.4 + rng.normal(0, bend * 0.3) * np.sin(t * np.pi * rng.uniform(0.6, 1.6)), y1 + (y0 - y1) * t,
                    z + rng.normal(0, 0.004) + rng.uniform(0, 0.012) * t], 1)
    c = colors[rng.choice(len(colors), p=p)] * rng.uniform(0.75, 1.2)
    shade = np.linspace(0.78, 1.05, m)[:, None] * c
    st.tube(pts, np.full(m, rng.uniform(*r)) * np.linspace(1, 0.8, m), shade, 5)


def thatch_cards():
    """Eight pictures of half a metre: 0-3 thick thatch, 4-5 loose fringe, 6 a few stray stalks, 7 ears of barley."""
    color, norm, alpha = np.zeros((1024, 2048, 3)), np.zeros((1024, 2048, 3)), np.zeros((1024, 2048))
    for k in range(8):
        rng = np.random.default_rng(40 + k)
        st = Stalks()
        if k < 4:
            tufts = noise((1, 64), 0.05, rng, 2)[0]
            for _ in range(1500):
                x = rng.uniform(0.0, 0.5)
                y = 0.05 + 0.055 * (tufts[int(x * 127.9)] + 1) * 0.6 + abs(rng.normal(0, 0.03)) + (rng.uniform(0, 0.3) if rng.random() < 0.35 else 0)
                straw(st, rng, x, max(y, 0.004), 0.52, 0.018, z=rng.uniform(-0.02, 0.015))
        elif k < 6:
            for _ in range(190):
                straw(st, rng, rng.uniform(0.02, 0.48), abs(rng.normal(0.0, 0.14)) + 0.008, 0.52, 0.05, bend=0.05, z=rng.uniform(-0.02, 0.02))
        elif k == 6:
            for _ in range(26):
                straw(st, rng, rng.uniform(0.05, 0.45), abs(rng.normal(0.0, 0.12)) + 0.01, 0.52, 0.09, bend=0.12)
        else:
            gold = [hexc(h) for h in ("#d9b469", "#c79a4f", "#e6c988", "#b68745")]
            for _ in range(75):
                x, y = rng.uniform(0.07, 0.43), rng.uniform(0.10, 0.36)
                straw(st, rng, x, y + 0.02, 0.52, 0.0, r=(0.0010, 0.0017), colors=gold)
                turn, c = rng.normal(0, 0.35), gold[rng.integers(4)] * rng.uniform(0.8, 1.15)
                d, s = np.array([math.sin(turn), -math.cos(turn), 0]), np.array([math.cos(turn), math.sin(turn), 0])
                z = rng.uniform(0.0, 0.03)
                o = np.array([x, y + 0.025, z])
                for g in range(11):  # grains in two rows, each with its long beard
                    for e in (-1, 0, 1):
                        a = o + d * g * 0.0052 + s * e * 0.0033
                        b = a + d * 0.009 + s * e * 0.0022
                        st.tube([a, (a + b) / 2 + s * e * 0.001 + [0, 0, 0.001], b], [0.0008, 0.0022, 0.0006], c * rng.uniform(0.85, 1.1), 5)
                        if g > 2 and rng.random() < 0.7:
                            st.tube([b, b + d * rng.uniform(0.045, 0.075) + s * e * rng.uniform(0.004, 0.014)], [0.0006, 0.0002], c * 1.15, 3)
        c, n, ao, a = photograph(st, 0.5, 0.5, 1024)
        x, y = k % 4 * 512, k // 4 * 512
        color[y:y + 512, x:x + 512] = bleed(c * (0.25 + 0.75 * ao[..., None]), a)
        norm[y:y + 512, x:x + 512] = bleed(n, a)
        alpha[y:y + 512, x:x + 512] = a
    save("straw_cards.png", np.dstack([srgb(color), alpha]))
    save("straw_cards_normal.jpg", norm)


def thorn_cards():
    """Four pictures of 0.7 m: dead thorny twigs (jujube grows zigzag, with paired spines)."""
    size, W = 512, 0.7
    color, norm, alpha = np.zeros((1024, 1024, 3)), np.zeros((1024, 1024, 3)), np.zeros((1024, 1024))
    wood = [hexc(h) for h in ("#8f8071", "#a29383", "#776455", "#6a5240", "#b0a08c")]

    def twig(st, rng, p, ang, length, r, depth):
        m = max(4, int(length / 0.022))
        pts, q, a = [p], np.array(p, float), ang
        for i in range(m):
            a += rng.normal(0, 0.10)
            zig = 0.32 * (1 if i % 2 else -1)
            q = q + np.array([math.cos(a + zig), math.sin(a + zig), rng.normal(0, 0.12)]) * length / m
            pts.append(q.copy())
        pts = np.array(pts)
        c = wood[rng.integers(5)] * rng.uniform(0.7, 1.1)
        st.tube(pts, np.linspace(r, r * 0.4, m + 1), c, 6)
        for i in range(1, m):
            for e in (-1, 1):
                if rng.random() < 0.55:
                    b = a + e * rng.uniform(0.7, 1.4)
                    L = rng.uniform(0.008, 0.02)
                    st.tube([pts[i], pts[i] + np.array([math.cos(b), math.sin(b), rng.uniform(-0.4, 0.8)]) * L], [r * 0.35 + 0.0004, 0.0002], c * 1.1, 4)
            if depth and rng.random() < 0.5:
                e = 1 if i % 2 else -1
                twig(st, rng, pts[i], a + e * rng.uniform(0.5, 1.1), length * rng.uniform(0.3, 0.6) * (1 - i / m * 0.5), r * 0.55, depth - 1)

    for k in range(4):
        rng = np.random.default_rng(90 + k)
        st = Stalks()
        for i in range(4):
            twig(st, rng, [W / 2 + rng.normal(0, 0.05), -0.01, rng.uniform(-0.05, 0.05)], math.pi / 2 + (i - 1.5) * 0.34 + rng.normal(0, 0.1), rng.uniform(0.45, 0.62), 0.0055, 2)
        c, n, ao, a = photograph(st, W, W, size / W)
        x, y = k % 2 * 512, k // 2 * 512
        color[y:y + 512, x:x + 512] = bleed(c * (0.35 + 0.65 * ao[..., None]), a)
        norm[y:y + 512, x:x + 512] = bleed(n, a)
        # Twigs are thinner than a pixel at the tips. Widen what is there so they survive at a distance.
        alpha[y:y + 512, x:x + 512] = np.clip(np.maximum(a, gaussian_filter(a, 0.8) * 1.5), 0, 1)
    save("thorn_cards.png", np.dstack([srgb(color), alpha]))
    save("thorn_cards_normal.jpg", norm)


def reed_mat():
    """One square metre of reeds laid side by side and twined with cord. Frayed left and right ends."""
    rng = np.random.default_rng(5)
    st = Stalks()
    reeds = [hexc(h) for h in ("#c3a263", "#b08d50", "#a08453", "#8e7a56", "#cdb27a", "#947043", "#8a8067")]
    n = 118
    cords = np.arange(0.1, 1.0, 0.2)
    for i in range(-2, n + 2):
        y = (i + 0.5) / n + rng.normal(0, 0.0012)
        x0, x1 = abs(rng.normal(0, 0.014)) + 0.004, 1 - abs(rng.normal(0, 0.014)) - 0.004
        m = 14
        x = np.linspace(x0, x1, m)
        pts = np.stack([x, y + rng.normal(0, 0.0009, m), rng.normal(0, 0.0012, m)], 1)
        c = reeds[rng.integers(7)] * rng.uniform(0.75, 1.15) * (1 + 0.12 * rng.normal(size=(m, 1)))
        st.tube(pts, np.full(m, rng.uniform(0.0036, 0.0046)), np.clip(c, 0.01, 1), 7)
    cord = hexc("#7d6340")
    for cx in cords:
        y = np.linspace(-0.02, 1.02, n * 8)
        for ph in (0, math.pi):
            w = y * n * math.pi + ph
            st.tube(np.stack([cx + 0.0045 * np.cos(w) * 0.8, y, 0.0052 * np.sin(w) + 0.0008], 1), np.full(len(y), 0.0021), cord * rng.uniform(0.9, 1.1), 5)
    c, nm, ao, a = photograph(st, 1.0, 1.0, 1024)
    # Where one reed ends short of the next there is another layer behind: dark, but not a hole. Only the frayed ends stay open.
    full = np.minimum(1, gaussian_filter((a > 0.5).astype(float), [9, 0.5]) * 1.8)
    hole = np.clip(full - a, 0, 1)[..., None]
    c = c * (1 - hole) + hexc("#4a3a24") * hole
    nm = nm * (1 - hole) + np.array([0.5, 0.5, 1.0]) * hole
    ao, a = ao * (1 - hole[..., 0]) + 0.6 * hole[..., 0], np.maximum(a, full)
    grime = 0.86 + 0.14 * noise((1024, 1024), 0.06, rng)
    save("reed_mat.png", np.dstack([srgb(bleed(c * (0.42 + 0.58 * ao[..., None]) * grime[..., None], a)), a]))
    save("reed_mat_normal.jpg", bleed(nm, a))


# --- Woven and coiled surfaces, worked out as heights --------------------------------------------

def plait(n, px, rng, step=2):
    """Flat palm strips, over two and under two. Returns height, strip number, which way."""
    y, x = np.mgrid[0:px, 0:px] / px * n
    i, j = np.floor(x).astype(int), np.floor(y).astype(int)
    fx, fy = x - i - 0.5, y - j - 0.5
    over = ((i + j) % (2 * step)) < step          # the vertical strip is on top here
    # how far along its float this crossing sits, so strips arch over two and dive under two
    along_v = ((j + i) % (2 * step) + fy + 0.5)
    along_h = ((i + j) % (2 * step) + fx + 0.5 - step)
    hv = np.sin(np.clip(along_v / step, 0, 1) * np.pi) ** 0.5 * over
    hh = np.sin(np.clip(along_h / step, 0, 1) * np.pi) ** 0.5 * ~over
    edge = np.where(over, 1 - (np.abs(fx) * 2) ** 6, 1 - (np.abs(fy) * 2) ** 6)
    h = np.where(over, hv, hh) * 0.75 + 0.25 * edge
    return np.clip(h, 0, 1) * np.clip(edge * 4, 0, 1), i % n, j % n, over, np.where(over, fx, fy)


def palm_plait():
    """Plaited dwarf palm, still the usual fibre for mats here. Half a metre. A few dyed strips, no signs."""
    rng = np.random.default_rng(21)
    px, n = 1024, 40
    h, i, j, over, f = plait(n, px, rng)
    base = [hexc(k) for k in ("#c8ab72", "#b99a60", "#a98a56", "#d2b985", "#9c7f52")]
    pick = np.array(base)
    cv, ch = pick[rng.integers(5, size=n)] * rng.uniform(0.85, 1.1, (n, 1)), pick[rng.integers(5, size=n)] * rng.uniform(0.85, 1.1, (n, 1))
    red, dark = hexc("#7d4a33"), hexc("#6a513a")
    for k in (8, 9, 10):
        ch[k] = red * rng.uniform(0.85, 1.2)
    for k in (6, 12):
        ch[k] = dark * rng.uniform(0.9, 1.2)
    c = np.where(over[..., None], cv[i], ch[j])
    fibre = noise((px, 1), 0.0015, rng, 2) * np.ones((1, px))
    fibre = np.where(over, fibre.T, fibre)
    c = c * (0.35 + 0.65 * h[..., None] ** 0.6) * (1 + 0.10 * fibre[..., None]) * (1 + 0.10 * noise((px, px), 0.08, rng)[..., None])
    c = c.mean(-1, keepdims=True) * 0.25 + c * 0.75
    save("palm_plait.jpg", srgb(c))
    save("palm_plait_normal.jpg", normal_from_height(h * 7 + fibre * 0.35, 0.8))


def coil_basket():
    """Coiled esparto: one coil per eighth of the picture, bound with slanting stitches. 0.32 x 0.16 m."""
    rng = np.random.default_rng(22)
    H, W, coils, stitches = 512, 1024, 8, 52
    y, x = np.mgrid[0:H, 0:W].astype(float)
    row = y / H * coils
    k = np.floor(row).astype(int)
    t = (row - k) * 2 - 1
    round_ = np.sqrt(np.clip(1 - t * t * 0.96, 0, 1))
    s = x / W * stitches + 0.35 * t + rng.random(coils)[k]
    si = np.floor(s).astype(int) % stitches
    st = (s % 1) * 2 - 1
    bump = np.sqrt(np.clip(1 - np.abs(st) ** 2.5, 0, 1))
    h = round_ * (0.72 + 0.28 * bump)
    tone = rng.uniform(0.78, 1.15, (coils, stitches))[k, si]
    a, b = hexc("#c69f5c"), hexc("#8d6a3b")
    c = (b + (a - b) * np.clip(bump, 0, 1)[..., None]) * tone[..., None]
    c = c * (0.25 + 0.75 * h[..., None]) * (1 + 0.1 * noise((H, W), 0.004, rng)[..., None])
    save("coil_basket.jpg", srgb(c))
    save("coil_basket_normal.jpg", normal_from_height(h * 15, 0.55))


def cord():
    """Two-ply esparto cord: once round is the width of the picture, 6 cm is its height."""
    rng = np.random.default_rng(24)
    H, W = 512, 256
    y, x = np.mgrid[0:H, 0:W].astype(float)
    t = (x / W + y / H * 2) * 2 % 1 * 2 - 1
    ply = np.sqrt(np.clip(1 - t * t * 0.97, 0, 1))
    hair = noise((H, W), 0.006, rng, 3)
    fibre = np.sin(((x / W) * 2 - y / H * 7) * 2 * np.pi * 6 + hair * 2.0) * 0.5 + 0.5
    c = (hexc("#8d7650") * (0.55 + 0.45 * fibre)[..., None]) * (0.25 + 0.75 * ply)[..., None] * (1 + 0.2 * hair)[..., None]
    save("cord.jpg", srgb(c))
    save("cord_normal.jpg", normal_from_height(ply * 26 + fibre * 2.5, 0.5))


def wool_weave():
    """Undyed and madder-red wool, plain stripes across. Half a metre."""
    rng = np.random.default_rng(23)
    px, n = 1024, 128
    y, x = np.mgrid[0:px, 0:px] / px * n
    # Hand-spun thread is thick and thin and never beaten in quite straight; a perfect grid would shimmer.
    x, y = x + 1.1 * noise((px, px), 0.10, rng, 3), y + 1.3 * noise((px, px), 0.12, rng, 3)
    i, j = np.floor(x).astype(int), np.floor(y).astype(int)
    fx, fy = (x - i) * 2 - 1, (y - j) * 2 - 1
    i, j = i % n, j % n
    over = (i + j) % 2 == 0
    h = np.sqrt(np.clip(1 - fy ** 2, 0, 1)) * np.where(over, np.sqrt(np.clip(1 - (fx * 0.8) ** 2, 0, 1)), 0.45)
    cream, brown, red = hexc("#a3937a"), hexc("#4f4034"), hexc("#66402f")
    rows = np.array([cream] * n)
    for a, b, c in ((20, 26, brown), (28, 44, red), (46, 52, brown), (86, 90, brown), (94, 98, brown)):
        rows[a:b] = c
    rows = rows * rng.uniform(0.74, 1.12, (n, 1))
    fuzz = noise((px, px), 0.0025, rng, 3)
    worn = noise((px, px), 0.22, rng, 4)
    c = rows[j] * (0.62 + 0.38 * h[..., None]) * (1 + 0.16 * fuzz[..., None]) * (0.92 + 0.16 * worn[..., None])
    save("wool_weave.jpg", srgb(c))
    save("wool_weave_normal.jpg", normal_from_height(gaussian_filter(h, 0.7) * 3.2 + fuzz * 0.5, 0.8))


# --- Earth and clay --------------------------------------------------------------------------------

def draw_straws(rng, px, count, length, width):
    """Short bits of chopped straw at random, wrapping round the edges. Returns cover, tone, height."""
    big = px
    cover, tone = np.zeros((big, big)), np.zeros((big, big))
    for _ in range(count):
        L, a = rng.uniform(*length) * big, rng.normal(0, 0.9)
        x0, y0 = rng.uniform(0, big, 2)
        s = np.arange(0, L, 0.5)
        bend = rng.normal(0, 0.0012) * s ** 2 / 10
        cx, cy = x0 + np.cos(a) * s - np.sin(a) * bend, y0 + np.sin(a) * s + np.cos(a) * bend
        t, buried = rng.uniform(0.6, 1.2), rng.uniform(0.35, 1)
        for w in np.arange(-width * big / 2, width * big / 2 + 0.1, 0.6):
            xi, yi = np.round(cx - np.sin(a) * w).astype(int) % big, np.round(cy + np.cos(a) * w).astype(int) % big
            cover[yi, xi] = np.maximum(cover[yi, xi], buried)
            tone[yi, xi] = t
    return gaussian_filter(cover, 0.6, mode="wrap"), tone


def daub():
    """Smeared clay with chopped straw in it. Two metres. Alpha of the normal map is not used; cracks are a second pair."""
    rng = np.random.default_rng(31)
    px = 2048
    base, nor = linear(load("clay_plaster", "diff", px)[..., :3]), load("clay_plaster", "nor", px)[..., :3]
    disp = load("clay_plaster", "disp", px)
    disp = disp if disp.ndim == 2 else disp[..., 0]
    disp = (disp - disp.mean()) / disp.std()
    lum = base.mean(-1, keepdims=True)
    lum = lum / lum.mean()
    warm, pale = hexc("#94765a"), hexc("#b59a7c")
    blotch = np.clip(0.5 + 0.35 * noise((px, px), 0.05, rng) + 0.12 * disp, 0, 1)[..., None]
    c = (warm + (pale - warm) * blotch) * np.broadcast_to(lum ** 1.5, (px, px, 1))
    cover, tone = draw_straws(rng, px, 5200, (0.006, 0.026), 0.0013)
    straw_c = hexc("#cfae74") * tone[..., None]
    c = c + (straw_c - c) * (cover * 0.72)[..., None]
    grit = noise((px, px), 0.0012, rng, 2)
    c *= 1 + 0.05 * grit[..., None]
    n = nor * 2 - 1
    n[..., :2] *= 1.35
    s = normal_from_height(cover * 1.6 + grit * 0.25, 1.0) * 2 - 1
    n[..., :2] += s[..., :2]
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    small = lambda a: np.asarray(Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8)).resize((1024, 1024), Image.LANCZOS)) / 255
    save("daub.jpg", srgb(c), 88)
    save("daub_normal.jpg", n * 0.5 + 0.5, 90)
    d, dn = load("mud_cracked_dry_03", "disp", 1024), load("mud_cracked_dry_03", "nor", 1024)[..., :3]
    d = d if d.ndim == 2 else d[..., 0]
    d = (d - np.percentile(d, 1)) / (np.percentile(d, 90) - np.percentile(d, 1))
    # normal x, normal y and depth of the cracks in one picture
    save("daub_cracks.jpg", np.dstack([dn[..., 0], dn[..., 1], np.clip(d, 0, 1)]), 90)


def pottery():
    """Hand-rubbed clay: soft dents, burnishing strokes, grit. Grey, so each pot can have its own fire colours."""
    rng = np.random.default_rng(33)
    px = 1024
    dents = noise((px, px), 0.03, rng, 2)
    strokes = np.zeros((px, px))
    for _ in range(2600):
        x, y, L, w = rng.integers(px), rng.integers(px), rng.integers(60, 260), rng.uniform(3, 8)
        ys = np.arange(int(-w * 2), int(w * 2) + 1)
        prof = np.exp(-(ys / w) ** 2)
        xs = np.arange(L)
        fade = np.sin(xs / L * np.pi) ** 0.5
        slope = rng.normal(0, 0.06)
        yy = (y + ys[:, None] + (xs * slope)[None]).astype(int) % px
        xx = np.broadcast_to((x + xs)[None] % px, yy.shape)
        strokes[yy, xx] = np.maximum(strokes[yy, xx], prof[:, None] * fade * rng.uniform(0.5, 1))
    pits = np.clip(noise((px, px), 0.0022, rng, 1) - 1.5, 0, 1)
    tone = 0.80 + 0.10 * strokes + 0.05 * dents + 0.03 * noise((px, px), 0.0015, rng, 2) - 0.35 * pits
    save("pottery.jpg", np.dstack([tone] * 3))
    save("pottery_normal.jpg", normal_from_height(dents * 7 + strokes * 1.3 - pits * 3, 0.8))
    rough = 0.80 - 0.34 * strokes + 0.15 * pits
    save("pottery_rough.jpg", np.dstack([rough] * 3))


def tile_down(a, over):
    """Cuts a picture so that it repeats from top to bottom: the last rows melt into the first."""
    h = a.shape[0] - over
    w = np.linspace(0, 1, over).reshape([-1] + [1] * (a.ndim - 1))
    out = a[:h].copy()
    out[:over] = a[:over] * w + a[h:] * (1 - w)
    return out


def thatch():
    """The body of a roof, from Poly Haven's reed_roof_04 without its ridge. Repeats both ways."""
    d, n, r = (load("reed_roof_04", k, 2048)[230:2048] for k in ("diff", "nor", "rough"))
    d, n = tile_down(d[..., :3], 260), tile_down(n[..., :3], 260)
    fit = lambda a: np.asarray(Image.fromarray((a * 255).astype(np.uint8)).resize((1024, 1024), Image.LANCZOS)) / 255
    save("thatch.jpg", fit(d))
    save("thatch_normal.jpg", fit(n))


def plain():
    """Poly Haven surfaces used as they are, only smaller."""
    for src, name, size in (("bark_willow_02", "wood_bark", 1024), ("stacked_stone_wall", "dry_stone", 1024), ("burned_ground_01", "ash", 512),
                            ("dry_mud_field_001", "packed_earth", 1024), ("fabric_leather_02", "hide", 1024), ("hessian_230", "sack", 512)):
        c = load(src, "diff", size)[..., :3]
        if name == "hide":       # tanned leather is far too orange for scraped goat skin
            c = srgb(linear(c).mean(-1, keepdims=True) * np.array([1.7, 1.35, 1.0]) * 0.8 + linear(c) * 0.2)
            c[:, 370:460] = c[:, 470:560]          # a seam
        save(name + ".jpg", c)
        save(name + "_normal.jpg", load(src, "nor", size)[..., :3])


def scans():
    """The pictures that belong to the scanned stones and branches."""
    for src, name in (("namaqualand_rocks_01", "scan_stones"), ("dead_tree_trunk", "scan_log"), ("wooden_bowl_01", "scan_bowl")):
        for kind, end in (("diff", ""), ("nor_gl", "_normal")):
            im = Image.open(os.path.join(SRC, "mod", src, "textures", "%s_%s_1k.jpg" % (src, kind))).convert("RGB")
            a = np.asarray(im, float) / 255
            if kind == "diff" and name == "scan_stones":     # the scans are pink; the stones here are grey and dun
                a = srgb(linear(a).mean(-1, keepdims=True) * np.array([0.80, 0.70, 0.58]) + linear(a) * 0.25)
            save(name + end + ".jpg", a)


def grain():
    """A heap of barley grains seen from above, 0.12 m."""
    rng = np.random.default_rng(55)
    st = Stalks()
    gold = [hexc(h) for h in ("#d2ac63", "#c2954b", "#dfc083", "#a97b3c")]
    for layer in range(3):
        for _ in range(420):
            o, a = np.array([*rng.uniform(-0.005, 0.125, 2), layer * 0.002]), rng.uniform(0, math.pi)
            d = np.array([math.cos(a), math.sin(a), rng.normal(0, 0.2)]) * 0.0042
            st.tube([o - d, o - d * 0.5, o, o + d * 0.5, o + d], [0.0003, 0.0014, 0.0018, 0.0013, 0.0003], gold[rng.integers(4)] * rng.uniform(0.7, 1.15), 7)
    c, n, ao, a = photograph(st, 0.12, 0.12, 512 / 0.12)
    save("grain.jpg", srgb(c * (0.2 + 0.8 * ao[..., None]) * a[..., None] + hexc("#6b4a24") * 0.3 * (1 - a[..., None])))
    save("grain_normal.jpg", n * a[..., None] + np.array([0.5, 0.5, 1]) * (1 - a[..., None]))


os.makedirs(OUT, exist_ok=True)
for f in (thatch_cards, thorn_cards, reed_mat, palm_plait, coil_basket, cord, wool_weave, daub, pottery, thatch, plain, scans, grain):
    if not ONLY or f.__name__ in ONLY:
        f()
