"""Generates every sound of the first valley from noise and sine waves: no recordings, no licences.
Uses Blender's Python only because it ships with numpy. Run from the project folder:
  "C:/Program Files/Blender Foundation/Blender 5.3/blender.exe" -b --factory-startup --python tools/audio/build_valley_sounds.py
"""
import os
import wave

import numpy as np

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "assets", "audio", "first_valley")
SR = 22050
rng = np.random.default_rng(4)


def save(name, a, peak):
    a = a / np.abs(a).max() * peak
    with wave.open(os.path.join(OUT, name + ".wav"), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((a * 32767).astype("<i2").tobytes())


def noise(seconds, shape):
    """Noise with a given spectrum. Made in the frequency domain, so it loops without a click."""
    n = int(seconds * SR)
    f = np.fft.rfftfreq(n, 1 / SR)
    s = np.fft.rfft(rng.normal(size=n)) * shape(np.maximum(f, 1.0))
    a = np.fft.irfft(s, n)
    return a / a.std()


def band(lo, hi, slope=1.0):
    return lambda f: (f / lo) ** 2 / (1 + (f / lo) ** 2) / (1 + (f / hi) ** 2) ** slope


def swell(seconds, parts):
    """Slow loudness changes that also loop."""
    t = np.arange(int(seconds * SR)) / SR / seconds * 2 * np.pi
    return sum(a * np.sin(t * k + p) for k, a, p in parts)


def drops(seconds, count, lo, hi, length, gain):
    """Short sine blips: bubbles in water, crackle in fire."""
    n = int(seconds * SR)
    out = np.zeros(n)
    for _ in range(count):
        L = int(length * rng.uniform(0.5, 1.5) * SR)
        t = np.arange(L) / SR
        f = rng.uniform(lo, hi)
        s = np.sin(2 * np.pi * (f * t + f * 2.5 * t ** 2)) * np.exp(-t / (L / SR) * 5) * np.minimum(t * 900, 1)
        i = rng.integers(n)
        out[(i + np.arange(L)) % n] += s * rng.uniform(0.2, 1) ** 2 * gain
    return out


s = 14.0
low, high = noise(s, band(60, 260)), noise(s, band(300, 900, 1.5))
g = 0.6 + swell(s, [(1, 0.18, 0), (3, 0.14, 1), (5, 0.08, 2)])
save("wind", low * g + high * np.clip(g, 0, None) ** 2 * 0.5, 0.7)

s = 9.0
save("stream", noise(s, band(350, 1500)) * (0.8 + swell(s, [(7, 0.08, 0), (13, 0.06, 1)])) + drops(s, 900, 380, 1500, 0.05, 1.7), 0.7)

s = 7.0
crackle = np.zeros(int(s * SR))
for _ in range(130):
    i, L = rng.integers(len(crackle)), rng.integers(30, 260)
    crackle[(i + np.arange(L)) % len(crackle)] += rng.normal(size=L) * np.exp(-np.arange(L) / L * 6) * rng.uniform(0.3, 1) ** 3 * 14
save("fire", noise(s, band(50, 320)) * 0.7 + crackle, 0.7)

# Small birds: short falling or rising whistles in phrases, with silence in between.
s = 26.0
b = np.zeros(int(s * SR))
for _ in range(15):
    at, base, vol = rng.uniform(0, s - 2), rng.uniform(2600, 4600), rng.uniform(0.15, 1) ** 1.5
    kind = rng.integers(3)
    for k in range(rng.integers(3, 8)):
        L = rng.uniform(0.05, 0.11)
        t = np.arange(int(L * SR)) / SR
        bend = (-9000, 7000, 0)[kind] * (1 + 0.1 * k)
        f = base * (1 + 0.05 * (k % 2)) + bend * t + 160 * np.sin(2 * np.pi * 38 * t)
        a = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.sin(np.pi * t / L) ** 2
        i = int((at + k * (0.13 + 0.03 * kind)) * SR)
        b[i:i + len(a)] += a * vol
echo = np.zeros_like(b)
for d, v in ((0.09, 0.25), (0.17, 0.16), (0.29, 0.1)):
    echo += np.roll(b, int(d * SR)) * v
save("birds", b + echo, 0.6)

s = 2.4166  # one full push and pull of the grinder: sin(2.6 t)
t = np.arange(int(s * SR)) / SR
save("grind", noise(s, band(500, 2600)) * (0.12 + np.abs(np.cos(2 * np.pi * t / s)) ** 1.6), 0.6)

for i in range(4):
    t = np.arange(int(0.17 * SR)) / SR
    a = noise(0.17, band(90, 420)) * np.exp(-t * 34) + noise(0.17, band(900, 3000)) * np.exp(-t * 26) * 0.22 * np.minimum(t * 60, 1)
    save("step%d" % (i + 1), a * np.minimum(t * 400, 1), 0.7)
for i in range(3):
    t = np.arange(int(0.42 * SR)) / SR
    a = noise(0.42, band(400, 2200)) * np.exp(-t * 12) * np.minimum(t * 50, 1) + drops(0.42, 16, 420, 1400, 0.05, 1.5) * np.exp(-t * 5)
    save("splash%d" % (i + 1), a, 0.7)
print("SOUNDS OK")
