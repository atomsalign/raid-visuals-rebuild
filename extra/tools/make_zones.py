#!/usr/bin/env python3
"""Zones that belong to where a boss stands and which way he looks: Sartura, Ouro, the three drakes and the Eye of C'Thun.

The game draws these as a flat shape at the height of the feet, on top of everything. The rings of make_rings.py are painted on the ground.
Arrows show which way something moves: you, or the beam.

usage: make_zones.py OUTDIR      (needs numpy, pillow and scipy)
"""
import math, sys
from pathlib import Path
import numpy as np
from scipy.ndimage import gaussian_filter, map_coordinates
import make_breath as mb
import make_rings as mr
from make_rings import a, BIG, blp, empty, half, outline, over, polar, r, smooth, step, strokes, x, y

SARTURA, OURO, DRAKE, EYE = 2.75, 7.5, 1.3, 1.0      # shapes grow with the boss, so they are made smaller by this
ABOVE = 0.4                                         # yards above the floor
RED, WIND, WIND_DARK = (255, 96, 84), (214, 228, 250), (14, 18, 34)


def detail(size):
    """Draws at another size. The largest zones are drawn at 2048, and the picture only holds the part that is needed."""
    global BIG, x, y, r, a
    mr.grid(size)
    BIG, x, y, r, a = mr.BIG, mr.x, mr.y, mr.r, mr.a


def part(rgb, alpha, left, right, top, bottom):
    """Cuts a piece out of a drawing and makes it a full picture."""
    row = ((top + (np.arange(1024) + .5) / 1024 * (bottom - top)) + 1) / 2 * BIG - .5
    col = ((left + (np.arange(1024) + .5) / 1024 * (right - left)) + 1) / 2 * BIG - .5
    take = lambda m: map_coordinates(m, np.meshgrid(row, col, indexing="ij"), order=1, mode="nearest")
    see = take(alpha)
    return np.stack([take(rgb[..., i] * alpha) for i in range(3)], -1) / np.maximum(see, 1e-6)[..., None], see


def save(out, name, rgb, alpha, sides=4):
    edges = (alpha[:, -1], alpha[-1], alpha[0], alpha[:, 0])            # a side that is mirrored is not empty
    assert max(e.max() for e in edges[:sides]) == 0, f"{name}: the picture needs an empty edge"
    (out.parent / "Spells1024" / f"{name}.blp").write_bytes(blp(rgb, alpha))
    (out / f"{name}.blp").write_bytes(blp(*half(rgb, alpha)))


def flat(out, name, size, scale, ahead=0.0, model=None):
    """A square of 2 x size yards. The top of the picture points forward, and the boss stands `ahead` below its middle (1 = the edge)."""
    quad = [((ahead - v) * size, -u * size, (u + 1) / 2, (v + 1) / 2) for v in (-1, 1) for u in (-1, 1)]
    (out / f"{model or name}.m2").write_bytes(mb.model([quad], ABOVE, scale, name))


def pieces(out, name, size, scale, left, right, top, bottom, ahead=0.0, quarters=False):
    """As flat, for a picture that only holds a part of the drawing. quarters: the lower right quarter, mirrored to all four sides.
    left and top are then a little past the middle, so the parts join without a seam."""
    u0, v0 = (0.0, 0.0) if quarters else (left, top)
    quads = [[((ahead - sv * v) * size, -su * u * size, (u - left) / (right - left), (v - top) / (bottom - top)) for v in (v0, bottom) for u in (u0, right)]
             for sv in ((1, -1) if quarters else (1,)) for su in ((1, -1) if quarters else (1,))]
    (out / f"{name}.m2").write_bytes(mb.model(quads, ABOVE, scale, name))


def slashes():
    """Sartura, Whirlwind: slashes that turn along the edge. The middle stays free for everyone who fights her."""
    R, rng = .955, np.random.default_rng(6)
    rgb, alpha = over(*empty(), (120, 14, 18), (r < R) * (.05 + .14 * step(r, .5, R)))
    for q, count, long, wide in ((.845, 5, .95, .050), (.655, 4, 1.05, .040)):
        for i in range(count):
            t = i * 2 * math.pi / count + rng.uniform(-.12, .12) + (q < .7) * .6
            turn = (a - t + math.pi) % (2 * math.pi) - math.pi
            u, on = np.clip((turn + long) / long, 0, 1), (turn < 0) * (turn > -long)
            d = np.abs(r - q - .02 * np.sin(math.pi * u)) / (wide * np.sin(math.pi * u ** 1.6) ** .9 + 1e-4)
            rgb, alpha = over(rgb, alpha, (235, 44, 40), step(1.8 - d, 0, 1.0) * on * u * .42)
            rgb, alpha = over(rgb, alpha, (255, 176, 160), step(1 - d, 0, .5) * on * u * .80)
            rgb, alpha = over(rgb, alpha, (255, 248, 244), step(.42 - d, 0, .25) * on * u ** 1.5 * .9)
    rgb, alpha = over(rgb, alpha, (230, 30, 30), (r < R) * step(r, R - .09, R) * .30)
    return outline(rgb, alpha, R, RED, (40, 4, 8))


