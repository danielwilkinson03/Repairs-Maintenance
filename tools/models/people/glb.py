"""Minimal writer for the binary glTF files described in docs/MODELS.md."""
import io
import json
import struct

import numpy as np


class Glb:
    def __init__(self):
        self.bin = bytearray()
        self.d = {"asset": {"version": "2.0", "generator": "Repairs & Maintenance people builder"}, "scene": 0, "scenes": [{"nodes": []}],
                  "nodes": [], "meshes": [], "materials": [], "accessors": [], "bufferViews": [], "textures": [], "images": [],
                  "samplers": [{"magFilter": 9729, "minFilter": 9987, "wrapS": 10497, "wrapT": 10497}]}

    def _view(self, data, target=None):
        self.bin += b"\0" * (-len(self.bin) % 4)
        v = {"buffer": 0, "byteOffset": len(self.bin), "byteLength": len(data)}
        if target:
            v["target"] = target
        self.bin += data
        self.d["bufferViews"].append(v)
        return len(self.d["bufferViews"]) - 1

    def _accessor(self, a, kind, ctype, target, bounds=False):
        acc = {"bufferView": self._view(a.tobytes(), target), "componentType": ctype, "count": len(a), "type": kind}
        if bounds:
            acc["min"] = [float(v) for v in a.min(0)]; acc["max"] = [float(v) for v in a.max(0)]
        self.d["accessors"].append(acc)
        return len(self.d["accessors"]) - 1

    def image(self, img, quality=88, size=None, png=False):
        """Embed an image and return its texture index."""
        if size:
            img = img.resize((size, size), 1)
        b = io.BytesIO()
        img.save(b, "PNG", optimize=True) if png else img.save(b, "JPEG", quality=quality, optimize=True, subsampling=0 if quality >= 90 else 2)
        self.d["images"].append({"bufferView": self._view(b.getvalue()), "mimeType": "image/png" if png else "image/jpeg"})
        self.d["textures"].append({"sampler": 0, "source": len(self.d["images"]) - 1})
        return len(self.d["textures"]) - 1

    def material(self, name, color, normal=None, orm=None, roughness=1.0, double_sided=False, alpha=None):
        m = {"name": name, "pbrMetallicRoughness": {"baseColorTexture": {"index": color}, "metallicFactor": 0.0, "roughnessFactor": roughness}}
        if orm is not None:
            m["pbrMetallicRoughness"]["metallicRoughnessTexture"] = {"index": orm}
        if normal is not None:
            m["normalTexture"] = {"index": normal}
        if double_sided:
            m["doubleSided"] = True
        if alpha:
            m["alphaMode"] = alpha
            if alpha == "MASK":
                m["alphaCutoff"] = 0.35
        self.d["materials"].append(m)
        return len(self.d["materials"]) - 1

    def plain(self, name, rgb, roughness):
        """One flat colour (linear), no textures."""
        self.d["materials"].append({"name": name, "pbrMetallicRoughness": {"baseColorFactor": [*rgb, 1.0], "metallicFactor": 0.0, "roughnessFactor": roughness}})
        return len(self.d["materials"]) - 1

    def node(self, name, prims):
        """prims: list of (positions, normals, uvs or None, material), each array (triangles, 3, components)."""
        out = []
        for P, N, UV, mat in prims:
            has_uv = UV is not None
            UV = UV if has_uv else np.zeros((len(P), 3, 2))
            area = np.linalg.norm(np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]), axis=1) > 1e-13
            row = np.concatenate([P[area], N[area], UV[area]], 2).reshape(-1, 8)
            _, first, inv = np.unique(np.round(row * np.array([1e6] * 3 + [1e3] * 3 + [1e5] * 2)).astype(np.int64),
                                      axis=0, return_index=True, return_inverse=True)
            row = row[first].astype("<f4"); idx = inv.ravel()
            n = row[:, 3:6]; row[:, 3:6] = n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
            wide = len(row) > 65535
            attributes = {"POSITION": self._accessor(row[:, :3].copy(), "VEC3", 5126, 34962, True),
                          "NORMAL": self._accessor(row[:, 3:6].copy(), "VEC3", 5126, 34962)}
            if has_uv:
                attributes["TEXCOORD_0"] = self._accessor(row[:, 6:].copy(), "VEC2", 5126, 34962)
            out.append({"attributes": attributes,
                        "indices": self._accessor(idx.astype("<u4" if wide else "<u2"), "SCALAR", 5125 if wide else 5123, 34963), "material": mat})
        self.d["meshes"].append({"name": name, "primitives": out})
        self.d["nodes"].append({"name": name, "mesh": len(self.d["meshes"]) - 1})
        self.d["scenes"][0]["nodes"].append(len(self.d["nodes"]) - 1)

    def save(self, path):
        self.d["buffers"] = [{"byteLength": len(self.bin)}]
        j = json.dumps(self.d, separators=(",", ":")).encode(); j += b" " * (-len(j) % 4)
        b = bytes(self.bin) + b"\0" * (-len(self.bin) % 4)
        with open(path, "wb") as f:
            f.write(struct.pack("<III", 0x46546C67, 2, 28 + len(j) + len(b)) + struct.pack("<II", len(j), 0x4E4F534A) + j + struct.pack("<II", len(b), 0x004E4942) + b)
