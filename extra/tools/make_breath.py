#!/usr/bin/env python3
"""Danger zones for Onyxia's Deep Breath: one model per direction.

The fire is a row of bursts at fixed spots, each with a 30 yard radius. Each zone is one straight strip with round ends
that covers all of them. It follows the height of the floor.
It hangs from the boss, who hovers about 20 yards above the floor and faces the opposite side.
Each strip has its own picture: an outline, a light grid and arrows in the direction of her flight.

usage: make_breath.py OUTDIR      (needs numpy, pillow and shapely)
"""
import json, math, struct, sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union
from shapely import affinity

RADIUS = 31.0      # 30 yards, plus a margin
SCALE = 1.9        # shapes grow with the boss: 1.8 or 2, depending on the server
ABOVE = 0.7        # yards above the floor
data = json.loads((Path(__file__).parent / "breath.json").read_text())
floor = np.array(data["floor"])


def height(xy):
    """Smooth floor height: weighted average of the nearest known spots."""
    d2 = ((xy[:, None, :] - floor[None, :, :2]) ** 2).sum(-1)
    w = np.exp(-d2 / (2 * 5.0 ** 2)) + 1e-9 / (d2 + 1)
    return (w * floor[None, :, 2]).sum(1) / w.sum(1)


def strip(spell):
    """A straight strip over all fire, with her flight path as the middle line, seen from the boss."""
    (sx, sy, _), (ex, ey, _) = spell["start"], spell["end"]
    fire = np.array(spell["fire"])[:, :2] - [sx, sy]
    flight = math.atan2(ey - sy, ex - sx)
    along = fire @ [math.cos(flight), math.sin(flight)]
    side = fire @ [-math.sin(flight), math.cos(flight)]
    return flight, float(along.min()), float(along.max()), float(np.abs(side).max()) + RADIUS


RED, LIGHT = (225, 45, 35), (255, 125, 70)
SIZE, FINE = 512, 4                        # picture size, and how much larger it is drawn first


def picture(first, last, half):
    """One picture for the whole strip, with the strip lying along x. Returns it with the rectangle it covers, in yards."""
    a = LineString([(first, 0), (last, 0)]).buffer(half, 64)
    x0, y0, x1, y1 = a.buffer(2).bounds
    n = SIZE * FINE
    px = lambda g: [((x - x0) / (x1 - x0) * n, (y - y0) / (y1 - y0) * n) for x, y in g.coords]
    layer = np.zeros((n, n), np.float32)                       # how visible
    glow = np.zeros((n, n), np.float32)                        # red to light

    def paint(shape, strength, light):
        img = Image.new("L", (n, n))
        draw = ImageDraw.Draw(img)
        for g in getattr(shape, "geoms", [shape]):
            if g.is_empty or g.geom_type != "Polygon":
                continue
            draw.polygon(px(g.exterior), fill=255)
            for hole in g.interiors:
                draw.polygon(px(hole), fill=0)
        m = np.asarray(img, np.float32) / 255
        layer[:] = np.maximum(layer, m * strength)
        glow[:] = np.where(m > 0, np.maximum(glow, light), glow)

    paint(a, 0.07, 0.0)                                                     # fill
    for i in range(1, 9):                                                   # soft inner edge
        paint(a.difference(a.buffer(-0.5 * i)), 0.07 + 0.012 * (9 - i), 0.0)
    inside = a.buffer(-5.0)
    lines = [box(x - 0.14, y0, x + 0.14, y1) for x in np.arange(math.ceil(x0 / 10) * 10, x1, 10)]
    lines += [box(x0, y - 0.14, x1, y + 0.14) for y in range(-40, 41, 10)]
    paint(unary_union(lines).intersection(inside), 0.20, 0.0)               # grid of 10 yards
    chevron = Polygon([(3.2, 0), (-1.8, 5), (-4.4, 5), (0.6, 0), (-4.4, -5), (-1.8, -5)])
    arrows = [affinity.translate(chevron, x, 0) for x in np.arange(max(first, 0) + 8, last + half - 8, 10)]
    paint(unary_union(arrows).intersection(inside), 0.55, 0.6)              # direction of the flight
    paint(a.buffer(-4.2).difference(a.buffer(-4.6)), 0.45, 0.3)             # thin inner line
    paint(a.difference(a.buffer(-1.1)), 0.95, 1.0)                          # outline
    small = lambda m: np.asarray(Image.fromarray(m).resize((SIZE, SIZE), Image.BOX))
    return small(layer), small(glow * (layer > 0)) , (x0, y0, x1, y1), a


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


def body():
    """The one model that shows its picture in the game. Newly built models did not, for an unknown reason."""
    d = (Path(__file__).parent / "breath-body.m2").read_bytes()
    count, at = struct.unpack_from("<2I", d, 0x44)
    return d, at, np.array([struct.unpack_from("<2f", d, at + 48 * i) for i in range(count)])


def write(out, spell, rect):
    """Copy that model, stretch it over the strip, put it on the floor and lay the picture over it. Nothing else changes."""
    flight, first, last, half = strip(spell)
    d, at, p = body()
    d = bytearray(d)
    lo, hi = p.min(0), p.max(0)
    old, center = (hi[1] - lo[1]) / 2, (hi[1] + lo[1]) / 2
    grow = (half + 1.0) / old                               # a little wider than the picture
    y = (p[:, 1] - center) * grow
    x = np.interp(p[:, 0], [lo[0], lo[0] + old, hi[0] - old, hi[0]], [first - half - 1, first, last, last + half + 1])
    sx, sy, sz = spell["start"]
    world = np.stack([sx + x * math.cos(flight) - y * math.sin(flight), sy + x * math.sin(flight) + y * math.cos(flight)], 1)
    v = np.stack([x, y, height(world) + ABOVE - sz], 1) / SCALE
    x0, y0, x1, y1 = rect
    uv = np.clip(np.stack([(x - x0) / (x1 - x0), (y - y0) / (y1 - y0)], 1), 0, 1)
    for i in range(len(p)):
        struct.pack_into("<3f", d, at + 48 * i, *map(float, v[i]))
        struct.pack_into("<2f", d, at + 48 * i + 32, *map(float, uv[i]))
    struct.pack_into("<7f", d, 0xB4, *map(float, v.min(0)), *map(float, v.max(0)), float(np.linalg.norm(np.abs(v).max(0))))
    name = ("SPELLS\\" + out.stem.upper() + ".BLP").encode()
    assert d[0xA90:0xA97] == b"SPELLS\\" and len(name) <= 26
    d[0xA90:0xAAB] = name.ljust(27, b"\0")
    out.write_bytes(d)


if __name__ == "__main__":
    outdir = Path(sys.argv[1])
    for s in data["spells"]:
        flight, first, last, half = strip(s)
        alpha, glow, rect, shape = picture(first, last, half)
        write(outdir / f"DeepBreath_{s['name']}.m2", s, rect)
        (outdir / f"DeepBreath_{s['name']}.blp").write_bytes(blp(alpha, glow))
        print(s["name"], s["id"], "%.0f x %.0f yards" % (last - first + 2 * half, 2 * half))
