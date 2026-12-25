"""Simulates a camp fire in three dimensions and paints it into a looping strip of pictures.
Run:  python fire_sim.py OUT.png [--quick]
Needs numpy, scipy, numba and pillow. About 15 minutes on four cores; --quick is a small test.

Grey values only: red = heat seen through the whole flame, green = the bright thin edges, blue = soft glow round it.
The colours are chosen in flame.gdshader, so the same pictures work by day and by night.
"""
import sys

import numpy as np
from numba import njit, prange
from PIL import Image
from scipy.fft import dctn, idctn
from scipy.ndimage import gaussian_filter, zoom

OUT = sys.argv[1]
QUICK = "--quick" in sys.argv
NX, NY, NZ = (64, 112, 64) if QUICK else (112, 192, 112)      # width, height, depth
FRAMES, STEPS_PER_FRAME, WARM, FADE = 64, 3, 170, 16
CELL_W, CELL_H = 256, 384
K = NX / 112.0                                                 # everything is tuned at 112 cells
rng = np.random.default_rng(11)


@njit(parallel=True, fastmath=True, cache=False)
def advect(q, u, v, w, dt, out):
    ny, nz, nx = q.shape
    for j in prange(ny):
        for k in range(nz):
            for i in range(nx):
                x = min(max(i - dt * u[j, k, i], 0.0), nx - 1.001)
                y = min(max(j - dt * v[j, k, i], 0.0), ny - 1.001)
                z = min(max(k - dt * w[j, k, i], 0.0), nz - 1.001)
                a, b, c = int(x), int(y), int(z)
                fx, fy, fz = x - a, y - b, z - c
                out[j, k, i] = ((q[b, c, a] * (1 - fx) + q[b, c, a + 1] * fx) * (1 - fz) + (q[b, c + 1, a] * (1 - fx) + q[b, c + 1, a + 1] * fx) * fz) * (1 - fy) \
                    + ((q[b + 1, c, a] * (1 - fx) + q[b + 1, c, a + 1] * fx) * (1 - fz) + (q[b + 1, c + 1, a] * (1 - fx) + q[b + 1, c + 1, a + 1] * fx) * fz) * fy


@njit(parallel=True, fastmath=True, cache=False)
def sharpen(q, back, prev, u, v, w, dt, out):
    """Takes back half of the blur that moving the field caused, without overshooting."""
    ny, nz, nx = q.shape
    for j in prange(ny):
        for k in range(nz):
            for i in range(nx):
                e = out[j, k, i] + 0.5 * (prev[j, k, i] - back[j, k, i])
                x = min(max(i - dt * u[j, k, i], 0.0), nx - 1.001)
                y = min(max(j - dt * v[j, k, i], 0.0), ny - 1.001)
                z = min(max(k - dt * w[j, k, i], 0.0), nz - 1.001)
                a, b, c = int(x), int(y), int(z)
                lo, hi = 1e9, -1e9
                for p in range(2):
                    for r in range(2):
                        for s in range(2):
                            t = prev[b + p, c + r, a + s]
                            lo, hi = min(lo, t), max(hi, t)
                q[j, k, i] = min(max(e, lo), hi)


def move(q, u, v, w, dt):
    a, b, r = np.empty_like(q), np.empty_like(q), np.empty_like(q)
    advect(q, u, v, w, dt, a)
    advect(a, u, v, w, -dt, b)
    sharpen(r, b, q, u, v, w, dt, a)
    return r


def grad(p):
    return np.gradient(p, axis=2), np.gradient(p, axis=0), np.gradient(p, axis=1)


shape = (NY, NZ, NX)
u, v, w, heat, fuel = (np.zeros(shape, np.float32) for _ in range(5))
Y, Z, X = np.mgrid[0:NY, 0:NZ, 0:NX].astype(np.float32)
lap = sum(np.reshape(2 * np.cos(np.pi * np.arange(n) / n) - 2, s) for n, s in ((NY, (-1, 1, 1)), (NZ, (1, -1, 1)), (NX, (1, 1, -1)))).astype(np.float32)
lap[0, 0, 0] = 1

