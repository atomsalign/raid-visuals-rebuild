#!/usr/bin/env python3
"""Danger zones for the Temple of Ahn'Qiraj: Battleguard Sartura, Ouro and the Eye of C'Thun.

Same look as the Wing Buffet cone of make_cone.py: the game draws the shape at the height of the feet, on top of everything.
Round and even shapes only have a quarter or a half in the picture and mirror it, so the picture is sharper.

usage: make_aq40.py OUTDIR      (needs numpy, pillow and shapely)
"""
import math, struct, sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
from shapely.geometry import LineString, Point, Polygon
from shapely import affinity
import make_breath as mb

SARTURA, OURO, EYE = 2.75, 7.5, 1.0           # shapes grow with the boss, so they are made smaller by this
EDGE = 0.8         # yards of empty picture around the shape
PAST = 1.5         # yards of picture past a mirror line, so the parts join without a seam
ABOVE = 0.4        # yards above the floor
RED = ((190, 10, 20), (255, 45, 45))
PURPLE = ((125, 45, 225), (205, 130, 255))    # knockback, as for Wing Buffet
SAND = ((205, 130, 15), (255, 210, 70))
ORANGE = ((225, 70, 20), (255, 150, 50))


def wedge(radius, degrees):
    """A piece of a circle in front of the boss, who stands in 0,0 and faces along x."""
    t = np.radians(np.linspace(-degrees / 2, degrees / 2, 241))
    return Polygon([(0, 0)] + [(radius * math.cos(a), radius * math.sin(a)) for a in t])


def arrow(r, degrees, turn, size=1.0):
    """An arrow at r yards from the boss. It points away from him, or `turn` degrees to his left."""
    a = Polygon([(x * size, y * size) for x, y in ((1.5, 0), (-0.7, 2.0), (-1.9, 2.0), (0.3, 0), (-1.9, -2.0), (-0.7, -2.0))])
    a = affinity.translate(affinity.rotate(a, turn, origin=(0, 0)), r, 0)
    return affinity.rotate(a, degrees, origin=(0, 0))


def blade(degrees, start, end, sweep, width):
    """A curved blade from start to end yards from the boss, that turns `sweep` degrees on its way out."""
    t = np.linspace(0, 1, 60)
    a = np.radians(degrees + sweep * t)
    m = start + (end - start) * t ** 0.75
    w = width * np.sin(np.pi * np.clip(t * 0.97 + 0.02, 0, 1)) ** 0.7 * (0.35 + 0.65 * t)
    side = lambda k: [(rr * math.cos(b), rr * math.sin(b)) for rr, b in zip(m + k * w / 2, a)]
    return Polygon(side(1) + side(-1)[::-1]).buffer(0)


def zone(shape, fill, line, arrows=()):
    """What to draw, from the bottom up: a fill, a soft inner edge, arrows and the outline."""
    soft = [(shape.difference(shape.buffer(-line * i / 2)), fill + 0.015 * (9 - i), 0.0) for i in range(1, 9)]
    return [(shape, fill, 0.0)] + soft + [(a, 0.75, 1.0) for a in arrows] + [(shape.difference(shape.buffer(-line)), 0.95, 1.0)]


def picture(parts, rect, size):
    """Draws the parts that lie in the rectangle. Rows are x, columns are y."""
    x0, y0, x1, y1 = rect
    n = size * 4
    alpha, light = np.zeros((n, n), np.float32), np.ones((n, n), np.float32)
    for shape, strength, glow in parts:
        img = Image.new("L", (n, n))
        draw = ImageDraw.Draw(img)
        px = lambda ring: [((y - y0) / (y1 - y0) * n, (x - x0) / (x1 - x0) * n) for x, y in ring.coords]
        for g in getattr(shape, "geoms", [shape]):
            if g.geom_type == "Polygon" and not g.is_empty:
                draw.polygon(px(g.exterior), fill=255)
                for hole in g.interiors:
                    draw.polygon(px(hole), fill=0)
        m = (np.asarray(img) > 0) & (alpha < strength)
        alpha[m], light[m] = strength, glow
    a = mb.shrink(alpha, size)
    return a, np.where(a > 0, mb.shrink(alpha * light, size) / np.maximum(a, 1e-6), 1.0)


