"""One bare right foot pressed into dust, as color with cover and as a normal map: python build_footprint.py <project folder>"""
import sys

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter

H, W = 512, 256
y, x = np.mgrid[0:H, 0:W].astype(float)
u, v = (x - W / 2) / (W / 2), (y - H / 2) / (H / 2)       # -1..1, toes at the top


def blob(cu, cv, ru, rv, turn=0.0):
    a, b = (u - cu), (v - cv) * 2
    c, s = np.cos(turn), np.sin(turn)
    return 1 - np.hypot((a * c + b * s) / ru, (-a * s + b * c) / (rv * 2))


sole = np.maximum.reduce([blob(-.02, .60, .40, .25), blob(.16, .18, .30, .40, .08), blob(-.02, -.22, .56, .24, .25)])
toes = np.maximum.reduce([blob(-.42, -.64, .20, .125), blob(-.08, -.70, .13, .09), blob(.16, -.65, .125, .08), blob(.37, -.57, .115, .075), blob(.55, -.46, .105, .07)])
deep = np.maximum(np.clip(sole * 5, 0, 1), np.clip(toes * 4, 0, 1))
rng = np.random.default_rng(3)
dust = gaussian_filter(rng.standard_normal((H, W)), 3)
dust /= dust.std()
deep = gaussian_filter(deep, 5)
rim = np.clip(gaussian_filter(deep, 13) - deep, 0, 1)
h = -deep * 26 + rim * 20 + dust * 0.9 * (0.3 + deep)
gy, gx = np.gradient(h)
n = np.stack([-gx, gy, np.ones_like(h) * 1.6], -1)
n /= np.linalg.norm(n, axis=-1, keepdims=True)
alpha = np.clip(deep * 0.85 + rim * 1.2, 0, 1) * np.clip((1 - np.maximum(abs(u), abs(v))) * 8, 0, 1)
shade = np.where(deep > rim, 0.20, 0.42)[..., None] * np.array([1.0, 0.80, 0.60]) + dust[..., None] * 0.012
out = sys.argv[1] + "/assets/textures/look/"
Image.fromarray((np.clip(np.concatenate([shade, alpha[..., None]], -1), 0, 1) * 255).astype(np.uint8)).save(out + "footprint.png")
Image.fromarray(((n * .5 + .5) * 255).astype(np.uint8)).save(out + "footprint_normal.png")
