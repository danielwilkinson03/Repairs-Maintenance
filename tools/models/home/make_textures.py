"""Prepare textures: generated ones (shingles, carpet, insulation) and resized/tinted CC0 ones.

Usage: python make_textures.py <polyhaven_texture_dir> <out_dir>
"""
import os
import sys

import numpy as np
from PIL import Image, ImageFilter

SRC, OUT = sys.argv[1], sys.argv[2]
os.makedirs(OUT, exist_ok=True)
rng = np.random.default_rng(7)


def save(name, arr, q=86):
    Image.fromarray(np.clip(arr * 255, 0, 255).astype(np.uint8)).save(f"{OUT}/{name}.jpg", quality=q)


def blur(a, r):
    """Gaussian blur that wraps, so the result still tiles."""
    f = np.fft.rfft2(a)
    fy, fx = np.fft.fftfreq(a.shape[0])[:, None], np.fft.rfftfreq(a.shape[1])[None]
    return np.fft.irfft2(f * np.exp(-2 * (np.pi * r) ** 2 * (fx**2 + fy**2)), a.shape)


def noise(n, r):
    a = blur(rng.standard_normal((n, n)), r)
    return a / a.std()


def normal(h, strength):
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * strength
    dy = (np.roll(h, 1, 0) - np.roll(h, -1, 0)) * strength  # OpenGL: +Y is up the image
    n = np.dstack([-dx, -dy, np.ones_like(h)])
    return n / np.linalg.norm(n, axis=2, keepdims=True) * 0.5 + 0.5


def shingles(n=1024, rows=14):
    """Architectural asphalt shingles, 2 m x 2 m, uphill is up the image."""
    tone, height = np.zeros((n, n)), np.zeros((n, n))
    edges = np.linspace(0, n, rows + 1).astype(int)
    for r in range(rows):
        y0, y1 = edges[r], edges[r + 1]
        t = (np.arange(y1 - y0) / (y1 - y0))[:, None]  # 0 uphill edge, 1 butt edge
        x, spans = 0, []
        while x < n:
            w = int(rng.uniform(60, 170))
            spans.append((x, min(n, x + w)))
            x += w
        for i, (a, b) in enumerate(spans):
            raised = (i + r) % 2
            tone[y0:y1, a:b] = rng.uniform(-0.035, 0.035) + (0.022 if raised else -0.03)
            height[y0:y1, a:b] = t * 3 + raised * 1.6
        tone[y0 : y0 + 7] -= np.linspace(0.13, 0, 7)[:, None]
    grain = rng.standard_normal((n, n))
    v = 0.275 + tone + grain * 0.045 + noise(n, 60) * 0.012
    warm = noise(n, 2) * 0.012
    save("shingle_col", np.dstack([v + warm + 0.004, v + 0.003, v - warm + 0.004]))
    save("shingle_nor", normal(blur(height, 0.7) + grain * 0.10, 0.8))


def carpet(n=512):
    h = noise(n, 1.2)
    v = 0.60 + h * 0.055 + noise(n, 40) * 0.012
    save("carpet_col", np.dstack([v, v * 0.95, v * 0.87]))
    save("carpet_nor", normal(h, 0.5))


def insulation(n=512):
    h = noise(n, 3) * 0.6 + noise(n, 9)
    v = 0.74 + h * 0.055
    save("insulation_col", np.dstack([v * 1.12, v * 0.72, v * 0.76]))
    save("insulation_nor", normal(h, 1.6))


def rug(n=512):
    y, x = np.mgrid[0:n, 0:n] / n
    lattice = np.minimum(np.abs((x * 8 + y * 8) % 1 - 0.5), np.abs((x * 8 - y * 8) % 1 - 0.5))
    v = np.where(lattice < 0.07, 0.72, 0.30)
    v = v + noise(n, 1) * 0.03
    save("rug_col", np.dstack([v * 0.92, v * 0.97, v * 1.05]))


def tinted(name, out, size, gain=(1, 1, 1), sat=1.0, nor=True, mean=None):
    im = Image.open(f"{SRC}/{name}/col.jpg").convert("RGB").resize((size, size), Image.LANCZOS)
    a = np.asarray(im) / 255.0
    g = a.mean(axis=2, keepdims=True)
    a = g + (a - g) * sat
    if mean is not None:
        a = a * (np.array(mean) / a.mean(axis=(0, 1)))
    save(out + "_col", a * np.array(gain))
    if nor:
        Image.open(f"{SRC}/{name}/nor.jpg").convert("RGB").resize((size, size), Image.LANCZOS).save(
            f"{OUT}/{out}_nor.jpg", quality=86
        )


shingles()
carpet()
insulation()
rug()
tinted("grass_ground", "grass", 1024, nor=False, mean=(0.42, 0.50, 0.25))
tinted("brushed_concrete", "concrete", 1024, sat=0.6, mean=(0.62, 0.60, 0.57))
tinted("garage_floor", "slab", 1024, sat=0.4, mean=(0.62, 0.61, 0.59))
tinted("concrete_block_wall", "block", 512, sat=0.4, mean=(0.50, 0.49, 0.47))
tinted("red_brick_03", "brick", 1024, gain=(1.25, 1.15, 1.1))
tinted("wood_floor", "floor", 1024, gain=(1.05, 1.0, 0.95))
tinted("interior_tiles", "tile", 512, sat=0.35, mean=(0.72, 0.71, 0.69))
tinted("long_white_tiles", "walltile", 512, sat=0.4, mean=(0.86, 0.87, 0.87))
tinted("oriented_strand_board", "osb", 512, nor=False)
tinted("plywood", "lumber", 512, mean=(0.74, 0.60, 0.42), nor=False)
tinted("plywood", "deck", 512, sat=0.7, mean=(0.46, 0.34, 0.24), nor=False)
tinted("oak_veneer_01", "doorwood", 512, gain=(0.62, 0.48, 0.36), nor=False)
tinted("dirt", "dirt", 512)
tinted("wood_chips", "mulch", 512, mean=(0.30, 0.20, 0.13))
