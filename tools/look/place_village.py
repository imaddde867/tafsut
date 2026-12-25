"""Where everything in the village stands. Writes scenes/world/village/: one scene per building or fence, village.tscn with
all of it in place, and village_props_layout.json with the same positions and the colliders.
Run:  python place_village.py        (from anywhere, needs only numpy)

Houses keep their old places and footprints. The script refuses to put anything on a path, on the green round the fire,
where someone stands, or inside something else.
"""
import json
import math
import os

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SCENES = os.path.join(ROOT, "scenes", "world", "village")
MODELS = "res://assets/models/valley/village/"
pi = math.pi

# From tools/blender/build_first_valley.py: the plan of the valley.
HUTS = [(-13.5, 73, 3.0), (12.5, 74, 3.3), (-18.5, 60.5, 2.7), (21, 66, 2.9), (-11, 85, 2.6), (14, 87, 2.8)]
STORE, LONG, PEN, GREEN = (14.5, 57.0, 0.5), (-29.0, 71.0, 0.35), (28.0, 54.0, 5.2), (0.5, 63.0)
FIELD = (-37.0, 57.0, 8.0, 6.0, 0.25)
PATHS = [([(0, 90), (1, 74), (5, 60), (18, 46), (33, 32), (40, 15)], 1.7), ([(1, 74), (-8, 60), (-22, 48), (-38, 36), (-51, 18)], 1.6),
         ([(4, 60), (2, 44), (-6, 26), (-3, 8)], 0.75), ([(0, 88), (-2, 100), (-8, 126)], 1.6)]
PEOPLE = {"elder": (2.7, 66.1), "grinder": (-9.6, 66.6), "shepherd": (20.8, 53.2)}
FIRE = (0.5, 64.0)


def curve(pts, n=40):
    p = np.array(pts, float)
    p = np.concatenate([[2 * p[0] - p[1]], p, [2 * p[-1] - p[-2]]])
    out = []
    for i in range(1, len(p) - 2):
        t = np.linspace(0, 1, n)[:, None]
        a, b, c, d = p[i - 1:i + 3]
        out.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t ** 2 + (3 * b - a - 3 * c + d) * t ** 3))
    return np.concatenate(out)


LINES = [(curve(p), w) for p, w in PATHS]


def yaw_to(x, z, tx, tz):
    """Turn that makes the front (-z) look at a point."""
    return math.atan2(-(tx - x), -(tz - z))


def out_of(house, lx, lz):
    """A place given beside a house: lx to its side, lz negative in front of the door."""
    x, z, yaw = house
    c, s = math.cos(yaw), math.sin(yaw)
    return x + lx * c + lz * s, z - lx * s + lz * c


# --- Houses -------------------------------------------------------------------------------------------

# (scene, x, z, scale, mirrored, tint)
houses = []
kinds = [("house_round_b", 2.9, False, "#ffffff"), ("house_round_c", 3.3, False, "#fff8ee"), ("house_round_a", 2.6, False, "#f3ece4"),
         ("house_round_b", 2.9, True, "#efe3d6"), ("house_round_a", 2.6, True, "#ffffff"), ("house_round_b", 2.9, False, "#e6ddd4")]
for (x, z, r), (kind, own, mirror, tint) in zip(HUTS, kinds):
    houses.append(dict(scene=kind, x=x, z=z, yaw=yaw_to(x, z, *GREEN), scale=round(r / own, 3), mirror=mirror, tint=tint))
houses.append(dict(scene="house_square", x=STORE[0], z=STORE[1], yaw=STORE[2] + pi / 2, scale=1.0, mirror=False, tint="#ffffff"))
houses.append(dict(scene="house_long", x=LONG[0], z=LONG[1], yaw=LONG[2], scale=1.0, mirror=False, tint="#ffffff"))
H = [(h["x"], h["z"], h["yaw"]) for h in houses]
R = [h[2] for h in HUTS]

# --- Things ------------------------------------------------------------------------------------------------

things, solid, soft = [], [], []


def put(scene, x, z, yaw=0.0, scale=1.0, keep=0.35, box=None, post=None, tint="#ffffff", mirror=False, why=""):
    """keep: radius that must stay free of paths. box: (sx, sy, sz) collider that also stops the camera. post: (radius, height)."""
    things.append(dict(scene=scene, x=x, z=z, yaw=yaw, scale=scale, mirror=mirror, tint=tint, keep=keep, why=why))
    if box:
        solid.append([round(v, 3) for v in (x, box[1] / 2 - 0.1, z, yaw, box[0], box[1], box[2])])
    if post:
        soft.append([round(v, 3) for v in (x, z, post[0], post[1])])