# Fuel burns where the logs cross: a handful of tongues, each breathing at its own pace.
n = 9
ang = np.arange(n) * 2.4
rad = 29 * K * np.sqrt((np.arange(n) + 0.3) / n)
sx, sz = NX / 2 + np.cos(ang) * rad, NZ / 2 + np.sin(ang) * rad
size, power = rng.uniform(4.5, 7.5, n) * K, rng.uniform(0.7, 1.1, n) * np.linspace(1.15, 0.7, n)
speed, phase = rng.uniform(0.09, 0.24, n), rng.uniform(0, 6.28, n)
edge = np.clip(np.minimum(np.minimum(X, NX - 1 - X), np.minimum(Z, NZ - 1 - Z)) / (7 * K), 0, 1)
# A steady draught: air rushes in at the foot and up. It draws the flames out into tongues; in still air they would roll
# into mushrooms.
dx, dz = X - (NX - 1) / 2, Z - (NZ - 1) / 2
draught = np.exp(-(dx ** 2 + dz ** 2) / (40 * K) ** 2)
rising = 2.75 * K * draught * np.clip(0.38 + Y / (48 * K), 0, 1.9)
inward = 0.012 * draught * np.clip(Y / (18 * K), 0, 1) * np.clip(2.2 - Y / (75 * K), 0, 1)


def whirls(size, seed):
    """A field of eddies that flows without piling up anywhere, and repeats from top to bottom."""
    q = np.random.default_rng(seed)
    pot = [gaussian_filter(q.normal(size=shape).astype(np.float32), size * K, mode="wrap") for _ in range(3)]
    d = lambda p, ax: (np.roll(p, -1, ax) - np.roll(p, 1, ax)) / 2
    c = [d(pot[2], 0) - d(pot[1], 1), d(pot[0], 1) - d(pot[2], 2), d(pot[1], 2) - d(pot[0], 0)]
    k = np.sqrt(sum((i ** 2).mean() for i in c))
    return [i / k for i in c]


big, small = whirls(9.0, 5), whirls(3.8, 6)
lid = np.clip((NY - 1 - Y) / (14 * K), 0, 1)


def source(s):
    f = np.zeros(shape, np.float32)
    b = int(16 * K)
    for i in range(n):
        breath = np.clip(0.72 + 0.5 * np.sin(s * speed[i] + phase[i]) + 0.22 * np.sin(s * speed[i] * 2.7 + phase[i] * 2), 0.05, 1.4)
        cx, cz = sx[i] + 2.5 * K * np.sin(s * 0.03 + phase[i]), sz[i] + 2.5 * K * np.cos(s * 0.026 + phase[i])
        f[:b] += power[i] * breath * np.exp(-((X[:b] - cx) ** 2 + (Z[:b] - cz) ** 2) / size[i] ** 2 - ((Y[:b] - 5 * K) / (4 * K)) ** 2)
    return np.clip(f, 0, 1.3)


