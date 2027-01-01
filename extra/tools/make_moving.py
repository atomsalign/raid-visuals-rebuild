#!/usr/bin/env python3
"""Zones that move, and the pool of Loktanag.

A zone is a stack of pictures. Each picture has its own bone, which turns it or changes its size, and its own track for how visible it is.
Blizzard builds Ragnaros' fire nova and the auras of paladins in the same way. The outer edge of a zone never moves.

usage: make_moving.py OUTDIR      after make_zones.py, which draws the slashes of Sartura (needs numpy, pillow and scipy)
"""
import math, struct, sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import gaussian_filter, map_coordinates
import make_rings as mr
import make_zones as mz
from make_rings import BIG, a, clouds, empty, over, polar, r, smooth, step, x

PI = math.pi
PAINTED, FLAT = 4, 16         # painted on the ground, or a flat plate at the height of the feet. See loose() in make_breath.py


# ---- the model

class Layer:
    """One picture in a zone. half: yards from the middle to the side. piece: only a part of the drawing (left, right, top, bottom), placed at `at` degrees,
    clockwise from the front. see, size and turn: functions of the time in seconds, or numbers. turn is in degrees, against the clock.
    loop: seconds after which it starts again, for a zone without a fixed end."""
    def __init__(self, picture, see=1.0, size=1.0, turn=0.0, loop=None, piece=None, at=0.0):
        self.picture, self.see, self.size, self.turn, self.loop, self.piece, self.at = picture, see, size, turn, loop, piece, at


def keys(value, end, close):
    """The values of a function over time, without the ones a straight line already gives."""
    if not callable(value):
        return [(0, value)]
    times = np.arange(0, end + 1e-6, 1 / 30)
    if times[-1] < end - 1e-3:
        times = np.append(times, end)
    values = np.array([value(float(t)) for t in times], float)
    keep, todo = {0, len(times) - 1}, [(0, len(times) - 1)]
    while todo:
        i, j = todo.pop()
        if j - i < 2:
            continue
        line = np.interp(times[i:j + 1], times[[i, j]], values[[i, j]])
        off = np.abs(values[i:j + 1] - line)
        k = int(off.argmax())
        if off[k] > close:
            keep.add(i + k)
            todo += [(i, i + k), (i + k, j)]
    return [(int(round(times[k] * 1000)), float(values[k])) for k in sorted(keep)]


def turning(points):
    """At most 5 degrees between two keys. The game draws a straight line between two turns, and then the zone shrinks: 7% with 45 degrees, 0.1% with 5."""
    out = points[:1]
    for (t0, v0), (t1, v1) in zip(points, points[1:]):
        n = max(1, math.ceil(abs(v1 - v0) / 5))
        out += [(int(round(t0 + (t1 - t0) * k / n)), v0 + (v1 - v0) * k / n) for k in range(1, n + 1)]
    return out


def model(source, layers, half, kind, end=None, height=0.0, scale=1.0, long=None):
    """The ring model of the mod with other contents. end: seconds, after that everything stays as it is. Without it the zone goes on.
    long: seconds, for an effect the game shows once on the floor. It stays there as long as its animation is."""
    d = bytearray(source)
    loops = sorted({int(l.loop * 1000) for l in layers if l.loop})
    total = int(long * 1000) if long else 120000 if end is None else int(end * 1000) + 600000

    def add(data):
        while len(d) % 16:
            d.append(0)
        at = len(d)
        d.extend(data)
        return at

    def track(points, pack, loop=None):
        times, values = struct.pack(f"<{len(points)}I", *(t for t, _ in points)), b"".join(pack(v) for _, v in points)
        ranges = (0, 0) if loop else (1, add(struct.pack("<2I", 0, len(points) - 1)))
        return struct.pack("<hh6I", 1, loops.index(int(loop * 1000)) if loop else -1, *ranges, len(points), add(times), len(points), add(values))

    still = bytes(struct.pack("<hh6I", 0, -1, 0, 0, 0, 0, 0, 0))
    pictures = list(dict.fromkeys(l.picture for l in layers))
    n = len(layers)
    bones, sees, verts, tris, parts, batches = [], [], [], [], [], []
    for i, l in enumerate(layers):
        last = l.loop or end or 1.0
        size, turn, see = keys(l.size, last, .004), [(t, v - l.at) for t, v in turning(keys(l.turn, last, .4))], keys(l.see, last, .012)
        if end is not None and not l.loop:                              # comes up softly, and stays when it is full
            t = int(end * 1000)
            see = [(0, 0.0)] + [(max(120, k), v) if k < 120 else (k, v) for k, v in see[:1]] + [(k, v) for k, v in see[1:] if k > 120] if see[0][1] > 0 else see
            see += [(t, see[-1][1])] if see[-1][0] < t else []
            see += [(total, see[-1][1])] if total > t else []
        s = track(size, lambda v: struct.pack("<3f", v, v, v), l.loop) if len(size) > 1 or size[0][1] != 1 else still
        q = track(turn, lambda v: struct.pack("<4f", 0, 0, math.sin(math.radians(v) / 2), math.cos(math.radians(v) / 2)), l.loop) if len(turn) > 1 or turn[0][1] else still
        bones.append(struct.pack("<iIhH", -1, 512 if s != still or q != still else 0, -1, 0) + still + q + s + struct.pack("<3f", 0, 0, 0))
        sees.append(track(see, lambda v: struct.pack("<h", int(round(min(max(v, 0), 1) * 32767))), l.loop))
        if l.piece:
            u0, u1, v0, v1 = l.piece
            quad = [((u, -v), (k, m)) for m, v in ((0, v0), (1, v1)) for k, u in ((0, u0), (1, u1))]       # all in front, the bone turns them
        else:
            quad = [((-v, -u), ((u + 1) / 2, (v + 1) / 2)) for v in (-1, 1) for u in (-1, 1)]
        for (px, py), (u, v) in quad:
            verts.append(struct.pack("<3f8B3f4f", px * half / scale, py * half / scale, height / scale, 255, 0, 0, 0, i, 0, 0, 0, 0, 0, 1, u, v, 0, 0))
        p = [c for c, _ in quad]
        up = (p[1][0] - p[0][0]) * (p[2][1] - p[0][1]) - (p[1][1] - p[0][1]) * (p[2][0] - p[0][0])
        tris += [4 * i + c for c in ((0, 1, 2, 2, 1, 3) if up > 0 else (0, 2, 1, 1, 2, 3))]
        parts.append(struct.pack("<10H3f", 0, 0, 4 * i, 4, 6 * i, 6, n, 0, 1, i, 0, 0, 0))
        batches.append(struct.pack("<2B11H", kind, i, 0, i, i, 0, 0, 0, 1, pictures.index(l.picture), 0, i, 0))
    struct.pack_into("<2I", d, 0x13C, 0, 0)          # the old model has two sources of mist on its second and third bone. Without those bones the game crashes
    names = [f"SPELLS\\{p.upper()}.BLP".encode() + b"\0" for p in pictures]
    places = [(len(x), add(x)) for x in names]
    header = lambda at, count, data: struct.pack_into("<2I", d, at, count, add(data)) if count else None
    header(0x14, len(loops), struct.pack(f"<{len(loops)}I", *loops))
    struct.pack_into("<2I", d, struct.unpack_from("<I", d, 0x20)[0] + 4, 0, total)
    header(0x34, n, b"".join(bones))
    header(0x44, 4 * n, b"".join(verts))
    header(0x5C, len(pictures), b"".join(struct.pack("<4I", 0, 0, *p) for p in places))
    header(0x64, n, b"".join(sees))
    header(0x8C, n, struct.pack(f"<{n}H", *range(n)))
    header(0x94, len(pictures), struct.pack(f"<{len(pictures)}H", *range(len(pictures))))
    header(0xA4, n, struct.pack(f"<{n}H", *range(n)))
    mats = struct.unpack_from("<I", d, 0x88)[0]
    struct.pack_into("<2H", d, mats, 17 if kind == PAINTED else 29, 2)
    lists = (4 * n, add(struct.pack(f"<{4 * n}H", *range(4 * n))), 6 * n, add(struct.pack(f"<{6 * n}H", *tris)), 4 * n, add(b"".join(bytes([i, 0, 0, 0]) * 4 for i in range(n))),
             n, add(b"".join(parts)), n, add(b"".join(batches)))
    views, at = struct.unpack_from("<2I", d, 0x4C)
    for i in range(views):
        struct.pack_into("<10I", d, at + 44 * i, *lists)
    far = half * 1.1 / scale
    struct.pack_into("<7f", d, 0xB4, -far, -far, height / scale - .1, far, far, height / scale + .1, far * 1.5)
    return bytes(d)


# ---- drawing

def still_edge(R, w=.016, glow=(255, 140, 50), light=(255, 220, 150), dark=(40, 6, 0)):
    rgb, alpha = over(*empty(), dark, np.clip(1 - np.abs(r - R) / (w * 2.2), 0, 1) * .6)
    rgb, alpha = over(rgb, alpha, glow, np.clip(1 - np.abs(r - R) / w, 0, 1))
    return over(rgb, alpha, light, np.clip(1 - np.abs(r - R) / (w * .4), 0, 1))


