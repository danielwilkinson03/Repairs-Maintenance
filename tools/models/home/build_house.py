"""Build content/home/<id>/model.glb.

Usage: python build_house.py <textures> <polyhaven_models> <out.glb> [--no-ao]
"""
import json
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy

import house
import kit

TEX, MODELS, OUT = (os.path.abspath(p) for p in sys.argv[1:4])
AO = "--no-ao" not in sys.argv
AO_SIZE = 2048

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
kit.TEX = TEX
house.make(MODELS)
objs = kit.build(scene.collection)
meshes = [o for o in scene.objects if o.type == "MESH"]
for o in meshes:
    o.data.calc_loop_triangles()
tris = {o.name: len(o.data.loop_triangles) for o in meshes}
print("TRIANGLES", sum(tris.values()), sorted(tris.items(), key=lambda t: -t[1])[:14])

if AO:
    # One shared contact-shadow map on a second UV set, so rooms and eaves look grounded on a phone.
    skip = ("body_grass_blades", "body_shrub", "body_box")
    baked = [o for o in meshes if not o.name.startswith(skip)]
    for o in baked:
        lm = o.data.uv_layers.new(name="AO")
        o.data.uv_layers.active = lm
    bpy.ops.object.select_all(action="DESELECT")
    for o in baked:
        o.select_set(True)
    bpy.context.view_layer.objects.active = baked[0]
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=1.15, island_margin=0.0, scale_to_bounds=False)
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.average_islands_scale()
    bpy.ops.uv.pack_islands(margin=0.0006, rotate=False, shape_method="AABB")
    bpy.ops.object.mode_set(mode="OBJECT")
    img = bpy.data.images.new("ao", AO_SIZE, AO_SIZE)
    img.generated_color = (1, 1, 1, 1)
    for m in {s.material for o in baked for s in o.material_slots}:
        n = m.node_tree.nodes.new("ShaderNodeTexImage")
        n.name = "AO_TARGET"
        n.image = img
        m.node_tree.nodes.active = n
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 32
    w = bpy.data.worlds.new("w")
    scene.world = w
    w.light_settings.distance = 1.1
    covers = [o for o in baked if o.name.startswith("cover_")]
    for group, hide in ((covers, False), ([o for o in baked if o not in covers], True)):
        for c in covers:
            c.hide_render = hide
        bpy.ops.object.select_all(action="DESELECT")
        for o in group:
            o.select_set(True)
        bpy.context.view_layer.objects.active = group[0]
        bpy.ops.object.bake(type="AO", margin=3, use_clear=False)
    for c in covers:
        c.hide_render = False
    img.filepath_raw = OUT + ".ao.png"
    img.file_format = "PNG"
    img.save()
    for m in bpy.data.materials:
        if m.node_tree and "AO_TARGET" in m.node_tree.nodes:
            m.node_tree.nodes.remove(m.node_tree.nodes["AO_TARGET"])
    for o in baked:
        o.data.uv_layers.active = o.data.uv_layers[0]
        o.data.uv_layers[0].active_render = True

os.makedirs(os.path.dirname(OUT), exist_ok=True)
bpy.ops.export_scene.gltf(filepath=OUT, export_format="GLB", export_yup=True, export_apply=True, export_image_format="JPEG",
                          export_jpeg_quality=84, export_unused_textures=False, export_unused_images=False, export_animations=False, export_cameras=False, export_lights=False,
                          export_tangents=False, export_texcoords=True, export_normals=True)


def pack_second_uv(j, blob):
    """Store the 0..1 shadow-map coordinates as 16-bit values, which glTF allows without extensions."""
    small = {p["attributes"]["TEXCOORD_1"] for m in j["meshes"] for p in m["primitives"] if "TEXCOORD_1" in p["attributes"]}
    data = {}
    for a in small:
        acc = j["accessors"][a]
        v = j["bufferViews"][acc["bufferView"]]
        assert not acc.get("byteOffset") and v["byteLength"] == acc["count"] * 8, "expected one accessor per view"
        uv = struct.unpack_from(f"<{acc['count'] * 2}f", blob, v.get("byteOffset", 0))
        data[acc["bufferView"]] = struct.pack(f"<{len(uv)}H", *(round(min(max(c, 0), 1) * 65535) for c in uv))
        acc.update(componentType=5123, normalized=True)
        acc.pop("min", None), acc.pop("max", None)
    out = bytearray()
    for i, v in enumerate(j["bufferViews"]):
        o = v.get("byteOffset", 0)
        part = data.get(i, blob[o : o + v["byteLength"]])
        v["byteOffset"], v["byteLength"] = len(out), len(part)
        out += part
        out += bytes(-len(out) % 4)
    return out


def attach_ao(path, png):
    """Point every material at the shared map through the second UV set."""
    import io
    from PIL import Image

    raw = open(path, "rb").read()
    n = struct.unpack("<I", raw[12:16])[0]
    j = json.loads(raw[20 : 20 + n])
    blob = bytearray(raw[20 + n + 8 :])
    buf = io.BytesIO()
    Image.open(png).convert("L").point(lambda v: 64 + v * 191 // 255).convert("RGB").save(buf, "JPEG", quality=82)
    while len(blob) % 4:
        blob.append(0)
    j["bufferViews"].append({"buffer": 0, "byteOffset": len(blob), "byteLength": buf.tell()})
    blob += buf.getvalue()
    while len(blob) % 4:
        blob.append(0)
    j["images"].append({"name": "contact_shadows", "mimeType": "image/jpeg", "bufferView": len(j["bufferViews"]) - 1})
    j["textures"].append({"source": len(j["images"]) - 1, "sampler": 0})
    ti = len(j["textures"]) - 1
    blob = pack_second_uv(j, blob)
    has, lacks = set(), set()
    for m in j["meshes"]:
        for p in m["primitives"]:
            (has if "TEXCOORD_1" in p["attributes"] else lacks).add(p["material"])
    clone = {}
    for m in j["meshes"]:  # a material shared with an un-baked mesh needs its own copy
        for p in m["primitives"]:
            if p["material"] in has & lacks and "TEXCOORD_1" not in p["attributes"]:
                k = p["material"]
                if k not in clone:
                    j["materials"].append(json.loads(json.dumps(j["materials"][k])))
                    clone[k] = len(j["materials"]) - 1
                p["material"] = clone[k]
    for k in has:
        j["materials"][k]["occlusionTexture"] = {"index": ti, "texCoord": 1}
    j["buffers"][0]["byteLength"] = len(blob)
    s = json.dumps(j, separators=(",", ":")).encode()
    s += b" " * (-len(s) % 4)
    with open(path, "wb") as f:
        f.write(struct.pack("<4sII", b"glTF", 2, 28 + len(s) + len(blob)) + struct.pack("<I4s", len(s), b"JSON") + s)
        f.write(struct.pack("<I4s", len(blob), b"BIN\0") + blob)


if AO:
    attach_ao(OUT, OUT + ".ao.png")
    os.remove(OUT + ".ao.png")
print("SIZE_MB", round(os.path.getsize(OUT) / 1e6, 2))
