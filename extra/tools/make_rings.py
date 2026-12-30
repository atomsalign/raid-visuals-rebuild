#!/usr/bin/env python3
"""Rings with a picture of their own spell: fire, a rune, poison, ice and an explosion.

The models are rings of the mod with another size and another picture. The game paints these on the ground.

usage: make_rings.py OUTDIR MOD_SPELLS      (needs numpy, pillow and scipy)
MOD_SPELLS: the folder includes/Spells of the mod. The fire ring of Grizikil uses ring-body.m2, a ring of the mod that is 44 yards wide.
"""
import math, struct, sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import gaussian_filter, map_coordinates
from scipy.spatial import cKDTree

BIG = 1024
SOFT = 0.7        # pixels
FIRE, FIRE_EDGE = 22.0, 0.975     # half the width of the picture in yards, and where the bright line is. The range is 20 yards
SMALL_FIRE = 11.0                 # the same picture for the Rain of Fire with a range of 10 yards
RUNE, RUNE_EDGE = 8.8, 0.945      # the range is 8 yards. The circle in the old picture had the same size
POOL, POOL_EDGE = 6.0, 0.93       # the range is 5 yards
ICE, ICE_EDGE = 11.0, 0.965       # the range is 10 yards
CRACKS_EDGE, LIGHTNING_EDGE, CLAWS_EDGE, SUN_EDGE, BURNING_EDGE, JAWS_EDGE = 0.95, 0.95, 0.90, 0.955, 0.955, 0.94
TURQUOISE, TURQUOISE_LIGHT, TURQUOISE_LINE = (0, 190, 214), (214, 255, 255), (70, 240, 255)
TURQUOISE_FLOOR, TURQUOISE_DARK = (0, 70, 92), (0, 22, 34)
BURST, BURST_EDGE = 11.2, 0.955   # the range is 10 yards. It grows with the player: gnomes and male tauren get a larger one


def grid(size):
    """The place of every pixel. The middle is 0, 0 and the edges are at 1."""
    global BIG, x, y, r, a
    BIG = size
    y, x = np.mgrid[0:BIG, 0:BIG]
    x, y = (x + .5) / BIG * 2 - 1, (y + .5) / BIG * 2 - 1
    r, a = np.hypot(x, y), np.arctan2(y, x)


grid(BIG)


def clouds(seed, b=4):
    def one(f, s):
        g = np.random.default_rng(s).random((f + 1, f + 1))
        return map_coordinates(g, [(y + 1) / 2 * (f - 1), (x + 1) / 2 * (f - 1)], order=3, mode="nearest")
    return sum(one(b * 2 ** i, seed + i) / 2 ** i for i in range(5)) / 1.94


def around(nr, na, seed):
    """Noise that follows the circle, without a seam."""
    g = np.pad(np.random.default_rng(seed).random((nr, na)), ((0, 0), (3, 3)), mode="wrap")
    return map_coordinates(g, [np.clip(r, 0, 1) * (nr - 1), (a / (2 * np.pi) + .5) * na + 3], order=3, mode="nearest")


def step(v, lo, hi):
    t = np.clip((v - lo) / (hi - lo), 0, 1)
    return t * t * (3 - 2 * t)


def band(c, w):
    return np.clip(1 - np.abs(r - c) / w, 0, 1)


def over(rgb, alpha, color, strength):
    """Paints a color on top of the picture."""
    s = np.clip(strength, 0, 1)
    out = s + alpha * (1 - s)
    color = np.broadcast_to(np.asarray(color, float), rgb.shape)
    mix = (color * s[..., None] + rgb * (alpha * (1 - s))[..., None]) / np.maximum(out, 1e-6)[..., None]
    return np.where(out[..., None] > 1e-6, mix, color), out


def flames(rgb, alpha, depth, along, period, seed):
    """Low, see-through flames on the edge, without gaps. depth: yards from the edge, along: yards along it, which repeat
    after `period`. The bright line on the edge matters most, so the flames get weaker towards their tips."""
    rng = np.random.default_rng(seed)
    u = along % period
    grid = np.pad(np.random.default_rng(seed + 1).random((7, round(period / 2.6))), ((0, 0), (3, 3)), mode="wrap")
    curl = map_coordinates(grid, [np.clip(depth / 9, 0, 1) * 6, u / period * (grid.shape[1] - 6) + 3], order=3, mode="nearest") - .5
    q = 1 - depth / .9
    count = round(period / 4.5)
    for i in range(count):
        at = (i + rng.uniform(-.3, .3)) * period / count
        tall, wide = rng.choice([2.2, 3.2, 5.2]) * rng.uniform(.85, 1.15), 1.55 * rng.uniform(.85, 1.2)
        lean = tall * rng.uniform(.15, .4)
        t = np.clip(depth / tall, 0, 1)
        side = (u - at - lean * t ** 1.6 - curl * 2.2 * t + period / 2) % period - period / 2
        q = np.maximum(q, 1 - depth / tall - np.abs(side / wide) ** 1.2 * .8)
    burns = depth > 0
    near = np.clip(1 - depth / 6.2, 0, 1)
    tone = np.stack([np.interp(q, (0, .35, .8, 1), c) for c in ((225, 245, 255, 255), (60, 105, 165, 205), (8, 18, 50, 100))], -1)
    rgb, alpha = over(rgb, alpha, tone, step(q, .01, .08) * (.16 + .34 * near ** 1.3) * burns)
    return over(rgb, alpha, (255, 150, 50), np.clip(1 - np.abs(q - .07) / .07, 0, 1) * .55 * (.35 + .65 * near) * burns)