def bright_edge(R):
    rgb, alpha = over(*empty(), (255, 70, 20), np.clip(1 - np.abs(r - R + .015) / .06, 0, 1) * .9 * (1 - step(r, R + .02, R + .03)))
    return over(rgb, alpha, (255, 245, 220), np.clip(1 - np.abs(r - R) / .026, 0, 1))


def alarm_red(R):
    return over(*empty(), (255, 30, 10), (r < R) * .80)


def cut(rgb, alpha, piece, size):
    """A part of the drawing as its own picture."""
    left, right, top, bottom = piece
    row = ((top + (np.arange(size) + .5) / size * (bottom - top)) + 1) / 2 * BIG - .5
    col = ((left + (np.arange(size) + .5) / size * (right - left)) + 1) / 2 * BIG - .5
    take = lambda m: map_coordinates(m, np.meshgrid(row, col, indexing="ij"), order=1, mode="nearest")
    see = take(alpha)
    return np.stack([take(rgb[..., i] * alpha) for i in range(3)], -1) / np.maximum(see, 1e-6)[..., None], see


def beat(t, hits, fade):
    return max([1 - (t - h) / fade for h in hits if 0 <= t - h < fade] + [0])


def flash(t, start, first, last, end):
    """Flashes that get faster: `first` to `last` times per second."""
    if t < start:
        return 0
    s, long = t - start, end - start
    return .5 - .5 * math.cos(2 * PI * (first * s + (last - first) * s * s / (2 * long)))


def armageddon():
    """The sun grows and beats faster and faster. After 8 seconds he explodes."""
    R, hits = mr.SUN_EDGE, (0, 2, 3.6, 4.8, 5.7, 6.4, 6.9, 7.3, 7.65)
    rgb, alpha = mr.sun()
    wave = over(*empty(), (255, 90, 20), np.clip(1 - np.abs(r - .86) / .10, 0, 1) ** 1.5 * .9)
    wave = over(*wave, (255, 230, 170), np.clip(1 - np.abs(r - .89) / .03, 0, 1) * .95)
    pictures = {"ArmaEdge": (rgb, alpha * step(r, .86, .90)), "ArmaSun": (rgb, alpha * (1 - step(r, .84, .88))), "ArmaRed": alarm_red(R),
                "ArmaWave": wave, "ArmaBright": bright_edge(R)}
    b = lambda t: beat(t, hits, .33)
    layers = [Layer("ArmaEdge"), Layer("ArmaRed", lambda t: b(t) * (.12 + .88 * max(0, (t / 8 - .45) / .55))),
              Layer("ArmaSun", size=lambda t: (.15 + .85 * t / 8) * (1 + .10 * b(t)) * .98)]
    for k in range(3):                                                  # three waves take turns, because they overlap at the end
        own = hits[k::3]
        age = lambda t, own=own: min([t - h for h in own if t >= h] + [9])
        layers.append(Layer("ArmaWave", lambda t, age=age: (1 - age(t) / .75) ** .6 if age(t) < .75 else 0, lambda t, age=age: .1 + .9 * min(age(t) / .75, 1)))
    layers.append(Layer("ArmaBright", lambda t: b(t) * (.3 + .7 * t / 8)))
    return pictures, layers


ARC, ARCS = (.77, .985, -.195, .195), 24
BIT, BITS, STEP, SOFT = (.77, .985, -.115, .115), 6, 6, 5      # the front of the fire: pieces of 6 degrees. Their ends fade over 5 degrees and overlap
BLOCK, BLOCKS = (.76, .96, -.16, .16), 20


def fuse():
    """Living Bomb: a spark runs around the edge. When the circle is full, after 8 seconds, the player explodes."""
    R = mr.BURNING_EDGE
    rgb, alpha = mr.burning()
    fire = rgb, alpha * (1 - step(r, .60, .66))
    base = over(*empty(), (140, 30, 8), (r < R) * (.05 + .13 * step(r, .5, R)))
    edge = still_edge(R - .004, .030)
    base = over(*base, edge[0], edge[1] * .85 * (1 - step(r, .970, .995)))

    def arc(wide):
        """A piece of the burning edge. Both ends fade out, and the next piece fades in there, so you see no seam."""
        wide, soft = math.radians(wide + SOFT) / 2, math.radians(SOFT)
        w = np.clip((wide - np.abs(a)) / soft, 0, 1) ** .7 * (x > 0)
        rgb, alpha = over(*empty(), (255, 80, 16), np.clip(1 - np.abs(r - R + .045) / .10, 0, 1) ** 1.2 * .85 * (1 - step(r, R + .01, R + .02)))
        rgb, alpha = over(rgb, alpha, (255, 170, 60), np.clip(1 - np.abs(r - R + .01) / .036, 0, 1) * (1 - step(r, R + .015, R + .025)))
        rgb, alpha = over(rgb, alpha, (255, 246, 215), np.clip(1 - np.abs(r - R + .006) / .020, 0, 1))
        return rgb, alpha * w

    spark = over(*empty(), (255, 130, 30), np.clip(1 - r / .92, 0, 1) ** 1.6)
    spark = over(*spark, (255, 252, 235), np.clip((.42 - r) / .22, 0, 1))
    pictures = {"FuseBase": base, "FuseRed": alarm_red(R), "FuseFire": fire, "FuseArc": cut(*arc(360 / ARCS), ARC, 512), "FuseBit": cut(*arc(STEP), BIT, 512), "FuseSpark": cut(*spark, (-1, 1, -1, 1), 256), "FuseBright": bright_edge(R)}
    f = lambda t: flash(t, 6.4, 2, 2.375, 8)
    layers = [Layer("FuseBase"), Layer("FuseRed", lambda t: f(t) * .9), Layer("FuseFire", size=lambda t: .85 + .25 * t / 8, turn=lambda t: -20 * t)]
    wide, at = 360 / ARCS, lambda t: 360 * t / 7.85                     # at: how far the spark is, in degrees
    # The front moves along with the spark: small pieces that slide out from under each other at the start.
    # The pieces that stay behind come up while the front still covers them, so nothing pops up.
    layers += [Layer("FuseArc", lambda t, k=k: min(max(at(t) / wide - k - 1, 0), 1), piece=ARC, at=(k + .5) * wide - SOFT / 2) for k in range(ARCS)]
    layers += [Layer("FuseBit", lambda t, k=k: min(max((at(t) - k * STEP) / (STEP if k == 0 else STEP / 2), 0), 1),
                     turn=lambda t, k=k: STEP / 2 + SOFT / 2 - 1 - max(min(at(t), 360) - k * STEP, 0 if k == 0 else STEP), piece=BIT) for k in range(BITS - 1, -1, -1)]
    layers += [Layer("FuseSpark", lambda t: 1 if t < 7.85 else 0, turn=lambda t: -360 * min(t / 7.85, 1), piece=(R - .15, R + .13, -.14, .14)), Layer("FuseBright", f)]
    return pictures, layers


def clock():
    """Burning Adrenaline: one block for each second. The player explodes after 20 seconds."""
    R = mr.BURST_EDGE
    leave, mr.leave = mr.leave, lambda rgb, alpha, *_: (rgb, alpha)
    rgb, alpha = mr.burst()
    mr.leave = leave
    base = over(*empty(), (120, 18, 6), (r < R) * (.10 + .12 * step(r, .4, R)))
    base = over(*base, rgb, alpha * (1 - step(r, R - .05, R - .02)) * .65)
    edge = still_edge(R)
    base = over(*base, edge[0], edge[1] * .95)
    g = step(PI / BLOCKS - .022 - np.abs(a), 0, .012) * step(r, .80, .812) * (1 - step(r, .925, .937))
    block = over(*over(*empty(), (255, 96, 20), g * .92), (255, 226, 150), np.clip(gaussian_filter(g, 1.5) - gaussian_filter(g, 7), 0, 1) * g * 2.4)
    pictures = {"ClockBase": base, "ClockRed": alarm_red(R), "ClockBlock": cut(*block, BLOCK, 256), "ClockArrow": leave(*empty(), .43, (255, 214, 110), (22, 3, 0), shadow=(15, 3.6)),
                "ClockWhite": leave(*empty(), .43, (255, 250, 235), (22, 0, 0), shadow=(15, 3.6), solid=True), "ClockBright": bright_edge(R)}
    f = lambda t: flash(t, 15, 1, 2.8, 20)
    layers = [Layer("ClockBase"), Layer("ClockRed", lambda t: f(t) * min(1, (t - 15) / 2 + .3))]
    layers += [Layer("ClockBlock", lambda t, k=k: min(max((t - k) / .15, 0), 1), piece=BLOCK, at=(k + .5) * 360 / BLOCKS) for k in range(BLOCKS)]
    layers += [Layer("ClockArrow", lambda t: 1 - step(t, 14.9, 15.05)), Layer("ClockWhite", lambda t: step(t, 14.9, 15.05), lambda t: 1 + .06 * f(t)), Layer("ClockBright", f)]
    return pictures, layers


# The colors of a wave: the floor, the wave, its front, the line at the front, the arrows, and the dark around them.
FIRE = (130, 26, 8), (225, 60, 10), (255, 170, 60), (255, 245, 210), (255, 214, 110), (40, 4, 0)
SLIME = (34, 78, 10), (84, 168, 24), (176, 240, 70), (240, 255, 205), (226, 255, 170), (8, 26, 0)
ARCANE = (92, 16, 92), (196, 48, 190), (255, 132, 240), (255, 232, 255), (255, 206, 250), (34, 0, 36)


