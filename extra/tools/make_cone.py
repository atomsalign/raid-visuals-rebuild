#!/usr/bin/env python3
"""Danger zone in the shape of a cone, for Wing Buffet of Firemaw, Ebonroc and Flamegor.

Uses the same model as Deep Breath. The game draws it at the height of the boss's feet, on top of everything.
A ring of the mod is painted on the ground instead, but only close to the height of the boss.
The model has two complete layers. One becomes the left half of the cone, the other the right half.
Both show the same picture, mirrored, so the picture only holds half a cone and is twice as sharp.

usage: make_cone.py OUTDIR      (needs numpy, pillow and shapely)
"""
import math, struct, sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
from shapely.geometry import Polygon
import make_breath as mb

SCALE = 1.3        # shapes grow with the boss; the three drakes have size 1.3
ANGLE = 120        # degrees. Open-source servers use 120 or 82: too wide is safer than too narrow
MARGIN = 1.0       # yards on top of the range
EDGE = 1.0         # yards of empty picture around the cone
MIDDLE = 1.5       # yards of picture past the middle line, so the halves join without a seam
ABOVE = 0.4        # yards above the floor
LINE = 0.6         # yards, the width of the outline
INSIDE = (5.0, -28.0, 75.0, 28.0)             # a rectangle that lies fully inside the shape of the model
PURPLE = ((125, 45, 225), (205, 130, 255))    # dark and light


def wedge(radius):
    """The cone, with the boss in 0,0 and facing along x."""
    t = np.radians(np.linspace(-ANGLE / 2, ANGLE / 2, 241))
    return Polygon([(0, 0)] + [(radius * math.cos(a), radius * math.sin(a)) for a in t])


def arrows(radius):
    """Arrows away from the boss: the way the knockback throws you."""
    shape = [(1.5, 0), (-0.7, 2.0), (-1.9, 2.0), (0.3, 0), (-1.9, -2.0), (-0.7, -2.0)]
    out = []
    for r, count in ((radius * 0.50, 3), (radius * 0.76, 5)):
        for a in np.radians((np.arange(count) - (count - 1) / 2) * ANGLE / count):
            out.append(Polygon([((r + x) * math.cos(a) - y * math.sin(a), (r + x) * math.sin(a) + y * math.cos(a)) for x, y in shape]))
    return out


def picture(radius, size, with_arrows):
    """Half a cone. Returns how visible and how light each pixel is, and the rectangle in yards. Rows are x, columns are y."""
    cone = wedge(radius)
    x0, _, x1, y1 = cone.buffer(EDGE).bounds
    y0 = -MIDDLE
    n = size * 4
    alpha, light = np.zeros((n, n), np.float32), np.ones((n, n), np.float32)

    def paint(shape, strength, glow):
        img = Image.new("L", (n, n))
        draw = ImageDraw.Draw(img)
        px = lambda ring: [((y - y0) / (y1 - y0) * n, (x - x0) / (x1 - x0) * n) for x, y in ring.coords]
        for g in getattr(shape, "geoms", [shape]):
            draw.polygon(px(g.exterior), fill=255)
            for hole in g.interiors:
                draw.polygon(px(hole), fill=0)
        m = (np.asarray(img) > 0) & (alpha < strength)
        alpha[m], light[m] = strength, glow

    paint(cone, 0.13, 0.0)                                              # fill: the ground stays visible
    for i in range(1, 9):                                               # soft inner edge
        paint(cone.difference(cone.buffer(-0.3 * i)), 0.13 + 0.015 * (9 - i), 0.0)
    for a in arrows(radius) if with_arrows else []:
        paint(a, 0.75, 1.0)
    paint(cone.difference(cone.buffer(-LINE)), 0.95, 1.0)               # outline
    small = lambda m: mb.shrink(m, size)
    a = small(alpha)
    return a, np.where(a > 0, small(alpha * light) / np.maximum(a, 1e-6), 1.0), (x0, y0, x1, y1)


def write(outdir, name, yards, colors, with_arrows=False):
    radius = yards + MARGIN
    mb.RED, mb.LIGHT = colors
    for size, folder in mb.sizes(outdir):
        alpha, light, (x0, y0, x1, y1) = picture(radius, size, with_arrows)
        mb.SIZE = size
        (folder / f"{name}.blp").write_bytes(mb.blp(alpha, light.clip(0, 1)))
    d, at, p = mb.body()
    d = bytearray(d)
    half = len(p) // 2                                                  # the first layer, then the second
    a0, b0, a1, b1 = INSIDE
    along = ((p[:, 0] - a0) / (a1 - a0)).clip(0, 1)                     # points outside move to the edge
    side = ((p[:, 1] - b0) / (b1 - b0)).clip(0, 1)
    x = x0 + along * (x1 - x0)
    y = np.where(np.arange(len(p)) < half, -y1 + side * y1, side * y1)
    v = np.stack([x, y, np.full(len(p), ABOVE)], 1) / SCALE
    uv = np.stack([(np.abs(y) - y0) / (y1 - y0), (x - x0) / (x1 - x0)], 1)
    for i in range(len(p)):
        struct.pack_into("<3f", d, at + 48 * i, *map(float, v[i]))
        struct.pack_into("<2f", d, at + 48 * i + 32, *map(float, uv[i]))
    struct.pack_into("<7f", d, 0xB4, *map(float, v.min(0)), *map(float, v.max(0)), float(np.linalg.norm(np.abs(v).max(0))))
    path = f"SPELLS\\{name.upper()}.BLP".encode()
    assert d[0xA90:0xA97] == b"SPELLS\\" and len(path) <= 26
    d[0xA90:0xAAB] = path.ljust(27, b"\0")
    (outdir / f"{name}.m2").write_bytes(d)
    print(f"{name}: {yards} yards, {ANGLE} degrees, {512 / (y1 - y0):.0f} or {1024 / (y1 - y0):.0f} pixels per yard")


if __name__ == "__main__":
    out = Path(sys.argv[1])
    write(out, "ConeWingBuffet", 20, PURPLE, with_arrows=True)