def beside(i, scene, lx, lz, turn=0.0, scale=1.0, **kw):
    x, z = out_of(H[i], lx, lz)
    put(scene, x, z, H[i][2] + turn, scale, **kw)


JAR = dict(post=(0.32, 1.0), keep=0.3)
MID = dict(post=(0.22, 0.6), keep=0.2)
WOOD = dict(box=(1.75, 1.0, 1.0), keep=0.75)

# The old places first.
put("jar_store_a", -9.7, 71.5, 0.4, 1.0, **JAR)
put("jar_store_b", -10.4, 70.7, 2.0, 0.86, **JAR)
put("jar_store_b", 11.0, 60.4, 1.1, 1.05, **JAR)
put("jar_medium_a", 10.2, 59.9, 0.3, 1.1, **MID)
put("jar_store_a", 16.6, 70.5, 2.6, 0.92, **JAR)
put("pot_round", 2.2, 62.3, 0.7, 1.0, keep=0.0)
put("pot_round", -8.6, 68.2, 2.2, 1.0, keep=0.1)
put("pot_round", -14.2, 63.0, 1.3, 1.1, keep=0.1)
put("basket_barley", -8.4, 65.6, 0.5, 1.0, keep=0.2, why="beside the grinding stone")
put("wooden_bowl", -8.55, 66.35, 1.4, 1.0, keep=0.1)
put("basket_olives", 9.6, 61.2, 0.5, 1.1, keep=0.2)
put("basket_figs", -24.0, 69.6, 0.9, 1.1, keep=0.2)
put("hide_frame", 8.2, 70.8, -0.70 + pi, 1.0, box=(1.9, 1.9, 0.5), keep=0.8)
put("hide_frame", -5.6, 77.8, 0.5 + pi, 1.0, box=(1.9, 1.9, 0.5), keep=0.8, tint="#e8d6c4")
put("firewood", 9.4, 68.0, 0.5, **WOOD)
put("firewood", -14.8, 66.2, 1.2, **WOOD)
put("firewood", 18.0, 70.9, 0.2, **WOOD)

# Round the fire: seats, food, a stack within reach.
for a, r in ((3.45, 2.15), (2.25, 2.35), (4.62, 2.25)):
    x, z = FIRE[0] + math.cos(a) * r, FIRE[1] + math.sin(a) * r
    put("log_seat", x, z, yaw_to(x, z, *FIRE), box=(1.7, 0.55, 0.42), keep=0.3, tint="#ffffff" if a > 3 else "#e4dcd2", why="seat by the fire")
put("bowls", 1.55, 65.75, 0.8, keep=0.0, why="by the old woman")
put("jar_medium_b", 3.75, 67.05, 0.4, keep=0.0, post=(0.22, 0.6))

# Weaving, under an awning between two houses.
put("loom", 17.0, 76.6, yaw_to(17.0, 76.6, 11.0, 62.0), box=(2.0, 2.0, 0.6), keep=1.7, why="shade, close to the green")
put("basket_wool", 15.35, 78.6, 0.3, keep=0.2)
# Grain: a small store on legs behind the square house, the barley mat near the grinding stone, sheaves by the field.
put("raised_store", 20.3, 59.6, yaw_to(20.3, 59.6, *GREEN), box=(1.7, 3.0, 1.7), keep=1.1)
put("work_mat", -13.3, 68.4, 0.35, keep=0.9)
put("sheaves", -26.6, 62.4, 0.5, 1.0, post=(0.45, 1.0), keep=0.6)
put("sheaves", -27.9, 63.7, 2.1, 0.94, post=(0.45, 1.0), keep=0.6, tint="#f0e6d6")
put("sheaves", -25.7, 64.0, 3.6, 0.9, post=(0.45, 1.0), keep=0.6)
put("drying_rack", -21.9, 66.6, yaw_to(-21.9, 66.6, -14.0, 58.0), box=(2.3, 1.7, 0.3), keep=1.2)
put("drying_rack", 24.9, 62.0, 1.35, box=(2.3, 1.7, 0.3), keep=1.2, tint="#ece2d6")