def crackle(seed, colors):
    """Arcs of mana from the middle of a wave to its front."""
    rng, R = np.random.default_rng(seed), BOOM_EDGE
    thick, thin = [], []
    for i in range(5):
        t, q = (i + rng.uniform(-.28, .28)) * 2 * math.pi / 5, rng.uniform(.10, .18)
        line = [(q, t)]
        while q < R - .07:
            q, t = min(q + rng.uniform(.05, .10), R - .05), t + rng.uniform(-.13, .13) / max(q, .35)
            line.append((q, t))
        thick.append(line)
        for k in rng.choice(range(2, len(line) - 2), 2, replace=False):     # two branches
            (q, t), side, twig = line[k], rng.choice((-1, 1)), [line[k]]
            for _ in range(3):
                q, t = min(q + rng.uniform(.03, .07), R - .05), t + side * rng.uniform(.04, .13) / max(q, .35)
                twig.append((q, t))
            thin.append(twig)
    at = lambda line: [(BIG + BIG * q * math.cos(t), BIG + BIG * q * math.sin(t)) for q, t in line]
    draw = lambda lines, wide: mr.smooth(lambda d: [d.line(at(l), fill=255, width=wide, joint="curve") for l in lines])
    core = np.maximum(draw(thick, 7), draw(thin, 4) * .8)
    rgb, alpha = over(*empty(), colors[1], np.clip(mr.gaussian_filter(core, 9) * 2.6, 0, 1) * .75)
    rgb, alpha = over(rgb, alpha, colors[2], np.clip(mr.gaussian_filter(core, 2.5) * 1.6, 0, 1) * .85)
    return over(rgb, alpha, (255, 250, 255), core)


def boom(seconds, last, name="Boom", colors=FIRE):
    """Anubisaths, the bugs of the Twins, Incindis, Grobbulus and Kel'Thuzad: a wave grows from the middle. It explodes when the wave reaches the edge.
    last: how many seconds before that it starts to flash."""
    R, (floor, fill, front, light, arrows, dark) = BOOM_EDGE, colors
    base = over(*empty(), floor, (r < R) * (.10 + .12 * step(r, .4, R)))
    if colors is FIRE:
        edge = still_edge(R)
    else:
        edge = over(*empty(), dark, step(1 - np.abs(r - R) / .034, 0, .6) * .8)
        edge = over(*edge, fill, step(1 - np.abs(r - R) / .017, 0, .6))
        edge = over(*edge, light, step(1 - np.abs(r - R) / .006, 0, .8) * .9)
    wave = over(*empty(), fill, (r < R) * (.20 + .45 * step(r, .45, R) ** 2))
    if colors is SLIME:                                                     # bubbles in the slime
        rng = np.random.default_rng(11)
        for _ in range(46):
            t, q, size = rng.uniform(0, 2 * math.pi), rng.uniform(.60, .84), rng.uniform(.012, .034)
            away = np.hypot(mr.x - q * math.cos(t), mr.y - q * math.sin(t))
            wave = over(*over(*wave, front, (away < size) * .22), light, step(1 - np.abs(away - size) / .006, 0, .8) * .75)
    wave = over(*wave, front, np.clip(1 - np.abs(r - R + .02) / .035, 0, 1) * .95)
    wave = over(*wave, light, np.clip(1 - np.abs(r - R + .02) / .012, 0, 1))
    arrow = lambda color, solid: mr.leave(*empty(), .43, color, dark, shadow=(12, 3), solid=solid)
    pictures = {"Base": over(*base, *edge), "Wave": (wave[0], wave[1] * (1 - step(r, R + .01, R + .03))), "Arrow": arrow(arrows, False),
                "White": arrow((255, 250, 235), True), "Bright": bright_edge(R)}
    start = seconds - last
    f, end = lambda t: flash(t, start, 2, 2.6, seconds), lambda t: step(t, start - .1, start + .05)
    grow = lambda t: .06 + .94 * min(t / seconds, 1)
    sparks = []
    if colors is ARCANE:                                                    # crackles: first now and then, at the end with the flashes of the edge
        pictures |= {"Spark1": crackle(3, colors), "Spark2": crackle(8, colors)}
        pop = lambda t, at: max(0.0, min((t - at) / .05, 1, (at + .34 - t) / .22)) if at <= t <= at + .34 else 0.0
        times = ((.7, 1.9, 2.95), (1.35, 2.45))
        sparks = [Layer(name + "Spark1", lambda t: max([pop(t, a) for a in times[0]] + [f(t) * .9]), grow, lambda t: 40.0 * (t > 1.5) + 25.0 * (t > 2.7)),
                  Layer(name + "Spark2", lambda t: max([pop(t, a) for a in times[1]] + [step(t, start, seconds) * .8]), grow)]
    return {name + k: v for k, v in pictures.items()}, [Layer(name + "Base"), Layer(name + "Wave", size=grow), *sparks, Layer(name + "Arrow", lambda t: 1 - end(t)),
                      Layer(name + "White", end, lambda t: 1 + .06 * f(t)), Layer(name + "Bright", f)]


def locusts():
    """Anub'Rekhan, Locust Swarm: two swarms fly around him, in both directions. It is not a timer."""
    R, rng = BOOM_EDGE, np.random.default_rng(4)
    base = over(*empty(), (70, 62, 14), (r < R) * (.10 + .14 * step(r, .5, R)))
    base = over(*base, (20, 16, 0), step(1 - np.abs(r - R) / .030, 0, .6) * .8)
    base = over(*base, (196, 180, 50), step(1 - np.abs(r - R) / .014, 0, .6))
    base = over(*base, (255, 250, 190), step(1 - np.abs(r - R) / .005, 0, .8) * .9)
    def swarm(count, near, far, way):
        bodies, wings = [], []
        for i in range(count):                                              # spread evenly, or they look like specks and lumps
            t, q, s = (i + rng.uniform(-.3, .3)) * 2 * math.pi / count, near + (far - near) * ((i * .618) % 1), rng.uniform(1.4, 1.9)
            h = t + way * math.pi / 2 + rng.uniform(-.35, .35)               # the way it flies
            at = lambda f, w: (BIG + BIG * (q * math.cos(t) + s * (f * math.cos(h) - w * math.sin(h))), BIG + BIG * (q * math.sin(t) + s * (f * math.sin(h) + w * math.cos(h))))
            bodies.append([at(.026, 0), at(.008, .007), at(-.024, .004), at(-.024, -.004), at(.008, -.007)])
            wings += [[at(.010, .004), at(-.006, .030), at(-.022, .022)], [at(.010, -.004), at(-.006, -.030), at(-.022, -.022)]]
        body, wing = (mr.smooth(lambda d: [d.polygon(p, fill=255) for p in shapes]) for shapes in (bodies, wings))
        rgb, alpha = over(*empty(), (16, 12, 0), np.clip(mr.gaussian_filter(np.maximum(body, wing), 5) * 1.8, 0, 1) * .5)
        rgb, alpha = over(rgb, alpha, (206, 196, 110), wing * .55)
        return over(rgb, alpha, (250, 236, 130), body * .95)
    pictures = {"SwarmBase": base, "SwarmOut": swarm(40, .70, .88, 1), "SwarmIn": swarm(12, .42, .58, -1)}
    return pictures, [Layer("SwarmBase"), Layer("SwarmOut", turn=lambda t: -30 * t, loop=12), Layer("SwarmIn", turn=lambda t: 30 * t, loop=12)]


def power():
    """Rune of Power: the runes turn one way and the squares the other. The color stays still, and energy flows out of the middle."""
    k = mr.RUNE_EDGE
    at = lambda q, t: (BIG + q * BIG * math.cos(t), BIG + q * BIG * math.sin(t))

    def lines(paint):
        im = Image.new("L", (BIG * 2, BIG * 2))
        paint(ImageDraw.Draw(im))
        line = np.asarray(im.resize((BIG, BIG), Image.LANCZOS)) / 255.
        glow = gaussian_filter(line, 9)
        w = line.clip(0, 1)[..., None]
        return np.array([140, 45, 215.]) * (1 - w) + np.array([238, 205, 255.]) * w, np.maximum(line * .97, glow / glow.max() * .5) * step(1 - r, .005, .03)

    ring = lambda d, q, w: d.ellipse([BIG - q * BIG, BIG - q * BIG, BIG + q * BIG, BIG + q * BIG], outline=255, width=w)

    def squares(d):
        for s in (0, PI / 4):
            p = [at(k * .84, s + i * PI / 2) for i in range(4)]
            d.line(p + [p[0]], fill=190, width=8)
        for i in range(8):
            q = at(k * .84, i * PI / 4)
            d.ellipse([q[0] - 26, q[1] - 26, q[0] + 26, q[1] + 26], fill=0, outline=255, width=8)

    def runes(d):
        rng = np.random.default_rng(11)
        for i in range(32):
            if i % 4 == 0:
                continue
            t = i * PI / 16
            u, o = np.array([math.cos(t), math.sin(t)]), np.array(at(k * .919, t))
            v = np.array([-u[1], u[0]])
            pt = lambda h, w: tuple(o + (u * h + v * w) * 46)
            d.line([pt(-1, 0), pt(1, 0)], fill=255, width=9)
            for _ in range(2):
                h, s = rng.choice([-.6, -.1, .4, .9]), rng.choice([-1, 1])
                d.line([pt(h, 0), pt(h - rng.choice([.5, -.4]), .55 * s)], fill=255, width=9)

    circles = lines(lambda d: [ring(d, k * q, w) for q, w in ((1, 18), (.84, 8), (.44, 8), (.39, 4))])
    pictures = {"PowerFill": over(*empty(), (140, 45, 215), (r < k) * (.24 + .12 * step(r, .3, k))), "PowerCore": over(*empty(), (170, 80, 240), (1 - step(r, 0, k * .62)) * .55),
                "PowerWave": over(*empty(), (200, 130, 255), np.clip(1 - np.abs(r - .78) / .16, 0, 1) ** 1.6 * .55), "PowerStar": lines(squares), "PowerRunes": lines(runes), "PowerRings": circles}
    layers = [Layer("PowerFill"), Layer("PowerCore", lambda t: .675 - .325 * math.cos(2 * PI * t / 4), loop=4),
              Layer("PowerWave", lambda t: math.sin(PI * t / 4) * .9, lambda t: .15 + .85 * t / 4, loop=4),
              Layer("PowerStar", turn=lambda t: 360 * t / 48, loop=48), Layer("PowerRunes", turn=lambda t: -360 * t / 48, loop=48), Layer("PowerRings")]
    return pictures, layers


