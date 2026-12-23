"""Builds the bodies of the hero and the Brute as separate rigid parts, posed in the game by
scripts/characters/body_rig.gd. Same flat look and helpers as the first valley. Run from the project folder:
  "C:/Program Files/Blender Foundation/Blender 5.3/blender.exe" -b --factory-startup --python tools/blender/build_characters.py
Optionally add  -- wanderer  or  -- giant.

Every part has its origin at its joint. Limbs hang down (-y) from it, everything faces -z.
The lengths here must match the exports of the two rigs (hero_body.gd, brute_body.gd).
"""
import math
import os
import sys

import bpy
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_first_valley as fv
from build_first_valley import Flat, hexc, kit, mix, rot

fv.kit.MODELS = MODELS = os.path.join(kit.ROOT, "assets", "models", "characters")
MATERIAL = "res://assets/materials/characters/body.tres"


def export(name):
    kit.export(name)
    with open(os.path.join(MODELS, name + ".glb.import"), "w", newline="\n") as fh:
        fh.write('[remap]\n\nimporter="scene"\nimporter_version=1\ntype="PackedScene"\n\n[deps]\n\n'
                 'source_file="res://assets/models/characters/%s.glb"\n\n[params]\n\nmeshes/generate_lods=false\n'
                 'meshes/ensure_tangents=false\n_subresources={\n"materials": {\n"body": {"use_external/enabled": true, '
                 '"use_external/fallback_path": "%s", "use_external/path": "%s"}\n}\n}\n' % (name, MATERIAL, MATERIAL))


def limb(name, pts, radii, color, sides=7, rng=None, extra=None):
    b = Flat()
    b.tube(pts, radii, sides, color, 0.05, rng)
    b.blob(pts[0], [radii[0] * 0.9] * 3, color, 1, 0.03)  # closes the joint when it bends
    b.blob(pts[-1], [radii[-1] * 1.12] * 3, color, 1, 0.03)
    if extra:
        extra(b)
    b.put(name, "body")


def lit(color, k=0.18):
    """A little lighter on top, darker below, so shapes read in shadow."""
    return lambda c, n: color * (1 - k + 2 * k * (0.5 + 0.5 * n[1]))