def empty():
    return np.zeros((BIG, BIG, 3)), np.zeros((BIG, BIG))


def smooth(paint):
    """Draws polygons and lines twice as large, then makes them small."""
    im = Image.new("L", (BIG * 2, BIG * 2))
    paint(ImageDraw.Draw(im))
    return np.asarray(im.resize((BIG, BIG), Image.LANCZOS)) / 255.


def strokes(parts):
    """Lines that get wider: points, first width, last width, power."""
    def paint(d):
        for points, w0, w1, power in parts:
            n = len(points) - 1
            for k in range(n):
                w = max(1.2, w0 + (w1 - w0) * ((k + .5) / n) ** power) * BIG / 1024
                d.line(points[k:k + 2], fill=255, width=int(round(w)))
                if w > 4:
                    (px, py), h = points[k + 1], w / 2 - .5
                    d.ellipse([px - h, py - h, px + h, py + h], fill=255)
    return smooth(paint)


def leave(rgb, alpha, start, color, dark, size=1.0, strong=False):
    """Six thick arrows that point outwards: walk out of this. start: how far from the middle they begin. strong: a darker shadow."""
    shape = [(.21, 0), (.07, .115), (0, .115), (.14, 0), (0, -.115), (.07, -.115)]
    def at(q, w, t):
        q, w = start + q * size, w * size
        return BIG + BIG * (q * math.cos(t) - w * math.sin(t)), BIG + BIG * (q * math.sin(t) + w * math.cos(t))
    arrows = smooth(lambda d: [d.polygon([at(q, w, (i + .5) * math.pi / 3) for q, w in shape], fill=255) for i in range(6)])
    blur, more, dim = (9, 2.6, .9) if strong else (5, 1.6, .7)
    rgb, alpha = over(rgb, alpha, dark, np.clip(gaussian_filter(arrows, blur) * more, 0, 1) * dim)
    return over(rgb, alpha, color, arrows * .97)


def fire():
    """Rain of Fire: a closed ring of fire that burns inwards. The middle stays free."""
    R, wide = FIRE_EDGE, FIRE
    depth = (R - r) * wide
    rgb, alpha = over(*empty(), (190, 40, 8), (r < R) * (.04 + .12 * step(-depth, -7, 0)))
    rgb, alpha = flames(rgb, alpha, depth, a * R * wide, 2 * math.pi * R * wide, 6)
    rgb, alpha = over(rgb, alpha, (40, 6, 0), step(band(R + .012, .009), 0, 1) * (r > R) * .5)
    rgb, alpha = leave(rgb, alpha, .43, (255, 214, 110), (50, 6, 0))
    return over(rgb, alpha, (255, 205, 112), step(band(R, .009), 0, .7) * .95)


def pool():
    """Viscidus: a pool of poison with bubbles. The edge moves less than 2% in and out."""
    rng = np.random.default_rng(5)
    edge = POOL_EDGE + .009 * np.sin(9 * a + 1) + .008 * np.sin(14 * a + 4) + .005 * np.sin(5 * a)
    inside = r < edge
    rgb, alpha = over(*empty(), (48, 120, 18), inside * (.24 + .26 * step(clouds(31, 5), .38, .68)))
    rgb, alpha = over(rgb, alpha, (105, 190, 35), inside * .30 * step(clouds(77, 9), .52, .60) * step(r, .1, .7))
    rgb, alpha = over(rgb, alpha, (95, 190, 30), inside * .55 * step((r - edge) / .16, -1.06, -.06))
    bubbles = []
    for _ in range(9000):
        t, s = rng.random() * 2 * math.pi, rng.choice([.012, .018, .026, .038, .055], p=[.33, .27, .2, .13, .07])
        q = (1 - rng.random() ** 1.5 * .8) * (POOL_EDGE - .04 - s)
        b = (q * math.cos(t), q * math.sin(t), s)
        if all(math.hypot(b[0] - o[0], b[1] - o[1]) > s + o[2] + .012 for o in bubbles):
            bubbles.append(b)
        if len(bubbles) == 95:
            break
    for bx, by, s in bubbles:
        d = np.hypot(x - bx, y - by)
        rgb, alpha = over(rgb, alpha, (120, 215, 40), (d < s) * .45)
        rgb, alpha = over(rgb, alpha, (205, 255, 110), step(1 - np.abs(d - s) / .0055, 0, .8) * .95)
        rgb, alpha = over(rgb, alpha, (245, 255, 215), step(1 - np.hypot(x - bx + s * .36, y - by + s * .36) / (s * .26), 0, .6) * .9)
    rgb, alpha = over(rgb, alpha, (14, 40, 4), step(1 - np.abs(r - edge - .013) / .012, 0, 1) * .6)
    rgb, alpha = leave(rgb, alpha, .43, (255, 255, 255), (0, 20, 0), strong=True)
    return over(rgb, alpha, (190, 255, 70), step(1 - np.abs(r - edge) / .012, 0, .7))