def spin():
    """Sartura: the slashes turn along with her, once every 2 seconds."""
    return {}, [Layer("SarturaWhirl", turn=lambda t: -180 * t, loop=2)]


def quicksand():
    """Kurinnaxx, Sand Trap: sand turns and sinks into a dark hole. The game does not tell when the trap goes off, so this is not a timer.
    Dark inside, with a dark line around the edge, because the floor has the color of sand too."""
    R, inside = mr.TRAP_EDGE, r < mr.TRAP_EDGE
    base = over(*empty(), (52, 26, 12), inside * (.42 + .16 * step(r, .45, R)))
    base = over(*base, (14, 5, 3), (1 - step(r, .04, .40)) * .92)
    base = over(*base, (24, 6, 2), step(1 - np.abs(r - R) / .050, 0, .7) * .9)
    base = over(*base, (255, 70, 20), step(1 - np.abs(r - R) / .024, 0, .6))
    base = over(*base, (255, 226, 170), step(1 - np.abs(r - R) / .009, 0, .8) * .95)
    arms = np.sin(3 * (a - 1.9 * np.log(np.maximum(r, .03))) + 2.2 * (clouds(5, 6) - .5))
    there = step(r, .06, .22) * (1 - step(r, R - .10, R - .03))
    sand = over(*over(*empty(), (30, 13, 6), step(arms, 0, .9) * .50 * there), (255, 214, 150), step(arms, .80, 1) * .72 * there)
    pictures = {"TrapBase": base, "TrapSand": sand, "TrapArrow": mr.leave(*empty(), .43, (255, 250, 238), (20, 6, 2), shadow=(9, 3.6))}
    return pictures, [Layer("TrapBase"), Layer("TrapSand", turn=lambda t: -30 * t, loop=12), Layer("TrapArrow")]


# ---- Timbermaw Hold. The nightmare is violet with a red heart, the furbolgs are the color of wood and embers.

NIGHT = (54, 14, 74), (120, 40, 160), (200, 110, 235), (246, 220, 255), (232, 196, 255), (14, 0, 22)
BLOOD = (120, 8, 24), (214, 24, 44), (255, 104, 96)
BEAR = (84, 44, 16), (196, 104, 34), (255, 178, 84), (255, 240, 208), (255, 220, 160), (28, 10, 0)


def spot(q, t):
    return BIG + BIG * q * math.cos(t), BIG + BIG * q * math.sin(t)


def shapes(polygons):
    return mr.smooth(lambda d: [d.polygon(p, fill=255) for p in polygons])


def colored_edge(R, colors):
    rgb, alpha = over(*empty(), colors[5], step(1 - np.abs(r - R) / .034, 0, .6) * .8)
    rgb, alpha = over(rgb, alpha, colors[1], step(1 - np.abs(r - R) / .017, 0, .6))
    return over(rgb, alpha, colors[3], step(1 - np.abs(r - R) / .006, 0, .8) * .9)


def timer(name, colors, seconds, last, wave, turn=0.0):
    """A floor, a wave that grows to the edge, and arrows that turn white in the last seconds."""
    R, start = BOOM_EDGE, seconds - last
    base = over(*over(*empty(), colors[0], (r < R) * (.16 + .20 * step(r, .3, R))), *colored_edge(R, colors))
    arrow = lambda color, solid: mr.leave(*empty(), .43, color, colors[5], shadow=(12, 3), solid=solid)
    pictures = {"Base": base, "Wave": wave, "Arrow": arrow(colors[4], False), "White": arrow((255, 250, 235), True), "Bright": bright_edge(R)}
    f, end = lambda t: flash(t, start, 2, 2.6, seconds), lambda t: step(t, start - .1, start + .05)
    return {name + k: v for k, v in pictures.items()}, [Layer(name + "Base"), Layer(name + "Wave", size=lambda t: .09 + .91 * min(t / seconds, 1), turn=turn),
            Layer(name + "Arrow", lambda t: 1 - end(t)), Layer(name + "White", end, lambda t: 1 + .06 * f(t)), Layer(name + "Bright", f)]


def thorn(q, t, long, wide, bend):
    """A bent thorn. q: where its foot is. long: how far it reaches, negative goes to the middle."""
    f = np.linspace(0, 1, 9)
    line = [(q + long * k, t + bend * k * k, wide * (1 - k) ** .8 / max(q, .2)) for k in f]
    return [spot(y, u - w) for y, u, w in line] + [spot(y, u + w) for y, u, w in line[::-1]]


def thorns():
    """Peroth'arn, Flames of Purgation: a wreath of thorns grows to the edge, red inside."""
    rng, q, n = np.random.default_rng(6), .835, 20
    wave = over(*empty(), BLOOD[0], (r < q) * (.30 + .45 * step(r, .25, q) ** 2))
    wave = over(*wave, BLOOD[1], np.clip(1 - np.abs(r - q + .05) / .13, 0, 1) * .65)
    out = [thorn(q, (i + rng.uniform(-.15, .15)) * 2 * PI / n, rng.uniform(.095, .112), .030, .08) for i in range(n)]
    vine = lambda amp, w: mr.smooth(lambda d: d.line([spot(q + amp * math.sin(11 * t + 3.2), t) for t in np.linspace(0, 2 * PI, 361)], fill=255, width=w, joint="curve"))
    m = np.maximum(shapes(out + [thorn(q, (i + .5) * 2 * PI / n, -.085, .022, -.08) for i in range(n)]), np.maximum(vine(.018, 20), vine(-.018, 14)))
    wave = over(*wave, NIGHT[5], np.clip(gaussian_filter(m, 7) * 2, 0, 1) * .75)
    wave = over(*over(*wave, NIGHT[1], m * .95), NIGHT[2], np.clip(gaussian_filter(m, 2) - gaussian_filter(m, 8), 0, 1) * 2.7)
    wave = over(*wave, BLOOD[2], np.clip(1 - np.abs(r - q + .045) / .016, 0, 1) * .9)
    return timer("Thorn", NIGHT, 8.0, 1.5, (wave[0], wave[1] * (1 - step(r, .965, .975))), lambda t: -5 * t)


def claw(t, near, far, apart=.10, wide=.036, bend=.10):
    """Three claw marks next to each other, from the middle to the edge."""
    out, f = [], np.linspace(0, 1, 17)
    for j in (-1, 0, 1):
        q0, q1 = near + (.05 if j else 0), far - (.05 if j else 0)
        line = [(q0 + (q1 - q0) * k, j * apart + bend * math.sin(k * PI), wide * math.sin(PI * min(max(k, .02), .98) ** .75) + .001) for k in f]
        at = lambda q, s: (BIG + BIG * (q * math.cos(t) - s * math.sin(t)), BIG + BIG * (q * math.sin(t) + s * math.cos(t)))
        out.append([at(q, s - w) for q, s, w in line] + [at(q, s + w) for q, s, w in line[::-1]])
    return out


def torn(rgb, alpha, m):
    rgb, alpha = over(rgb, alpha, (20, 4, 0), np.clip(gaussian_filter(m, 8) * 2.2, 0, 1) * .8)
    rgb, alpha = over(rgb, alpha, (120, 14, 0), m)
    rgb, alpha = over(rgb, alpha, (255, 120, 40), np.clip(m - gaussian_filter(m, 5), 0, 1) * 2.2 * m)
    return over(rgb, alpha, BEAR[3], np.clip(m - gaussian_filter(m, 2.2), 0, 1) * 2 * m)


def front(rgb, alpha, R):
    rgb, alpha = over(rgb, alpha, BEAR[2], np.clip(1 - np.abs(r - R + .02) / .035, 0, 1) * .95)
    rgb, alpha = over(rgb, alpha, BEAR[3], np.clip(1 - np.abs(r - R + .02) / .012, 0, 1))
    return rgb, alpha * (1 - step(r, R + .01, R + .03))