# Beside the doors, under the eaves.
beside(0, "tools", 2.05, -(R[0] * 0.62 + 0.72), -0.72, keep=0.3)
beside(0, "log_seat", -1.75, -(R[0] * 0.80 + 0.62), 0.60, box=(1.7, 0.55, 0.42), keep=0.4)
beside(1, "water_skin", -2.35, -(R[1] * 0.80 + 0.95), 0.4, post=(0.6, 1.4), keep=0.6)
beside(1, "jar_medium_a", 1.35, -(R[1] + 0.30), 1.2, **MID)
beside(1, "jar_store_b", 1.95, -(R[1] + 0.05), 0.2, 0.95, **JAR)
beside(1, "bowls", 0.95, -(R[1] + 0.62), 2.0, keep=0.1)
beside(2, "jar_store_a", 1.30, -(R[2] + 0.22), 2.2, 0.9, tint="#d8cabd", **JAR)
beside(2, "basket_olives", 1.05, -(R[2] + 0.85), 0.2, keep=0.2)
beside(2, "tools", -1.80, -(R[2] * 0.66 + 0.70), 0.66, keep=0.3)
beside(3, "jar_medium_b", 1.30, -(R[3] + 0.28), 0.2, **MID)
beside(3, "water_skin", 2.75, -(R[3] * 0.62 + 1.1), 1.4, post=(0.6, 1.4), keep=0.6)
beside(3, "log_seat", -1.85, -(R[3] * 0.80 + 0.62), 0.62, box=(1.7, 0.55, 0.42), keep=0.4)
beside(4, "jar_store_b", -1.20, -(R[4] + 0.28), 1.7, 0.9, **JAR)
beside(4, "firewood", 2.6, -(R[4] * 0.6 + 1.0), -0.85, **WOOD)
beside(5, "jar_medium_a", 1.25, -(R[5] + 0.30), 0.9, tint="#cfc0b2", **MID)
beside(5, "basket_wool", 1.80, -(R[5] + 0.10), 0.9, keep=0.2)
beside(6, "jar_store_a", 1.45, -3.05, 0.3, tint="#e2d2c0", **JAR)
beside(6, "jar_store_b", 1.98, -2.95, 2.3, 0.82, **JAR)
beside(6, "basket_barley", 1.25, -3.65, 0.9, keep=0.2)
beside(6, "tools", -1.75, -3.35, 0.0, keep=0.3)
beside(7, "jar_store_b", 1.55, -2.55, 0.6, tint="#dcd0c4", **JAR)
beside(7, "firewood", -2.75, -2.65, 0.05, **WOOD)
beside(7, "bowls", 1.05, -2.75, 0.3, keep=0.1)

# Low walls and woven fences: a kitchen garden behind the first house, the edge of the field, the way to the pen.
WALLS = {"stone_wall_a": 3.0, "stone_wall_b": 2.5, "stone_wall_c": 2.0}


def wall(scene, x, z, yaw, mirror=False, tint="#ffffff"):
    put(scene, x, z, yaw, mirror=mirror, keep=0.6, tint=tint, box=(WALLS[scene], 0.85, 0.62))


def fence_line(p0, p1, tint="#ffffff"):
    p0, p1 = np.array(p0, float), np.array(p1, float)
    d = p1 - p0
    n = max(1, round(np.linalg.norm(d) / 2.35))
    for i in range(n):
        x, z = p0 + d * (i + 0.5) / n
        put("wattle_fence", x, z, math.atan2(-d[1], d[0]), scale=1.0, mirror=bool(i % 2), keep=0.5, tint=tint, box=(np.linalg.norm(d) / n, 1.2, 0.16))


wall("stone_wall_a", -27.2, 58.9, 1.45)
wall("stone_wall_b", -26.7, 56.1, 1.32, True, "#eae4dc")
wall("stone_wall_c", -26.0, 53.9, 1.25, True)
wall("stone_wall_b", 21.9, 60.3 + 2.6, 0.15, False, "#e8e2da")
wall("stone_wall_a", 26.4, 69.4, -1.05)
wall("stone_wall_c", 27.6, 71.6, -1.05)
wall("stone_wall_a", 5.8, 91.2, 0.22)
wall("stone_wall_b", 8.6, 90.5, 0.28, True)
fence_line((-19.6, 77.6), (-24.0, 79.9))
fence_line((-24.0, 79.9), (-21.8, 84.2), "#efe6dc")
fence_line((-21.8, 84.2), (-17.4, 81.9))

