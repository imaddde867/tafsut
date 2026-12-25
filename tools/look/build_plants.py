"""Bushes (mastic) and trees (wild olive) for the valley, light enough to stand in hundreds.

  python tools/look/build_plants.py <folder with Poly Haven models> <project folder>

Every plant comes in four weights, 0 (near) to 3 (on far hills). A lighter one keeps fewer leaves and
makes each bigger, so the plant keeps its shape. Vertex colour: r = 1 leaf, 0 wood; g = random per leaf;
b = how freely it moves in the wind. Leaf normals point out of the crown, which makes the light soft.
Sources: Searsia burchellii and Island Tree 02, Poly Haven, CC0."""
import os
import sys

import bpy
import numpy as np
from PIL import Image
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from meshio import compact, read_gltf, write_glb

SRC, ROOT = sys.argv[1:3]
OUT = ROOT + "/assets/models/valley/nature/"
TEX = ROOT + "/assets/textures/look/"
os.makedirs(OUT, exist_ok=True)


def pieces(o):
    """Which loose piece each triangle belongs to, with piece centres and sizes."""
    f = o["weld"][o["f"]]
    e = np.concatenate([f[:, :2], f[:, 1:]])
    n = o["weld"].max() + 1
    _, label = connected_components(coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), shape=(n, n)), directed=False)
    ids, tri = np.unique(label[f[:, 0]], return_inverse=True)
    corner = np.repeat(tri, 3)
    p = o["v"][o["f"].ravel()]
    lo, hi = np.full((len(ids), 3), 1e9), np.full((len(ids), 3), -1e9)
    np.minimum.at(lo, corner, p)
    np.maximum.at(hi, corner, p)
    return tri, (lo + hi) / 2, np.linalg.norm(hi - lo, axis=1)


def part(o, i):
    f = o["f"][o["parts"] == i]
    used, inv = np.unique(f.ravel(), return_inverse=True)
    return dict(v=o["v"][used], n=o["n"][used], uv=o["uv"][used], weld=o["weld"][used], f=inv.reshape(-1, 3))


def as_diamonds(s):
    """Each leaf, however finely modelled, becomes two triangles: a diamond along its length."""
    tri, _, _ = pieces(s)
    corner = np.repeat(tri, 3)
    order = np.argsort(corner, kind="stable")
    idx = s["f"].ravel()[order]
    start = np.searchsorted(corner[order], np.arange(tri.max() + 2))
    v, n, uv = [], [], []
    for a, b in zip(start[:-1], start[1:]):
        q = np.unique(idx[a:b])
        P, T = s["v"][q], s["uv"][q]
        m = P.mean(0)
        _, _, ax = np.linalg.svd(P - m, full_matrices=False)
        x, y = (P - m) @ ax[0], (P - m) @ ax[1]
        ends = [x.argmin(), y.argmax(), x.argmax(), y.argmin()]
        v.append(P[ends])
        uv.append(T[ends])
        n.append(np.repeat(ax[2][None], 4, 0))
    k = np.arange(len(v))[:, None] * 4
    f = np.concatenate([k + [0, 1, 2], k + [0, 2, 3]])
    v = np.concatenate(v)
    return dict(v=v, n=np.concatenate(n), uv=np.concatenate(uv), weld=np.arange(len(v)), f=f)


def keep(s, share, grow, always, rng):
    """A share of the loose pieces, each grown around its own middle; pieces longer than `always` all stay."""
    tri, mid, size = pieces(s)
    big = size > always
    sel = big | (rng.random(len(size)) < share)
    f = s["f"][sel[tri]]
    own = np.zeros(len(s["v"]), int)
    own[s["f"].ravel()] = np.repeat(tri, 3)
    g = np.where(big, 1.0, grow)[own][:, None]
    return dict(v=mid[own] + (s["v"] - mid[own]) * g, n=s["n"], uv=s["uv"], f=f, own=own)