def roar():
    """Kodiak, Fearful Roar: claw marks tear outwards between the arrows."""
    R = BOOM_EDGE
    wave = over(*empty(), BEAR[1], (r < R) * (.10 + .42 * step(r, .45, R) ** 2))
    return timer("Roar", BEAR, 4.0, 1.2, front(*torn(*wave, shapes([p for i in range(6) for p in claw(i * PI / 3, .40, .90)])), R))


STRIKE = 60             # degrees to each side. Open-source servers use 120 degrees for this kind of spell, as for Wing Buffet


def strike():
    """Partath, Leeching Strike: a band with the carvings of the furbolgs runs forward from his feet."""
    R, half, n = BOOM_EDGE, math.radians(STRIKE), 9
    side = r * np.sin(half - np.abs(a))                                 # how far inside the two straight sides
    side = np.where(np.abs(a) > half, -r * np.sin(np.minimum(np.abs(a) - half, PI / 2)), np.where(half - np.abs(a) > PI / 2, r, side))
    inside = step(side, -.002, .004) * (r < R)
    depth = np.minimum(side, R - r)
    line = lambda w: step(1 - np.abs(depth) / w, 0, .6)
    base = over(*empty(), BEAR[0], inside * (.20 + .20 * step(r, .3, R)))
    base = over(*over(*over(*base, BEAR[5], line(.034) * .8), BEAR[1], line(.017)), BEAR[3], line(.006) * .9)
    zigzag = mr.smooth(lambda d: d.line([spot(.90 if i % 2 else .79, -half + i * half / n) for i in range(2 * n + 1)], fill=255, width=24, joint="curve"))
    m = np.maximum(zigzag, np.clip(1 - np.abs(r - .745) / .013, 0, 1)) * inside
    wave = over(*empty(), BEAR[1], inside * (.10 + .42 * step(r, .45, R) ** 2))
    wave = over(*over(*wave, (20, 6, 0), np.clip(gaussian_filter(m, 7) * 2, 0, 1) * .8 * inside), BEAR[2], m)
    wave = front(*torn(*wave, shapes(claw(0, .26, .71, .085, .020, .035)) * inside), R)
    bright = over(*over(*empty(), (255, 70, 20), step(1 - np.abs(depth) / .038, 0, 1) * .9), (255, 245, 220), line(.020))
    pictures = {"StrikeBase": base, "StrikeWave": (wave[0], wave[1] * inside), "StrikeBright": bright}
    pictures = {k: (np.rot90(rgb).copy(), np.rot90(alpha).copy()) for k, (rgb, alpha) in pictures.items()}     # forward is the top of a picture
    return pictures, [Layer("StrikeBase"), Layer("StrikeWave", size=lambda t: .09 + .91 * min(t / 3.5, 1)), Layer("StrikeBright", lambda t: flash(t, 2.3, 2, 2.6, 3.5))]


def mud():
    """Loktanag, Infected Secretion: dark mud with roots and green boils. It stays still, because more of them lie in his room."""
    R, rng = BOOM_EDGE, np.random.default_rng(5)
    edge = R - .022 + .009 * np.sin(7 * a + 2) + .007 * np.sin(12 * a + 1) + .005 * np.sin(4 * a)
    inside = r < edge
    rgb, alpha = over(*empty(), (50, 16, 58), inside * (.50 + .20 * step(clouds(31, 5), .38, .68)))
    rgb, alpha = over(rgb, alpha, (96, 34, 104), inside * .50 * step((r - edge) / .20, -1, -.06))
    roots = []
    for j in range(11):
        t, w, long = j * 2 * PI / 11 + rng.uniform(-.1, .1), rng.choice((-1, 1)), rng.uniform(.26, .34)
        roots += [thorn(R - .03, t, -long, .030, .32 * w), thorn(R - .03 - long * .4, t + .051 * w, -.13, .016, -.22 * w), thorn(R - .03 - long * .62, t + .123 * w, -.09, .011, .30 * w)]
    m = shapes(roots) * inside
    rgb, alpha = over(rgb, alpha, (14, 0, 20), np.clip(gaussian_filter(m, 7) * 2, 0, 1) * .8 * inside)
    rgb, alpha = over(*over(rgb, alpha, (128, 52, 132), m * .95), (206, 130, 206), np.clip(gaussian_filter(m, 2) - gaussian_filter(m, 7), 0, 1) * 2 * m)
    rng, boils = np.random.default_rng(4), []
    while len(boils) < 13:
        s = rng.choice([.05, .065, .08, .032])
        t, q = rng.uniform(0, 2 * PI), rng.uniform(.68 + s, R - .045 - s)
        b = q * math.cos(t), q * math.sin(t), s
        if all(math.hypot(b[0] - o[0], b[1] - o[1]) > s + o[2] + .02 for o in boils):
            boils.append(b)
    for bx, by, s in boils:
        d = np.hypot(mr.x - bx, mr.y - by)
        rgb, alpha = over(rgb, alpha, (8, 14, 0), step(1 - np.abs(d - s * 1.08) / (s * .35), 0, 1) * .45)
        rgb, alpha = over(rgb, alpha, (104, 176, 30), (d < s) * (.55 + .4 * (1 - np.clip(d / s, 0, 1))))
        rgb, alpha = over(rgb, alpha, (200, 255, 90), step(1 - np.abs(d - s) / .007, 0, .8) * .85)
        rgb, alpha = over(rgb, alpha, (244, 255, 190), step(1 - d / (s * .34), 0, .9) * .95)
    rgb, alpha = over(rgb, alpha, (16, 0, 22), step(1 - np.abs(r - edge - .013) / .012, 0, 1) * .8)
    rgb, alpha = over(rgb, alpha, (176, 236, 70), step(1 - np.abs(r - edge) / .012, 0, .7))
    return {"Mud": mr.leave(rgb, alpha, .43, (240, 255, 220), (16, 0, 22))}, [Layer("Mud")]


PLAGUE = (58, 70, 14), (150, 160, 40), (226, 232, 110), (250, 255, 210), (16, 20, 0)          # floor, edge, light, arrows, dark
FROST = (96, 176, 226), (150, 216, 250), (236, 250, 255), (6, 30, 58)
SHADOW = (26, 4, 46), (122, 40, 190), (226, 150, 255), (244, 222, 255), (6, 0, 14)
pulse = lambda t, every, up, down: step(t % every, 0, up) * (1 - step(t % every, up, down))


def stripes(lines):
    """Lines with their own width: points, pixels."""
    return mr.smooth(lambda d: [d.line(points, fill=255, width=wide, joint="curve") for points, wide in lines])


def ringed(rgb, alpha, R, color, light, dark, w=.016):
    rgb, alpha = over(rgb, alpha, dark, step(1 - np.abs(r - R) / (w * 2.1), 0, .6) * .8)
    rgb, alpha = over(rgb, alpha, color, step(1 - np.abs(r - R) / w, 0, .6))
    return over(rgb, alpha, light, step(1 - np.abs(r - R) / (w * .38), 0, .8) * .9)


def glow(m, wide, strong):
    return np.clip(gaussian_filter(m, wide) * strong, 0, 1)


def scarabs():
    """Anubisaths, Plague: scarabs crawl around the edge. They light up every 3 seconds, when it hurts."""
    R, n, s, body, legs, backs = BOOM_EDGE, 12, .088, [], [], []
    for i in range(n):
        t = i * 2 * PI / n
        u, v, way = .80 * math.cos(t), .80 * math.sin(t), t + PI / 2
        at = lambda x, y: (BIG + BIG * (u + s * (x * math.cos(way) - y * math.sin(way))), BIG + BIG * (v + s * (x * math.sin(way) + y * math.cos(way))))
        oval = lambda x, w, h: [at(x + w * math.cos(z), h * math.sin(z)) for z in np.linspace(0, 2 * PI, 24)]
        body += [oval(-.25, .72, .52), oval(.52, .26, .42), oval(.86, .17, .24)]
        legs += [([at(x, y * side) for x, y in leg], 11) for side in (1, -1) for leg in (((.5, .3), (.85, .72), (1.15, .62)), ((0, .45), (.02, .9), (.28, 1.05)), ((-.5, .35), (-.72, .85), (-1.05, .95)))]
        backs += [([at(.26, 0), at(-.95, 0)], 7), ([at(.28, -.45), at(.28, .45)], 7)]
    b, l, c = shapes(body), stripes(legs), stripes(backs)
    bug = over(*empty(), (12, 14, 0), glow(np.maximum(b, l), 8, 2) * .8)
    bug = over(*over(*bug, (30, 34, 8), l), (92, 104, 22), b)
    bug = over(*over(*bug, (190, 200, 84), np.clip(b - gaussian_filter(b, 7), 0, 1) * 1.5 * b), (20, 24, 2), c * b)
    lit = over(*over(*empty(), (214, 240, 90), glow(b, 9, 1) * .8), (246, 255, 190), b * .95)
    lit = over(*lit, (70, 90, 10), c * b)
    base = over(*empty(), PLAGUE[0], (r < R) * (.24 + .30 * step(clouds(25, 5), .38, .70)))
    base = over(*base, PLAGUE[1], (r < R) * .45 * step((r - R) / .20, -1, -.05))
    base = over(*base, PLAGUE[1], np.clip(1 - np.abs(r - .655) / .008, 0, 1) * .8)
    base = ringed(*base, R, PLAGUE[1], PLAGUE[2], PLAGUE[4])
    pictures = {"ScarabBase": mr.leave(*base, .34, PLAGUE[3], PLAGUE[4], size=.85, shadow=(12, 3)), "ScarabBug": bug, "ScarabLit": lit}
    return pictures, [Layer("ScarabBase"), Layer("ScarabBug", turn=lambda t: 20 * t), Layer("ScarabLit", lambda t: pulse(t, 3, .15, .9) * (t > 2.9), turn=lambda t: 20 * t)]


