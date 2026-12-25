"""Turns a dressed person into a game model: hides what clothes cover, adds eyes, hair, belts and shoes,
paints the skin, hangs everything on a small skeleton and writes the .glb.

  python finish.py MAKEHUMAN_DATA DRESSED_DIR GAME_DIR person [person ...] [--no-skin]
"""
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
from PIL import Image
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import dijkstra
from scipy.spatial import ConvexHull, cKDTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import atlas
import bl
import hair
import mh
import pose
import skin
from cast import D
from looks import LOOK

# Game bone -> MakeHuman bones it carries. Order matters: parents first.
BONES = [
    ("Hips", None, ["root", "spine05"]), ("Spine", "Hips", ["spine04", "spine03"]), ("Chest", "Spine", ["spine02", "spine01", "breast.L", "breast.R"]),
    ("Neck", "Chest", ["neck01", "neck02"]), ("Head", "Neck", ["neck03", "head"]), ("EyeL", "Head", ["eye.L"]), ("EyeR", "Head", ["eye.R"]),
]
for S in "LR":
    BONES += [("Clav" + S, "Chest", ["clavicle." + S, "shoulder01." + S]), ("UpperArm" + S, "Clav" + S, ["upperarm01." + S, "upperarm02." + S]),
              ("Forearm" + S, "UpperArm" + S, ["lowerarm01." + S, "lowerarm02." + S]), ("Hand" + S, "Forearm" + S, ["wrist." + S, "metacarpal"]),
              ("Fingers" + S, "Hand" + S, ["finger2", "finger3", "finger4", "finger5"]), ("Thumb" + S, "Hand" + S, ["finger1"]),
              ("Thigh" + S, "Hips", ["pelvis." + S, "upperleg01." + S, "upperleg02." + S]), ("Shin" + S, "Thigh" + S, ["lowerleg01." + S, "lowerleg02." + S]),
              ("Foot" + S, "Shin" + S, ["foot." + S, "toe"])]
BONE_ID = {n: i for i, (n, _, _) in enumerate(BONES)}


def merge_weights(b):
    """MakeHuman's 163 columns down to ours."""
    out = np.zeros((len(b.v), len(BONES)))
    owner = {}
    for i, (n, _, src) in enumerate(BONES):
        for name in b.names:
            for s in src:
                if name == s or (("." not in s and s.startswith(("finger", "toe", "metacarpal"))) and name.startswith(s) and name.endswith("." + n[-1])):
                    owner[name] = i
    for name in b.names:          # the many small face bones belong to the head
        k = name
        while k not in owner:
            k = b.base.bones[k]["parent"]
        out[:, owner[k]] += b.base.w[:, b.at[name]]
    return out


