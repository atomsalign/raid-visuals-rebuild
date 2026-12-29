#!/usr/bin/env python3
"""Danger zone for Onyxia's Deep Breath: one flat strip below her, in the direction she faces.

The server only says in chat that she takes a deep breath, and a patch cannot react to that. So the strip belongs to her
Hover buff: it is there during all of phase 2. Right after the emote she turns to her flight path, and the strip with her.
The fire stays within 6 yards of that path and each burst has a 30 yard radius. Only two bursts on the diagonals
(southeast to northwest and back) are 13 yards to the side.

The picture holds one piece of 10 yards that repeats, and one round end. Both are half as wide as the strip and mirrored.
make_cone.py and make_aq40.py use the functions of this file too.

usage: make_breath.py OUTDIR      (needs numpy, pillow and shapely)
"""
import struct, sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
from shapely.geometry import Polygon, Point, box

SCALE = 1.9        # shapes grow with the boss: 1.8 or 2, depending on the server
BELOW = 21.0       # yards from her feet to the floor. It is 19 to 24, depending on the place
HALF = 38.0        # half the width
LAST = 150.0       # the middle of the far round end. From north to south the fire goes on into the entrance
PIECE = 10.0       # yards, the length of the piece that repeats
MIDDLE = 1.5       # yards of picture past the middle line, so the halves join without a seam
PAD = 2.0          # yards of extra picture around each piece, for the same reason
EDGE = 1.0         # yards of empty picture outside the outline
WAIT = 17.0        # seconds before the strip shows. Nefarian has the same buff for 14 seconds, her first breath comes after 20
MINUTES = 30       # how long the strip stays. The game starts it again after that
RED, LIGHT = (225, 45, 35), (255, 125, 70)
SIZE = 512
SOFT = 0.75        # pixels


def sizes(outdir):
    """The normal game takes pictures up to 512. With VanillaHelpers it takes 1024: those go in their own folder."""
    sharp = outdir.parent / "Spells1024"
    sharp.mkdir(exist_ok=True)
    return (512, outdir), (1024, sharp)


def shrink(m, size):
    """Makes the large drawing small. At 512 the edges are soft, which looks less jagged."""
    a = np.asarray(Image.fromarray(m).resize((size, size), Image.BOX))
    if size > 512:
        return a
    k = np.exp(-np.arange(-3, 4) ** 2 / (2 * SOFT ** 2))
    k /= k.sum()
    for axis in (0, 1):
        pad = [(3, 3) if i == axis else (0, 0) for i in (0, 1)]
        b = np.pad(a, pad, mode="edge")
        a = sum(w * np.take(b, range(i, i + size), axis) for i, w in enumerate(k))
    return a.astype(np.float32)