def build_wanderer():
    """The player: a traveller in a hooded cape. Deliberately nobody in particular."""
    rng = np.random.default_rng(5)
    SKIN, WOOL, CAPE, CAPE_D = hexc("#8d5638"), hexc("#e6d3b4"), hexc("#6a7573"), hexc("#434b4d")
    LEATHER, WRAP, INK = hexc("#5f3a2c"), hexc("#b99b78"), hexc("#23161f")

    b = Flat()  # hips and the skirt of the tunic
    b.lathe([(0.3, -0.31), (0.25, -0.15), (0.185, 0.03), (0.17, 0.12)][::1], 9, lit(WOOL), 0.05, rng, 0.8)
    b.lathe([(0.306, -0.315), (0.296, -0.265)], 9, CAPE_D, squash=0.82)
    b.lathe([(0.19, 0.03), (0.192, 0.1)], 9, LEATHER, squash=0.84)
    b.blob((0.15, -0.03, 0.08), (0.06, 0.08, 0.05), LEATHER, 1, 0.05)
    b.put("Hips", "body")

    b = Flat()  # origin at the waist
    b.lathe([(0.165, -0.02), (0.19, 0.16), (0.215, 0.32), (0.18, 0.43), (0.075, 0.49)], 9, lit(WOOL), 0.05, rng, 0.72)
    b.tube([(-0.17, 0.42, -0.1), (0.0, 0.2, -0.165), (0.16, 0.0, -0.12)], [0.022, 0.024, 0.022], 5, LEATHER)
    b.tube([(0, 0.44, 0), (0, 0.56, -0.005)], [0.06, 0.055], 7, SKIN)
    # shoulder part of the cape: a short collar all around, open at the throat
    a = np.linspace(-0.25 * math.pi, 1.25 * math.pi, 11)
    rows = [np.stack([np.cos(a) * r * 1.1, 0 * a + y - 0.03 * np.abs(np.cos(a)), np.sin(a) * r * 0.86], 1) for r, y in ((0.1, 0.55), (0.21, 0.485), (0.32, 0.31))]
    for i in range(2):
        for j in range(10):
            q = np.array([rows[i][j], rows[i][j + 1], rows[i + 1][j + 1], rows[i + 1][j]])
            c = CAPE * rng.uniform(0.94, 1.06)
            b.poly(q, c)
            b.poly(q[::-1], CAPE_D)
    b.put("Chest", "body")

    b = Flat()  # origin at the base of the skull
    b.blob((0, 0.13, -0.015), (0.105, 0.14, 0.12), SKIN, 1, 0.04)
    b.blob((0, 0.12, -0.122), (0.014, 0.026, 0.018), SKIN * 0.92, 1, 0)
    for x in (-0.042, 0.042):
        b.blob((x, 0.15, -0.115), (0.014, 0.012, 0.012), INK, 1, 0)
    b.poly([(-0.1, 0.1, -0.09), (0.1, 0.1, -0.09), (0.085, 0.0, -0.1), (-0.085, 0.0, -0.1)], CAPE_D)  # scarf at the chin
    # hood: rings leaning back, open at the face
    a = np.linspace(-0.2 * math.pi, 1.2 * math.pi, 10)
    prof = [(0.03, 0.335, 0.06), (0.1, 0.3, 0.03), (0.15, 0.2, 0.015), (0.155, 0.08, 0.02), (0.15, -0.06, 0.03)]
    rows = [np.stack([np.cos(a) * r, 0 * a + y, np.sin(a) * r * 1.0 + z], 1) for r, y, z in prof]
    for i in range(4):
        for j in range(9):
            q = np.array([rows[i][j], rows[i][j + 1], rows[i + 1][j + 1], rows[i + 1][j]])
            b.poly(q, CAPE * rng.uniform(0.93, 1.05))
            b.poly(q[::-1], CAPE_D * 0.8)
    top = rows[0]
    b.poly(top[::-1], CAPE)
    b.poly(top, CAPE_D)
    brow = [rows[1][0], rows[1][-1], rows[0][-1], rows[0][0]]
    b.poly(brow, CAPE)
    b.poly(brow[::-1], CAPE)
    b.put("Head", "body")

    for part, top_y, bot_y, r0, r1, sway in (("CapeTop", 0.0, -0.36, 0.25, 0.3, 0.0), ("CapeLow", 0.0, -0.36, 0.3, 0.36, 0.0)):
        b = Flat()
        a = np.linspace(0.02 * math.pi, 0.98 * math.pi, 9)
        r = [np.stack([np.cos(a) * w, 0 * a + y, np.sin(a) * w * 0.66 + 0.0 + (0.018 * np.cos(a * 9) if k else 0)], 1) for k, (w, y) in enumerate(((r0, top_y), (r1, bot_y)))]
        for j in range(8):
            q = np.array([r[0][j], r[0][j + 1], r[1][j + 1], r[1][j]])
            b.poly(q, CAPE * (0.92 if j % 2 else 1.05))
            b.poly(q[::-1], CAPE_D)
            if part == "CapeLow":  # woven border
                e = np.array([mix(r[0][j], r[1][j], 0.84), mix(r[0][j + 1], r[1][j + 1], 0.84), r[1][j + 1], r[1][j]]) + [0, 0, 0.006]
                b.poly(e, WOOL * (1.0 if j % 2 else 0.8))
        b.put(part, "body")

    for s, side in ((-1, "L"), (1, "R")):
        limb("UpperArm" + side, [(0, 0.0, 0), (0, -0.14, 0), (0, -0.28, 0)], [0.056, 0.066, 0.06], lit(WOOL), rng=rng)
        limb("Forearm" + side, [(0, 0, 0), (0, -0.1, 0), (0, -0.25, 0)], [0.05, 0.05, 0.036], SKIN, rng=rng,
             extra=lambda b: (b.tube([(0, -0.1, 0), (0, -0.22, 0)], [0.055, 0.045], 7, LEATHER), b.blob((0, -0.285, -0.005), (0.04, 0.05, 0.045), SKIN, 1, 0.04)))
        limb("Thigh" + side, [(0, 0, 0), (0, -0.2, 0), (0, -0.42, 0)], [0.092, 0.082, 0.06], lit(WRAP * 0.75), rng=rng)
        limb("Shin" + side, [(0, 0, 0), (0, -0.14, 0.012), (0, -0.4, 0)], [0.062, 0.068, 0.042], WRAP, rng=rng,
             extra=lambda b: [b.tube([(0, y, 0.01), (0, y - 0.03, 0.01)], [0.074 - 0.07 * -y / 0.4 * 0.45, 0.072 - 0.07 * -y / 0.4 * 0.45], 7, LEATHER) for y in (-0.1, -0.21, -0.32)])
        b = Flat()  # origin at the ankle, sole at y = -0.07
        b.blob((0, -0.03, -0.05), (0.052, 0.045, 0.125), LEATHER, 1, 0.02)
        b.put("Foot" + side, "body")

    # Short curved sword; the hand is at the origin, the blade points to -z.
    b = Flat()
    b.tube([(0, 0, 0.11), (0, 0, -0.07)], [0.02, 0.018], 6, LEATHER)
    b.blob((0, 0, 0.125), (0.03, 0.03, 0.025), hexc("#caa24c"), 1, 0)
    b.box((0, 0, -0.08), (0.035, 0.13, 0.03), hexc("#caa24c"))
    STEEL = hexc("#dfe0e6")
    z = np.linspace(-0.09, -0.82, 6)
    up = 0.05 * ((z + 0.09) / 0.73) ** 2
    w = np.array([0.028, 0.03, 0.033, 0.036, 0.032, 0.002])
    for i in range(5):
        for s in (-1, 1):
            e0, e1 = (0, up[i] - w[i], z[i]), (0, up[i + 1] - w[i + 1], z[i + 1])
            m0, m1 = (s * 0.011, up[i] + 0.004, z[i]), (s * 0.009 * (i < 4), up[i + 1] + 0.004, z[i + 1])
            t0, t1 = (0, up[i] + w[i], z[i]), (0, up[i + 1] + w[i + 1], z[i + 1])
            for q, c in (([e0, e1, m1, m0], STEEL), ([m0, m1, t1, t0], STEEL * 0.72)):
                b.poly(q if s < 0 else q[::-1], c)
    b.put("Weapon", "body")
    export("wanderer")