def simpler(s, faces):
    """Blender's decimation for trunks."""
    if len(s["f"]) <= faces:
        return s
    me = bpy.data.meshes.new("x")
    w, first, inv = np.unique(np.round(s["v"], 5), axis=0, return_index=True, return_inverse=True)
    f = inv.reshape(-1)[s["f"]]
    ok = (f[:, 0] != f[:, 1]) & (f[:, 1] != f[:, 2]) & (f[:, 0] != f[:, 2])
    me.from_pydata(w.tolist(), [], f[ok].tolist())
    layer = me.uv_layers.new()
    layer.data.foreach_set("uv", s["uv"][s["f"][ok].ravel()].astype(np.float32).ravel())
    o = bpy.data.objects.new("x", me)
    bpy.context.scene.collection.objects.link(o)
    bpy.context.view_layer.objects.active = o
    o.select_set(True)
    m = o.modifiers.new("d", "DECIMATE")
    m.ratio = faces / len(me.polygons)
    bpy.ops.object.modifier_apply(modifier="d")
    me = o.data
    me.calc_loop_triangles()
    for p in me.polygons:
        p.use_smooth = True
    loops = np.array([t.loops for t in me.loop_triangles])
    vi = np.array([l.vertex_index for l in me.loops])
    co = np.array([v.co for v in me.vertices])
    no = np.array([v.normal for v in me.vertices])
    uv = np.array([d.uv for d in layer.data]) if False else np.array([d.uv for d in me.uv_layers[0].data])
    bpy.data.objects.remove(o)
    return dict(v=co[vi], n=no[vi], uv=uv, f=loops)


def finish(leaves, woods, centre, height, rng, soft=0.72):
    out = []
    v = leaves["v"]
    away = (v - centre) / np.array([1.0, 0.8, 1.0])
    away /= np.linalg.norm(away, axis=1, keepdims=True) + 1e-6
    n = leaves["n"] * np.sign((leaves["n"] * away).sum(1, keepdims=True) + 1e-6)
    n = n * (1 - soft) + away * soft
    n /= np.linalg.norm(n, axis=1, keepdims=True)
    rnd = rng.random(leaves["own"].max() + 1)[leaves["own"]]
    # Deep inside a crown it is dark: kept in alpha for the shader.
    r = np.linalg.norm((v - centre) / (np.abs(v - centre).max(0) + 1e-6), axis=1)
    c = np.stack([np.ones(len(v)), rnd, np.clip(v[:, 1] / height, 0, 1), np.clip(0.35 + 0.75 * r, 0, 1)], 1)
    out.append(compact(dict(v=v, n=n, uv=leaves["uv"], c=c, f=leaves["f"])))
    for w in woods:
        if len(w["f"]) == 0:
            continue
        c = np.stack([np.zeros(len(w["v"])), np.full(len(w["v"]), .5), np.clip(w["v"][:, 1] / height, 0, 1) ** 2, np.ones(len(w["v"]))], 1)
        out.append(compact(dict(v=w["v"], n=w["n"], uv=w["uv"], c=c, f=w["f"])))
    return out


def picture(src, dst, size, tint=(1, 1, 1), sat=1.0, val=1.0):
    im = Image.open(src).convert("RGB")
    im.thumbnail((size, size), Image.LANCZOS)
    if "nor" not in src:
        a = np.asarray(im, np.float32) / 255
        a = np.where(a <= .04045, a / 12.92, ((a + .055) / 1.055) ** 2.4)
        top = a.max(2, keepdims=True)
        a = np.clip((top + (a - top) * sat) * val * np.array(tint), 0, 1)
        a = np.where(a <= .0031308, a * 12.92, 1.055 * a ** (1 / 2.4) - .055)
        im = Image.fromarray((a * 255).astype(np.uint8))
    im.save(TEX + dst, quality=88)


