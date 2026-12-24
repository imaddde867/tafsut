"""Four puffs of smoke, each lit three times: from the right, from above and from the left (red, green, blue). Alpha is thickness.
Run:  python smoke_puffs.py OUT.png     Needs numpy, scipy and pillow.
"""
import sys

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter, zoom

N, OUT_PX = 128, 256
sheet = np.zeros((OUT_PX * 2, OUT_PX * 2, 4))
z, y, x = np.mgrid[-1:1:N * 1j, -1:1:N * 1j, -1:1:N * 1j]
for k in range(4):
    rng = np.random.default_rng(70 + k)
    n = np.zeros((N, N, N))
    for o in range(5):
        c = 4 * 2 ** o
        q = gaussian_filter(rng.normal(size=(c + 3,) * 3), 0.7)
        q = zoom(q, N / c, order=3 if o < 3 else 1)[:N, :N, :N]
        n += q / q.std() * 0.55 ** o
    n /= n.std()
    r = np.sqrt(x ** 2 + y ** 2 + z ** 2) + 0.16 * n
    d = np.clip((0.62 - r) / 0.42, 0, 1) ** 1.2 * np.clip(1 + 0.35 * n, 0.1, 2)
    d *= np.clip((0.98 - np.sqrt(x ** 2 + y ** 2)) / 0.2, 0, 1)
    step = 6.5 / N
    toward = {0: np.cumsum(d[:, :, ::-1], 2)[:, :, ::-1], 1: np.cumsum(d, 1), 2: np.cumsum(d, 2)}
    through = np.exp(-np.cumsum(d, 0) * step)
    a = 1 - through[-1]
    w = np.concatenate([np.ones((1, N, N)), through[:-1]]) * (1 - np.exp(-d * step))
    lit = np.stack([(w * np.exp(-toward[i] * step * 0.75)).sum(0) / np.maximum(a, 1e-3) for i in range(3)], -1)
    for i in range(3):       # carry the light out past the edge
        m = gaussian_filter(lit[..., i] * a, 6) / np.maximum(gaussian_filter(a, 6), 1e-3)
        lit[..., i] = np.where(a > 0.02, lit[..., i], m)
    img = np.dstack([np.clip(lit, 0, 1), a])
    img = np.stack([zoom(img[..., i], OUT_PX / N, order=1) for i in range(4)], -1)
    sheet[k // 2 * OUT_PX:(k // 2 + 1) * OUT_PX, k % 2 * OUT_PX:(k % 2 + 1) * OUT_PX] = img
Image.fromarray((np.clip(sheet, 0, 1) * 255).astype(np.uint8)).save(sys.argv[1], optimize=True)