def shelter():
    """Sapphiron, Icebolt: hide behind this player. A calm snowflake, and arrows that go to the middle. No red and no flashes, because this is a good place."""
    R, lines = BOOM_EDGE, []
    for i in range(6):
        t = i * PI / 3
        lines.append(([spot(.10, t), spot(.80, t)], 15))
        for q, long in ((.39, .11), (.55, .15), (.70, .11)):
            x, y = spot(q, t)
            lines += [([(x, y), (x + BIG * long * math.cos(t + side * PI / 3), y + BIG * long * math.sin(t + side * PI / 3))], 15) for side in (1, -1)]
    m = stripes(lines)
    base = ringed(*over(*empty(), FROST[0], (r < R) * (.20 + .22 * step(-r, -.9, 0))), R, FROST[1], FROST[2], FROST[3], .013)
    base = over(*over(*base, FROST[3], glow(m, 10, 2) * .75), FROST[2], m * .96)
    shape = [(-.235, 0), (-.075, .135), (.03, .135), (-.13, 0), (.03, -.135), (-.075, -.135)]
    def at(q, w, t):
        q, w = .80 + q * .95, w * .95
        return BIG + BIG * (q * math.cos(t) - w * math.sin(t)), BIG + BIG * (q * math.sin(t) + w * math.cos(t))
    m = shapes([[at(q, w, (i + .5) * PI / 3) for q, w in shape] for i in range(6)])
    arrows = over(*over(*empty(), FROST[3], glow(m, 12, 2) * .75), (255, 255, 255), m * .96)
    return {"ShelterBase": base, "ShelterIn": arrows}, [Layer("ShelterBase"), Layer("ShelterIn", lambda t: step(t, 0, .4) * (1 - step(t, 1.5, 2)), lambda t: 1.05 - .21 * t, loop=2.0)]


def crystals():
    """Kel'Thuzad, Frost Blast: five crystals around a cross. One goes dark with every hit, and five hits kill the player without heals."""
    R, dark_side, light_side = BOOM_EDGE, [], []
    for t, top, wide in ((-.34, .74, .13), (.34, .74, .13), (0, .91, .19)):
        t -= PI / 2
        dark_side.append([spot(.47, t), spot(.66, t - wide), spot(top, t)])
        light_side.append([spot(.47, t), spot(.66, t + wide), spot(top, t)])
    d, l = shapes(dark_side), shapes(light_side)
    rim = stripes([(s + s[:1], 6) for s in dark_side + light_side])
    def paint(left, right, line):
        k = over(*empty(), FROST[3], glow(np.maximum(d, l), 9, 2) * .8)
        return over(*over(*over(*k, left, d), right, l), line, rim * .9)
    base = ringed(*over(*empty(), (20, 62, 120), (r < R) * (.40 + .22 * step(clouds(14, 5), .4, .7))), R, (110, 190, 250), FROST[2], FROST[3], .014)
    s, w = .30, .105
    at = lambda u, v: (BIG + BIG * u, BIG + BIG * v)
    m = shapes([[at(*p) for p in ((-w, -s), (w, -s), (w, -w), (s, -w), (s, w), (w, w), (w, s), (-w, s), (-w, w), (-s, w), (-s, -w), (-w, -w))]])
    cross = over(*over(*empty(), FROST[3], glow(m, 12, 2) * .75), (255, 255, 255), m * .96)
    pictures = {"CrystalBase": base, "CrystalDark": paint((16, 40, 80), (30, 62, 110), (70, 110, 160)), "CrystalLit": paint((84, 170, 236), (206, 240, 255), (255, 255, 255)), "CrystalCross": cross}
    layers = [Layer("CrystalBase")] + [Layer("CrystalDark", turn=-72.0 * i) for i in range(5)]
    layers += [Layer("CrystalLit", lambda t, i=i: 1 - step(t, i + .82, i + 1), lambda t, i=i: 1 + .05 * step(t, i + .8, i + 1), -72.0 * i) for i in range(5)]
    return pictures, layers + [Layer("CrystalCross", size=lambda t: 1 + .10 * pulse(t, 1, .12, .5))]


def eye():
    """Kel'Thuzad, Shadow Fissure: an eye opens, and cracks run from it to the edge. The blast comes when they touch it."""
    R, rng, n, wide, frames, last = BOOM_EDGE, np.random.default_rng(5), 12, .70, 8, 2.5
    base = over(*empty(), SHADOW[0], (r < R) * (.50 + .20 * step(clouds(17, 5), .4, .7)))
    parts = []
    for i in range(n):                                                      # each crack splits once, and they never cross
        t = (i + .5) * 2 * PI / n
        line = [(q, t + (.055 if k % 2 else -.055) * rng.uniform(.5, 1)) for k, q in enumerate(np.linspace(.30, .70, 6))]
        q, u = line[-1]
        for points, w0, w1 in ((line, 30, 20), *(([(q, u), (.79, u + k * .05), (.87, u + k * .14), (R - .012, t + k * .17)], 18, 7) for k in (-1, 1))):
            parts += [([spot(*a), spot(*b)], int(w0 + (w1 - w0) * k / len(points))) for k, (a, b) in enumerate(zip(points, points[1:]))]
    m, inside = stripes(parts) * (r < R), r < R
    cracks = over(*empty(), SHADOW[1], glow(m, 15, 2.6) * inside)
    cracks = over(*over(*cracks, SHADOW[2], glow(m, 6, 2) * .95 * inside), SHADOW[4], m)
    pictures = {"EyeBase": ringed(*base, R, SHADOW[1], SHADOW[3], SHADOW[4]), "EyeCracks": cracks, "EyeBright": bright_edge(R)}
    layers = [Layer("EyeBase"), Layer("EyeCracks", size=lambda t: .42 + .58 * min(t / 2.95, 1))]
    x, y, far = mr.x, mr.y, np.abs(mr.x)
    iris = np.array((150, 20, 200.)) * (.75 + .25 * np.sin(a * 26 + 3 * np.sin(a * 5)))[..., None] + np.array((255, 120, 240.)) * np.clip(1 - np.abs(r - .20) / .10, 0, 1)[..., None] * .6
    for i in range(frames):
        lid = (.03 + .43 * (i / (frames - 1)) ** .9) * np.clip(1 - (x / wide) ** 2, 0, 1) ** .8
        depth = lid - np.abs(y)                                             # how far inside the eyelids
        white = step(depth, 0, .010) * (far < wide)
        k = over(*empty(), SHADOW[1], np.clip(1 + depth / .10, 0, 1) ** 1.5 * (depth <= 0) * np.clip((wide - far) / .22, 0, 1) * .9)
        k = over(*k, SHADOW[4], step(1 - np.abs(depth) / .030, 0, .7) * np.clip((wide - far) / .05, 0, 1))
        k = over(*over(*k, (150, 84, 186), white), (52, 10, 80), white * np.clip(1 - depth / .10, 0, 1) * .85)
        k = over(*over(*k, np.clip(iris, 0, 255), white * step(.34 - r, 0, .01)), (40, 0, 60), white * step(1 - np.abs(r - .34) / .018, 0, 1))
        k = over(*k, (4, 0, 10), white * ((far / (.055 + .03 * i / frames)) ** 1.5 + (np.abs(y) / .30) ** 1.5 < 1))
        pictures[f"Eye{i}"] = over(*k, (255, 255, 255), white * step(1 - np.hypot(x + .11, y + .10) / .045, 0, .5))
        start, stop = i * last / frames, (i + 1) * last / frames
        layers.append(Layer(f"Eye{i}", lambda t, i=i, start=start, stop=stop: (step(t, start - .12, start + .02) if i else 1) * (1 if i == frames - 1 else 1 - step(t, stop + .02, stop + .12))))
    return pictures, layers + [Layer("EyeBright", lambda t: flash(t, 2, 2, 2.6, 3) * .9)]