def write(outdir, name, parts, colors, scale, mirror="", flipped=None):
    """mirror: "" for the whole shape, "y" for left and right, "xy" for all four quarters, "turn" for four turned quarters.
    flipped: the name of a second model with the same picture, but left and right swapped."""
    whole = parts[0][0]
    for shape, _, _ in parts:
        whole = whole.union(shape)
    x0, y0, x1, y1 = whole.buffer(EDGE).bounds
    turn = mirror == "turn"
    from_x, from_y = (0.0 if "x" in mirror or turn else x0), (0.0 if "y" in mirror or turn else y0)
    x0, y0 = (-PAST if "x" in mirror or turn else x0), (-PAST if "y" in mirror or turn else y0)
    mb.RED, mb.LIGHT = colors
    for size, folder in mb.sizes(outdir):
        alpha, light = picture(parts, (x0, y0, x1, y1), size)
        assert max(alpha[-1].max(), alpha[:, -1].max()) == 0, "the picture needs an empty edge"
        mb.SIZE = size
        (folder / f"{name}.blp").write_bytes(mb.blp(alpha, light.clip(0, 1)))
    u = lambda y: (y - y0) / (y1 - y0)
    v = lambda x: (x - x0) / (x1 - x0)
    for model, side in ((name, 1), (flipped, -1)):
        if model is None:
            continue
        quads = []
        if turn:                                                        # x, y becomes -y, x for each quarter turn
            corner = [(x, y) for x in (from_x, x1) for y in (from_y, y1)]
            for cos, sin in ((1, 0), (0, 1), (-1, 0), (0, -1)):
                quads.append([(x * cos - y * sin, x * sin + y * cos, u(y), v(x)) for x, y in corner])
        for sx in () if turn else ((1, -1) if "x" in mirror else (1,)):
            for sy in ((1, -1) if "y" in mirror else (side,)):
                quads.append([(sx * x, sy * y, u(y), v(x)) for x in (from_x, x1) for y in (from_y, y1)])
        (outdir / f"{model}.m2").write_bytes(mb.model(quads, ABOVE, scale, name))
        print(f"{model}: {x1 - from_x:.0f} x {y1 - from_y:.0f} yards in the picture, {1024 / (y1 - y0):.0f} pixels per yard")


if __name__ == "__main__":
    out = Path(sys.argv[1])
    # Whirlwind: 10 yards around her, with blades that spin
    disc = lambda r: Point(0, 0).buffer(r, 256)
    ring = disc(10.7)
    blades = [blade(a, 3.2, 9.4, 62, 1.5) for a in range(0, 360, 45)]
    write(out, "SarturaWhirl", zone(ring, 0.16, 0.6, blades), RED, SARTURA, "turn")
    # Sweep: 30 yards around him, with a knockback
    away = [arrow(r, a, 0, 1.6) for r in (16, 25) for a in range(0, 360, 45)]
    away = [affinity.rotate(a, 22.5, origin=(0, 0)) for a in away]
    write(out, "OuroSweep", zone(Point(0, 0).buffer(31, 256), 0.10, 0.8, away), PURPLE, OURO, "xy")
    # Sand Blast: 40 yards, a quarter circle in front of him
    write(out, "OuroSandBlast", zone(wedge(41, 90), 0.13, 0.7), SAND, OURO, "y")
    # Dark Glare: 15 degrees. First the place where the beam starts, then the beam with arrows to the side it turns to
    beam = wedge(60, 15)
    write(out, "GlareStart", zone(beam, 0.20, 0.45), ORANGE, EYE, "y")
    edge = lambda s: LineString([(1.5, 1.5 * s * math.tan(math.radians(7.5))), (60 * math.cos(math.radians(7.5)), 60 * s * math.sin(math.radians(7.5)))])
    front = edge(1).buffer(0.45, cap_style="flat").intersection(beam.buffer(0.45))
    back = edge(-1).buffer(0.15, cap_style="flat")
    turns = [arrow(r, 7.5 + math.degrees(2.6 / r), 90, 0.9) for r in range(12, 60, 9)]
    write(out, "GlareLeft", [(beam, 0.10, 0.0), (back, 0.35, 0.3)] + [(a, 0.80, 1.0) for a in turns] + [(front, 0.95, 1.0)], ORANGE, EYE, "", "GlareRight")