def blp(alpha, glow):
    """BLP2 in the same format as the rings of the mod (DXT5). Colors run from RED to LIGHT."""
    packed = lambda c: (c[0] * 31 // 255) << 11 | (c[1] * 63 // 255) << 5 | (c[2] * 31 // 255)
    ends = struct.pack("<2H", packed(LIGHT), packed(RED))

    def level(a, g):
        n = a.shape[0]
        if n < 4:                                                   # the smallest sizes fill one block
            a, g = np.resize(a, (4, 4)), np.resize(g, (4, 4))
        blocks = lambda m: m.reshape(m.shape[0] // 4, 4, m.shape[1] // 4, 4).transpose(0, 2, 1, 3).reshape(-1, 16)
        out = []
        for ab, gb in zip(blocks((a * 255).round().astype(int)), blocks(g)):
            hi, lo = int(ab.max()), int(ab.min())
            bits = 0
            if hi > lo:
                step = ((hi - ab) * 7 / (hi - lo)).round().astype(int)     # 0 is hi, 7 is lo
                for i, k in enumerate(step):
                    bits |= (0 if k == 0 else 1 if k == 7 else int(k) + 1) << 3 * i
            mix = ((1 - gb) * 3).round().astype(int)                       # 0 is light, 3 is red
            color = 0
            for i, k in enumerate(mix):
                color |= (0, 2, 3, 1)[k] << 2 * i
            out.append(bytes((hi, lo)) + bits.to_bytes(6, "little") + ends + color.to_bytes(4, "little"))
        return b"".join(out)

    levels, a, g = [], alpha, glow
    while True:
        levels.append(level(a, g))
        if a.shape[0] == 1:
            break
        half = lambda m: m.reshape(m.shape[0] // 2, 2, m.shape[1] // 2, 2).mean((1, 3))
        w = half(a)
        g, a = np.where(w > 0, half(g * a) / np.maximum(w, 1e-6), half(g)), w
    at, starts, sizes = 148 + 1024, [], []
    for l in levels:
        starts.append(at); sizes.append(len(l)); at += len(l)
    pad = [0] * (16 - len(levels))
    return struct.pack("<4sI4B2I", b"BLP2", 1, 2, 8, 7, 1, SIZE, SIZE) + struct.pack("<16I", *starts, *pad) + struct.pack("<16I", *sizes, *pad) + bytes(1024) + b"".join(levels)


def loose(d):
    """Makes the game draw the shape itself, at its own height.

    The rings of the mod have flag 4, "projected texture": the game then ignores the shape and paints the picture on
    every surface near the height of the first triangle. Normal effects have 16 there.
    """
    d = bytearray(d)
    views, at = struct.unpack_from("<2I", d, 0x4C)
    for i in range(views):
        count, batch = struct.unpack_from("<2I", d, at + 44 * i + 32)
        for k in range(count):
            assert d[batch + 24 * k] in (4, 16)
            d[batch + 24 * k] = 16
    return bytes(d)


def body():
    """The base model: a flat strip with two complete layers of 1,002 points on top of each other."""
    d = loose((Path(__file__).parent / "breath-body.m2").read_bytes())
    count, at = struct.unpack_from("<2I", d, 0x44)
    return d, at, np.array([struct.unpack_from("<2f", d, at + 48 * i) for i in range(count)])


def model(quads, height, scale, picture, moments=(0, 1, 150, 119500, 120000)):
    """The base model with new flat pieces. A piece has 4 corners: x, y in yards and the place on the picture.
    moments: invisible until the second one, visible from the third to the fourth, gone at the last. In milliseconds."""
    d, at, _ = body()
    d = bytearray(d)
    points = [p for q in quads for p in q]
    corners = [4 * i + c for i in range(len(quads)) for c in (0, 1, 2, 2, 1, 3)]
    total = struct.unpack_from("<I", d, 0x44)[0]
    points += [points[0]] * (total - len(points))                                           # the rest is not used
    for i, (x, y, u, v) in enumerate(points):
        struct.pack_into("<3f", d, at + 48 * i, x / scale, y / scale, height / scale)
        struct.pack_into("<2f", d, at + 48 * i + 32, u, v)
    views, view = struct.unpack_from("<2I", d, 0x4C)
    for i in range(views):
        count, lookup, amount, index = struct.unpack_from("<4I", d, view + 44 * i)
        place = {v: k for k, v in enumerate(struct.unpack_from(f"<{count}H", d, lookup))}
        struct.pack_into(f"<{amount}H", d, index, *[place[c] for c in corners], *[place[0]] * (amount - len(corners)))
    xs, ys = [p[0] / scale for p in points], [p[1] / scale for p in points]
    z = height / scale
    far = (max(map(abs, xs)) ** 2 + max(map(abs, ys)) ** 2 + z ** 2) ** 0.5
    struct.pack_into("<7f", d, 0xB4, min(xs), min(ys), z, max(xs), max(ys), z, far)
    assert struct.unpack_from("<I", d, 0x168)[0] == 30000 and struct.unpack_from("<5I", d, 0xAE0) == (0, 150, 1000, 31000, 32000)
    struct.pack_into("<I", d, 0x168, moments[-1])
    struct.pack_into("<5I", d, 0xAE0, *moments)
    struct.pack_into("<5H", d, 0xB00, 0, 0, 32767, 32767, 0)
    path = f"SPELLS\\{picture.upper()}.BLP".encode()
    assert d[0xA90:0xA97] == b"SPELLS\\" and len(path) <= 26, picture
    d[0xA90:0xAAB] = path.ljust(27, b"\0")
    return bytes(d)


TALL = (PIECE + 2 * PAD) + (PAD + HALF + EDGE)          # yards of strip in the picture: the piece, then the round end


def picture(size):
    """Rows run along the strip, columns from the middle to the side."""
    wide = MIDDLE + HALF + EDGE
    n = size * 4
    alpha, light = np.zeros((n, n), np.float32), np.ones((n, n), np.float32)

    def paint(shape, strength, glow, low, high, start):
        """Draws a shape of the strip. Only the part from low to high, which begins at row start of the picture."""
        img = Image.new("L", (n, n))
        draw = ImageDraw.Draw(img)
        px = lambda ring: [((y + MIDDLE) / wide * n, (x - low + start) / TALL * n) for x, y in ring.coords]
        for g in getattr(shape, "geoms", [shape]):
            if g.geom_type == "Polygon" and not g.is_empty:
                draw.polygon(px(g.exterior), fill=255)
                for hole in g.interiors:
                    draw.polygon(px(hole), fill=0)
        rows = slice(round(start / TALL * n), round((start + high - low) / TALL * n))
        m = np.zeros((n, n), bool)
        m[rows] = np.asarray(img)[rows] > 0
        m &= alpha < strength
        alpha[m], light[m] = strength, glow

    body = box(-200, -HALF, 0, HALF)
    strip = body.union(Point(0, 0).buffer(HALF, 256))                   # 0 is the middle of the round end
    inside = strip.buffer(-5.0, 64)
    grid = [box(x - 0.14, -HALF, x + 0.14, HALF) for x in range(-40, 41, 10)] + [box(-200, y - 0.14, HALF, y + 0.14) for y in range(-30, 31, 10)]
    chevron = [(3.2, 0), (-1.8, 5), (-4.4, 5), (0.6, 0), (-4.4, -5), (-1.8, -5)]
    for low, high, start, arrows in ((-20 - PAD, -10 + PAD, 0.0, True), (-PAD, HALF + EDGE, PIECE + 2 * PAD, False)):
        go = lambda shape, strength, glow: paint(shape, strength, glow, low, high, start)
        go(strip, 0.08, 0.0)                                            # fill
        for i in range(1, 9):                                           # soft inner edge
            go(strip.difference(strip.buffer(-0.5 * i, 64)), 0.08 + 0.012 * (9 - i), 0.0)
        for line in grid:
            go(line.intersection(inside), 0.20, 0.0)
        if arrows:
            go(Polygon([(x - 14.4, y) for x, y in chevron]), 0.55, 0.6)
        go(strip.buffer(-4.2, 64).difference(strip.buffer(-4.6, 64)), 0.45, 0.3)
        go(strip.difference(strip.buffer(-1.1, 64)), 0.95, 1.0)         # outline
    a = shrink(alpha, size)
    return a, np.where(a > 0, shrink(alpha * light, size) / np.maximum(a, 1e-6), 1.0)


def write(outdir, name):
    global SIZE
    for SIZE, folder in sizes(outdir):
        alpha, light = picture(SIZE)
        (folder / f"{name}.blp").write_bytes(blp(alpha, light.clip(0, 1)))
    wide = MIDDLE + HALF + EDGE
    side = HALF + EDGE
    row = lambda yards: yards / TALL
    # from x, to x, and the rows of the picture that belong to them
    cap = PIECE + 2 * PAD + PAD
    parts = [(0.0, -side, row(cap), row(cap + side))]                                       # the round end behind her
    parts += [(x, x + PIECE, row(PAD), row(PAD + PIECE)) for x in np.arange(0, LAST, PIECE)]
    parts += [(LAST, LAST + side, row(cap), row(cap + side))]                               # the far round end
    quads = [[(x, y, u, v) for x, v in ((x0, v0), (x1, v1)) for y, u in ((0.0, MIDDLE / wide), (s * side, 1.0))]
             for x0, x1, v0, v1 in parts for s in (-1, 1)]
    end = MINUTES * 60000
    wait = int(WAIT * 1000)
    d = model(quads, -BELOW, SCALE, name, (0, wait, wait + 500, end - 500, end))
    (outdir / f"{name}.m2").write_bytes(d)
    print(f"{name}: {LAST + 2 * HALF:.0f} x {2 * HALF:.0f} yards, {1024 / TALL:.0f} x {1024 / wide:.0f} pixels per yard")


if __name__ == "__main__":
    write(Path(sys.argv[1]), "BreathStrip")