class Maker:
    def __init__(self, base, who, src, out):
        bl.clear()
        self.base, self.who, self.out, self.look = base, who, out, LOOK[who]
        self.b = b = mh.Body(base, **D[who])
        self.info = getattr(pose, who)(b)
        self.M = b.matrices()
        self.v = b.skin()
        self.w = merge_weights(b)
        z = np.load(os.path.join(src, who + "_worn.npz"), allow_pickle=True)
        self.cloth = {str(n): {k: z[f"{n}/{k}"] for k in ("v", "faces", "uv")} for n in z["names"]}
        self.faces, self.uv, self.island = atlas.repack(base)
        neutral = mh.Body(base, male=.5, age=25)
        self.neutral = neutral
        self.mm = (neutral.v - neutral.world("head")) * 1000
        self.head_turn = self.M[b.at["head"]][:3, :3]
        self.normal = vertex_normals(self.v, self.faces)
        self.objects = []
        self.mats = {}
        self.skin_tree = cKDTree(self.v[np.unique(self.faces)])
        self.skin_ids = np.unique(self.faces)
        self.up = 0.0
        self.extra_bones = {}
        self.loose = []
        c = self.cloth["tunic"]
        uvv = np.zeros((len(c["v"]), 2))
        uvv[c["faces"].ravel()] = c["uv"]
        c["v"] = self.lay_neck(c["v"], c["faces"], uvv)

    # --- bookkeeping --------------------------------------------------------------------
    def material(self, name):
        if name not in self.mats:
            self.mats[name] = bpy.data.materials.new(name)
        return self.mats[name]

    def add(self, name, v, faces, uv, material, weights=None, color=None, normal=None, uv2=None, bone=None):
        """weights: (n, bones); or bone: the one bone that carries it all."""
        if uv2 is not None:
            faces_ = np.asarray(faces)
            if faces_.ndim == 2 and faces_.shape[1] == 4:   # rows of four where triangles repeat a corner
                k = np.ones(faces_.shape, bool)
                k[:, 3] = faces_[:, 3] != faces_[:, 2]
                uv2 = np.asarray(uv2)[k.ravel()]
        o = bl.mesh(name, v, faces, uv, self.material(material))
        n = len(v)
        c = np.ones((n, 4)) if color is None else np.asarray(color, float)
        if c.shape[1] == 3:
            c = np.concatenate([c, np.zeros((n, 1))], 1)
        o.data.color_attributes.new("Color", "FLOAT_COLOR", "POINT").data.foreach_set("color", c.astype(np.float32).ravel())
        if uv2 is not None:
            o.data.uv_layers.new(name="Edge").data.foreach_set("uv", np.asarray(uv2, np.float32).ravel())
        if bone:
            weights = np.zeros((n, len(BONES) + 1))
            weights[:, len(BONES) if bone == "Prop" else BONE_ID[bone]] = 1
        self.weigh(o, weights)
        if normal is not None:
            o.data.normals_split_custom_set_from_vertices([tuple(map(float, x)) for x in normal])
        self.objects.append(o)
        return o

    def weigh(self, o, w):
        w = np.asarray(w, float)
        most = self.look.get("influences", 4)
        if w.shape[1] == len(BONES):
            w = np.concatenate([w, np.zeros((len(w), 1))], 1)
        cut = np.sort(w, 1)[:, -most][:, None]
        w = np.where(w >= np.maximum(cut, .01), w, 0)
        w /= w.sum(1, keepdims=True)
        for i, n in enumerate([b[0] for b in BONES] + ["Prop"]):
            ids = np.where(w[:, i] > 0)[0]
            if len(ids) or n == "Prop":
                g = o.vertex_groups.new(name=n)
                for x in ids:
                    g.add([int(x)], float(w[x, i]), "REPLACE")

    def near_weights(self, v, k=10, soft=.03):
        d, i = self.skin_tree.query(v, k)
        g = np.exp(-((d - d[:, :1]) / soft) ** 2)
        g /= g.sum(1, keepdims=True)
        return np.einsum("nk,nkb->nb", g, self.w[self.skin_ids[i]])

    # --- skin ---------------------------------------------------------------------------
    def body(self):
        solids = [(self.v, self.faces)] + [(c["v"], c["faces"]) for c in self.cloth.values()] + self.eye_solids()
        tree = bvh(solids)
        cen = self.v[self.faces].mean(1)
        n = face_normals(self.v, self.faces)
        seen = visibility(tree, cen, n, 40, 2.5)
        show = seen > .015
        if self.look.get("cover"):                         # places we know are hidden, such as under a hood
            show &= ~self.look["cover"](self.mm[self.faces].mean(1))
        vis = np.zeros(len(self.v), bool)
        vis[self.faces[show]] = True
        show = vis[self.faces].any(1)
        show &= self.island != "mouth"
        lid = np.zeros(len(self.v), bool)                  # behind the lids the eyeball takes over
        lid[self.faces[self.island == "head"]] = True
        show &= (self.island != "socket") | lid[self.faces].any(1)
        # a dark patch right behind the lips instead of a whole mouth
        T = self.head_turn
        l, r = self.head_point(-24.5, 84, -33.4)[0], self.head_point(24.5, 84, -33.4)[0]
        t_ = np.linspace(0, 2 * np.pi, 14, endpoint=False)
        patch = (l + r) / 2 + T @ np.array([0, .003, 0]) + np.outer(np.cos(t_), (r - l) * .5) + np.outer(np.sin(t_), T @ np.array([0, 0, .012]))
        self.add("Mouth", np.concatenate([patch, patch]), [tuple(range(14)), tuple(range(14, 28))[::-1]], np.zeros((28, 2)), "leather", bone="Head", color=np.tile([.030, .007, .006], (28, 1)))
        f, uv, isl = self.faces[show], self.uv[show], self.island[show]
        used, inv = np.unique(f, return_inverse=True)
        f2 = inv.reshape(f.shape)
        v = self.v[used].copy()
        # what is only just covered goes a little deeper, so it never pokes through when the cloth moves
        cov = np.zeros(len(self.v))
        np.maximum.at(cov, self.faces.ravel(), np.repeat((seen > .06).astype(float), 4))
        v -= self.normal[used] * .008 * (1 - cov[used])[:, None]
        o = self.add("Skin", v, f2, uv.reshape(-1, 2), "skin_" + self.who, self.w[used])
        # fewer triangles where nobody looks closely
        g = o.vertex_groups.new(name="_thin")
        free = np.zeros(len(used), bool)
        free[f2[isl != "head"]] = True
        free[f2[(isl == "head") | (isl == "socket")]] = False
        if self.look.get("hair"):                          # and none need be under thick hair
            free |= skin.hair_edge(self.mm, self.look["hair"].get("line", 94.0))[used] > 14
            free &= ~((self.mm[used, 1] > 45) & (self.mm[used, 2] < 85) & (self.mm[used, 2] > -90))    # but the face stays whole
        for i in np.where(free)[0]:
            g.add([int(i)], 1.0, "REPLACE")
        part = free[f2].all(1).sum()
        m = o.modifiers.new("d", "DECIMATE")
        m.ratio = 1 - self.look.get("thin", .80) * part / len(f2)
        m.vertex_group = "_thin"
        apply(o)
        o.vertex_groups.remove(o.vertex_groups["_thin"])
        self.skin_o = o
        self.blink(o, self.v)

    def blink(self, o, posed):
        """Closed eyes as a shape the game can mix in."""
        delta = np.zeros_like(self.v)
        for side in ("left", "right"):
            idx, d = self.base.target(f"expression/units/caucasian/eye-{side}-closure")
            delta[idx] += d @ mh.TO_US.T * self.b.scale
        delta = delta @ self.head_turn.T
        moved = np.where(np.linalg.norm(delta, axis=1) > 1e-5)[0]
        tree = cKDTree(posed[moved])
        co = bl.coords(o)
        dist, i = tree.query(co)
        o.shape_key_add(name="Basis")
        k = o.shape_key_add(name="blink")
        new = co.copy()
        ok = dist < 1e-4
        new[ok] += delta[moved[i[ok]]]
        k.data.foreach_set("co", new.astype(np.float32).ravel())
        k.value = 0

    def paint(self):
        r = atlas.Raster(self.faces, self.uv, 2048)
        hand, foot = np.zeros(len(self.v)), np.zeros(len(self.v))
        hand[np.unique(self.faces[self.island == "hand"])] = 1
        foot[np.unique(self.faces[self.island == "foot"])] = 1
        tree = bvh([(self.v, self.faces)] + self.eye_solids())
        ids = self.skin_ids
        ao = np.ones(len(self.v))
        ao[ids] = visibility(tree, self.v[ids], self.normal[ids], 40, .09)
        s = skin.Skin(r, self.neutral.v, self.neutral.world("head"), hand, foot, self.look["seed"])
        a, n, g = s.paint(ao=ao, male=D[self.who]["male"] > .5 and self.who != "child", **self.look["skin"])
        if self.look.get("dark_face"):                     # nobody yet: the hood keeps the face in shadow
            head = r.image(r.sample(skin.sm(-120, -70, self.mm[:, 2])).astype(np.float32))
            a = (a * (1 - (1 - self.look["dark_face"] ** .45) * np.clip(head, 0, 1))[..., None]).astype(np.uint8)
        folder = os.path.join(self.out, "assets/textures/people")
        os.makedirs(folder, exist_ok=True)
        half = self.look.get("skin_size", 2048)
        for pic, tag, size, q in ((a, "color", half, 88), (n, "normal", half, 88), (g, "gloss", 512, 88)):
            Image.fromarray(pic).resize((size, size), Image.LANCZOS).save(f"{folder}/{self.who}_skin_{tag}.jpg", quality=q)

    # --- eyes ---------------------------------------------------------------------------
    def eye_shape(self, s):
        """Center, forward direction and radius of an eyeball from MakeHuman's own placeholder."""
        ids = np.unique(self.base.faces[self.base.group == f"helper-{s.lower()}-eye"])
        p = self.v[ids]
        f = self.head_turn @ np.array([0, 1., 0])
        r = (p @ self.head_turn)[:, 0]
        r = (r.max() - r.min()) / 2
        c = p.mean(0)
        c = c + f * ((p - c) @ f).max() - f * r * 1.03
        return c, f, r

    def eye_solids(self):
        out = []
        for s in "LR":
            c, f, r = self.eye_shape(s)
            u = np.linspace(0, 2 * np.pi, 12, endpoint=False)
            pts = [c + self.head_turn @ (np.array([np.cos(a) * np.sin(t), np.cos(t), np.sin(a) * np.sin(t)]) * r * .97) for t in np.linspace(.05, 3.09, 8) for a in u]
            fs = [(i * 12 + j, i * 12 + (j + 1) % 12, i * 12 + 12 + (j + 1) % 12, i * 12 + 12 + j) for i in range(7) for j in range(12)]
            out.append((np.array(pts), np.array(fs)))
        return out

    def eyes(self):
        tree = bvh([(self.v, self.faces)])
        for s in "LR":
            c, f, r = self.eye_shape(s)
            rings = np.radians([0, 8, 16, 24, 30, 36, 46, 58, 72, 92])
            N = 20
            v, uv = [c + f * r * 1.07], [(.5, .5)]
            for t in rings[1:]:
                bulge = 1.07 - .07 * np.clip((np.degrees(t) - 4) / 28, 0, 1) ** 1.6
                for k in range(N):
                    a = 2 * np.pi * k / N
                    q = np.array([np.cos(a) * np.sin(t), np.cos(t), np.sin(a) * np.sin(t)]) * r * bulge
                    v.append(c + self.head_turn @ q)
                    uv.append((.5 + .46 * np.cos(a) * np.degrees(t) / 92, .5 + .46 * np.sin(a) * np.degrees(t) / 92))
            faces = [(0, 1 + (k + 1) % N, 1 + k) for k in range(N)]
            for i in range(len(rings) - 2):
                for k in range(N):
                    a, b_ = 1 + i * N + k, 1 + i * N + (k + 1) % N
                    faces.append((a, b_, b_ + N, a + N))
            v = np.array(v)
            out = v - c
            light = visibility(tree, v, out / np.linalg.norm(out, axis=1, keepdims=True), 60, .05)
            light = np.clip(.22 + 1.05 * light, 0, 1) * np.where(np.linalg.norm(np.array(uv) - .5, axis=1) > .2, .82, 1)
            self.add("Eye" + s, v, faces, [uv[i] for q in faces for i in q], self.look.get("eye", "eye_dark"), bone="Eye" + s,
                     color=light[:, None] ** np.array([[.9, 1.05, 1.1]]))
        # lashes: the upper strip of each eye
        for s in "lr":
            g = self.base.group == f"helper-{s}-eyelashes-2"
            top = [g, self.base.group == f"helper-{s}-eyelashes-1"]
            g = max(top, key=lambda m: self.v[np.unique(self.base.faces[m])][:, 2].mean())
            f = self.base.faces[g]
            used, inv = np.unique(f, return_inverse=True)
            F = inv.reshape(f.shape)
            across, along = grid_of(F, self.v[used], self.eye_shape(s.upper())[0])
            # Only the root row, as one dark line: from where the game's camera stands that is what lashes are.
            F = F[across[F].max(1) < .3]
            keep, inv = np.unique(F, return_inverse=True)
            used, across, along = used[keep], across[keep], along[keep]
            f = inv.reshape(F.shape)
            u0, u1, v0, v1 = hair.STRIPS["lash"]
            uv = np.stack([u0 + (u1 - u0) * along, v0 + .004 + .02 * across], 1)[inv.reshape(-1)]
            o = self.add("Lash" + s.upper(), self.v[used], inv.reshape(f.shape), uv, "hair", self.w[used], np.tile([.012, .009, .008], (len(used), 1)))
            self.blink(o, self.v)

    # --- hair ---------------------------------------------------------------------------
    def roots(self, mask, count, rng, spacing):
        """Evenly scattered points on the skin where mask (per vertex) allows. Returns points, normals, neutral mm."""
        t = np.concatenate([self.faces[:, [0, 1, 2]], self.faces[:, [0, 2, 3]]])
        area = np.linalg.norm(np.cross(self.v[t[:, 1]] - self.v[t[:, 0]], self.v[t[:, 2]] - self.v[t[:, 0]]), axis=1)
        m = mask[t].mean(1)
        p = area * m
        pick = rng.choice(len(t), count * 6, p=p / p.sum())
        a, b_ = rng.random((2, len(pick)))
        flip = a + b_ > 1
        a, b_ = np.where(flip, 1 - a, a), np.where(flip, 1 - b_, b_)
        w = np.stack([1 - a - b_, a, b_], 1)
        P = np.einsum("nk,nkc->nc", w, self.v[t[pick]])
        chosen, grid = [], {}
        for i in range(len(P)):
            key = tuple((P[i] / spacing).astype(int))
            near = [q for dx in (-1, 0, 1) for dy in (-1, 0, 1) for dz in (-1, 0, 1) for q in grid.get((key[0] + dx, key[1] + dy, key[2] + dz), ())]
            if all(np.linalg.norm(P[i] - P[q]) > spacing for q in near):
                chosen.append(i)
                grid.setdefault(key, []).append(i)
                if len(chosen) >= count:
                    break
        c = np.array(chosen)
        n = np.einsum("nk,nkc->nc", w[c], self.normal[t[pick[c]]])
        return P[c], n / np.linalg.norm(n, axis=1, keepdims=True), np.einsum("nk,nkc->nc", w[c], self.mm[t[pick[c]]])

    def hair_color(self, rng, grey=None):
        a, g, share = self.look["hair"]["dark"], self.look["hair"].get("light", (.35, .33, .31)), self.look["hair"].get("grey", 0)
        k = np.clip(rng.normal(share if grey is None else grey, .22), 0, 1) if share or grey else 0
        return np.array(a) * (1 - k) * rng.uniform(.7, 1.35) + np.array(g) * k * rng.uniform(.75, 1.15)

    def hair(self):
        h = self.look.get("hair")
        rng = np.random.default_rng(self.look["seed"] + 40)
        if not h:
            return
        T = self.head_turn
        head_c = self.b.world("head") + T @ np.array([0, .01, .06]) * self.b.scale
        edge = skin.hair_edge(self.mm, h.get("line", 94.0))
        edge = np.where(self.island_of("head"), edge, -99)
        bald = h.get("bald", 0)
        if bald:
            top = np.exp(-((np.maximum(0, self.mm[:, 1] + 15) / 75) ** 2)) * 0 + skin.sm(70, 104, self.mm[:, 2] + .25 * self.mm[:, 1])
            edge = np.where(top > .5, -99, edge)
        style = h["style"]
        # A solid cap so no scalp shows between the strips.
        mask = skin.sm(1, 16, edge)
        f = self.faces[(mask[self.faces] > .02).any(1) & (self.island == "head")]
        if style != "bald":
            used, inv = np.unique(f, return_inverse=True)
            lift = h.get("lift", .004) * mask[used] ** .7
            q = self.mm[used]
            lump = np.sin(q[:, 0] * .16 + 1) * np.sin(q[:, 1] * .13) * np.sin(q[:, 2] * .15 + 2)
            v = self.v[used] + self.normal[used] * (lift * (1 + .35 * lump) - .0012)[:, None]
            pole = np.array(h.get("pole", (0, -88, 58.))) if style == "back" else np.array([0, -30, 143.])
            axis = pole - np.array([0, 5, 55.])
            axis /= np.linalg.norm(axis)
            d = q - np.array([0, 5, 55.])
            d /= np.linalg.norm(d, axis=1, keepdims=True)
            e1 = np.cross(axis, (1, 0, 0))
            e1 /= np.linalg.norm(e1)
            e2 = np.cross(axis, e1)
            polar = np.arccos(np.clip(d @ axis, -1, 1))
            az = np.arctan2(d @ e2, d @ e1) / (2 * np.pi)
            F = inv.reshape(f.shape)
            au = az[F]
            au = np.where(au - au[:, :1] > .5, au - 1, np.where(au - au[:, :1] < -.5, au + 1, au))
            uv = np.stack([au * h.get("tile", 5), polar[F] * 1.1], -1).reshape(-1, 2)
            col = np.array([self.hair_color(rng) for _ in used]) * h.get("cap", .55)
            if style != "curly":
                self.add("HairCap", v, F, uv, "hair_cap", self.w[used], col)
        if style in ("curly", "bald"):
            out = lambda p: np.array([0, -.15, -.25]) + 0 * p
            self.shells(skin.sm(-3, 12, edge), h["length"] * .42 * (.55 + .45 * skin.sm(0, 30, edge)), 6, "fur_curl", rng, out)
        pile = hair.Pile()
        W = []

        over = [(c["v"], c["faces"]) for c in list(self.cloth.values())[1:] if c["v"][:, 2].max() > head_c[2] + .05]
        over = bvh(over) if over else None

        def put(p, n, flow, length, width, lift, name, soft=.6, **k):
            if over and (over.ray_cast(Vector(p - n * .004), Vector(n), .12)[0] or over.find_nearest(Vector(p), .030)[0]):
                return                                     # under a headcloth
            close = k.pop("close", None)
            v, fs, uv, c = hair.strip(p, n, flow, length, width, lift, name, color=self.hair_color(rng, k.pop("grey", None)), rng=rng, **k)
            if close:                                      # combed hair lies along the skull
                _, i = self.skin_tree.query(v)
                on, out_ = self.v[self.skin_ids[i]], self.normal[self.skin_ids[i]]
                high = ((v - on) * out_).sum(1)
                v = v + out_ * (np.clip(high, close * .4, close) - high)[:, None]
            out = p - head_c
            out /= np.linalg.norm(out)
            nn = n * (1 - soft) + out * soft
            pile.add(v, fs, uv, c, nn / np.linalg.norm(nn))
            W.append(np.repeat(self.near_weights(p[None], 4), len(v), 0))
        if style in ("curly", "bald"):
            P, N, Q = self.roots(skin.sm(-2, 10, edge), h.get("count", 460), rng, h.get("gap", .0085))
            for p, n, q in zip(P, N, Q):
                away = T @ np.array([q[0], q[1] + 25, -18.])
                away = away / np.linalg.norm(away) + rng.normal(size=3) * h.get("mess", .55)
                e = skin.sm(0, 30, skin.hair_edge(q[None], h.get("line", 94.0))[0])
                put(p - n * .002, n, away, h["length"] * rng.uniform(.75, 1.2) * (.55 + .45 * e), h.get("width", .024) * rng.uniform(.8, 1.2),
                    rng.uniform(*h.get("stand", (.32, .68))), f"curl{rng.integers(8)}", curl=h.get("curl", .45), twist=rng.normal() * .5, droop=.15)
        if style == "back":                              # combed to a knot or braid at the back
            pole = np.array(h.get("pole", (0, -88, 58.)))
            band = np.exp(-((edge - 5) / 7) ** 2)
            P, N, Q = self.roots(band, h.get("count", 150), rng, .006)
            for p, n, q in zip(P, N, Q):
                put(p - n * .001, n, T @ (pole - q), h.get("length", .06) * rng.uniform(.7, 1.2), .022, rng.uniform(.04, .11), f"lock{rng.integers(4)}", curl=.5, close=h.get("lift", .008) + .003, segs=4)
            P, N, Q = self.roots(np.exp(-((edge - 1) / 5) ** 2), 60, rng, .009)
            for p, n, q in zip(P, N, Q):
                put(p, n, T @ (pole - q) / 100 + rng.normal(size=3) * .5, .028 * rng.uniform(.6, 1.3), .018, .35, f"wisp{rng.integers(2)}", curl=-.2)
            P, N, Q = self.roots(skin.sm(14, 30, edge), 170, rng, .012)
            for p, n, q in zip(P, N, Q):
                put(p + n * h.get("lift", .008) * .75, n, T @ (pole - q), .075 * rng.uniform(.7, 1.2), .028, .07, f"lock{rng.integers(4)}", curl=.35, close=h.get("lift", .008) + .004, segs=4)
        b_ = self.look.get("beard")
        if b_:
            zone = np.where(self.island_of("head"), skin.beard_zone(self.mm, self.look["skin"].get("beard_top", 0)), 0)
            grow = self.mm.T
            chin_ = np.exp(-((grow[0] / 32) ** 2)) * skin.sm(-30, -58, grow[2])
            down = lambda p: np.array([0, .25, -1.1]) + 0 * p
            self.shells(zone * skin.sm(84, 74, np.abs(grow[0])), b_["length"] * (.40 + .45 * chin_) * (1 - .35 * skin.sm(-36, -30, grow[2]) * skin.sm(78, 86, grow[1])), 7, "fur_beard", rng, down, b_.get("grey"))
            x, y, z = grow
            lip = skin.sm(-36, -30, z) * skin.sm(78, 86, y)
            under = skin.sm(-22, -26, z) * skin.sm(30, 26, np.abs(x))              # the moustache grows below the nose only
            zone = zone * skin.sm(80, 72, np.abs(x)) * (1 - lip * (1 - under)) * skin.sm(-95, -80, z)
            P, N, Q = self.roots(zone * (1 + 1.5 * lip), b_.get("count", 90), rng, b_.get("gap", .010))
            for p, n, q in zip(P, N, Q):
                chin = np.exp(-((q[0] / 30) ** 2)) * skin.sm(-30, -58, q[2])
                lipz = skin.sm(-38, -30, q[2]) * skin.sm(76, 86, q[1])
                if lipz > .15 or abs(q[0]) > 62:             # the layers do better here than single locks
                    continue
                flow = T @ (np.array([.10 * np.sign(q[0]) * (1 - chin), .30 + .1 * chin, -1.0]) if lipz < .5 else np.array([.8 * np.sign(q[0]) * min(1, abs(q[0]) / 8) + .02, .1, -.7]))
                flow = flow + rng.normal(size=3) * b_.get("mess", .22)
                L = b_["length"] * (.72 + .55 * chin) * (1 - .45 * lipz) * rng.uniform(.75, 1.2)
                put(p - n * .0015, n, flow, L, b_.get("width", .021) * (1 - .4 * lipz) * rng.uniform(.8, 1.2), rng.uniform(.16, .32) * (1 - .3 * lipz), f"beard{rng.integers(4)}",
                    curl=b_.get("curl", .10), droop=.35, segs=2, grey=b_.get("grey"), twist=rng.normal() * .3)
        if pile.n:
            v, fs, uv, c, n = pile.done()
            self.add("Hair", v, fs, uv, "hair", np.concatenate(W), c, n)
        for extra in h.get("more", ()):
            extra(self, rng)

    def shells(self, mask, length, layers, material, rng, flow, grey=None, dark=2.6, most=430):
        """Copies of the skin stacked outward. The shader cuts a block of painted hair with them (hair.volume)."""
        f = self.faces[(mask[self.faces] > .03).any(1) & (self.island == "head")]
        used, inv = np.unique(f, return_inverse=True)
        F = inv.reshape(f.shape)
        T = self.head_turn
        n0 = self.normal[used]
        n = n0 + (flow(self.mm[used]) @ T.T)
        n /= np.linalg.norm(n, axis=1, keepdims=True)
        m = mask[used]
        L = np.asarray(length)[used] if np.ndim(length) else length
        V, FF, UV, UV2, C = [], [], [], [], []
        base = np.array([self.hair_color(rng, grey) for _ in used])
        base = base * (1 + (dark - 1) * np.exp(-base.mean(1, keepdims=True) * 14))       # black hair needs the light more than grey
        for k in range(layers):
            h = (k + .6) / layers
            out = (L * h * skin.sm(0, .6, m))[:, None]
            v = self.v[used] + n * out
            q = (self.mm[used] + (n @ T) * out * 1000) / 28.0
            V.append(v)
            FF.append(F + k * len(used))
            UV.append(q[F][..., :2].reshape(-1, 2))
            UV2.append(np.stack([q[F][..., 2], np.full(F.shape, h)], -1).reshape(-1, 2))
            C.append(np.concatenate([base, m[:, None]], 1))
        o = self.add("Shells", np.concatenate(V), np.concatenate(FF), np.concatenate(UV), material, np.tile(self.w[used], (layers, 1)), np.concatenate(C),
                     np.tile(n0, (layers, 1)), uv2=np.concatenate(UV2))
        tris = 2 * len(F)
        if tris > most:
            d = o.modifiers.new("d", "DECIMATE")
            d.ratio = most / tris
            apply(o)

    def island_of(self, name):
        m = np.zeros(len(self.v), bool)
        m[self.faces[self.island == name]] = True
        return m

    def head_point(self, x, y, z):
        """Where a point of the neutral head (mm) lies on this person: the nearest skin, by neutral coordinates."""
        ids = np.where(self.island_of("head"))[0]
        i = ids[np.argmin(np.linalg.norm(self.mm[ids] - [x, y, z], axis=1))]
        return self.v[i], self.normal[i]

    # --- cloth --------------------------------------------------------------------------
    def clothes(self):
        solids = [(self.v, self.faces)] + [(c["v"], c["faces"]) for c in self.cloth.values()]
        tree = bvh(solids)
        for at, (name, c) in enumerate(self.cloth.items()):
            look = self.look["cloth"][name]
            v, f, uv = c["v"].copy(), c["faces"], c["uv"]
            nrm = vertex_normals(v, f)
            light = visibility(tree, v + nrm * .002, nrm, 36, .30)
            if at < len(self.cloth) - 1:                   # what lies right under a cloak sinks a little, so it stays under
                over = visibility(bvh([(o["v"], o["faces"]) for o in list(self.cloth.values())[at + 1:]]), v, nrm, 24, .05)
                v -= nrm * (.016 * skin.sm(.5, .1, over))[:, None]
            back = visibility(tree, v - nrm * .002, -nrm, 24, .30)
            light = np.maximum(light, back * .8)
            uvv = np.zeros((len(v), 2))
            uvv[f.ravel()] = uv
            edge = edge_distance(v, f, uv)
            graph = neighbours(f, len(v))
            w = self.near_weights(v, 14, .05)
            if look.get("head"):                       # a headcloth follows the head above the shoulders
                k = skin.sm(self.b.world("neck01", M=self.M)[2] - .02, self.b.world("head", M=self.M)[2], v[:, 2])[:, None]
                w *= 1 - k
                w[:, BONE_ID["Head"]] += k[:, 0]
            if look.get("no_arms"):
                for S in "LR":
                    arm_ = [BONE_ID[k + S] for k in ("UpperArm", "Forearm", "Hand", "Fingers", "Thumb")]
                    w[:, BONE_ID["Chest"]] += w[:, arm_].sum(1) * look["no_arms"]
                    w[:, arm_] *= 1 - look["no_arms"]
            hands = [BONE_ID[k + S] for k in ("Hand", "Fingers", "Thumb") for S in "LR"]
            w[:, hands] = 0
            w[:, 0] += 1e-4
            w /= w.sum(1, keepdims=True)
            for _ in range(look.get("smooth", 14)):
                w = .4 * w + .6 * (graph @ w)
            if "weights" in look:
                w = look["weights"](self, v, c, w)
            for _ in range(2):
                light = .5 * light + .5 * (graph @ light)
            loose = np.clip((edge.max() - edge) / max(edge.max(), 1e-3), 0, 1)
            sway = look.get("sway", .0) * skin.sm(.45, 1.0, loose) * skin.sm(.0, .5, self.b.height * .62 - v[:, 2])
            n1 = skin.Noise(5)
            worn = n1(v * 1000 + 400, 260, 3)
            col = (.42 + .58 * skin.sm(.05, .75, light))[:, None] * np.ones(3)
            dust = np.clip(skin.sm(.55, .02, v[:, 2]) * .55 * worn * 1.6 + skin.sm(.62, .8, worn) * look.get("patches", .25), 0, .8) * look.get("dust", .6)
            col = np.stack([col[:, 0], dust, worn, sway], 1)          # the wool shader reads these as numbers, not a color
            o = self.add(name.capitalize(), v, f, uv, look["wool"], w, col, uv2=np.stack([edge[f], uvv[:, 1][f] * 0], -1).reshape(-1, 2))
            target = look.get("tris", 4800)
            tris = 2 * len(f)
            fine = (v.copy(), nrm)
            if tris > target:
                # open edges keep all their points, or necklines turn into polygons
                g = o.vertex_groups.new(name="_thin")
                rim = np.zeros(len(v), bool)
                rim[edge < .012] = True
                rim[uvv[:, 1] > uvv[:, 1].max() - .025] = True
                for i in np.where(~rim)[0]:
                    g.add([int(i)], 1.0, "REPLACE")
                m = o.modifiers.new("d", "DECIMATE")
                m.ratio = target / tris
                m.vertex_group = "_thin"
                apply(o)
                o.vertex_groups.remove(o.vertex_groups["_thin"])
            hem(o, .0045)
            co = bl.coords(o)
            d, i = cKDTree(fine[0]).query(co, 3)
            k = 1 / (d + .002)
            n = (fine[1][i] * k[..., None]).sum(1)
            n /= np.linalg.norm(n, axis=1, keepdims=True)
            o.data.normals_split_custom_set_from_vertices([tuple(map(float, x)) for x in n])

    def lay_neck(self, v, f, uvv):
        """Stiff cloth stands up in corners at the neck opening; wool that was worn for years lies down there."""
        x = np.where(uvv[:, 0] > 1.5, uvv[:, 0] - 3, uvv[:, 0])
        count = {}
        for q in f:
            for i in range(4):
                k = tuple(sorted((int(q[i]), int(q[(i + 1) % 4]))))
                if k[0] != k[1]:
                    count[k] = count.get(k, 0) + 1
        rim = [k for k, c in count.items() if c == 1 and max(abs(uvv[k[0], 1]), abs(uvv[k[1], 1])) < .01 and max(abs(x[k[0]]), abs(x[k[1]])) < .2]
        ids = np.unique(rim)
        v = v.copy()
        for _ in range(3):                                 # rounds the opening
            mean = np.zeros_like(v)
            n = np.zeros(len(v))
            for a, b_ in rim:
                mean[a] += v[b_]
                mean[b_] += v[a]
                n[[a, b_]] += 1
            two = n == 2
            v[two] = .5 * v[two] + .5 * mean[two] / 2
        d = cKDTree(v[ids]).query(v)[0]
        near = np.where(d < .12)[0]
        body = bvh([(self.v, self.faces)])
        limit = skin.sm(.12, .06, d)

        def fit(low, high):
            for i in near:
                at, n, _, _ = body.find_nearest(Vector(v[i]), .15)
                if at is not None:
                    h = float((Vector(v[i]) - at).dot(n))
                    v[i] += np.array(n) * (max(low, min(h, high[i])) - h) * (limit[i] if h > low else 1)
        fit(.006, .007 + .22 * d)
        g = neighbours(f, len(v))
        soft = skin.sm(.12, .07, d)[:, None] * .5
        soft[ids] = 0
        for _ in range(4):
            v = v * (1 - soft) + (g @ v) * soft
        fit(.007, np.full(len(v), 9.0))
        return v

    def ring_at(self, z=None, pieces=None, half=.012):
        """Outline of what is worn at a height: smoothed radius around the middle. Returns center and a function of angle."""
        p = np.concatenate([self.cloth[k]["v"] for k in (pieces or self.cloth)])
        p = p[np.abs(p[:, 2] - z) < half]
        c = np.array([(p[:, 0].min() + p[:, 0].max()) / 2, (p[:, 1].min() + p[:, 1].max()) / 2])
        return p, c

    def belt(self, name="tunic", height=.028, thick=.004, material="leather", color=(.10, .055, .03), knot=True, tail=.24, soft=False):
        """Sits on the row of the tunic that was pulled in."""
        c = self.cloth[name]
        uvv = np.zeros((len(c["v"]), 2))
        uvv[c["faces"].ravel()] = c["uv"]
        rows = np.round(uvv[:, 1], 4)
        best = None
        for r in np.unique(rows):
            if not (.25 < -r / -rows.min() * -1 < .7 or .25 < r / rows.min() < .7):
                continue
            p = c["v"][rows == r]
            size = np.linalg.norm(p - p.mean(0), axis=1).mean()
            if best is None or size < best[0]:
                best = (size, p)
        p = best[1]
        # Work in the belt's own plane: whoever leans forward wears it tilted.
        heart, axes = p.mean(0), np.linalg.svd(p - p.mean(0))[2]
        up_ = axes[2] * np.sign(axes[2][2])
        right = np.cross((0, 1.0, 0), up_)
        right /= np.linalg.norm(right)
        F = np.stack([right, np.cross(up_, right), up_])
        p = (p - heart) @ F.T
        cv = (c["v"] - heart) @ F.T
        near = np.concatenate([p, cv[np.abs(cv[:, 2]) < height * .45]])
        near = near[(np.abs(near[:, 0] - p[:, 0].mean()) < np.ptp(p[:, 0]) * .5 + .004) & (np.abs(near[:, 1] - p[:, 1].mean()) < np.ptp(p[:, 1]) * .5 + .012)]
        mid = p.mean(0)
        t = np.linspace(-np.pi, np.pi, 44, endpoint=False)
        r = outline(near[:, :2] - mid[:2], t)
        for _ in range(3):
            r = np.maximum(r, .5 * r + .25 * (np.roll(r, 1) + np.roll(r, -1)))
        r = .5 * r + .25 * (np.roll(r, 1) + np.roll(r, -1)) + .001
        a = np.arctan2(p[:, 1] - mid[1], p[:, 0] - mid[0])
        o = np.argsort(a)
        zz = np.interp(t, a[o], p[o, 2], period=2 * np.pi)
        for _ in range(8):
            zz = .4 * zz + .3 * (np.roll(zz, 1) + np.roll(zz, -1))
        self.belt_ring = (mid, t, r, zz)
        v, f, uv = ribbon(np.stack([mid[0] + np.cos(t) * r, mid[1] + np.sin(t) * r, zz], 1), np.stack([np.cos(t), np.sin(t), 0 * t], 1), height, thick)
        v = v @ F + heart
        w = self.near_weights(v, 20, .08)
        arms = [BONE_ID[k + S] for k in ("UpperArm", "Forearm", "Hand", "Fingers", "Thumb", "Clav") for S in "LR" if k + S in BONE_ID]
        w[:, arms] = 0
        w += 1e-6
        self.add("Belt", v, f, uv, material, w / w.sum(1, keepdims=True), np.tile(color, (len(v), 1)))
        if knot:
            a = 1.35                                       # a little to one side of the front
            i = np.argmin(np.abs(t - a))
            at = np.array([mid[0] + np.cos(a) * (r[i] + .008), mid[1] + np.sin(a) * (r[i] + .008), zz[i]]) @ F + heart
            out = np.array([np.cos(a), np.sin(a), 0]) @ F
            out = np.array([out[0], out[1], 0]) / np.hypot(out[0], out[1])
            side = np.array([-out[1], out[0], 0])
            pile = hair.Pile()
            q = np.linspace(0, 2 * np.pi, 9)
            loop = at + np.outer(np.cos(q), side) * height * .55 + np.outer(np.sin(q), (0, 0, 1)) * height * .62 + out * .002
            vv, ff, uu, cc = hair.tube(loop, .0075 if soft else .006, 6, .8, color=color)
            pile.add(vv, ff, uu, cc)
            for s, L in ((-1, tail), (1, tail * .8)):
                k = np.linspace(0, 1, 7)
                path = at + np.outer(s * (.008 + .022 * k), side) + np.outer(-L * k, (0, 0, 1)) + np.outer(.004 + .012 * np.sin(k * 2.6), out)
                hit = self.push_out(path, .008)
                vv, ff, uu, cc = hair.tube(hit, height * .40, 6, .22, up=out, color=color)
                pile.add(vv, ff, uu, cc)
            v, f, uv, c_, n = pile.done()
            wk = np.repeat(w[[np.argmin(np.linalg.norm(self.near(v[:1]) - v[:1], axis=1))]] * 0 + self.near_weights(at[None], 20, .1), len(v), 0)
            wk[:, arms] = 0
            self.add("Knot", v, f, uv, material, wk / wk.sum(1, keepdims=True), c_)

    def near(self, v):
        return v

    def push_out(self, path, gap):
        """Lay a hanging end on the cloth instead of inside it."""
        c = self.cloth["tunic"]
        tr = cKDTree(c["v"])
        n = vertex_normals(c["v"], c["faces"])
        out = path.copy()
        for k in range(len(path)):
            d, i = tr.query(out[k], 6)
            h = ((out[k] - c["v"][i]) * n[i]).sum(1).min()
            if h < gap:
                out[k] += n[i].mean(0) * (gap - h)
        return out

    # --- feet ---------------------------------------------------------------------------
    def sandals(self, sole=.012, color=(.16, .09, .05), straps=True):
        for S in "LR":
            ids = np.unique(self.faces[self.island == "foot"])
            ids = ids[(self.w[ids, BONE_ID["Foot" + S]] > .5)]
            p = self.v[ids]
            low = p[p[:, 2] < p[:, 2].min() + .028]
            h = low[ConvexHull(low[:, :2]).vertices][:, :2]
            c = h.mean(0)
            n = 28
            t = np.linspace(-np.pi, np.pi, n, endpoint=False)
            a = np.arctan2(h[:, 1] - c[1], h[:, 0] - c[0])
            o = np.argsort(a)
            r = np.interp(t, a[o], np.hypot(*(h - c).T)[o], period=2 * np.pi)
            r = .5 * r + .25 * (np.roll(r, 1) + np.roll(r, -1)) + .006
            ring = np.stack([c[0] + np.cos(t) * r, c[1] + np.sin(t) * r], 1)
            z0 = p[:, 2].min()
            v = [np.append(q, z0 + dz) for dz in (.001, -sole * .6, -sole) for q in ring * 1.0]
            v = np.array(v)
            v[2 * n:, :2] = c + (v[2 * n:, :2] - c) * .985
            f = [(k * n + i, k * n + n + i, k * n + n + (i + 1) % n, k * n + (i + 1) % n) for k in range(2) for i in range(n)]
            f += [tuple(range(n)), tuple(range(3 * n - 1, 2 * n - 1, -1))]
            uv = [(v[i][0] * 4, v[i][1] * 4 + v[i][2] * 4) for q in f for i in q]
            self.add("Sole" + S, v, f, uv, "leather", bone="Foot" + S, color=np.tile(np.array(color) * .8, (len(v), 1)))
            if not straps:
                continue
            ank = self.b.world("foot." + S)
            toe = self.b.world("toe3-1." + S)
            fwd = toe - ank
            fwd[2] = 0
            L = np.linalg.norm(fwd)
            fwd /= L
            leg = self.faces[(self.w[self.faces][:, :, [BONE_ID["Foot" + S], BONE_ID["Shin" + S]]].sum(2) > .9).all(1)]
            cuts = [(ank + fwd * L * .92 + [0, 0, -.01], fwd + [0, 0, .25], .016), (ank + fwd * L * .45, fwd * .85 + np.array([0, 0, .55]), .013),
                    (ank + [0, 0, .035], fwd * .25 + np.array([0, 0, 1.]), .015)]
            pile = hair.Pile()
            W = []
            for at, nn, wide in cuts:
                loop, out = slice_loop(self.v, leg, at, nn / np.linalg.norm(nn), within=.095)
                if loop is None:
                    continue
                v, f, uv = ribbon(loop, out, wide, .003, up=nn / np.linalg.norm(nn))
                v[:, 2] = np.maximum(v[:, 2], z0 - .002)
                pile.add(v, f, uv, np.tile(color, (len(v), 1)))
                W.append(self.near_weights(v, 6, .01))
            v, f, uv, c_, n_ = pile.done()
            self.add("Straps" + S, v, f, uv, "leather", np.concatenate(W), c_)
        self.up = sole

    def rock_seat(self, name):
        """A scanned stone (Poly Haven, CC0) under whoever sits."""
        rocks = os.environ.get("ROCKS", "/tmp/src/ph/a")
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=find(os.path.join(rocks, name), ".gltf"))
        new = [o for o in bpy.data.objects if o not in before]
        o = max((x for x in new if x.type == "MESH"), key=lambda x: len(x.data.polygons))
        bpy.context.view_layer.update()
        v = np.array([o.matrix_world @ x.co for x in o.data.vertices])
        faces = [tuple(p.vertices) for p in o.data.polygons]
        uv = np.empty(len(o.data.loops) * 2, np.float32)
        o.data.uv_layers.active.data.foreach_get("uv", uv)
        size = np.ptp(v, axis=0)
        v = (v - (v.max(0) + v.min(0)) / 2) / size * [.46, .40, 1]
        v[:, 2] = v[:, 2] - v[:, 2].min()
        top = self.info["seat"]
        near = np.hypot(v[:, 0], v[:, 1]) < .12
        v[:, 2] = np.minimum(v[:, 2] * (top + .10) / np.percentile(v[near][:, 2], 60) - .10, top + .012)
        v[:, 1] -= .17
        for x in new:
            bpy.data.objects.remove(x)
        s = self.add("Seat", v, faces, uv.reshape(-1, 2), "stone_" + name, bone="Prop")
        s["grounded"] = 1
        s.modifiers.new("w", "WELD").merge_threshold = 1e-4
        m = s.modifiers.new("d", "DECIMATE")
        m.ratio = min(1, 1100 / sum(len(f) - 2 for f in faces))
        for tag, suffix in (("color", "diff"), ("normal", "nor_gl")):
            Image.open(find(os.path.join(rocks, name), suffix + "_2k.jpg")).convert("RGB").resize((1024, 1024), Image.LANCZOS).save(
                f"{self.out}/assets/textures/people/seat_{name[-2:]}_{tag}.jpg", quality=86)
        apply(s)

    # --- out ----------------------------------------------------------------------------
    def export(self):
        arm = bpy.data.armatures.new("Rig")
        rig = bpy.data.objects.new("Rig", arm)
        bpy.context.scene.collection.objects.link(rig)
        bpy.context.view_layer.objects.active = rig
        rig.select_set(True)
        bpy.ops.object.mode_set(mode="EDIT")
        b = self.b
        lift = np.array([0, 0, self.up])
        tips = {"Hips": "spine04", "Spine": "spine02", "Chest": "neck01", "Neck": "neck03"} | self.look.get("tips", {})
        first = {n: src[0] for n, _, src in BONES if src}
        for S in "LR":
            tips |= {"Clav" + S: "upperarm01." + S, "UpperArm" + S: "lowerarm01." + S, "Forearm" + S: "wrist." + S, "Hand" + S: "finger3-1." + S,
                     "Thigh" + S: "lowerleg01." + S, "Shin" + S: "foot." + S, "Foot" + S: "toe3-1." + S}
            first |= {"Fingers" + S: "finger3-1." + S, "Thumb" + S: "finger1-1." + S, "Thigh" + S: "upperleg01." + S}
        for n, parent, _ in BONES:
            e = arm.edit_bones.new(n)
            if n in self.extra_bones:
                h, t = self.extra_bones[n]
                e.head, e.tail = h + lift, t + lift
                e.parent = arm.edit_bones[parent]
                continue
            h = b.world(first[n], M=self.M)
            if n in self.look.get("joints", {}):
                h = np.array(self.look["joints"][n](self))
            if n.startswith("Eye"):
                h, f, r = self.eye_shape(n[-1])
                t = h + f * .03
            elif n in tips:
                t = b.world(tips[n], M=self.M)
            else:
                t = b.world({"Head": "head", "FingersL": "finger3-2.L", "FingersR": "finger3-2.R", "ThumbL": "finger1-2.L", "ThumbR": "finger1-2.R"}[n], True, self.M)
            e.head, e.tail = h + lift, t + lift
            if parent:
                e.parent = arm.edit_bones[parent]
        e = arm.edit_bones.new("Prop")
        e.head, e.tail = (0, 0, 0), (0, .1, 0)
        bpy.ops.object.mode_set(mode="OBJECT")
        tris = 0
        # one mesh per material keeps the drawing cheap
        groups = {}
        for o in self.objects:
            if not o.get("grounded"):
                o.data.transform(Matrix.Translation(lift), shape_keys=True)
            groups.setdefault((o.data.materials[0].name, o.data.shape_keys is not None), []).append(o)
        for (m, keyed), os_ in groups.items():
            bpy.ops.object.select_all(action="DESELECT")
            for o in os_:
                o.select_set(True)
            bpy.context.view_layer.objects.active = os_[0]
            if len(os_) > 1:
                bpy.ops.object.join()
            o = bpy.context.view_layer.objects.active
            o.name = {"eye_dark": "Eyes"}.get(m, "".join(x.capitalize() for x in m.replace("skin_" + self.who, "skin").split("_"))) + ("Lashes" if keyed and m == "hair" else "")
            o.parent = rig
            mod = o.modifiers.new("rig", "ARMATURE")
            mod.object = rig
            o.data.calc_loop_triangles()
            tris += len(o.data.loop_triangles)
            print("  ", o.name, len(o.data.loop_triangles))
        for o in self.loose:                               # things that are not part of the body, such as a sword
            o.data.calc_loop_triangles()
            tris += len(o.data.loop_triangles)
        rig.name = self.who
        path = os.path.join(self.out, "assets/models/people", self.who + ".glb")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        bpy.ops.object.select_all(action="SELECT")
        bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True, export_yup=True, export_apply=False, export_animations=False,
                                  export_skins=True, export_morph=True, export_morph_normal=True, export_tangents=False, export_materials="EXPORT",
                                  export_vertex_color="ACTIVE", export_influence_nb=self.look.get("influences", 4), export_all_influences=False)
        print(self.who, "triangles", tris, "file", os.path.getsize(path) // 1024, "KB")


# --- geometry helpers ---------------------------------------------------------------------

def apply(o):
    bpy.context.view_layer.objects.active = o
    for m in list(o.modifiers):
        bpy.ops.object.modifier_apply(modifier=m.name)


def face_normals(v, f):
    p = v[f]
    n = np.cross(p[:, 2] - p[:, 0], p[:, 3] - p[:, 1]) if f.shape[1] == 4 else np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
    return n / (np.linalg.norm(n, axis=1, keepdims=True) + 1e-12)


def vertex_normals(v, f):
    p = v[f]
    n = np.cross(p[:, 2] - p[:, 0], p[:, 3] - p[:, 1])
    out = np.zeros_like(v)
    for k in range(f.shape[1]):
        np.add.at(out, f[:, k], n)
    return out / (np.linalg.norm(out, axis=1, keepdims=True) + 1e-12)


def bvh(solids):
    vv, ff, n = [], [], 0
    for v, f in solids:
        vv += [tuple(x) for x in np.asarray(v, float)]
        ff += [tuple(int(i) + n for i in q) for q in f]
        n += len(v)
    return BVHTree.FromPolygons(vv, ff)


def visibility(tree, p, n, rays, far):
    """Share of the sky each point sees, looking along its normal."""
    k = np.arange(rays) + .5
    z = np.sqrt(1 - k / rays)
    a = k * 2.399963
    d0 = np.stack([np.cos(a) * np.sqrt(1 - z * z), np.sin(a) * np.sqrt(1 - z * z), z], 1)
    out = np.zeros(len(p))
    for i in range(len(p)):
        m = n[i]
        t = np.cross(m, (0, 0, 1.0) if abs(m[2]) < .9 else (1.0, 0, 0))
        t /= np.linalg.norm(t) + 1e-12
        d = d0 @ np.stack([t, np.cross(m, t), m])
        o = Vector(p[i] + m * .0012)
        out[i] = sum(tree.ray_cast(o, Vector(q), far)[0] is None for q in d) / rays
    return out


def neighbours(f, n):
    a = np.concatenate([f[:, i] for i in range(f.shape[1])])
    b = np.concatenate([f[:, (i + 1) % f.shape[1]] for i in range(f.shape[1])])
    g = coo_matrix((np.ones(2 * len(a)), (np.r_[a, b], np.r_[b, a])), (n, n)).tocsr()
    g.data[:] = 1
    return coo_matrix(g).multiply(1 / np.maximum(np.asarray(g.sum(1)), 1)).tocsr()


def edge_distance(v, f, uv):
    """How far each point is from the hem and other open edges, along the cloth, but not from the neck opening."""
    e = {}
    for q in f:
        for i in range(4):
            k = tuple(sorted((q[i], q[(i + 1) % 4])))
            if k[0] == k[1]:
                continue
            e[k] = e.get(k, 0) + 1
    uvv = np.zeros((len(v), 2))
    uvv[f.ravel()] = uv
    top = uvv[:, 1].max()
    src = {i for k, c in e.items() if c == 1 for i in k if uvv[i, 1] < top - .001}
    k = np.array(list(e))
    L = np.linalg.norm(uvv[k[:, 0]] - uvv[k[:, 1]], axis=1)
    L = np.where(L > .5, .02, L)
    n = len(v)
    s = np.array(sorted(src))
    g = coo_matrix((np.r_[L, np.full(len(s), 1e-6)], (np.r_[k[:, 0], np.full(len(s), n)], np.r_[k[:, 1], s])), (n + 1, n + 1)).tocsr()
    return dijkstra(g, directed=False, indices=n)[:n]


def grid_of(F, v, eye):
    """For a strip that is a grid of quads: each point's share across (0 at the long side nearest the eye) and along."""
    n = len(v)
    count = {}
    for q in F:
        for i in range(4):
            k = tuple(sorted((int(q[i]), int(q[(i + 1) % 4]))))
            count[k] = count.get(k, 0) + 1
    rim = [k for k, c in count.items() if c == 1]
    valence = np.bincount(np.array(list(count)).ravel(), minlength=n)
    next_ = {}
    for a, b in rim:
        next_.setdefault(a, []).append(b)
        next_.setdefault(b, []).append(a)
    start = int(np.where(valence == 2)[0][0])
    loop, prev = [start], None
    while True:
        step = [x for x in next_[loop[-1]] if x != prev][0]
        prev = loop[-1]
        if step == start:
            break
        loop.append(step)
    corner = [i for i, x in enumerate(loop) if valence[x] == 2] + [len(loop)]
    sides = [(loop + loop[:1])[corner[i]:corner[i + 1] + 1] for i in range(4)]
    long_ = sorted(sides, key=len)[-2:]
    root = min(long_, key=lambda x: np.linalg.norm(v[x] - eye, axis=1).mean())
    g = coo_matrix((np.ones(len(count)), np.array(list(count)).T), (n, n)).tocsr()
    d = dijkstra(g, directed=False, indices=root)
    along = d.argmin(0) / (len(root) - 1)
    d = d.min(0)
    return d / d.max(), along if v[root[0]][0] < v[root[-1]][0] else 1 - along


def ribbon(ring, out, height, thick, up=None):
    """A closed band with thickness around a ring of points."""
    n = len(ring)
    u = np.array([0, 0, 1.0]) if up is None else np.asarray(up)
    prof = [(-.5, 0), (-.5, .8), (-.32, 1), (.32, 1), (.5, .8), (.5, 0)]
    v = np.concatenate([ring + u * height * a + out * thick * b for a, b in prof])
    k = len(prof)
    f, uv = [], []
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.roll(ring, -1, 0) - ring, axis=1))])
    for j in range(k - 1):
        for i in range(n):
            f.append((j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i))
            uv += [(s[i] * 6, j * .05), (s[i + 1] * 6, j * .05), (s[i + 1] * 6, (j + 1) * .05), (s[i] * 6, (j + 1) * .05)]
    c = ring.mean(0)
    q = v[list(f[2 * n])]
    if np.dot(np.cross(q[1] - q[0], q[2] - q[0]), q.mean(0) - c) < 0:
        f = [t[::-1] for t in f]
        uv = [x for i in range(0, len(uv), 4) for x in uv[i:i + 4][::-1]]
    return v, f, uv