def ice():
    """Blizzard: one clean blue line with shards of ice that grow inwards. They let some of the ground through."""
    R, rng = ICE_EDGE, np.random.default_rng(12)
    rgb, alpha = over(*empty(), (80, 158, 230), (r < R) * (.07 + .27 * step(r, .72, R)))
    at = lambda q, t: (BIG + q * BIG * math.cos(t), BIG + q * BIG * math.sin(t))
    for count, sizes, dark, light, line in ((30, (.08, .12), .30, .38, .35), (24, (.12, .17, .28), .50, .66, .75)):
        for i in range(count):
            t = (i + rng.uniform(-.25, .25)) * 2 * math.pi / count
            tall, k, lean = rng.choice(sizes) * rng.uniform(.9, 1.15), rng.uniform(.8, 1.2) * .052, rng.uniform(-.07, .07)
            left, right, tip, mid = at(R, t - k), at(R, t + k), at(R - tall, t + lean), at(R, t + k * .2)
            s0, s1 = at(R - tall * .55, t - k * .95 + lean * .5), at(R - tall * .55, t + k * .95 + lean * .5)
            rgb, alpha = over(rgb, alpha, (72, 150, 226), smooth(lambda d: d.polygon([left, mid, tip, s0], fill=255)) * dark)
            rgb, alpha = over(rgb, alpha, (196, 232, 255), smooth(lambda d: d.polygon([mid, right, s1, tip], fill=255)) * light)
            rgb, alpha = over(rgb, alpha, (228, 246, 255), smooth(lambda d: d.line([left, s0, tip, s1, right], fill=255, width=5)) * line)
    rgb, alpha = leave(rgb, alpha, .43, (222, 243, 255), (10, 40, 90))
    rgb, alpha = over(rgb, alpha, (70, 160, 255), (r < R) * step(r, R - .10, R) * .34)
    return outline(rgb, alpha, R, (164, 222, 255), (8, 26, 56), .0135)


def burst():
    """Vaelastrasz, Burning Adrenaline: the ground breaks open, and arrows point away from the player who explodes."""
    R, rng = BURST_EDGE, np.random.default_rng(9)
    points, sample = rng.uniform(-1.15, 1.15, (110, 2)), rng.uniform(-1.15, 1.15, (40000, 2))
    for _ in range(3):                                                  # spreads the pieces evenly
        own = cKDTree(points).query(sample)[1]
        points = np.array([sample[own == i].mean(0) if (own == i).any() else points[i] for i in range(len(points))])
    bent = np.dstack([x + .05 * (clouds(12, 6) - .5), y + .05 * (clouds(22, 6) - .5)]).reshape(-1, 2)
    d, near = cKDTree(points).query(bent, k=5)
    crack = np.min([(d[:, j] ** 2 - d[:, 0] ** 2) / np.linalg.norm(points[near[:, j]] - points[near[:, 0]], axis=1) for j in range(1, 5)], 0).reshape(BIG, BIG)
    inside, hot = r < R, .35 + .65 * step(r, .25, .95)
    rgb, alpha = over(*empty(), (150, 18, 4), inside * (.14 + .22 * step(r, .35, .95)))
    rgb, alpha = over(rgb, alpha, (225, 55, 6), inside * np.clip(1 - crack / .06, 0, 1) ** 1.4 * .75 * hot)
    rgb, alpha = over(rgb, alpha, (255, 190, 70), inside * step(1 - crack / .016, 0, .8) * .95 * hot)
    rgb, alpha = leave(rgb, alpha, .55, (255, 214, 110), (50, 6, 0))
    rgb, alpha = over(rgb, alpha, (255, 90, 10), inside * step(r, .86, R) * .6)
    rgb, alpha = over(rgb, alpha, (40, 6, 0), step(band(R + .017, .012), 0, 1) * .6)
    rgb, alpha = over(rgb, alpha, (255, 175, 60), step(band(R, .017), 0, .6))
    return over(rgb, alpha, (255, 240, 190), step(band(R, .007), 0, .7))