def arrows(rgb, alpha, at, lines, inside, far, color, tip, dark, wide):
    """Thin lines that grow into an arrow. lines: angle, start, and the tip."""
    parts = [([at(q0 + (q1 - .15 - q0) * v, t) for v in np.linspace(0, 1, 16)], 1, 13, 1.6) for t, q0, q1 in lines]
    heads = [[at(q1, t), at(q1 - .17, t + wide), at(q1 - .14, t), at(q1 - .17, t - wide)] for t, _, q1 in lines]
    line, head = strokes(parts) * inside, smooth(lambda d: [d.polygon(p, fill=255) for p in heads]) * inside
    rgb, alpha = over(rgb, alpha, dark, np.clip(gaussian_filter(np.maximum(line, head), BIG / 256) * 1.5, 0, 1) * inside * .45)
    rgb, alpha = over(rgb, alpha, color, line * step(far, .15, .72) * .80)
    return over(rgb, alpha, tip, head * .92)


def sweep():
    """Ouro, Sweep: you fly away from him, whichever side you are on."""
    R, lines = .95, [((i + .5) * math.pi / 4, .30, .90, .125) for i in range(8)]
    rgb, alpha = over(*empty(), mr.TURQUOISE_FLOOR, (r < R) * (.20 + .24 * step(r, .35, R)))
    rgb, alpha = mr.raised(rgb, alpha, mr.darts(polar, lines), mr.darts(polar, lines, True))
    return outline(rgb, alpha, R, mr.TURQUOISE_LINE, mr.TURQUOISE_DARK, .014)


class Cone:
    """A piece of a circle. The boss stands `ahead` below the middle of the picture. size: from him to the far edge, in half pictures."""
    def __init__(self, degrees, size, ahead):
        self.half, self.size, self.ahead = math.radians(degrees / 2), size, ahead
        self.far, self.turn = np.hypot(x, y - ahead) / size, np.arctan2(x, ahead - y)
        off = self.half - np.abs(self.turn)
        side = np.where(off > 0, self.far * np.sin(np.clip(off, 0, math.pi / 2)), -self.far * np.abs(np.sin(off)))
        self.depth = np.minimum(side, 1 - self.far)
        self.inside = self.depth > 0

    def at(self, q, t):
        return BIG + BIG * q * self.size * math.sin(t), BIG + BIG * (self.ahead - q * self.size * math.cos(t))

    def fill(self, color, low, high, wide=.16):
        return over(*empty(), color, self.inside * (low + high * step(-self.depth, -wide, 0)))

    def edge(self, rgb, alpha, color, dark, wide=.009):
        w, on = wide / self.size, step(self.far, .015, .10)
        rgb, alpha = over(rgb, alpha, dark, step(1 - np.abs(self.depth + w * 1.4) / w, 0, 1) * on * .5)
        return over(rgb, alpha, color, step(1 - np.abs(self.depth) / w, 0, .7) * on * .95)


BLAST, BUFFET = (90, 1.32, .70), (120, 1.10, .56)


def blast():
    """Ouro, Sand Blast: arrows that fly forward."""
    c = Cone(*BLAST)
    lines = [(-.57, .42, .90, .100), (-.20, .46, .95, .108), (.20, .46, .95, .108), (.57, .42, .90, .100),
             (-.30, .17, .46, .060), (.30, .17, .46, .060), (0, .20, .52, .064)]
    rgb, alpha = c.fill(mr.TURQUOISE_FLOOR, .20, .24, .20)
    rgb, alpha = mr.raised(rgb, alpha, mr.darts(c.at, lines), mr.darts(c.at, lines, True))
    return c.edge(rgb, alpha, mr.TURQUOISE_LINE, mr.TURQUOISE_DARK, .014)


def buffet():
    """Firemaw, Ebonroc and Flamegor, Wing Buffet: you fly away from the drake."""
    c = Cone(*BUFFET)
    rgb, alpha = c.fill((84, 100, 150), .05, .17)
    lines = [((i - 5) * 2 * c.half / 11, .16 + .10 * (i % 2), .93 - .09 * (i % 2)) for i in range(11)]
    rgb, alpha = arrows(rgb, alpha, c.at, lines, c.inside, c.far, (170, 190, 232), WIND, WIND_DARK, .060)
    return c.edge(rgb, alpha, WIND, WIND_DARK)


