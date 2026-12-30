"""Surface textures and printed labels, all drawn here so nothing needs a license."""
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFont

FONT = "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"
FONT_R = "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf"


def font(size, bold=True):
    try:
        return ImageFont.truetype(FONT if bold else FONT_R, size)
    except OSError:
        return ImageFont.load_default(size)      # Pillow's own font, where Liberation isn't installed


def noise(n, cells, rng):
    """Tileable smooth noise in 0..1."""
    spec = np.fft.fft2(rng.standard_normal((n, n)))
    f = np.fft.fftfreq(n) * n
    r = np.hypot(*np.meshgrid(f, f))
    a = np.fft.ifft2(spec * np.exp(-((r - cells) / (cells * 0.45)) ** 2)).real
    a -= a.min()
    return a / a.max()


def normal_map(h, strength):
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * strength
    dy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * strength
    n = np.dstack([-dx, dy, np.ones_like(h)])
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    return Image.fromarray(((n * 0.5 + 0.5) * 255).round().astype(np.uint8))


def grey(a):
    return Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8)).convert("RGB")


def tint(a, lo, hi):
    a = a[..., None]
    c = np.array(lo) * (1 - a) + np.array(hi) * a
    return Image.fromarray(np.clip(c, 0, 255).astype(np.uint8))


def centred(d, xy, text, f, fill):
    d.text(xy, text, font=f, fill=fill, anchor="mm")


def make(out):
    os.makedirs(out, exist_ok=True)
    rng = np.random.default_rng(7)
    n = 512
    save = lambda im, name: im.save(f"{out}/{name}.png")

    grain = noise(n, 90, rng)
    save(normal_map(grain, 1.6), "grain_n")
    lumps = noise(n, 60, rng) * 0.6 + noise(n, 140, rng) * 0.4
    blotch = noise(n, 5, rng)
    save(normal_map(lumps, 2.6), "cast_n")
    save(tint(blotch * 0.6 + lumps * 0.4, (128, 129, 130), (186, 187, 188)), "cast_c")
    save(tint(blotch * 0.5 + noise(n, 14, rng) * 0.5, (92, 74, 62), (150, 140, 132)), "hot_c")

    # Radiator: thin fins between flat tubes.
    y, x = np.mgrid[0:n, 0:n]
    tube = ((y % 32) < 7).astype(float)
    fin = (np.sin(x / n * 2 * np.pi * 64 + np.sin(y / 32 * 2 * np.pi) * 1.2) > 0.1).astype(float)
    a = np.where(tube > 0, 0.75, 0.10 + 0.42 * fin)
    save(tint(a, (18, 19, 20), (170, 172, 174)), "fins_c")
    save(normal_map(np.where(tube > 0, 1.0, fin * 0.6), 1.2), "fins_n")

    # Trunk carpet.
    fuzz = noise(n, 160, rng)
    save(tint(fuzz * 0.7 + noise(n, 30, rng) * 0.3, (44, 44, 47), (112, 112, 117)), "carpet_c")
    save(normal_map(fuzz, 2.2), "carpet_n")

    # Labels share one sheet: 1024 x 1024, cells listed in LABELS.
    sheet = Image.new("RGB", (1024, 1024), (20, 20, 22))
    for name, (box, draw) in LABELS.items():
        w, h = box[2] - box[0], box[3] - box[1]
        im = Image.new("RGB", (w, h))
        draw(im, ImageDraw.Draw(im), w, h)
        sheet.paste(im, box[:2])
    save(sheet, "labels")

    # Neutral screens instead of the source's ones, which showed other companies' logos.
    im = Image.new("RGB", (512, 512), (10, 14, 20)); d = ImageDraw.Draw(im)
    d.rectangle((0, 0, 512, 46), fill=(18, 24, 34)); d.text((18, 12), "12:00", font=font(22), fill=(230, 235, 240))
    for i, (t, c) in enumerate((("Navigation", (52, 120, 190)), ("Music", (150, 80, 160)),
                                ("Phone", (60, 150, 100)), ("Vehicle", (190, 120, 50)))):
        y0 = 62 + i * 92
        d.rounded_rectangle((16, y0, 496, y0 + 80), 14, fill=(28, 36, 48))
        d.rounded_rectangle((30, y0 + 14, 82, y0 + 66), 12, fill=c)
        d.text((104, y0 + 24), t, font=font(28, False), fill=(235, 238, 242))
    centred(d, (256, 470), "72°", font(40, False), (235, 238, 242))
    save(im.transpose(Image.FLIP_TOP_BOTTOM), "screen_centre")
    im = Image.new("RGB", (1024, 1024), (2, 3, 5)); d = ImageDraw.Draw(im)
    d.rounded_rectangle((45, 300, 1000, 640), 160, fill=(8, 13, 22), outline=(60, 130, 190), width=5)
    for cx, big, small in ((230, "0", "mph"), (810, "P", "gear")):
        d.ellipse((cx - 130, 340, cx + 130, 600), outline=(70, 90, 115), width=8)
        centred(d, (cx, 455), big, font(96), (240, 243, 246)); centred(d, (cx, 535), small, font(30, False), (170, 180, 190))
    centred(d, (520, 440), "Ready", font(44, False), (220, 226, 232))
    centred(d, (520, 520), "Range 380 mi", font(32, False), (160, 172, 185))
    save(im.transpose(Image.FLIP_TOP_BOTTOM), "screen_driver")