def build_giant():
    """The Brute: big shoulders, small low head, ram horns, a shaggy mantle, a root for a club."""
    rng = np.random.default_rng(9)
    HIDE, HIDE_D, FUR, FUR_L = hexc("#94705f"), hexc("#5d4448"), hexc("#5a4148"), hexc("#8d6654")
    HORN, HORN_D, CLOTH, ROPE = hexc("#e8d3ac"), hexc("#a07f62"), hexc("#75604f"), hexc("#c9a067")
    skin = lit(HIDE, 0.25)

    def tufts(b, rings, count, length, c0, c1, spread=0.35):
        """Rows of flat hair locks hanging from ellipses (y, rx, rz, z offset)."""
        for k, (y, rx, rz, zo) in enumerate(rings):
            for j in range(count):
                a = 2 * math.pi * (j + 0.5 * (k % 2)) / count + rng.normal(0, 0.05)
                n = np.array([math.cos(a), 0, math.sin(a)])
                p = np.array([n[0] * rx, y, n[2] * rz + zo])
                t = np.array([-n[2], 0, n[0]]) * (2.6 * max(rx, rz) / count)
                L = length * rng.uniform(0.75, 1.25)
                tip = p + n * L * spread + np.array([0, -L, 0]) + t * rng.normal(0, 0.4)
                c = mix(c0, c1, rng.uniform(0, 1))
                out = p + n * 0.035 + [0, -L * 0.35, 0]
                for q in ([p - t, out, tip], [out, p + t, tip], [p - t, p + t, out]):
                    q = np.array(q)
                    if np.cross(q[1] - q[0], q[2] - q[0]) @ (n + [0, 0.3, 0]) < 0:
                        q = q[::-1]
                    b.poly(q, c * rng.uniform(0.9, 1.1))
                b.poly(np.array([p - t, p + t, tip]) - n * 0.004, c * 0.85)
                b.poly((np.array([p - t, p + t, tip]) - n * 0.004)[::-1], c * 0.85)

    b = Flat()
    b.blob((0, 0.03, 0), (0.33, 0.24, 0.26), skin, 2, 0.06, jitter=0.04, rng=rng)
    tufts(b, [(0.02, 0.3, 0.25, 0), (0.1, 0.32, 0.27, 0)], 13, 0.34, CLOTH, CLOTH * 0.7, 0.12)
    b.lathe([(0.335, 0.08), (0.345, 0.17)], 11, ROPE, squash=0.82)
    b.put("Hips", "body")

    b = Flat()  # origin at the waist
    b.blob((0, 0.14, -0.03), (0.34, 0.26, 0.29), skin, 2, 0.05, 2, jitter=0.04, rng=rng)      # belly
    b.blob((0, 0.42, 0.02), (0.44, 0.27, 0.3), skin, 2, 0.06, 4, jitter=0.04, rng=rng)        # chest
    for s in (-1, 1):
        b.blob((s * 0.17, 0.42, -0.2), (0.18, 0.12, 0.1), skin, 1, 0.05, 5)
    b.blob((0, 0.6, 0.1), (0.33, 0.2, 0.24), lit(FUR), 2, 0.1, 6)                          # hump
    tufts(b, [(0.5, 0.45, 0.31, 0.03), (0.6, 0.4, 0.28, 0.05), (0.7, 0.28, 0.22, 0.08), (0.78, 0.16, 0.14, 0.08), (0.83, 0.05, 0.05, 0.08)], 15, 0.26, FUR, FUR_L, 0.45)
    b.put("Chest", "body")

    b = Flat()  # origin at the neck; the head hangs forward
    b.blob((0, 0.08, -0.1), (0.15, 0.17, 0.17), skin, 2, 0.05, 3, jitter=0.04, rng=rng)
    b.blob((0, 0.0, -0.2), (0.115, 0.09, 0.1), lit(HIDE * 1.15, 0.2), 1, 0.05, 8)               # muzzle
    b.box((0, 0.145, -0.225), (0.24, 0.045, 0.08), HIDE_D)                                     # brow
    for s in (-1, 1):
        b.blob((s * 0.062, 0.1, -0.248), (0.024, 0.016, 0.018), hexc("#f3ecd2"), 1, 0)
        b.blob((s * 0.04, 0.02, -0.29), (0.015, 0.012, 0.012), HIDE_D * 0.4, 1, 0)
        b.tube([(s * 0.07, -0.03, -0.26), (s * 0.085, 0.045, -0.3)], [0.018, 0.004], 5, HORN)    # tusks
        # horns: out, back, down and forward again, like a ram
        t = np.linspace(0, 1, 9)
        ang = 0.5 + t * 4.3
        pts = np.stack([s * (0.1 + 0.27 * np.minimum(t * 2.2, 1) ** 0.8 + 0.05 * t), 0.12 + 0.165 * np.sin(ang), 0.02 - 0.17 * np.cos(ang) + 0.05], 1)
        rad = 0.066 * (1 - t) ** 0.7 + 0.006
        for i in range(8):
            b.tube([pts[i], pts[i + 1]], [rad[i] * 1.08, rad[i + 1]], 7, mix(HORN_D, HORN, (i % 2) * 0.55 + 0.45 * i / 8))
        b.poly([(s * 0.13, 0.08, -0.08), (s * 0.29, 0.02, -0.04), (s * 0.13, 0.0, -0.06)][::s], HIDE_D)
        b.poly([(s * 0.13, 0.08, -0.08), (s * 0.29, 0.02, -0.04), (s * 0.13, 0.0, -0.06)][::-s], HIDE_D)
    tufts(b, [(-0.02, 0.1, 0.08, -0.15)], 8, 0.24, FUR, FUR_L, 0.05)                           # beard
    tufts(b, [(0.2, 0.1, 0.12, -0.04), (0.24, 0.05, 0.06, -0.04)], 9, 0.12, FUR, FUR_L, 0.6)
    b.put("Head", "body")

    for s, side in ((-1, "L"), (1, "R")):
        limb("UpperArm" + side, [(0, 0.02, 0), (s * 0.02, -0.17, 0), (0, -0.4, 0)], [0.155, 0.145, 0.105], skin, 8, rng,
             lambda b: tufts(b, [(0.06, 0.13, 0.13, 0)], 9, 0.2, FUR, FUR_L, 0.35))
        limb("Forearm" + side, [(0, 0, 0), (0, -0.16, 0), (0, -0.38, 0)], [0.105, 0.125, 0.078], skin, 8, rng,
             lambda b: (b.tube([(0, -0.24, 0), (0, -0.35, 0)], [0.118, 0.1], 8, ROPE * 0.8), b.blob((0, -0.44, -0.01), (0.095, 0.1, 0.1), HIDE * 0.85, 1, 0.06)))
        limb("Thigh" + side, [(0, 0, 0), (0, -0.2, -0.01), (0, -0.43, 0)], [0.17, 0.16, 0.11], skin, 8, rng)
        limb("Shin" + side, [(0, 0, 0), (0, -0.14, 0.02), (0, -0.4, 0)], [0.112, 0.12, 0.08], skin, 8, rng,
             lambda b: tufts(b, [(-0.22, 0.09, 0.09, 0.01)], 9, 0.17, FUR, FUR_L, 0.25))
        b = Flat()  # origin at the ankle, sole at y = -0.08
        b.blob((0, -0.025, -0.07), (0.1, 0.06, 0.19), HIDE * 0.8, 1, 0.03)
        for k in (-1, 0, 1):
            b.blob((k * 0.06, -0.045, -0.235), (0.032, 0.03, 0.04), HIDE_D, 1, 0)
        b.put("Foot" + side, "body")

    # Club: a root with stones bound into the head. The hand is at the origin, it points to -z.
    BARK, STONE = hexc("#6b4632"), hexc("#a8958f")
    b = Flat()
    b.tube([(0, 0, 0.36), (0.01, 0, 0.0), (-0.01, 0.01, -0.35), (0.0, 0, -0.62), (0, 0, -0.86)], [0.045, 0.05, 0.07, 0.125, 0.09], 8, BARK, 0.12, rng)
    b.blob((0, 0, -0.86), (0.095, 0.095, 0.05), BARK * 1.4, 1, 0.05)
    b.blob((0, 0, 0.36), (0.06, 0.06, 0.05), BARK, 1, 0.05)
    for k in range(6):
        a = k * 2.4
        c = np.array([math.cos(a) * 0.115, math.sin(a) * 0.115, -0.5 - 0.055 * k])
        b.blob(c, (0.065, 0.065, 0.07), lit(STONE), 1, 0.2, k)
    for z in (-0.42, -0.45, -0.8):
        b.tube([(0, 0, z), (0, 0, z - 0.025)], [0.1 if z > -0.5 else 0.115, 0.1 if z > -0.5 else 0.115], 8, ROPE)
    b.put("Weapon", "body")
    export("giant")


for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)
ONLY = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
for part, fn in {"wanderer": build_wanderer, "giant": build_giant}.items():
    if part in ONLY or not ONLY:
        fn()
print("CHARACTERS OK")