def blast():
    """Kel'Thuzad, Void Blast: the eye bursts. One flash and spikes of shadow up to the edge. The edge does not move."""
    R, rng, n = BOOM_EDGE, np.random.default_rng(9), 22
    spikes = []
    for i in range(n):
        t, top, w = (i + rng.uniform(-.25, .25)) * 2 * PI / n, rng.uniform(.74, .93), rng.uniform(.07, .11)
        spikes.append([spot(.16, t - w * 2), spot(.45, t - w), spot(top, t), spot(.45, t + w), spot(.16, t + w * 2)])
    m, inside = np.maximum(shapes(spikes), step(.30 - r, 0, .02)), r < R
    burst = over(*empty(), SHADOW[1], inside * (.55 + .35 * step(r, .4, R)))
    burst = over(*over(*burst, SHADOW[2], glow(m, 14, 2) * .95 * inside), (14, 0, 26), m)
    flash_ = over(*over(*empty(), SHADOW[2], inside * .85), (255, 245, 255), inside * np.clip(1 - r / .8, 0, 1) ** .7)
    pictures = {"BlastBurst": burst, "BlastFlash": flash_, "BlastEdge": ringed(*empty(), R, SHADOW[2], (255, 255, 255), SHADOW[4])}
    return pictures, [Layer("BlastBurst", lambda t: 1 - step(t, .45, 1), lambda t: .35 + .65 * step(t, 0, .22)), Layer("BlastFlash", lambda t: 1 - step(t, .05, .40)), Layer("BlastEdge", lambda t: 1 - step(t, .5, 1))]


SPEW = math.radians(45)              # to each side. The flames in the model of the game reach 52 degrees, and the last part is almost invisible


def tongue(p, q, wide, bend, n=14):
    """A flame from p to q, with a bend."""
    dx, dy = q[0] - p[0], q[1] - p[1]
    long = math.hypot(dx, dy)
    nx, ny, line = -dy / long, dx / long, []
    for i in range(n + 1):
        f = i / n
        b = bend * math.sin(f * PI * 1.25) * long
        line.append((p[0] + dx * f + nx * b, p[1] + dy * f + ny * b, wide * math.sin(PI * min(1, f * .93 + .07) ** 1.5) ** .9 * (1 - f) ** .35))
    at = lambda x, y: (BIG + BIG * x, BIG + BIG * y)
    return [at(x + nx * h, y + ny * h) for x, y, h in line] + [at(x - nx * h, y - ny * h) for x, y, h in line[::-1]]


def spew(name, ways):
    """Trioch, Flame Spew: the ground splits and glows hotter for 4 seconds, and then fire comes out of it. Each flame takes a quarter of the circle.
    It glows everywhere at the same time, because nobody sees the whole circle. White arrows cross the lines to the quarters that are safe.
    ways: the directions in degrees, 0 is forward."""
    R, rng = BOOM_EDGE, np.random.default_rng(8)
    near = np.min([np.abs((a - math.radians(w) + PI) % (2 * PI) - PI) for w in ways], 0)           # the angle to the middle of the nearest flame
    inside = (near < SPEW + .002) * (r < R)
    borders = [(math.radians(w + 45 * s), -s) for w in (0, 90, 180, 270) if w not in ways for s in (-1, 1) if (w + 90 * s) % 360 in ways]
    between = np.min([np.where(np.cos(a - t) > 0, np.abs(r * np.sin(a - t)), r) for t, _ in borders], 0)
    depth = np.minimum(between, R - r)
    line = lambda w: step(1 - np.abs(depth) / w, 0, .6) * (((near < SPEW + .002) | (between < .02)) & (r < R + .02))
    cracks = []
    for w in ways:                                                      # each crack splits once
        for i in range(4):
            t = math.radians(w) - .56 + .373 * i
            z = [(q, t + (.05 if k % 2 else -.05) * rng.uniform(.5, 1)) for k, q in enumerate(np.linspace(.10, .60, 6))]
            q, u = z[-1]
            for points, w0, w1 in ((z, 32, 22), *(([(q, u), (.72, u + s * .05), (.84, u + s * .11), (.93, t + s * .13)], 20, 7) for s in (-1, 1))):
                cracks += [([spot(*b), spot(*c)], int(w0 + (w1 - w0) * k / len(points))) for k, (b, c) in enumerate(zip(points, points[1:]))]
    m = stripes(cracks) * inside
    base = over(*empty(), (44, 12, 6), inside * (.56 + .16 * step(clouds(12, 5), .4, .7)))
    base = over(*over(*base, (10, 2, 0), glow(m, 6, 2) * .8 * inside), (110, 18, 2), m)
    base = over(*over(*over(*base, (24, 4, 0), line(.030) * .85), (246, 96, 20), line(.017)), (255, 232, 170), line(.007) * .95)
    hot = over(*over(*empty(), (236, 48, 0), inside * .30), (255, 66, 0), glow(m, 24, 2.8) * .9 * inside)
    hot = over(*over(*hot, (255, 128, 10), glow(m, 5, 1.7) * inside), (255, 226, 90), np.clip(gaussian_filter(m, 2) - .30, 0, 1) * 1.43 * m)
    flames = []
    for w in ways:
        for q, n, long in ((.20, 3, .17), (.40, 6, .19), (.60, 8, .20), (.78, 11, .17)):
            flames += [(q, math.radians(w) - .73 + (i + .5) * 1.46 / n + rng.uniform(-.03, .03), long * rng.uniform(.85, 1.15), rng.choice((-1, 1)) * .07) for i in range(n)]
    at = lambda q, t: (q * math.cos(t), q * math.sin(t))
    parts = [shapes([tongue(at(q - long * f * .1, t), at(min(.94, q + long * f), t), .045 * f, bend) for q, t, long, bend in flames]) * inside for f in (1., .72, .42)]
    fire = over(*over(*empty(), (226, 56, 0), inside * .62), (120, 12, 0), glow(parts[0], 6, 1.7) * .7 * inside)
    for color, part in zip(((232, 60, 4), (255, 150, 26), (255, 238, 150)), parts):
        fire = over(*fire, color, part)
    shape, s, arrows = [(.1525, 0), (-.0075, .135), (-.1125, .135), (.0475, 0), (-.1125, -.135), (-.0075, -.135)], .42, []
    for t, side in borders:
        for q in (.25, .47, .70):
            (x0, y0), way = at(q, t), t + side * PI / 2
            arrows.append([(BIG + BIG * (x0 + s * (u * math.cos(way) - v * math.sin(way))), BIG + BIG * (y0 + s * (u * math.sin(way) + v * math.cos(way)))) for u, v in shape])
    m = shapes(arrows)
    sign = over(*over(*empty(), (24, 4, 0), glow(m, 10, 2.4) * .85), (255, 250, 235), m * .97)
    bright = over(*over(*empty(), (255, 70, 20), line(.036) * .9), (255, 248, 226), line(.018))
    pictures = {"Base": base, "Hot": hot, "Fire": fire, "Bright": bright, "Sign": sign}
    pictures = {name + k: (np.rot90(rgb).copy(), np.rot90(alpha).copy()) for k, (rgb, alpha) in pictures.items()}     # forward is the top of a picture
    return pictures, [Layer(name + "Base"), Layer(name + "Hot", lambda t: min(t / 3.3, 1)), Layer(name + "Fire", lambda t: step(t, 3.35, 3.75)),
                      Layer(name + "Bright", lambda t: flash(t, 2.8, 2, 2.6, 4)), Layer(name + "Sign")]


def meteors():
    """Rain of Fire of Gehennas, Faerlina, the Blackwing Warlocks and Selenaxx: meteors strike and leave glowing craters that cool down.
    The whole circle hurts, so the ground is scorched up to the edge. It goes around, because the spell lasts 6 or 10 seconds."""
    R, rng, T, groups, holes = BOOM_EDGE, np.random.default_rng(5), 4.8, 6, []
    while len(holes) < 18:
        t, q, c = rng.uniform(0, 2 * PI), R * math.sqrt(rng.uniform(0, .80)), rng.uniform(.095, .135)
        h = q * math.cos(t), q * math.sin(t), c
        if q + c < R - .03 and all(math.hypot(h[0] - o[0], h[1] - o[1]) > c + o[2] + .03 for o in holes):
            holes.append(h)
    base = over(*empty(), (36, 12, 8), (r < R) * (.40 + .26 * step(clouds(14, 5), .38, .7)))
    base = over(*base, (130, 30, 6), (r < R) * .45 * step((r - R) / .26, -1, -.05))
    base = ringed(*base, R, (240, 92, 20), (255, 236, 180), (28, 4, 0), .015)
    hot, hit = [empty() for _ in range(groups)], [empty() for _ in range(groups)]
    for i, (x, y, c) in enumerate(holes):
        d, t = np.hypot(mr.x - x, mr.y - y) / c, np.arctan2(mr.y - y, mr.x - x)
        e, ray = d * (1 + .07 * np.sin(5 * t + x * 40) + .05 * np.sin(9 * t + y * 30)), np.clip(np.cos(t * 9 + x * 20), 0, 1) ** 2
        base = over(*base, (12, 4, 2), step(1 - np.abs(e - .55) / .55, 0, 1) * .55)
        base = over(*over(*base, (70, 40, 28), step(1 - np.abs(e - .82) / .16, 0, 1) * .75), (18, 6, 4), step(1 - e / .72, 0, .35) * .9)
        k = over(*hot[i % groups], (255, 80, 10), np.clip(1 - e / 1.35, 0, 1) ** 1.2 * .8)
        k = over(*over(*k, (255, 120, 20), step(1 - e / .80, 0, .3)), (255, 214, 90), step(1 - e / .55, 0, .5))
        hot[i % groups] = over(*k, (255, 250, 215), step(1 - e / .30, 0, .7))
        k = over(*hit[i % groups], (255, 150, 40), np.clip(1 - d / (1 + .75 * ray), 0, 1) ** .7)
        k = over(*k, (255, 255, 235), np.clip(1 - d / (.7 + .45 * ray), 0, 1) ** .6)
        hit[i % groups] = over(*k, (255, 200, 110), step(1 - np.abs(d - 1.35) / .13, 0, 1) * .8)
    pictures = {"MeteorBase": base, "MeteorWay": mr.leave(*empty(), .38, (255, 228, 160), (28, 4, 0), size=.95, shadow=(12, 3))}
    layers = [Layer("MeteorBase")]
    for i in range(groups):
        pictures[f"MeteorHot{i}"], pictures[f"MeteorHit{i}"] = ((p[0], p[1] * (r < R - .01)) for p in (hot[i], hit[i]))
        since = lambda t, i=i: (t - i * T / groups - .1) % T                # seconds since this meteor struck
        layers += [Layer(f"MeteorHot{i}", lambda t, u=since: step(u(t), 0, .08) * (1 - step(u(t), .5, 3.6)), loop=T),
                   Layer(f"MeteorHit{i}", lambda t, u=since: step(u(t), 0, .05) * (1 - step(u(t), .08, .42)), loop=T)]
    return pictures, layers + [Layer("MeteorWay")]