def main():
    rng = np.random.default_rng(4)
    d = SRC + "/searsia_burchellii/"
    for i, o in enumerate(read_gltf(d + "searsia_burchellii.gltf")):
        name = o["materials"]
        lv, st, tw = (part(o, next(k for k, m in enumerate(name) if test(m))) for test in
                      (lambda m: "leaves" in m, lambda m: m.endswith("burchellii"), lambda m: "twigs" in m))
        foot = np.concatenate([st["v"], tw["v"]])
        foot = foot[foot[:, 1] < 0.12]
        shift = np.array([foot[:, 0].mean(), 0, foot[:, 2].mean()])
        for s in (lv, st, tw):
            s["v"] = s["v"] - shift
        height = lv["v"][:, 1].max()
        lo, hi = lv["v"].min(0), lv["v"].max(0)
        centre = np.array([(lo[0] + hi[0]) / 2, height * 0.35, (lo[2] + hi[2]) / 2])
        f = [1.0, 1.5, 4.0][i]
        for lod, (ls, lg, stem, twig) in enumerate(((.27, 1.7, (.10, 1.2, .5), (.25, 1.3, .8)), (.075, 3.0, (.0, 1, .7), (.03, 1.5, 1.0)),
                                                    (.017, 6.0, (0, 1, 1.1), (0, 1, 9)), (.0042, 11.5, (0, 1, 9), (0, 1, 9)))):
            woods = [keep(st, stem[0], *stem[1:], rng), keep(tw, twig[0], *twig[1:], rng)]
            woods = [{k: w[k] for k in ("v", "n", "uv", "f")} for w in woods]
            joined = dict(v=np.concatenate([w["v"] for w in woods]), n=np.concatenate([w["n"] for w in woods]), uv=np.concatenate([w["uv"] for w in woods]),
                          f=np.concatenate([woods[0]["f"], woods[1]["f"] + len(woods[0]["v"])]))
            if len(joined["f"]):
                joined = simpler(compact(joined), (12000, 2500, 500, 0)[lod])
            surf = finish(keep(lv, min(ls * f, 1), lg / f ** .4, 99, rng), [joined], centre, height, rng)
            # leaves and wood share one texture, so one surface is enough
            one = {k: np.concatenate([s[k] for s in surf]) for k in ("v", "n", "uv", "c")}
            off = np.cumsum([0] + [len(s["v"]) for s in surf])
            one["f"] = np.concatenate([s["f"] + k for s, k in zip(surf, off)])
            write_glb(OUT + "bush_%d_%d.glb" % (i, lod), {"bush": [one]})
            print("bush", i, lod, len(one["f"]), "height", round(float(height), 2))
    t = d + "textures/searsia_burchellii_"
    picture(t + "diff_1k.jpg", "bush_albedo.jpg", 1024, (1.0, 1.05, .75), 1, 1.7)
    picture(t + "nor_gl_1k.jpg", "bush_normal.jpg", 1024)

    d = SRC + "/island_tree_02/"
    o = read_gltf(d + "island_tree_02.gltf")[0]
    kinds = o["materials"]
    lv, trunk, br = (part(o, next(k for k, m in enumerate(kinds) if test(m))) for test in
                     (lambda m: "leaves" in m, lambda m: m.endswith("tree_02"), lambda m: "branches" in m))
    foot = trunk["v"][trunk["v"][:, 1] < 0.05]
    shift = np.array([foot[:, 0].mean(), 0, foot[:, 2].mean()])
    for s in (lv, trunk, br):
        s["v"] = s["v"] - shift
    lv = as_diamonds(lv)
    height = lv["v"][:, 1].max()
    lo, hi = lv["v"].min(0), lv["v"].max(0)
    centre = np.array([(lo[0] + hi[0]) / 2, height * 0.62, (lo[2] + hi[2]) / 2])
    for lod, (ls, lg, bs, tf, bf) in enumerate(((.62, 1.35, (.22, 1.2, .5), 10000, 16000), (.17, 2.4, (0, 1, .55), 3000, 3500),
                                                (.045, 4.4, (0, 1, 1.2), 700, 500), (.011, 8.5, (0, 1, 9), 160, 0))):
        b = keep(br, *bs, rng)
        b = simpler({k: b[k] for k in ("v", "n", "uv", "f")}, bf) if len(b["f"]) and bf else dict(v=b["v"], n=b["n"], uv=b["uv"], f=b["f"][:0])
        surf = finish(keep(lv, ls, lg, 99, rng), [simpler(trunk, tf), b], centre, height, rng)
        write_glb(OUT + "olive_%d.glb" % lod, {"olive": surf})
        print("olive", lod, [len(s["f"]) for s in surf])
    t = d + "textures/island_tree_02_"
    kw = dict(tint=(1.05, 1.02, .95), sat=.75, val=1.5)
    for a, b in (("leaves_", "olive_leaf_"), ("", "olive_bark_"), ("branches_", "olive_branch_")):
        picture(t + a + "diff_1k.jpg", b + "albedo.jpg", 1024 if a != "leaves_" else 512, **kw)
        picture(t + a + "nor_gl_1k.jpg", b + "normal.jpg", 1024 if a != "leaves_" else 512)


main()