def outline(q, t):
    """Radius of the convex outline of flat points, seen from 0,0, at angles t."""
    h = q[ConvexHull(q).vertices]
    h = h[np.argsort(np.arctan2(h[:, 1], h[:, 0]))]
    hx = np.concatenate([h, h[:1]])
    d = np.concatenate([hx[i] + (hx[i + 1] - hx[i]) * np.linspace(0, 1, 16)[:, None] for i in range(len(h))])
    a = np.arctan2(d[:, 1], d[:, 0])
    o = np.argsort(a)
    return np.interp(t, a[o], np.hypot(*d[o].T), period=2 * np.pi)


def slice_loop(v, faces, at, n, points=24, within=9.0):
    """Outline of a mesh cut by a plane, as an even ring and its outward directions."""
    t = np.concatenate([faces[:, [0, 1, 2]], faces[:, [0, 2, 3]]])
    d = (v - at) @ n
    pts = []
    for a, b in ((0, 1), (1, 2), (2, 0)):
        i, j = t[:, a], t[:, b]
        m = d[i] * d[j] < 0
        k = d[i[m]] / (d[i[m]] - d[j[m]])
        pts.append(v[i[m]] + (v[j[m]] - v[i[m]]) * k[:, None])
    p = np.concatenate(pts)
    p = p[np.linalg.norm(p - at, axis=1) < within]
    if len(p) < 6:
        return None, None
    e1 = np.cross(n, (1, 0, 0) if abs(n[0]) < .8 else (0, 1, 0))
    e1 /= np.linalg.norm(e1)
    e2 = np.cross(n, e1)
    q = np.stack([(p - at) @ e1, (p - at) @ e2], 1)
    h = q[ConvexHull(q).vertices]
    c = h.mean(0)
    a = np.arctan2(*(h - c).T[::-1])
    o = np.argsort(a)
    tt = np.linspace(-np.pi, np.pi, points, endpoint=False)
    # points along the straight edges of the outline, not only its corners
    hx = np.concatenate([h[o], h[o][:1]])
    dense = np.concatenate([hx[i] + (hx[i + 1] - hx[i]) * np.linspace(0, 1, 12)[:, None] for i in range(len(hx) - 1)])
    da = np.arctan2(*(dense - c).T[::-1])
    r = np.interp(tt, np.sort(da), np.hypot(*(dense - c).T)[np.argsort(da)], period=2 * np.pi)
    ring = at + np.outer(c[0] + np.cos(tt) * r, e1) + np.outer(c[1] + np.sin(tt) * r, e2)
    return ring, np.outer(np.cos(tt), e1) + np.outer(np.sin(tt), e2)


