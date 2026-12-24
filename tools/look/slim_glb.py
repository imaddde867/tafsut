"""Makes a finished .glb smaller without a visible change: lighter pictures, bone weights in bytes, no tangents
(Godot makes its own).

    python slim_glb.py in.glb out.glb [relief quality, default 82]
Pictures whose name ends in _surface (roughness and so on) go to half size.
"""
import io
import json
import struct
import sys

import numpy as np
from PIL import Image

SRC, OUT = sys.argv[1], sys.argv[2]
QUALITY = int(sys.argv[3]) if len(sys.argv) > 3 else 82
raw = open(SRC, "rb").read()
size = struct.unpack("<I", raw[12:16])[0]
doc, data = json.loads(raw[20:20 + size]), raw[28 + size:]
views, access = doc["bufferViews"], doc["accessors"]
part = [data[v.get("byteOffset", 0):v.get("byteOffset", 0) + v["byteLength"]] for v in views]

for image in doc["images"]:
    if image["mimeType"] != "image/jpeg":
        continue
    im = Image.open(io.BytesIO(part[image["bufferView"]])).convert("RGB")
    if image["name"].endswith("_surface") and im.width > 1024:
        im = im.resize((im.width // 2, im.height // 2), Image.LANCZOS)
    b = io.BytesIO()
    im.save(b, "JPEG", quality=QUALITY if not image["name"].endswith("_colour") else 90, subsampling=2 if image["name"].endswith("_surface") else 0, optimize=True)
    if b.tell() < len(part[image["bufferView"]]):
        part[image["bufferView"]] = b.getvalue()

for mesh in doc["meshes"]:
    for p in mesh["primitives"]:
        if "TANGENT" in p["attributes"]:
            part[access[p["attributes"].pop("TANGENT")]["bufferView"]] = b""
        a = access[p["attributes"]["WEIGHTS_0"]] if "WEIGHTS_0" in p["attributes"] else None
        if a and a["componentType"] == 5126 and part[a["bufferView"]]:
            w = np.frombuffer(part[a["bufferView"]], np.float32).reshape(-1, 4)
            q = np.rint(w * 255).astype(int)
            q[np.arange(len(q)), q.argmax(1)] += 255 - q.sum(1)      # must add up exactly
            part[a["bufferView"]] = q.astype(np.uint8).tobytes()
            a["componentType"], a["normalized"] = 5121, True
            a.pop("min", None), a.pop("max", None)

# Leave out what nothing points to any more, and number the rest again.
used = sorted({i for m in doc["meshes"] for p in m["primitives"] for i in [*p["attributes"].values(), p["indices"]]} | {s["inverseBindMatrices"] for s in doc.get("skins", [])})
new = {a: i for i, a in enumerate(used)}
doc["accessors"] = [access[a] for a in used]
for m in doc["meshes"]:
    for p in m["primitives"]:
        p["attributes"] = {k: new[v] for k, v in p["attributes"].items()}
        p["indices"] = new[p["indices"]]
for s in doc.get("skins", []):
    s["inverseBindMatrices"] = new[s["inverseBindMatrices"]]
keep = [i for i in range(len(views)) if part[i]]
where = {v: i for i, v in enumerate(keep)}
blob, out = b"", []
for i in keep:
    blob += b"\0" * (-len(blob) % 4)
    out.append({**{k: v for k, v in views[i].items() if k in ("target", "byteStride")}, "buffer": 0, "byteOffset": len(blob), "byteLength": len(part[i])})
    blob += part[i]
blob += b"\0" * (-len(blob) % 4)
for x in doc["accessors"] + doc["images"]:
    x["bufferView"] = where[x["bufferView"]]
doc["bufferViews"], doc["buffers"] = out, [{"byteLength": len(blob)}]
text = json.dumps(doc, separators=(",", ":")).encode()
text += b" " * (-len(text) % 4)
with open(OUT, "wb") as f:
    f.write(struct.pack("<4sII", b"glTF", 2, 28 + len(text) + len(blob)) + struct.pack("<I4s", len(text), b"JSON") + text + struct.pack("<I4s", len(blob), b"BIN\0") + blob)
print(OUT, len(raw) // 1000, "kB ->", (28 + len(text) + len(blob)) // 1000, "kB")
