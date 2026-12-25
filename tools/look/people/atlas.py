"""One 2048 picture per person for skin: MakeHuman's own unwrapping, repacked so the face gets half of it."""
import numpy as np
from scipy import ndimage
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components


def repack(base):
    """New texture coordinates per face corner for the body faces. Returns (faces, uv (n,4,2), island name per face)."""
    keep = base.group == "body"
    f, fu = base.faces[keep], base.face_uv[keep]
    n = len(base.vt)
    a = np.concatenate([fu[:, i] for i in range(4)])
    b = np.concatenate([fu[:, (i + 1) % 4] for i in range(4)])
    _, lab = connected_components(coo_matrix((np.ones(len(a)), (a, b)), (n, n)), directed=False)
    uv = base.vt[fu].copy()
    out = uv.copy()
    name = np.empty(len(f), object)
    for k in np.unique(lab[fu[:, 0]]):
        s = lab[fu[:, 0]] == k
        lo, hi = uv[s].reshape(-1, 2).min(0), uv[s].reshape(-1, 2).max(0)
        c = (lo + hi) / 2
        if c[0] > .7 and c[1] > .3:
            n_, at, sc = "head", (.003, .004), 1.40
            lo0 = lo
        elif s.sum() > 3000:
            n_, at, sc = "torso", (.503, .452), .652
            lo0 = lo
        elif c[1] > .4:
            n_, at, sc = "socket", (.02 + .1 * (c[0] > .08), .968), .3
            lo0 = lo
        elif c[0] > .74:
            n_, at, sc = "mouth", (.25, .965), .15
            lo0 = lo
        elif c[0] < .37:
            n_, at, sc = "foot", (.503, .226), 1.26
            lo0 = np.array([.022, .005])
        else:
            n_, at, sc = "hand", (.503, .003), 1.10
            lo0 = np.array([.358, .005])
        out[s] = (uv[s] - lo0) * sc + at
        name[s] = n_
    return f, out, name


class Raster:
    """For every pixel of the picture: which triangle covers it, and where in the triangle."""

    def __init__(self, faces, uv, size):
        self.size = size
        t = np.concatenate([faces[:, [0, 1, 2]], faces[:, [0, 2, 3]]])
        tu = np.concatenate([uv[:, [0, 1, 2]], uv[:, [0, 2, 3]]]) * size
        self.tri = t
        self.which = -np.ones((size, size), np.int32)
        self.bary = np.zeros((size, size, 3), np.float32)
        for i, p in enumerate(tu):
            x0, y0 = np.floor(p.min(0) - .5).astype(int)
            x1, y1 = np.ceil(p.max(0) + .5).astype(int)
            x0, y0, x1, y1 = max(x0, 0), max(y0, 0), min(x1, size), min(y1, size)
            if x1 <= x0 or y1 <= y0:
                continue
            X, Y = np.meshgrid(np.arange(x0, x1) + .5, np.arange(y0, y1) + .5)
            a, b, c = p
            d = (b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1])
            if abs(d) < 1e-9:
                continue
            w1 = ((X - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (Y - a[1])) / d
            w2 = ((b[0] - a[0]) * (Y - a[1]) - (X - a[0]) * (b[1] - a[1])) / d
            w0 = 1 - w1 - w2
            ok = np.minimum(np.minimum(w0, w1), w2) > -.02
            sub = self.which[y0:y1, x0:x1]
            sub[ok] = i
            self.bary[y0:y1, x0:x1][ok] = np.stack([w0, w1, w2], -1)[ok]
        self.on = self.which >= 0
        self.near = ndimage.distance_transform_edt(~self.on, return_distances=False, return_indices=True)

    def sample(self, values):
        """Per-vertex values to pixels that are on the body, as a flat list."""
        t = self.tri[self.which[self.on]]
        w = self.bary[self.on]
        v = np.asarray(values, float)
        return np.einsum("nk,nk...->n...", w, v[t]) if v.ndim > 1 else (v[t] * w).sum(1)

    def image(self, flat):
        """Flat list back to a picture, with edges bled outward. Row 0 is the top, as image files want."""
        out = np.zeros((self.size, self.size) + flat.shape[1:], np.float32)
        out[self.on] = flat
        out = out[self.near[0], self.near[1]]
        return out[::-1]
