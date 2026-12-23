"""Generates every fight sound from noise and sine waves: no recordings, no licences.
Uses Blender's Python only because it ships with numpy. Run from the project folder:
  "C:/Program Files/Blender Foundation/Blender 5.3/blender.exe" -b --factory-startup --python tools/audio/build_fight_sounds.py
"""
import os
import wave

import numpy as np

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "assets", "audio", "fight")
SR = 32000
rng = np.random.default_rng(12)


def T(s):
    return np.arange(int(s * SR)) / SR


def noise(s, lo, hi):
    n = int(s * SR)
    f = np.maximum(np.fft.rfftfreq(n, 1 / SR), 1.0)
    a = np.fft.irfft(np.fft.rfft(rng.normal(size=n)) * (f / lo) ** 2 / (1 + (f / lo) ** 2) / (1 + (f / hi) ** 4), n)
    return a / a.std()


def tone(s, f0, f1, fall=6.0):
    """A sine sliding from f0 to f1."""
    t = T(s)
    return np.sin(2 * np.pi * np.cumsum(f1 + (f0 - f1) * np.exp(-t * fall)) / SR)


def decay(s, k, attack=0.002):
    t = T(s)
    return np.exp(-t * k) * np.minimum(t / attack, 1)


def bump(s, at, wide):
    t = T(s)
    return np.exp(-((t - at) / wide) ** 2)