def _battery(im, d, w, h):
    d.rectangle((0, 0, w, h), fill=(236, 238, 240))
    d.rectangle((0, 0, w, 78), fill=(24, 70, 130))
    centred(d, (w // 2, 40), "12V BATTERY", font(50), (255, 255, 255))
    d.text((24, 98), "Sealed lead-acid", font=font(28, False), fill=(30, 30, 32))
    centred(d, (62, 190), "–", font(80), (20, 20, 20)); centred(d, (w - 62, 190), "+", font(80), (190, 25, 25))
    d.polygon([(w // 2 - 52, 226), (w // 2 + 52, 226), (w // 2, 138)], fill=(245, 196, 20), outline=(20, 20, 20))
    centred(d, (w // 2, 200), "!", font(56), (20, 20, 20))


def _cap(bg, fg, lines):
    def draw(im, d, w, h):
        d.rectangle((0, 0, w, h), fill=bg)
        for i, t in enumerate(lines):
            centred(d, (w // 2, h // 2 + (i - (len(lines) - 1) / 2) * 44), t, font(38), fg)
    return draw


def _filter(im, d, w, h):
    d.rectangle((0, 0, w, h), fill=(228, 230, 232)); d.rectangle((0, 0, w, 56), fill=(200, 90, 20))
    centred(d, (w // 2, 28), "OIL FILTER", font(36), (255, 255, 255))
    centred(d, (w // 2, 100), "Spin-on type", font(28, False), (30, 30, 32))


def _plate(im, d, w, h):
    d.rectangle((0, 0, w, h), fill=(240, 241, 242)); d.rounded_rectangle((8, 8, w - 8, h - 8), 22, outline=(30, 60, 110), width=7)
    centred(d, (w // 2, h // 2 + 14), "SAMPLE", font(118), (28, 52, 100))
    d.rectangle((w - 104, 24, w - 30, 74), fill=(215, 160, 20)); d.rectangle((30, 24, 104, 74), fill=(215, 160, 20))


def _fuse(im, d, w, h):
    d.rectangle((0, 0, w, h), fill=(26, 27, 29))
    centred(d, (w // 2, h // 2), "FUSES", font(44), (205, 207, 210))


def _airbag(im, d, w, h):
    d.rectangle((0, 0, w, h), fill=(196, 180, 157)); centred(d, (w // 2, h // 2), "AIRBAG", font(40), (70, 62, 52))


LABELS = {
    "battery": ((0, 0, 512, 256), _battery),
    "oil": ((512, 0, 768, 256), _cap((22, 22, 24), (240, 200, 30), ("ENGINE", "OIL"))),
    "coolant": ((768, 0, 1024, 256), _cap((20, 20, 22), (245, 245, 245), ("COOLANT", "HOT"))),
    "washer": ((0, 256, 256, 512), _cap((24, 84, 170), (255, 255, 255), ("WASHER",))),
    "brake": ((256, 256, 512, 512), _cap((22, 22, 24), (245, 200, 30), ("BRAKE", "FLUID"))),
    "filter": ((512, 256, 768, 384), _filter),
    "airbox": ((768, 256, 1024, 384), _cap((26, 27, 29), (205, 207, 210), ("AIR FILTER",))),
    "fuse": ((512, 384, 768, 512), _fuse),
    "cabin": ((768, 384, 1024, 512), _cap((26, 27, 29), (205, 207, 210), ("CABIN AIR",))),
    "plate": ((0, 512, 640, 832), _plate),
    "airbag": ((640, 512, 896, 640), _airbag),
}


def cell(name):
    """UV rectangle (u0, v0, u1, v1) of a label, with v pointing up."""
    x0, y0, x1, y1 = LABELS[name][0]
    return x0 / 1024, 1 - y1 / 1024, x1 / 1024, 1 - y0 / 1024


if __name__ == "__main__":
    import sys
    make(sys.argv[1])