def glare(outdir, name, turns, flipped=None):
    """The beam of the Eye: a wedge with thin edges. When it turns, the front edge glows and lines sweep over it to the left."""
    n, wide = BIG, 7.5
    x0, x1, y0, y1 = -0.8, 61.6, -9.0, 13.6 if turns else 9.0
    row, col = np.mgrid[0:n, 0:n]
    x, y = x0 + (row + .5) / n * (x1 - x0), y0 + (col + .5) / n * (y1 - y0)
    r, angle = np.hypot(x, y), np.degrees(np.arctan2(y, x))
    front, back = r * np.sin(np.radians(angle - wide)), r * np.sin(np.radians(angle + wide))      # yards outside and inside
    beam = (np.abs(angle) < wide) & (r < 60) & (x > 0)
    ends = step(r, 1, 4) * step(60 - r, 0, 3) * (x > 0)
    line = lambda d, w: step(1 - np.abs(d) / w, 0, .8) * ends
    across = np.clip((angle + wide) / (2 * wide), 0, 1)
    rgb, alpha = over(*empty(), (150, 40, 10), beam * ends * (.05 + .13 * across if turns else .17))
    if not turns:
        for d in (front, back):
            rgb, alpha = over(rgb, alpha, (255, 110, 30), step(1 - np.abs(d) / .8, 0, 1) * ends * .30)
            rgb, alpha = over(rgb, alpha, (255, 190, 95), line(d, .22) * .9)
    else:
        rgb, alpha = over(rgb, alpha, (255, 150, 60), line(back, .16) * .42)
        for at in (9, 16, 23, 30, 37, 44, 51, 58):
            size = .6 + at / 90
            tail, tip = 2 * at * math.sin(math.radians(wide)), 3.4 * size
            u = (front + tail) / (tail + tip)                           # 0 at the back edge, 1 at the tip of the arrow
            thick = np.where(front > 1.5 * size, np.clip((tip - front) / (1.9 * size), 0, 1) * .92 * size, .07 + .26 * size * u.clip(0, 1))
            shape = step(thick - np.abs(r - at), 0, .10) * (u > 0) * (u < 1) * (x > 0)
            tone = np.stack([np.interp(u, (0, .6, 1), c) for c in ((190, 245, 255), (50, 120, 205), (15, 35, 110))], -1)
            rgb, alpha = over(rgb, alpha, tone, shape * (.05 + .85 * u.clip(0, 1) ** 1.3))
        rgb, alpha = over(rgb, alpha, (255, 110, 30), step(1 - np.abs(front) / .8, 0, 1) * ends * .30)
        rgb, alpha = over(rgb, alpha, (255, 190, 95), line(front, .24) * .9)
    save(outdir, name, rgb, alpha)
    for model, side in ((name, 1), (flipped, -1)):
        if model:
            quad = [(a, side * b, (b - y0) / (y1 - y0), (a - x0) / (x1 - x0)) for a in (x0, x1) for b in (y0, y1)]
            (outdir / f"{model}.m2").write_bytes(mb.model([quad], ABOVE, EYE, name))


if __name__ == "__main__":
    out = Path(sys.argv[1])
    save(out, "SarturaWhirl", *slashes())                               # 10 yards, the line is at 10.7
    flat(out, "SarturaWhirl", 10.7 / .955, SARTURA)
    detail(2048)
    cut = (-.03, .99, -.03, .99)
    save(out, "OuroSweep", *part(*sweep(), *cut), sides=2)              # 30 yards, the line is at 31. One quarter, four times
    pieces(out, "OuroSweep", 31 / .95, OURO, *cut, quarters=True)
    cut = (-.99, .99, BLAST[2] - BLAST[1] - .05, BLAST[2] + .06)
    save(out, "OuroSandBlast", *part(*blast(), *cut))                   # 40 yards, the line is at 41. Without the empty space around it
    pieces(out, "OuroSandBlast", 41 / BLAST[1], OURO, *cut, ahead=BLAST[2])
    detail(1024)
    save(out, "ConeWingBuffet", *buffet())                              # 20 yards, the line is at 21. Open-source servers use 120 or 82 degrees
    flat(out, "ConeWingBuffet", 21 / BUFFET[1], DRAKE, BUFFET[2])
    # Dark Glare: 15 degrees. First the place where the beam starts, then the beam with lines to the side it turns to
    glare(out, "GlareStart", False)
    glare(out, "GlareLeft", True, "GlareRight")
