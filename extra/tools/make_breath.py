#!/usr/bin/env python3
"""Danger zone for Onyxia's Deep Breath: one flat strip below her, in the direction she faces.

The server only says in chat that she takes a deep breath, and a patch cannot react to that. So the strip belongs to her
Hover buff: it is there during all of phase 2. Right after the emote she turns to her flight path, and the strip with her.
The fire stays within 6 yards of that path and each burst has a 30 yard radius. Only two bursts on the diagonals
(southeast to northwest and back) are 13 yards to the side.

The picture holds one piece of 30 yards that repeats, and one round end. Both are half as wide as the strip and mirrored.
The edges burn, with the flames of make_rings.py. The middle only has arrows, because the strip stays for minutes.
make_zones.py uses the functions of this file too.

usage: make_breath.py OUTDIR      (needs numpy, pillow and scipy)
"""
import struct, sys
from pathlib import Path
import numpy as np

SCALE = 1.8 * 5.5  # shapes grow with the boss. Her size is 1.8, and the point at her feet in her model makes everything 5.5 times larger
BELOW = 21.0       # yards from her feet to the floor. It is 19 to 24, depending on the place
HALF = 38.0        # half the width
LAST = 150.0       # the middle of the far round end. From north to south the fire goes on into the entrance
PIECE = 30.0       # yards, the length of the piece that repeats. Two of them are as long as a quarter of the round end
MIDDLE = 1.5       # yards of picture past the middle line, so the halves join without a seam
PAD = 2.0          # yards of extra picture around each piece, for the same reason
EDGE = 1.0         # yards of empty picture outside the outline
WAIT = 17.0        # seconds before the strip shows. Nefarian has the same buff for 14 seconds, her first breath comes after 20
MINUTES = 30       # how long the strip stays. The game starts it again after that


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


def picture():
    """Rows run along the strip, columns from the middle to the side. Returns the colors and how visible they are."""
    import make_rings as mr
    n = mr.BIG
    row, col = np.mgrid[0:n, 0:n]
    x = (row + .5) / n * TALL - PAD
    side = np.abs((col + .5) / n * (MIDDLE + HALF + EDGE) - MIDDLE)
    end = x > PIECE + PAD                                               # below the piece comes the round end
    x = np.where(end, x - PIECE - 2 * PAD, x)
    round_ = end & (x > 0)                                              # 0 is where the end begins to bend
    depth = np.where(round_, HALF - np.hypot(x, side), HALF - side)
    along = np.where(round_, np.arctan2(x, side) * 2 * PIECE / (np.pi / 2), x)
    inside = depth > 0
    rgb, alpha = mr.over(*mr.empty(), (180, 35, 8), inside * (.06 + .10 * mr.step(-depth, -8, 0)))
    # arrows of fire, one for each 15 yards: bright in front, dark behind
    behind = 11 - side * .95 - x % 15
    thick = 4.6 * np.clip(1 - side / 9.5, 0, 1) ** .6
    q = behind / np.maximum(thick, 1e-3)
    tone = np.stack([np.interp(q, (0, .3, .7, 1), c) for c in ((255, 252, 235, 150), (235, 160, 75, 20), (165, 30, 8, 3))], -1)
    shape = mr.step(behind, 0, .15) * mr.step(thick - behind, 0, .15) * (side < 9.5) * ~end
    rgb, alpha = mr.over(rgb, alpha, tone, shape * .85)
    rgb, alpha = mr.flames(rgb, alpha, depth, along, PIECE, 5)
    rgb, alpha = mr.over(rgb, alpha, (40, 6, 0), mr.step(1 - np.abs(depth + .35) / .4, 0, 1) * .6)
    return mr.over(rgb, alpha, (255, 200, 105), mr.step(1 - np.abs(depth - .3) / .36, 0, .7) * .92)


def write(outdir, name):
    import make_rings as mr
    rgb, alpha = picture()
    assert max(alpha[-1].max(), alpha[:, -1].max()) == 0, "the picture needs an empty edge"
    (outdir.parent / "Spells1024" / f"{name}.blp").write_bytes(mr.blp(rgb, alpha))
    (outdir / f"{name}.blp").write_bytes(mr.blp(*mr.half(rgb, alpha)))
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
