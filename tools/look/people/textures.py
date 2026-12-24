"""Pictures that all people share: weaves, leather, wood, clay, hair, eyes.

  python textures.py POLYHAVEN_WEAVES_DIR BROWN_LEATHER_DIR OUT_DIR
Weaves and leather are Poly Haven (CC0), turned to grey so each garment can have its own dye. The rest is painted here.
"""
import os
import sys

import numpy as np
from PIL import Image, ImageFilter
from scipy import ndimage

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hair

weaves, leather, out = sys.argv[1:4]
os.makedirs(out, exist_ok=True)
rng = np.random.default_rng(3)


def grey(src, dst, size, gain=1.0, flat=0.0):
    a = np.asarray(Image.open(src).convert("RGB").resize((size, size), Image.LANCZOS), np.float32) / 255
    a = (a ** 2.2 @ [.3, .55, .15]).astype(np.float32)
    if flat:                                    # take out the large pattern, keep the threads
        a = a / ndimage.gaussian_filter(a, flat, mode="wrap")
    a = a / a.mean() * .5
    a = .5 + (a - .5) * gain
    Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8)).save(f"{out}/{dst}.jpg", quality=88)


def normal(src, dst, size):
    Image.open(src).convert("RGB").resize((size, size), Image.LANCZOS).save(f"{out}/{dst}.jpg", quality=90)


grey(f"{weaves}/caban_diff.jpg", "felt_shade", 1024, 1.3)
normal(f"{weaves}/caban_nor_gl.jpg", "felt_normal", 1024)
grey(f"{weaves}/hessian_230_ao.jpg", "weave_shade", 1024, .9, 40)
normal(f"{weaves}/hessian_230_nor_gl.jpg", "weave_normal", 1024)
d = next(os.path.join(r, f) for r, _, fs in os.walk(leather) for f in fs if "diff" in f)
n = next(os.path.join(r, f) for r, _, fs in os.walk(leather) for f in fs if "nor_gl" in f)
grey(d, "leather_shade", 512, 1.2)
normal(n, "leather_normal", 512)


def fractal(shape, seed, stretch=(1, 1), beta=1.6):
    r = np.random.default_rng(seed)
    f = np.fft.fft2(r.normal(size=shape))
    ky, kx = np.meshgrid(np.fft.fftfreq(shape[0]) * shape[0] * stretch[0], np.fft.fftfreq(shape[1]) * shape[1] * stretch[1], indexing="ij")
    k = np.hypot(kx, ky)
    k[0, 0] = 1e9
    a = np.fft.ifft2(f / k ** beta).real
    return (a - a.mean()) / a.std()


def pair(h, shade, name, strength):
    gx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * strength
    gy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * strength
    q = np.stack([-gx, gy, np.ones_like(gx)], -1)
    q /= np.linalg.norm(q, axis=2, keepdims=True)
    Image.fromarray(((q * .5 + .5) * 255).astype(np.uint8)).save(f"{out}/{name}_normal.jpg", quality=90)
    Image.fromarray((np.clip(shade, 0, 1) * 255).astype(np.uint8)).save(f"{out}/{name}_shade.jpg", quality=88)


# peeled branch: long grain along v, a few cracks
g = fractal((512, 512), 1, (6, .7), 1.15)
b = fractal((512, 512), 2, (1, 1), 1.8)
crack = np.clip(np.abs(fractal((512, 512), 4, (9, .6), 1.3)) * 6, 0, 1)
pair(g * .5 + crack * .7, .5 + .11 * g + .07 * b - .20 * (1 - crack), "wood", 1.1)
# fired clay: finger marks around the pot, grit
f = fractal((512, 512), 5, (1, 1), 1.0)
r = fractal((512, 512), 6, (.5, 9), 1.6)
fire = fractal((512, 512), 7, (1, 1), 2.0)
grit = (fractal((512, 512), 8, (1, 1), .2) > 2.4) * 1.0
pair(f * .35 + r * .5 + grit * .5, .5 + .05 * f + .05 * r + .12 * fire + .15 * grit, "clay", .55)
hair.atlas(f"{out}/hair_strands.png")
hair.dense(f"{out}/hair_dense.jpg")
hair.volume(f"{out}/hair_volume.png")


def eye(name, iris, rim, white=(.56, .49, .42), old=0.0, S=512):
    """Seen from the front; the picture spans 92 degrees each way from the middle."""
    y, x = np.meshgrid((np.arange(S) + .5) / S * 2 - 1, (np.arange(S) + .5) / S * 2 - 1, indexing="ij")
    R = np.hypot(x, y) / .92 * 92                 # degrees from the middle
    a = np.arctan2(y, x)
    r = np.random.default_rng(9)
    strands = np.zeros((S, S))
    for k in (23, 41, 67, 97):
        ph = r.random() * 6.28
        strands += np.sin(a * k + ph + 1.5 * np.sin(R * .35 + ph)) * 23 / k ** 1.0
    strands /= strands.std()
    I, P = 28.5, 10.5
    t = np.clip((R - P) / (I - P), 0, 1)
    c = np.array(iris)[None, None] * (1 + .30 * strands * np.sin(np.pi * t))[..., None] * (1.35 - .55 * t)[..., None]
    glow = np.exp(-((t - .18) / .16) ** 2)[..., None]
    c = c * (1 + .5 * glow)
    c = c * (1 - .85 * np.clip((t - .80) / .20, 0, 1) ** 1.5)[..., None] + np.array(rim) * (np.clip((t - .80) / .20, 0, 1) ** 1.5)[..., None]
    if old:
        ring = np.exp(-((t - .93) / .07) ** 2)[..., None] * old
        c = c * (1 - ring) + np.array([.30, .31, .32]) * ring
    c = np.where((R < P)[..., None], .002, c)
    pe = np.clip((R - P) / 1.6, 0, 1)[..., None]
    c = c * pe + .002 * (1 - pe)
    w = np.array(white)[None, None] * np.ones((S, S, 1))
    vein = 1 - np.clip(np.abs(fractal((S, S), 12, (1, 1), 1.5)) * 9, 0, 1)
    far = np.clip((R - 38) / 40, 0, 1)
    w = w * (1 - (vein * .35 * far + .22 * far)[..., None] * np.array([.35, 1.0, 1.05]))
    w = w * (1 - .55 * np.clip((R - 52) / 30, 0, 1))[..., None]
    e = np.clip((R - (I - 1.2)) / 2.8, 0, 1)[..., None]
    c = c * (1 - e) + w * e
    c = np.where(c <= .0031308, c * 12.92, 1.055 * np.maximum(c, 1e-6) ** (1 / 2.4) - .055)
    Image.fromarray((np.clip(c, 0, 1) * 255).astype(np.uint8)).save(f"{out}/{name}.jpg", quality=92)


eye("eye_dark", (.055, .026, .012), (.008, .005, .004))
eye("eye_hazel", (.105, .062, .024), (.014, .010, .007), (.52, .45, .37))
eye("eye_old", (.075, .045, .028), (.02, .016, .014), (.50, .42, .33), .6)