def find(folder, ending):
    for root, _, files in os.walk(folder):
        for f in files:
            if f.endswith(ending):
                return os.path.join(root, f)
    raise FileNotFoundError(folder + " *" + ending)


def hem(o, depth):
    """Folds every open edge inward a little, so cloth has thickness where you see its end."""
    m = o.data
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(m)
    bm.normal_update()
    edges = [e for e in bm.edges if e.is_boundary]
    r = bmesh.ops.extrude_edge_only(bm, edges=edges)
    new = [x for x in r["geom"] if isinstance(x, bmesh.types.BMVert)]
    near = {}
    for x in new:
        old = [e.other_vert(x) for e in x.link_edges if e.other_vert(x) not in new]
        near[x] = old[0].normal.copy() if old else x.normal.copy()
    for x, n in near.items():
        x.co -= n * depth
    bm.to_mesh(m)
    bm.free()
    m.polygons.foreach_set("use_smooth", [True] * len(m.polygons))
    m.update()


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    data, src, out = args[:3]
    base = mh.Base(data)
    for who in args[3:]:
        m = Maker(base, who, src, out)
        m.body()
        if "--no-skin" not in sys.argv:
            m.paint()
        m.eyes()
        m.hair()
        m.clothes()
        for step in m.look.get("extra", ()):
            step(m)
        m.export()
