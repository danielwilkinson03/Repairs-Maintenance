"""Draws a model the way the app does, without a phone.

First run tools/preview/setup.sh once. Then, for example:
  python3 tools/preview/preview.py content/vehicles/my_car --out /tmp/car.png
  python3 tools/preview/preview.py content/vehicles/my_car --yaw 200 --status --inside
  python3 tools/preview/preview.py content/vehicles/my_car --select battery_12v
  python3 tools/preview/preview.py content/vehicles/my_car --view under_hood
Works before model.json exists. Needs: pip install pillow
"""
import argparse
import json
import math
import os
import re
import struct
import subprocess
import tempfile
from pathlib import Path

from PIL import Image

REPO = Path(__file__).resolve().parents[2]
FOV = 28.0
SCALE = [(0.0, 0x1F9D4D), (0.30, 0x86B817), (0.50, 0xF2C40F), (0.75, 0xF28A0F), (0.90, 0xEA5A12), (1.0, 0xD3201F)]


def home():
    version = re.search(r'^filament = "(.*)"', (REPO / "gradle/libs.versions.toml").read_text(), re.M)[1]
    base = os.environ.get("PREVIEW_HOME") or Path.home() / ".cache/repairs-preview"
    return Path(base) / version


def rgb(s):
    for (a, x), (b, y) in zip(SCALE, SCALE[1:]):
        if s <= b:
            t = (s - a) / (b - a)
            return [((x >> k & 255) + ((y >> k & 255) - (x >> k & 255)) * t) / 255 for k in (16, 8, 0)]


def linear(c):
    return [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in c]


def outward(yaw, pitch):
    y, p = math.radians(yaw), math.radians(pitch)
    return math.sin(y) * math.cos(p), math.sin(p), math.cos(y) * math.cos(p)


def framing(lo, hi, w, h, yaw, pitch):
    """Same sums as Orbit.framing in core."""
    o = outward(yaw, pitch)
    y = math.radians(yaw)
    right = (math.cos(y), 0.0, -math.sin(y))
    up = (o[1] * right[2] - o[2] * right[1], o[2] * right[0] - o[0] * right[2], o[0] * right[1] - o[1] * right[0])
    c = [(a + b) / 2 for a, b in zip(lo, hi)]
    hv = math.tan(math.radians(FOV / 2))
    hh = hv * w / h
    need = 0
    for i in range(8):
        v = [(hi if i >> k & 1 else lo)[k] - c[k] for k in range(3)]
        dot = lambda a: sum(p * q for p, q in zip(v, a))
        need = max(need, dot(o) + abs(dot(right)) / hh, dot(o) + abs(dot(up)) / hv)
    return c, need * 1.02


def best_yaw(part, box, now):
    """Same choice as Orbit.bestYaw in core."""
    sx, sz = part[3] - part[0], part[5] - part[2]
    radius = math.dist(box[:3], box[3:]) / 2
    ox, oz = [((part[k] + part[k + 3]) - (box[k] + box[k + 3])) / 2 / radius for k in (0, 2)]

    def score(yaw):
        x, _, z = outward(yaw, 0)
        turned = abs((yaw - now + 540) % 360 - 180) / 180
        return (abs(x) * sz + abs(z) * sx) / max(sx, sz, 1e-6) + 1.5 * (x * ox + z * oz) - 0.2 * turned
    return max((now + i * 15 for i in range(24)), key=score)


def draw(lines, w, h):
    tool = home() / "preview"
    if not tool.exists():
        raise SystemExit("Run tools/preview/setup.sh first.")
    env = dict(os.environ)
    if "VK_ICD_FILENAMES" not in env and Path("/opt/lavapipe/lvp_icd.json").exists():
        env["VK_ICD_FILENAMES"] = "/opt/lavapipe/lvp_icd.json"
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        (t / "scene").write_text("\n".join(lines + [f"size {w} {h}", f"out {t}/image", f"bounds {t}/bounds"]))
        r = subprocess.run([tool, t / "scene"], env=env, capture_output=True, text=True)
        if r.returncode:
            raise SystemExit(r.stderr[-2000:])
        bounds = {}
        for line in (t / "bounds").read_text().splitlines():
            k, *v = line.split()
            bounds[k] = [float(x) for x in v]
        return Image.frombytes("RGBA", (w, h), (t / "image").read_bytes()), bounds


