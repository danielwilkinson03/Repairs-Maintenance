"""Download the CC0 source models and textures from Poly Haven.

Usage: python fetch_sources.py <download_dir>
Fetches exactly what house.py and make_textures.py use.
"""
import concurrent.futures as cf
import json
import os
import re
import sys
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = sys.argv[1]
API = "https://api.polyhaven.com/files/"


def get(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "asset-fetch"}), timeout=60).read()


def save(path, url):
    if not os.path.exists(path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        data = get(url)
        with open(path, "wb") as f:
            f.write(data)


def model(name):
    root = os.path.abspath(f"{OUT}/models/{name}")
    j = json.loads(get(API + name))["gltf"]["1k"]["gltf"]
    for rel, f in j["include"].items():
        path = os.path.abspath(os.path.join(root, rel))
        if not path.startswith(root + os.sep):
            raise ValueError(f"unexpected path in {name}: {rel}")
        save(path, f["url"])
    save(f"{root}/{name}.gltf", j["url"])
    return name


def texture(name):
    j = json.loads(get(API + name))
    for kind, short in (("Diffuse", "col"), ("nor_gl", "nor")):
        save(f"{OUT}/tex/{name}/{short}.jpg", j[kind]["1k"]["jpg"]["url"])
    return name


models = set(re.findall(r'I\("(\w+)"', open(f"{HERE}/house.py").read()))
textures = set(re.findall(r'^tinted\("(\w+)"', open(f"{HERE}/make_textures.py").read(), re.M))
with cf.ThreadPoolExecutor(8) as pool:
    for done in [*pool.map(model, sorted(models)), *pool.map(texture, sorted(textures))]:
        print(done)