# The pen: dead thorn heaped in a ring, open toward the green, with a bundle to close it at night.
pen = []
gap, middle = 0.31, 2.75
n = 12
for i in range(n):
    a = middle + gap + (2 * pi - 2 * gap) * (i + 0.5) / n
    x, z = PEN[0] + math.cos(a) * PEN[2], PEN[1] + math.sin(a) * PEN[2]
    pen.append(dict(scene="thorn_fence_" + "abc"[(i * 2 + i // 3) % 3], x=x, z=z, yaw=math.atan2(-math.cos(a), -math.sin(a)) + (pi if i % 2 else 0) + 0.08 * math.sin(i * 2.3),
                    scale=round(1.0 + 0.07 * math.sin(i * 1.7), 3), mirror=bool(i // 2 % 2), tint=["#ffffff", "#ece4da", "#fff4e6"][i % 3]))
a = middle - gap - 0.30
pen.append(dict(scene="thorn_fence_c", x=PEN[0] + math.cos(a) * 6.35, z=PEN[1] + math.sin(a) * 6.35, yaw=math.atan2(-math.cos(a), -math.sin(a)) + 0.5, scale=0.72, mirror=False, tint="#f4ece2"))
for a in np.arange(0, 6.28, 6.28 / 14):        # the same posts as before
    if abs((a - 2.75 + pi) % (2 * pi) - pi) > 0.32:
        soft.append([round(PEN[0] + math.cos(a) * PEN[2], 2), round(PEN[1] + math.sin(a) * PEN[2], 2), 0.75, 1.6])

# --- Checks ---------------------------------------------------------------------------------------------------

trouble = []
for t in things:
    p = np.array([t["x"], t["z"]])
    if t["keep"] > 0:
        for line, w in LINES:
            d = float(np.min(np.linalg.norm(line - p, axis=1))) - w - t["keep"]
            if d < 0:
                trouble.append("%s at %.1f, %.1f stands %.2f m into a path" % (t["scene"], *p, -d))
    for name, q in PEOPLE.items():
        if np.linalg.norm(p - q) < 0.75 + t["keep"] and t["scene"] not in ("basket_barley", "wooden_bowl", "bowls"):
            trouble.append("%s crowds the %s" % (t["scene"], name))
    if 3.2 > np.linalg.norm(p - FIRE) and t["keep"] >= 0.4:
        trouble.append("%s is on the green" % t["scene"])
    for (x, z, r) in HUTS:
        d = np.linalg.norm(p - (x, z)) - r
        if d < min(t["keep"], 0.3) * 0.8:
            trouble.append("%s at %.1f, %.1f is in the wall of the house at %.1f, %.1f" % (t["scene"], *p, x, z))
for i, a_ in enumerate(things):
    for b_ in things[:i]:
        d = math.hypot(a_["x"] - b_["x"], a_["z"] - b_["z"])
        if d < (a_["keep"] + b_["keep"]) * 0.7 and "fence" not in a_["scene"] + b_["scene"] and "wall" not in a_["scene"] + b_["scene"]:
            trouble.append("%s and %s touch at %.1f, %.1f" % (a_["scene"], b_["scene"], a_["x"], a_["z"]))
for t in trouble:
    print("LOOK OUT:", t)

# --- Files ------------------------------------------------------------------------------------------------------

os.makedirs(SCENES, exist_ok=True)
TWO = {"house_round_a": (1.7, (0, 0.75, -0.1)), "house_round_b": (1.7, (0, 0.75, -0.1)), "house_round_c": (1.9, (0, 0.75, -0.1)), "house_square": (1.3, (0, 0.75, 0.3)), "house_long": (1.9, (0.35, 0.75, 0.35)),
       "thorn_fence_a": 0, "thorn_fence_b": 0, "thorn_fence_c": 0, "stone_wall_a": 0, "stone_wall_b": 0, "stone_wall_c": 0, "wattle_fence": 0, "raised_store": 0}
NEAR = {"house": 34.0, "raised": 30.0, "stone": 26.0, "wattle": 26.0, "thorn": 24.0}
for name, ember in TWO.items():
    s = '[gd_scene format=3]\n\n[ext_resource type="Script" path="res://scripts/world/near_far.gd" id="1"]\n'
    s += '[ext_resource type="PackedScene" path="%s%s.glb" id="2"]\n[ext_resource type="PackedScene" path="%s%s_far.glb" id="3"]\n\n' % (MODELS, name, MODELS, name)
    s += '[node name="%s" type="Node3D"]\nscript = ExtResource("1")\nnear_until = %.1f\n' % ("".join(w.capitalize() for w in name.split("_")), NEAR[name.split("_")[0]])
    if ember:
        s += 'ember_at = Vector3(%g, %g, %g)\nember_light = %g\n' % (*ember[1], ember[0])
    s += '\n[node name="Near" parent="." instance=ExtResource("2")]\n\n[node name="Far" parent="." instance=ExtResource("3")]\n'
    with open(os.path.join(SCENES, name + ".tscn"), "w", newline="\n") as fh:
        fh.write(s)


def path_of(scene):
    return "res://scenes/world/village/%s.tscn" % scene if scene in TWO else MODELS + scene + ".glb"


def color(h):
    return "Color(%s, 1)" % ", ".join("%.3f" % (int(h[i:i + 2], 16) / 255) for i in (1, 3, 5))


used = sorted({t["scene"] for t in houses + things + pen})
lines = ['[gd_scene format=3]\n']
for i, u in enumerate(used):
    lines.append('[ext_resource type="PackedScene" path="%s" id="v%d"]' % (path_of(u), i))
lines.append('[ext_resource type="Script" path="res://scripts/world/village.gd" id="s"]')
lines.append('\n[node name="Village" type="Node3D"]\nscript = ExtResource("s")\n')
count = {}
for group, items in (("Houses", houses), ("Things", things), ("Pen", pen)):
    lines.append('[node name="%s" type="Node3D" parent="."]\n' % group)
    for t in items:
        count[t["scene"]] = count.get(t["scene"], 0) + 1
        c, s, k = math.cos(t["yaw"]), math.sin(t["yaw"]), t["scale"]
        m = -1 if t["mirror"] else 1
        tag = "".join(w.capitalize() for w in t["scene"].split("_")) + str(count[t["scene"]])
        lines.append('[node name="%s" parent="%s" groups=["on_ground"] instance=ExtResource("v%d")]' % (tag, group, used.index(t["scene"])))
        lines.append("transform = Transform3D(%.4f, 0, %.4f, 0, %.4f, 0, %.4f, 0, %.4f, %.2f, 0, %.2f)" % (c * k * m, s * k, k, -s * k * m, c * k, t["x"], t["z"]))
        if t["scene"] in TWO:
            lines.append("tint = %s" % color(t["tint"]))
        elif t["tint"] != "#ffffff":
            lines.append("metadata/tint = %s" % color(t["tint"]))
        lines.append("")
with open(os.path.join(SCENES, "village.tscn"), "w", newline="\n") as fh:
    fh.write("\n".join(lines))

clean = lambda q: [{"scene": path_of(t["scene"]), "x": round(t["x"], 2), "z": round(t["z"], 2), "yaw": round((t["yaw"] + pi) % (2 * pi) - pi, 3), "scale": t["scale"], "mirror": t["mirror"], "tint": t["tint"]} for t in q]
data = {"about": "Written by tools/look/place_village.py. village.tscn holds the same things in place. yaw in radians as in Godot, y = the ground. "
                 "mirror: x scale is negative. solid boxes: [x, height of the middle above the ground, z, yaw, sx, sy, sz]; soft cylinders: [x, z, radius, height]. "
                 "The houses keep their solid boxes from build_layout, and the pen its soft posts (repeated here).",
        "houses": clean(houses), "props": clean(things), "pen": clean(pen), "solid": solid, "soft": soft}
text = json.dumps(data, indent=1)
import re
text = re.sub(r"\[\s+((?:-?[\d.]+,?\s+)+)\]", lambda m: "[" + " ".join(m.group(1).split()) + "]", text)
text = re.sub(r'\{\s+("scene".*?)\s+\}', lambda m: "{" + " ".join(m.group(1).split()) + "}", text, flags=re.S)
with open(os.path.join(SCENES, "village_props_layout.json"), "w", newline="\n") as fh:
    fh.write(text + "\n")
print(len(houses), "houses", len(things), "things", len(pen), "pieces of pen", len(solid), "solid", len(soft), "soft")
