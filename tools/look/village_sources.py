"""Fetches the Poly Haven (CC0) textures and models that the village is made from.
Run:  python village_sources.py FOLDER
"""
import json
import os
import sys
import urllib.request

OUT = sys.argv[1]
TEXTURES = ["clay_plaster", "mud_cracked_dry_03", "reed_roof_04", "bark_willow_02", "stacked_stone_wall", "burned_ground_01", "dry_mud_field_001", "fabric_leather_02", "hessian_230"]
MODELS = ["namaqualand_rocks_01", "dry_branches_medium_01", "dead_tree_trunk", "stone_fire_pit", "wooden_bowl_01"]


def get(url, path=None):
    data = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=120).read()
    if path:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as fh:
            fh.write(data)
    return data


for name in TEXTURES:
    files = json.loads(get("https://api.polyhaven.com/files/" + name))
    for kind, short in (("Diffuse", "diff"), ("nor_gl", "nor"), ("Rough", "rough"), ("Displacement", "disp")):
        if kind in files:
            get(files[kind]["2k"]["jpg"]["url"], os.path.join(OUT, "tex", name, short + ".jpg"))
    print(name)
for name in MODELS:
    g = json.loads(get("https://api.polyhaven.com/files/" + name))["gltf"]["1k"]["gltf"]
    get(g["url"], os.path.join(OUT, "mod", name, name + ".gltf"))
    for rel, f in g["include"].items():
        if ".." in rel or rel.startswith("/"):
            raise SystemExit("odd file name: " + rel)
        get(f["url"], os.path.join(OUT, "mod", name, rel))
    print(name)
