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


def model(source, layers, half, kind, end=None, height=0.0, scale=1.0):
    """The ring model of the mod with other contents. end: seconds, after that everything stays as it is. Without it the zone goes on."""
    d = bytearray(source)
    loops = sorted({int(l.loop * 1000) for l in layers if l.loop})
    total = 120000 if end is None else int(end * 1000) + 600000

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
            see += [(total, see[-1][1])]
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
    for name, (draw, half, kind, end, scale, height) in ZONES.items():
        pictures, layers = draw()
        for p, (rgb, alpha) in pictures.items():
            if p in done:                                               # more zones with the same picture
                continue
            done.add(p)
            if not any(l.piece and l.picture == p for l in layers):
                border = np.concatenate([alpha[0], alpha[-1], alpha[:, 0], alpha[:, -1]]).max()
                assert border == 0, f"{p}: the picture needs an empty edge"
            (sharp / f"{p}.blp").write_bytes(mr.blp(rgb, alpha))
            (out / f"{p}.blp").write_bytes(mr.blp(*mr.half(rgb, alpha)))
        file = out.parent / f"{name}.m2"
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(model(source, layers, half, kind, end, height, scale))
        copy = out.parent / "Still" / f"{name}.m2"
        copy.parent.mkdir(parents=True, exist_ok=True)
        copy.write_bytes(model(source, still(name, layers), half, kind, None, height, scale))
        print(f"{file.stem}: {len(layers)} layers, {half * 2:.1f} yards wide")