def main():
    a = argparse.ArgumentParser()
    a.add_argument("folder", type=Path, help="model folder, or a .glb file")
    a.add_argument("--out", default="preview.png")
    a.add_argument("--yaw", type=float, default=35)
    a.add_argument("--pitch", type=float, default=18)
    a.add_argument("--zoom", type=float, default=1)
    a.add_argument("--size", default="1280x1200")
    a.add_argument("--view", help="a view id from model.json")
    a.add_argument("--inside", action="store_true", help="open or fade every cover")
    a.add_argument("--select", help="a part id: moves in, highlights it, and opens what hides it")
    a.add_argument("--status", action="store_true", help="color the parts with made-up statuses")
    a.add_argument("--dark", action="store_true")
    o = a.parse_args()
    glb = o.folder if o.folder.suffix == ".glb" else o.folder / "model.glb"
    w, h = map(int, o.size.split("x"))
    raw = glb.read_bytes()
    gltf = json.loads(raw[20:20 + struct.unpack("<I", raw[12:16])[0]])
    names = [n.get("name", "") for n in gltf["nodes"]]
    covers = [n[6:] for n in names if n.startswith("cover_")]
    animated = {x.get("name", "")[5:] for x in gltf.get("animations", [])}
    spec_file = glb.with_name("model.json")
    spec = json.loads(spec_file.read_text()) if spec_file.exists() else {"parts": [], "views": []}
    away = covers if o.inside else []
    if o.select:
        away = away + next((p.get("hiddenBy", []) for p in spec["parts"] if p["id"] == o.select), [])

    base = [f"glb {glb.resolve()}", f"env {REPO}/app/src/main/assets/viewer/studio_ibl.ktx", f"materials {home()}/materials"]
    base += [f"{'open' if c in animated else 'ghost'} {c}" for c in dict.fromkeys(away)]
    _, bounds = draw(base, 16, 16)
    parts = [k for k in bounds if k != "__model__"]
    for i, p in enumerate(parts):
        if o.status or p == o.select:
            c = linear(rgb(i / max(1, len(parts) - 1)))
            base.append(f"coat {p} {c[0]} {c[1]} {c[2]} 0.58 {int(p == o.select)}")

    box = bounds["__model__"]
    yaw, pitch = o.yaw, o.pitch
    target, distance = framing(box[:3], box[3:], w, h, yaw, pitch)
    named = next((p.get("view") for p in spec["parts"] if p["id"] == o.select), None)
    own = o.view or named or o.select
    v = next((v for v in spec.get("views", []) if v["id"] == own), None)
    if o.view and not v:
        raise SystemExit(f"No view named {o.view}")
    if v:
        target, distance, yaw, pitch = v["target"], v["distance"], v["yaw"], v["pitch"]
    elif o.select:
        b = bounds[o.select]
        yaw = best_yaw(b, box, yaw)
        _, distance = framing(box[:3], box[3:], w, h, yaw, pitch)
        target, near = framing(b[:3], b[3:], w, h, yaw, pitch)
        distance = min(distance, max(near * 2.2, distance * 0.15))
    distance /= o.zoom
    eye = [t + d * distance for t, d in zip(target, outward(yaw, pitch))]
    size = math.dist(box[:3], box[3:])
    base.append("camera " + " ".join(map(str, [*eye, *target, FOV, distance * 0.02, distance + size * 4])))
    image, _ = draw(base, w, h)
    page = Image.new("RGBA", image.size, (22, 26, 31, 255) if o.dark else (233, 236, 239, 255))
    page.alpha_composite(image)
    page.convert("RGB").save(o.out)
    print(o.out)


if __name__ == "__main__":
    main()