shots = []
total = WARM + (FRAMES + FADE) * STEPS_PER_FRAME
for s in range(total):
    f = source(s)
    heat = np.maximum(heat, f)
    v += K * (heat * 0.045 + 0.02 * f)
    # Curl the edges: whirls that the grid blurs away are pushed back in.
    dudx, dudy, dudz = grad(u); dvdx, dvdy, dvdz = grad(v); dwdx, dwdy, dwdz = grad(w)
    ox, oy, oz = dwdy - dvdz, dudz - dwdx, dvdx - dudy
    om = np.sqrt(ox * ox + oy * oy + oz * oz)
    gx, gy, gz = grad(om)
    m = np.sqrt(gx * gx + gy * gy + gz * gz) + 1e-4
    gx, gy, gz = gx / m, gy / m, gz / m
    eps = 0.15
    u += eps * (gy * oz - gz * oy); v += eps * (gz * ox - gx * oz); w += eps * (gx * oy - gy * ox)
    # Keep the air from piling up; hot fuel swells a little.
    # (Each speed lives on the far face of its cell, so the pressure step is exact and nothing can ripple.)
    u[:, :, -1] = v[-1] = w[:, -1] = 0
    div = np.diff(u, axis=2, prepend=0) + np.diff(v, axis=0, prepend=0) + np.diff(w, axis=1, prepend=0) - 0.02 * f
    p = idctn(dctn(div, workers=4) / lap, workers=4).astype(np.float32)
    u[:, :, :-1] -= np.diff(p, axis=2); v[:-1] -= np.diff(p, axis=0); w[:, :-1] -= np.diff(p, axis=1)
    # Gusts bend the whole fire this way and that, more the higher up.
    high = np.clip(Y / (110 * K), 0, 1.3)
    sway = K * high * (0.7 * np.sin(Y * 0.045 / K - s * 0.13) + 0.45 * np.sin(s * 0.047 + 1))
    a, b = int(s * 1.5 * K), int(s * 2.3 * K)
    e1, e2 = K * (0.35 + 1.05 * high) * 1.15, K * (0.30 + 0.8 * high) * 0.75
    eddy = [np.roll(p, a, 0) * e1 + np.roll(q, b, 0) * e2 for p, q in zip(big, small)]
    tu, tv, tw = u + eddy[0] + sway - inward * dx, v + rising + eddy[1] * 0.6, w + eddy[2] - inward * dz
    damp = 0.993 * edge * lid
    un, vn, wn = (np.empty_like(u) for _ in range(3))
    for q, r in ((u, un), (v, vn), (w, wn)):
        advect(q, tu, tv, tw, 1.0, r)
        r *= damp
    heat = move(heat, tu, tv, tw, 1.0)
    u, v, w = un, vn, wn
    # Burn down: slow while hot, fast once cool, so tongues end in a point instead of fading.
    heat = np.clip(heat - (0.0128 + 0.0270 * (1 - np.clip(heat, 0, 1)) ** 1.5), 0, 2).astype(np.float32) * edge
    if s >= WARM and (s - WARM) % STEPS_PER_FRAME == 0:
        shots.append(heat.astype(np.float16))
    if s % 30 == 0:
        print(s, total, "heat top", float((heat.max((1, 2)) > 0.1).nonzero()[0].max()) / NY, "speed", float(np.abs(v).max()), flush=True)

# --- Paint ---
frames = []
for h in shots:
    h = h.astype(np.float32)
    e = np.clip((h - 0.10) / 0.9, 0, 1)
    soft = np.clip(h * 9 - 0.7, 0, 1)
    # Walk through the flame from the front. Thin glowing gas, slightly opaque where it is hot.
    dens = soft * (0.10 + 0.55 * e) * 0.17 / K
    acc, through = np.zeros((NY, NX), np.float32), np.ones((NY, NX), np.float32)
    for k in range(NZ):
        a = 1 - np.exp(-dens[:, k])
        acc += through * a * (0.35 + 1.0 * e[:, k])
        through *= 1 - a
    g = np.sqrt(np.gradient(h, axis=0) ** 2 + np.gradient(h, axis=2) ** 2 + np.gradient(h, axis=1) ** 2)
    rim = (g * soft * (1 - e * 0.6)).sum(1) * 0.35
    frames.append(np.stack([acc, rim], -1)[::-1])
frames = np.array(frames)
for i in range(FADE):     # the end melts into what came before the start
    t = (i + 0.5) / FADE
    frames[i] = frames[i] * t + frames[FRAMES + i] * (1 - t)
frames = frames[:FRAMES]
print("max", frames.reshape(-1, 2).max(0), np.percentile(frames.reshape(-1, 2), 99, axis=0))
frames[..., 0] /= np.percentile(frames[..., 0], 99.7)
frames[..., 1] /= np.percentile(frames[..., 1], 99.7)
sheet = np.zeros((CELL_H * 8, CELL_W * 8, 3), np.uint8)
yy, xx = np.mgrid[0:CELL_H, 0:CELL_W]
guard = np.clip(np.minimum(np.minimum(xx, CELL_W - 1 - xx) / 8, np.minimum(yy, CELL_H - 1 - yy) / 8), 0, 1)
for i, fr in enumerate(frames):
    a = np.stack([zoom(fr[..., c], (CELL_H / NY, CELL_W / NX), order=3) for c in range(2)], -1)
    glow = gaussian_filter(a[..., 0], 16)
    out = np.clip(np.dstack([a[..., 0], a[..., 1], glow]), 0, 1) ** (1 / 2.0) * guard[..., None]
    sheet[i // 8 * CELL_H:(i // 8 + 1) * CELL_H, i % 8 * CELL_W:(i % 8 + 1) * CELL_W] = out * 255 + 0.5
Image.fromarray(sheet).save(OUT, optimize=True)
print("wrote", OUT)