def rune():
    """A circle with runes on the edge of the range."""
    k = RUNE_EDGE
    im = Image.new("L", (BIG * 2, BIG * 2))
    draw = ImageDraw.Draw(im)
    at = lambda rad, t: (BIG + rad * BIG * math.cos(t), BIG + rad * BIG * math.sin(t))
    for rad, w in ((k, 18), (k * .84, 8), (k * .44, 8), (k * .39, 4)):
        draw.ellipse([BIG - rad * BIG, BIG - rad * BIG, BIG + rad * BIG, BIG + rad * BIG], outline=255, width=w)
    for s in (0, math.pi / 4):
        p = [at(k * .84, s + i * math.pi / 2) for i in range(4)]
        draw.line(p + [p[0]], fill=170, width=8)
    for i in range(8):
        q = at(k * .84, i * math.pi / 4)
        draw.ellipse([q[0] - 26, q[1] - 26, q[0] + 26, q[1] + 26], fill=0, outline=255, width=8)
    rng = np.random.default_rng(11)
    for i in range(32):
        if i % 4 == 0:
            continue
        t = i * math.pi / 16
        u, o = np.array([math.cos(t), math.sin(t)]), np.array(at(k * .919, t))
        v = np.array([-u[1], u[0]])
        pt = lambda h, w: tuple(o + (u * h + v * w) * 46)
        draw.line([pt(-1, 0), pt(1, 0)], fill=255, width=9)
        for _ in range(2):
            h, s = rng.choice([-.6, -.1, .4, .9]), rng.choice([-1, 1])
            draw.line([pt(h, 0), pt(h - rng.choice([.5, -.4]), .55 * s)], fill=255, width=9)
    line = np.asarray(im.resize((BIG, BIG), Image.LANCZOS)) / 255.
    glow = gaussian_filter(line, 9)
    alpha = np.maximum.reduce([line * .97, glow / glow.max() * .5, (r < k) * (.16 + .22 * step(clouds(60), .35, .7))])
    alpha = alpha * step(1 - r, .005, .03)
    w = np.clip(line, 0, 1)[..., None]
    return np.array([140, 45, 215.]) * (1 - w) + np.array([238, 205, 255.]) * w, alpha


def outline(rgb, alpha, R, color, dark, w=.010):
    rgb, alpha = over(rgb, alpha, dark, step(band(R + w * 1.3, w), 0, 1) * .5)
    return over(rgb, alpha, color, step(band(R, w), 0, .7) * .95)


def bolt(rng, p, q, bend, times):
    """A jagged line from p to q."""
    points = [p, q]
    for _ in range(times):
        out = [points[0]]
        for u, v in zip(points, points[1:]):
            long = math.hypot(v[0] - u[0], v[1] - u[1])
            k = rng.normal(0, bend) * long
            out += [((u[0] + v[0]) / 2 - (v[1] - u[1]) / long * k, (u[1] + v[1]) / 2 + (v[0] - u[0]) / long * k), v]
        points, bend = out, bend * .92
    return points


def darts(at, lines, core=False):
    """Bold arrows with a tail. lines: angle, start, tip and width. core: the light part inside them."""
    shapes = []
    for t, q0, q1, w in lines:
        if core:
            q0, q1, w = q0 + (q1 - q0) * .22, q1 - (q1 - q0) * .09, w * .45
        n = q1 - (q1 - q0) * .42
        back = n - (q1 - q0) * .06
        shapes.append([at(q1, t), at(back, t + w / n), at(n, t + w * .4 / n), at(q0, t), at(n, t - w * .4 / n), at(back, t - w / n)])
    return smooth(lambda d: [d.polygon(p, fill=255) for p in shapes])


def raised(rgb, alpha, shape, core):
    """Turquoise with a light middle and a dark shadow. This is the color of Ouro, because sand does not hide it."""
    rgb, alpha = over(rgb, alpha, TURQUOISE_DARK, np.clip(gaussian_filter(shape, 7 * BIG / 1024) * 1.7, 0, 1) * (shape.max() > 0) * .75)
    rgb, alpha = over(rgb, alpha, TURQUOISE, shape * .96)
    return over(rgb, alpha, TURQUOISE_LIGHT, core * .95)