def save(name, a, peak):
    a = np.tanh(a / np.abs(a).max() * 1.6)          # a touch of saturation: dense, not clipped
    a = a / np.abs(a).max() * peak
    k = int(0.012 * SR)
    a[-k:] *= np.linspace(1, 0, k)
    with wave.open(os.path.join(OUT, name + ".wav"), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((a * 32767).astype("<i2").tobytes())
    f = np.fft.rfftfreq(len(a), 1 / SR)
    p = np.abs(np.fft.rfft(a)) ** 2
    print("%-12s %.2f s  loudest at %.3f s  rms %.3f  centre %5.0f Hz" % (name, len(a) / SR, np.abs(a).argmax() / SR, a.std(), (f * p).sum() / p.sum()))


def voice(s, pitch, rough, peaks):
    """A throat: many harmonics of a wobbling pitch, shaped by a few resonances."""
    t = T(s)
    f = np.interp(t / s, np.linspace(0, 1, len(pitch)), pitch) * (1 + 0.03 * noise(s, 4, 18))
    ph = 2 * np.pi * np.cumsum(f) / SR
    a = np.zeros_like(t)
    for k in range(1, 28):
        fk = f.mean() * k
        g = sum(v / (1 + ((fk - c) / w) ** 2) for c, w, v in peaks)
        a += np.sin(ph * k + rng.uniform(0, 6)) * g / k ** 0.4
    a = a / a.std() * (1 + rough * np.sin(ph * 0.5))
    return a + noise(s, 200, 1200) * 0.25


for i in range(3):   # blade through air
    s = 0.2
    save("swing%d" % (i + 1), noise(s, 700, 2600 + 300 * i) * bump(s, 0.055, 0.035) + noise(s, 2500, 6000) * bump(s, 0.05, 0.02) * 0.35, 0.5)
s = 0.4
save("swing_club", noise(s, 90, 480) * bump(s, 0.1, 0.07) + noise(s, 500, 1300) * bump(s, 0.09, 0.045) * 0.4, 0.75)
for i in range(3):   # blade on hide
    s = 0.22
    save("hit%d" % (i + 1), tone(s, 210 - 15 * i, 70, 22) * decay(s, 20) * 1.5 + noise(s, 500, 2400) * decay(s, 55) * 0.7 + noise(s, 150, 700) * decay(s, 28) * 0.4, 0.75)
s = 0.4
save("hit_heavy", tone(s, 170, 48, 14) * decay(s, 10) * 1.8 + noise(s, 350, 1900) * decay(s, 34) * 0.8 + noise(s, 80, 400) * decay(s, 13) * 0.5, 0.9)
s = 0.3              # club on a raised blade: dull, short clank
clank = sum(np.sin(2 * np.pi * f * T(s) + f) * decay(s, k) * v for f, k, v in ((410, 24, 1), (983, 30, 0.7), (1627, 38, 0.5), (2741, 50, 0.3)))
save("block", clank + tone(s, 160, 70, 20) * decay(s, 20) * 1.4 + noise(s, 700, 3000) * decay(s, 70) * 0.5, 0.75)
s = 0.95             # perfect guard: a clear ring, unmistakably different from the dull block
ring = sum(np.sin(2 * np.pi * f * T(s) + f) * decay(s, k) * v for f, k, v in ((1174, 4.5, 1), (1181, 5, 0.6), (2349, 6, 0.55), (3520, 8, 0.4), (5190, 12, 0.22)))
save("perfect", ring + noise(s, 1800, 7000) * decay(s, 60) * 0.5 + tone(s, 200, 80, 20) * decay(s, 18), 0.75)
s = 0.55             # guard broken
save("break", noise(s, 300, 1800) * decay(s, 22) + sum(np.sin(2 * np.pi * f * T(s)) * decay(s, 14) * 0.6 for f in (331, 467, 702)) + np.roll(noise(s, 900, 4000) * decay(s, 40), int(0.07 * SR)) * 0.5, 0.8)
s = 0.32
save("hurt", tone(s, 150, 55, 18) * decay(s, 14) * 1.7 + noise(s, 200, 1000) * decay(s, 22) * 0.6, 0.85)
s = 0.4              # cloth and dust
save("roll", noise(s, 250, 1500) * (bump(s, 0.09, 0.06) + 0.7 * bump(s, 0.24, 0.06)) + noise(s, 60, 250) * bump(s, 0.2, 0.06) * 0.6, 0.45)
s = 0.75
save("fatal", tone(s, 190, 36, 9) * decay(s, 5.5) * 2 + noise(s, 250, 2600) * decay(s, 20) + noise(s, 50, 300) * decay(s, 8) * 0.6, 0.95)
s = 0.8              # a body meets the ground, twice
fall = tone(s, 110, 42, 14) * decay(s, 12) * 1.5 + noise(s, 100, 700) * decay(s, 18) * 0.6
save("fall", fall + np.concatenate([np.zeros(int(0.2 * SR)), fall[:-int(0.2 * SR)]]) * 0.55, 0.8)

for i in range(2):   # orange warning: a short grunt
    s = 0.42
    save("grunt%d" % (i + 1), voice(s, [62, 84 + 8 * i, 58], 0.7, ((260, 120, 1), (620, 160, 0.5))) * np.sin(np.pi * T(s) / s) ** 0.7, 0.6)
s = 0.75             # red warning: a long rising roar, clearly another sound
save("roar", voice(s, [80, 135, 165, 110], 0.9, ((420, 180, 1), (950, 260, 0.8), (1900, 500, 0.35))) * np.minimum(T(s) * 9, 1) * np.minimum((s - T(s)) * 7, 1), 0.85)
s = 0.95             # out of breath, on its knees
save("groan", voice(s, [104, 88, 66, 50], 0.5, ((240, 110, 1), (560, 150, 0.35))) * np.sin(np.pi * T(s) / s) ** 0.8, 0.6)
s = 0.7              # club on earth
dirt = np.zeros(int(s * SR))
for _ in range(26):
    i, L = int(rng.uniform(0.04, 0.4) * SR), int(rng.uniform(0.004, 0.02) * SR)
    dirt[i:i + L] += rng.normal(size=L) * np.exp(-np.arange(L) / L * 5) * rng.uniform(0.1, 0.5)
save("slam", tone(s, 120, 34, 11) * decay(s, 7) * 2 + noise(s, 60, 420) * decay(s, 12) + dirt, 0.95)
for i in range(3):
    s = 0.26
    save("thud%d" % (i + 1), tone(s, 88 - 6 * i, 40, 20) * decay(s, 17) * 1.5 + noise(s, 90, 420) * decay(s, 26) * 0.5, 0.6)
print("FIGHT SOUNDS OK")