# Explosions with a fixed moment. A zone grows with the creature, and with the hidden scale in its model, so these are smaller than the range:
# Anubisath Defenders 2.25 and Guardians 2.5, times 3.6 (20 yards). The bugs 1.2 to 1.65, and scarabs times 1.5 (15 yards). Incindis about 6 (15 yards).
BOOM_EDGE = .955

# file: the drawing, yards from the middle to the side, how the game draws it, seconds until the end, the size of the boss, yards above the floor
TRAP = "World/Kalimdor/Silithus/ActiveDoodads/AhnQirajDoor/AhnQirajSandTrap"      # an object on the floor with its own model, not an effect of a spell
ZONES = {
    "Spells/Armageddon": (armageddon, 22.0, PAINTED, 8.0, 4.0, 0.0),
    "Spells/LivingBomb": (fuse, 20.0, PAINTED, 8.0, 1.0, 0.0),
    "Spells/Adrenaline": (clock, mr.BURST, PAINTED, 20.0, 1.0, 0.0),
    "Spells/AnubisExplode": (lambda: boom(6.0, 1.5), 2.655, PAINTED, 6.0, 1.0, 0.0),
    "Spells/BugExplode": (lambda: boom(3.0, 1.0), 9.6, PAINTED, 3.0, 1.0, 0.0),
    "Spells/IncindisNova": (lambda: boom(4.5, 1.5), 2.757, PAINTED, 4.5, 1.0, 0.0),
    "Spells/Mutation": (lambda: boom(10.0, 2.0, "Slime", SLIME), 20.7 / BOOM_EDGE, PAINTED, 10.0, 1.0, 0.0),
    "Spells/ManaBomb": (lambda: boom(5.0, 1.5, "Arcane", ARCANE), 10.7 / BOOM_EDGE, PAINTED, 5.0, 1.0, 0.0),
    "Spells/Locusts": (locusts, 30.8 / BOOM_EDGE, PAINTED, None, 1.0, 0.0),
    "Spells/Thorns": (thorns, 8.6 / BOOM_EDGE, PAINTED, 8.0, 1.0, 0.0),
    "Spells/FearfulRoar": (roar, 10.7 / BOOM_EDGE / 2.25, PAINTED, 4.0, 1.0, 0.0),     # Kodiak has size 2.25 and Partath 3, from the tortoise-wow database
    "Spells/LeechStrike": (strike, 10.7 / BOOM_EDGE / 3, PAINTED, 3.5, 1.0, 0.0),
    "Spells/Infected": (mud, 10.7 / BOOM_EDGE, PAINTED, None, 1.0, 0.0),
    "Spells/FlameSpewSides": (lambda: spew("SpewS", (0, 90, 270)), 40 / BOOM_EDGE / 3.5, PAINTED, 4.0, 1.0, 0.0),      # Trioch has size 3.5. The flames go further than 40 yards
    "Spells/FlameSpewRear": (lambda: spew("SpewR", (0, 180)), 40 / BOOM_EDGE / 3.5, PAINTED, 4.0, 1.0, 0.0),
    "Spells/Meteors": (meteors, 10.7 / BOOM_EDGE, PAINTED, None, 1.0, 0.0),             # 10 yards
    "Spells/Scarabs": (scarabs, 5.35 / BOOM_EDGE, PAINTED, 40.0, 1.0, 0.0),              # 5 yards
    "Spells/IceShelter": (shelter, 4.3 / BOOM_EDGE, PAINTED, None, 1.0, 0.0),           # no range: a place to hide, as large as it looks good
    "Spells/FrostCrystals": (crystals, 4.0 / BOOM_EDGE, PAINTED, 5.0, 1.0, 0.0),        # the same: it calls for heals
    "Spells/ShadowEye": (eye, 5.35 / BOOM_EDGE, PAINTED, 3.0, 1.0, 0.0, 3.25),          # 5 yards. The game shows these two once on the floor
    "Spells/VoidBlast": (blast, 5.35 / BOOM_EDGE, PAINTED, 1.0, 1.0, 0.0, 1.0),
    "Spells/RunePower": (power, mr.RUNE, PAINTED, None, 1.0, 0.0),
    "Spells/SarturaWhirl": (spin, 10.7 / .955, FLAT, None, mz.SARTURA, mz.ABOVE),   # 10 yards, the line is at 10.7
    TRAP: (quicksand, 8.6 / mr.TRAP_EDGE, FLAT, None, 1.0, 0.2),                      # 8 yards, the line is at 8.6
}

# The same zones without movement, for players who prefer that: how each one looks at this second, without these pictures
STILL = {"Spells/Armageddon": (5.2, ("ArmaWave",)), "Spells/LivingBomb": (7.9, ("FuseRed", "FuseBright", "FuseSpark")), "Spells/Adrenaline": (19.9, ("ClockRed", "ClockWhite", "ClockBright", "ClockArrow")),
         **{f"Spells/{n}": (0.0, ("BoomWave", "BoomWhite", "BoomBright")) for n in ("AnubisExplode", "BugExplode", "IncindisNova")},
         "Spells/Mutation": (0.0, ("SlimeWave", "SlimeWhite", "SlimeBright")), "Spells/ManaBomb": (0.0, ("ArcaneWave", "ArcaneWhite", "ArcaneBright", "ArcaneSpark1", "ArcaneSpark2")), "Spells/Locusts": (0.0, ()),
         "Spells/Thorns": (0.0, ("ThornWave", "ThornWhite", "ThornBright")), "Spells/FearfulRoar": (0.0, ("RoarWave", "RoarWhite", "RoarBright")),
         "Spells/LeechStrike": (3.5, ("StrikeBright",)), "Spells/Infected": (0.0, ()),
         "Spells/Meteors": (2.0, tuple(f"MeteorHit{i}" for i in range(6))), "Spells/FlameSpewSides": (3.3, ("SpewSBright", "SpewSFire")), "Spells/FlameSpewRear": (3.3, ("SpewRBright", "SpewRFire")), "Spells/Scarabs": (0.0, ()), "Spells/IceShelter": (.7, ()), "Spells/FrostCrystals": (0.0, ()), "Spells/ShadowEye": (2.99, ("EyeBright",)), "Spells/VoidBlast": (.3, ("BlastFlash",)),
         "Spells/RunePower": (0.0, ("PowerWave",)), "Spells/SarturaWhirl": (0.0, ()), TRAP: (0.0, ())}


def still(name, layers):
    t, without = STILL[name]
    at = lambda v: float(v(t)) if callable(v) else v
    out = [Layer(l.picture, at(l.see), at(l.size), at(l.turn), None, l.piece, l.at) for l in layers if l.picture not in without and at(l.see) > .02]
    return out + ([Layer("ClockArrow")] if name.endswith("Adrenaline") else [])


if __name__ == "__main__":
    out, source = Path(sys.argv[1]), Path(__file__).with_name("ring-body.m2").read_bytes()
    sharp = out.parent / "Spells1024"
    done = set()
    for name, (draw, half, kind, end, scale, height, *long) in ZONES.items():
        pictures, layers = draw()
        for p, (rgb, alpha) in pictures.items():
            if p in done:                                               # more zones with the same picture
                continue
            done.add(p)
            if not any(l.piece and l.picture == p for l in layers):
                border = np.concatenate([alpha[0], alpha[-1], alpha[:, 0], alpha[:, -1]]).max()
                assert border == 0, f"{p}: the picture needs an empty edge"
            soft = p.startswith(("MeteorHot", "MeteorHit"))                 # only glow, so the small picture is sharp enough
            (sharp / f"{p}.blp").write_bytes(mr.blp(*(mr.half(rgb, alpha) if soft else (rgb, alpha))))
            (out / f"{p}.blp").write_bytes(mr.blp(*mr.half(rgb, alpha)))
        file = out.parent / f"{name}.m2"
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(model(source, layers, half, kind, end, height, scale, *long))
        copy = out.parent / "Still" / f"{name}.m2"
        copy.parent.mkdir(parents=True, exist_ok=True)
        copy.write_bytes(model(source, still(name, layers), half, kind, None, height, scale, *long))
        print(f"{file.stem}: {len(layers)} layers, {half * 2:.1f} yards wide")