def cracks():
    """Ouro, dirt mound: the ground breaks open. The zone moves along with the mound."""
    R, rng = CRACKS_EDGE, np.random.default_rng(11)
    at = lambda q, t: (BIG + q * BIG * math.cos(t), BIG + q * BIG * math.sin(t))
    rgb, alpha = over(*empty(), TURQUOISE_FLOOR, (r < R) * (.20 + .24 * step(r, .35, R)))
    wide, thin = [], []
    for i in range(9):
        t = i * 2 * math.pi / 9 + rng.uniform(-.1, .1)
        p = bolt(rng, at(.02, t), at(rng.uniform(.84, .93), t + rng.uniform(-.1, .1)), .12, 4)
        wide.append((p, 60, 13, 1))
        thin.append((p, 22, 3, 1))
        b = p[len(p) // 2]
        way = math.atan2(b[1] - BIG, b[0] - BIG) + rng.choice([-1, 1]) * rng.uniform(.4, .6)
        side = bolt(rng, b, (b[0] + math.cos(way) * BIG * .27, b[1] + math.sin(way) * BIG * .27), .12, 3)
        wide.append((side, 22, 10, 1))
        thin.append((side, 8, 2, 1))
    rgb, alpha = raised(rgb, alpha, np.maximum(strokes(wide), step(.05 - r, 0, .006)), np.maximum(strokes(thin), step(.03 - r, 0, .006)))
    return outline(rgb, alpha, R, TURQUOISE_LINE, TURQUOISE_DARK, .018)


def lightning():
    """Captain Drenn, Lightning Cloud: bolts from the edge to the middle."""
    R, rng = LIGHTNING_EDGE, np.random.default_rng(3)
    rgb, alpha = over(*empty(), (38, 60, 130), (r < R) * (.09 + .20 * step(r, .5, R)))
    at = lambda q, t: (BIG + q * BIG * math.cos(t), BIG + q * BIG * math.sin(t))
    lines = []
    for i in range(6):                                                   # between the arrows
        t = i * math.pi / 3 + rng.uniform(-.07, .07)
        end = rng.uniform(.24, .46)
        p = bolt(rng, at(R, t), at(end, t + rng.uniform(-.16, .16)), .13, 5)
        lines += [([p[k], p[k + 1]], 12 * (1 - k / len(p)) + 3) for k in range(len(p) - 1)]
        for _ in range(3):
            b = p[int(rng.uniform(.15, .75) * len(p))]
            way = math.atan2(BIG - b[1], BIG - b[0]) + rng.choice([-1, 1]) * rng.uniform(.35, .7)
            far = rng.uniform(90, 190)
            lines.append((bolt(rng, b, (b[0] + math.cos(way) * far, b[1] + math.sin(way) * far), .15, 4), 4))
    m = smooth(lambda d: [d.line(p, fill=255, width=max(1, int(w)), joint="curve") for p, w in lines]) * (r < R)
    far = gaussian_filter(m, 16)
    rgb, alpha = over(rgb, alpha, (70, 130, 255), far / far.max() * .55 * (r < R))
    rgb, alpha = over(rgb, alpha, (130, 180, 255), np.clip(gaussian_filter(m, 4) * 1.5, 0, 1) * .6 * (r < R))
    rgb, alpha = over(rgb, alpha, (226, 240, 255), m * .95)
    rgb, alpha = leave(rgb, alpha, .50, (222, 236, 255), (12, 22, 70))
    return outline(rgb, alpha, R, (175, 208, 255), (8, 14, 44))


def claws():
    """Sapphiron, Blizzard: claws of ice. He leaves up to five of these on top of each other, so the middle stays empty."""
    R, inside = CLAWS_EDGE, r < CLAWS_EDGE
    rgb, alpha = over(*empty(), (18, 84, 128), inside * (.10 + .32 * step(r, .45, R)))
    at = lambda q, t: (BIG + q * BIG * math.cos(t), BIG + q * BIG * math.sin(t))
    polygon = lambda p: smooth(lambda d: d.polygon(p, fill=255)) * inside
    small = [(i * math.pi / 3 + math.pi / 6 + .30, .24, 34, .20, .8) for i in range(6)]
    large = [(i * math.pi / 3, .52, 60, .42, 1.) for i in range(6)]
    for t, tall, w, lean, s in small + large:
        middle = [at(R + .03 - tall * u, t + lean * u ** 1.7) for u in np.linspace(0, 1, 24)]
        left, right = [], []
        for k, (px, py) in enumerate(middle):
            (ax, ay), (bx, by) = middle[max(0, k - 1)], middle[min(23, k + 1)]
            h, ww = math.hypot(bx - ax, by - ay), w * (1 - (k / 23) ** 1.25)
            left.append((px - (by - ay) / h * ww, py + (bx - ax) / h * ww))
            right.append((px + (by - ay) / h * ww, py - (bx - ax) / h * ww))
        shade = gaussian_filter(polygon(left + right[::-1]), 9)
        rgb, alpha = over(rgb, alpha, (4, 26, 48), shade / shade.max() * .55 * s * inside)
        rgb, alpha = over(rgb, alpha, (70, 150, 190), polygon(left + middle[::-1]) * .80 * s)
        rgb, alpha = over(rgb, alpha, (212, 240, 246), polygon(middle + right[::-1]) * .84 * s)
        rgb, alpha = over(rgb, alpha, (240, 254, 255), smooth(lambda d: d.line(right, fill=255, width=6)) * inside * .9 * s)
    rgb, alpha = over(rgb, alpha, (60, 190, 235), inside * step(r, .70, R) * .45 * (.5 + clouds(40, 5)))
    return outline(rgb, alpha, R, (214, 248, 255), (4, 26, 48), .016)


def sun():
    """Baron Geddon, Armageddon: a sun that bursts. It has to look different from his Inferno."""
    R, rng = SUN_EDGE, np.random.default_rng(4)
    rgb, alpha = over(*empty(), (140, 22, 6), (r < R) * (.12 + .12 * step(r, .5, R)))
    ray = np.zeros_like(r)
    for count, low, high, w, s in ((18, .62, .80, .060, .55), (12, .86, .90, .075, 1.)):
        for i in range(count):
            t = (i + rng.uniform(-.16, .16)) * 2 * math.pi / count + (.13 if count == 18 else 0)
            tall = rng.uniform(low, high)
            d = np.abs((a - t + math.pi) % (2 * math.pi) - math.pi) * np.maximum(r, .03)
            k = np.clip(1 - r / tall, 0, 1)
            ray = np.maximum(ray, s * np.clip(1 - d / (w * k ** .75 + 1e-4), 0, 1) * (r < tall) * step(k, 0, .12))
    near = np.clip(1 - r / .95, 0, 1)
    rgb, alpha = over(rgb, alpha, (205, 45, 8), step(ray, .0, .25) * (.30 + .25 * near))
    rgb, alpha = over(rgb, alpha, (255, 150, 45), step(ray, .30, .75) * (.36 + .30 * near))
    rgb, alpha = over(rgb, alpha, (255, 236, 185), step(ray, .62, 1) * (.35 + .5 * near))
    rgb, alpha = over(rgb, alpha, (255, 236, 185), (1 - step(r, .02, .17)) * .85)
    rgb, alpha = over(rgb, alpha, (255, 95, 15), (r < R) * step(r, R - .10, R) * .38)
    return outline(rgb, alpha, R, (255, 214, 130), (40, 6, 0), .012)


def polar(q, t):
    return BIG + q * BIG * math.cos(t), BIG + q * BIG * math.sin(t)


def burning():
    """Baron Geddon, Living Bomb: flames around the feet of the player who has it. The edge shows how far he explodes.
    No arrows: he has to walk away from the others."""
    R, start, rng = BURNING_EDGE, .20, np.random.default_rng(4)
    rgb, alpha = over(*empty(), (140, 30, 8), (r < R) * (.04 + .13 * step(r, .55, R)))
    rgb, alpha = over(rgb, alpha, (255, 80, 12), np.clip(1 - np.abs(r - .25) / .24, 0, 1) ** 1.5 * .55)
    heat, curl = np.full(r.shape, -9.), around(7, 40, 7) - .5
    for i in range(15):
        t = (i + rng.uniform(-.25, .25)) * 2 * math.pi / 15
        tall = rng.uniform(.17, .33) * (1.18 if i % 3 == 0 else .85)
        v = np.clip((r - start) / tall, 0, 1)
        lean = .16 * rng.uniform(.5, 1.4)
        side = (((a - t - lean * v ** 1.6 - curl * .42 * v + math.pi) % (2 * math.pi)) - math.pi) * np.maximum(r, .02)
        heat = np.maximum(heat, 1 - (r - start) / tall - np.abs(side / (.078 * rng.uniform(.85, 1.2))) ** 1.25 * .85)
    heat = np.where(r > start - .055, heat, -9)
    heat = np.where(r < start, np.minimum(heat, 1 - (start - r) / .055), heat)      # a clean edge around the feet
    for level, color, strength in ((.02, (176, 26, 6), .80), (.22, (236, 84, 14), .88), (.48, (255, 166, 50), .92), (.74, (255, 232, 160), .95)):
        rgb, alpha = over(rgb, alpha, color, step(heat, level, level + .10) * strength)
    rgb, alpha = over(rgb, alpha, (255, 90, 15), (r < R) * step(r, R - .09, R) * .32)
    return outline(rgb, alpha, R, (255, 208, 120), (40, 6, 0), .010)


def jaws():
    """Kurinnaxx, Sand Trap: teeth in the sand. The dark line around the edge makes it stand out on light sand."""
    R, rng, inside, n = JAWS_EDGE, np.random.default_rng(3), r < JAWS_EDGE, clouds(5, 6)
    turn = a - 1.2 * np.log(np.maximum(r, .02))
    rgb, alpha = over(*empty(), (58, 30, 14), inside * (.30 + .10 * n))
    rgb, alpha = over(rgb, alpha, (26, 10, 6), (1 - step(r, .10, .52)) * .62)
    rgb, alpha = over(rgb, alpha, (120, 72, 36), inside * step(np.sin(9 * turn + 2.5 * (n - .5)), .55, 1) * .30 * step(r, .12, .4))
    polygon = lambda p: smooth(lambda c: c.polygon(p, fill=255)) * inside
    for long, w, shift, s in ((.20, .105, .5, .75), (.34, .115, 0, 1)):
        for i in range(18):
            t = (i + shift) * math.pi / 9 + rng.uniform(-.03, .03)
            left, right, mid = (polar(R - .01, t + k) for k in (-w, w, .02))
            tip = polar(R - long * rng.uniform(.88, 1.1), t + .05)
            rgb, alpha = over(rgb, alpha, (24, 8, 4), np.clip(gaussian_filter(polygon([left, tip, right]), 7) * 1.5, 0, 1) * inside * .45)
            rgb, alpha = over(rgb, alpha, (196, 164, 120), polygon([left, mid, tip]) * .88 * s)
            rgb, alpha = over(rgb, alpha, (250, 234, 204), polygon([mid, right, tip]) * .92 * s)
    rgb, alpha = over(rgb, alpha, (30, 10, 4), step(1 - np.abs(r - R) / .034, 0, .6) * .80)
    rgb, alpha = over(rgb, alpha, (255, 86, 30), step(1 - np.abs(r - R) / .017, 0, .6) * .98)
    return over(rgb, alpha, (255, 214, 150), step(1 - np.abs(r - R) / .006, 0, .8) * .9)


def alarm():
    """Shows for a moment when a zone lands on you. It looks the same from every side."""
    def slash(wide):
        out = []
        for t in (math.pi / 4, math.pi * 3 / 4):
            ux, uy, sides = math.cos(t), math.sin(t), ([], [])
            for h in np.linspace(-.9, .9, 121):
                k = 1 - (h / .9) ** 2
                for side, points in zip((-1, 1), sides):
                    w = .055 * k + side * wide * max(0, 1 - abs(h) / .9) ** .8
                    points.append((BIG + BIG * (ux * h - uy * w + .055 * math.sqrt(2)), BIG + BIG * (uy * h + ux * w)))
            out.append(sides[0] + sides[1][::-1])
        return smooth(lambda c: [c.polygon(p, fill=255) for p in out])
    cross = slash(.105)
    rgb, alpha = over(*empty(), (34, 4, 6), np.clip(gaussian_filter(cross, 9) * 1.9, 0, 1) * .62)
    rgb, alpha = over(rgb, alpha, (255, 40, 20), np.clip(gaussian_filter(cross, 16) * 1.2, 0, 1) * .40)
    rgb, alpha = over(rgb, alpha, (255, 52, 36), cross * .97)
    rgb, alpha = over(rgb, alpha, (255, 232, 214), slash(.040) * .95)
    return rgb, alpha * step(1 - np.maximum(np.abs(x), np.abs(y)), .005, .03)


def dxt5(rgb, alpha):
    """One size of the picture. Every block of 4 x 4 pixels gets its own two colors."""
    n = rgb.shape[0]
    if n < 4:
        rgb, alpha = np.resize(rgb.mean((0, 1)), (4, 4, 3)), np.full((4, 4), alpha.mean())
        n = 4
    cut = lambda m: m.reshape(n // 4, 4, n // 4, 4, -1).transpose(0, 2, 1, 3, 4).reshape(-1, 16, m.shape[2] if m.ndim == 3 else 1)
    pack = lambda c: (int(round(c[0] * 31 / 255)) << 11) | (int(round(c[1] * 63 / 255)) << 5) | int(round(c[2] * 31 / 255))
    open_ = lambda p: np.array([(p >> 11) * 255 / 31, (p >> 5 & 63) * 255 / 63, (p & 31) * 255 / 31])
    out = []
    for c, al in zip(cut(rgb.clip(0, 255)), cut((alpha.clip(0, 1) * 255).round())):
        al = al[:, 0].astype(int)
        hi, lo, bits = int(al.max()), int(al.min()), 0
        if hi > lo:
            for i, k in enumerate(((hi - al) * 7 / (hi - lo)).round().astype(int)):
                bits |= (0 if k == 0 else 1 if k == 7 else int(k) + 1) << 3 * i
        w = al + 1e-3                                       # colors of invisible pixels do not count
        mid = (c * w[:, None]).sum(0) / w.sum()
        axis = np.linalg.eigh(((c - mid) * w[:, None]).T @ (c - mid))[1][:, -1]
        t = (c - mid) @ axis
        seen = al > 0 if al.any() else al >= 0
        p, q = pack((mid + axis * t[seen].max()).clip(0, 255)), pack((mid + axis * t[seen].min()).clip(0, 255))
        p, q = max(p, q), min(p, q)
        color = 0
        if p > q:
            e, f = open_(p), open_(q)
            table = np.array([e, f, (2 * e + f) / 3, (e + 2 * f) / 3])
            for i, k in enumerate(((c[:, None] - table[None]) ** 2).sum(2).argmin(1)):
                color |= int(k) << 2 * i
        out.append(bytes((hi, lo)) + bits.to_bytes(6, "little") + struct.pack("<2HI", p, q, color))
    return b"".join(out)


def half(rgb, alpha):
    box = lambda m: m.reshape(m.shape[0] // 2, 2, m.shape[1] // 2, 2, *m.shape[2:]).mean((1, 3))
    al = box(alpha)
    return np.where(al[..., None] > 1e-6, box(rgb * alpha[..., None]) / np.maximum(al, 1e-6)[..., None], box(rgb)), al


def soften(rgb, alpha):
    """Spreads every edge over about two pixels. A hard edge looks like a staircase in the game. The border stays empty."""
    if len(alpha) < 32:
        return rgb, alpha
    out = gaussian_filter(alpha, SOFT)
    mix = np.stack([gaussian_filter(rgb[..., i] * alpha, SOFT) for i in range(3)], -1)
    rgb = np.where(out[..., None] > 1e-6, mix / np.maximum(out, 1e-6)[..., None], rgb)
    for side in (out[0], out[-1], out[:, 0], out[:, -1]):
        side[:] = 0
    return rgb, out


def blp(rgb, alpha):
    size, levels = rgb.shape[0], []
    while True:
        levels.append(dxt5(*soften(rgb.clip(0, 255), alpha.clip(0, 1))))
        if rgb.shape[0] == 1:
            break
        rgb, alpha = half(rgb, alpha)
    at, starts = 148 + 1024, []
    for l in levels:
        starts.append(at)
        at += len(l)
    pad = [0] * (16 - len(levels))
    return struct.pack("<4sI4B2I", b"BLP2", 1, 2, 8, 7, 1, size, size) + struct.pack("<32I", *starts, *pad, *map(len, levels), *pad) + bytes(1024) + b"".join(levels)


def model(source, wide, name):
    """A ring of the mod, made `wide` yards from the middle to the side, with another picture."""
    d = bytearray(source)
    count, at = struct.unpack_from("<2I", d, 0x44)
    old = struct.unpack_from("<f", d, at + 48 * 3)[0]
    assert count == 4 and old > 0
    for i in range(4):
        struct.pack_into("<3f", d, at + 48 * i, *(v * wide / old for v in struct.unpack_from("<3f", d, at + 48 * i)))
    for at in (0xB4, 0xD0):
        struct.pack_into("<7f", d, at, *(v * wide / old for v in struct.unpack_from("<7f", d, at)))
    path = f"SPELLS\\{name.upper()}.BLP".encode()
    assert d[0xA90:0xA97].upper() == b"SPELLS\\" and len(path) <= 26
    d[0xA90:0xAAB] = path.ljust(27, b"\0")
    return bytes(d)


if __name__ == "__main__":
    out, mod = map(Path, sys.argv[1:3])
    sharp = out.parent / "Spells1024"
    body = Path(__file__).with_name("ring-body.m2")
    zone = lambda n: mod / f"DangerZone_{n}.m2"
    # picture, then the models that show it: name, the ring of the mod it is made from, and yards from the middle to the side.
    # A ring on a boss grows with him, so it is made smaller by his size: Geddon 4, dirt mounds 2.25, Incindis about 6,
    # Anubisath Defenders 2.25 and Guardians 2.5 (their explosion reaches 20 yards), the bugs of the Twins 1.2 to 1.65 (15 yards).
    # Some models make everything at their feet larger on top of that: Anubisath 3.6 times, scarabs 1.5 times.
    for name, draw, models in (
            ("FireRing", fire, (("FireRing", body, FIRE), ("FireRingSmall", zone("W22_S12_Flame"), SMALL_FIRE),
                                ("Inferno", zone("W10_S30_Flame"), 21.5 / 4), ("IncindisNova", zone("W7_S30_Flame"), 2.70),
                                ("Flamestrike", zone("W12_S8"), 6.0), ("AnubisExplode", zone("W4_S7_Flame"), 2.6))),
            ("RunePower", rune, (("RunePower", zone("W25_S13_Arcane"), RUNE),)),
            ("PoisonPool", pool, (("PoisonPool", zone("W12_S30_Jagged"), POOL), ("KriPool", zone("W20_S120_Jagged"), 10.2))),
            ("IceShards", ice, (("IceShards", zone("W22_S12_Frost"), ICE),)),
            ("Adrenaline", burst, (("Adrenaline", body, BURST), ("BugExplode", zone("W17_S30_Jagged"), 9.6))),
            ("SandCracks", cracks, (("SandCracks", zone("W8_S30"), 9.0 / 2.25),)),
            ("Lightning", lightning, (("Lightning", zone("W23_S30"), 11.3),)),
            ("FrostClaws", claws, (("FrostClaws", zone("W7_S18_Orange"), 3.6), ("FrostClawsStart", zone("W7_S2_Orange_Fast"), 3.6))),
            ("Armageddon", sun, (("Armageddon", body, 22.0 / 4),)),
            ("LivingBomb", burning, (("LivingBomb", zone("W35_S30"), 20.0),)),
            ("SandTrap", jaws, ()),
            ("Alarm", alarm, (("Alarm", zone("W10_S2_X"), 5.0),))):
        rgb, alpha = draw()
        edge = np.concatenate([alpha[0], alpha[-1], alpha[:, 0], alpha[:, -1]]).max()
        assert edge == 0, f"{name}: the picture needs an empty edge"
        (sharp / f"{name}.blp").write_bytes(blp(rgb, alpha))
        (out / f"{name}.blp").write_bytes(blp(*half(rgb, alpha)))
        for file, source, wide in models:
            (out / f"{file}.m2").write_bytes(model(source.read_bytes(), wide, name))
            print(f"{file}: {wide * 2:.1f} yards wide")
    # The trap is an object on the floor with its own model, not an effect of a spell. For those only a flat shape was tested in the game.
    # It is there for 5 seconds and never fades. The range is 8 yards, the line is at 8.6.
    import make_breath as mb
    size = 8.6 / JAWS_EDGE
    trap = bytearray(mb.model([[(px, py, (py / size + 1) / 2, (px / size + 1) / 2) for px in (-size, size) for py in (-size, size)]], 0.2, 1.0, "SandTrap"))
    struct.pack_into("<5H", trap, 0xB00, *[32767] * 5)
    place = out.parent / "World/Kalimdor/Silithus/ActiveDoodads/AhnQirajDoor"
    place.mkdir(parents=True, exist_ok=True)
    (place / "AhnQirajSandTrap.m2").write_bytes(trap)
