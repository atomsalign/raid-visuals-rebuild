#!/usr/bin/env python3
"""Draws the pictures of the window into src/window. Only needed after a change here. The results are in the repository.
usage: make_art.py      (needs cairosvg and pillow)

The circle around the turtle and the danger zones are not here: the program draws those itself, the zones from the same files the game gets.
"""
import io, math, struct, sys
from pathlib import Path
import cairosvg
from PIL import Image
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).parent))
import turtle as T

OUT = Path(__file__).resolve().parents[2] / "src/window"
SIZE = 688                                           # 344 on a normal screen, twice as many pixels for a sharp one
BOX = "0 -4 324 324"


def png(body, size=SIZE, box=BOX):
    return Image.open(io.BytesIO(cairosvg.svg2png(bytestring=f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" viewBox="{box}">{body}</svg>'.encode()))).convert("RGBA")


def lids():
    """Closed eyes, for a blink. The same numbers as the eyes in turtle.py."""
    K = T.KIND["both"]; _, skin, _, line = K["skin"]; x, y, r, w = K["hx"] * .47, K["hy0"] + K["hy"] * .02, 14.5, K["line"]
    return "".join(f'<ellipse cx="{160 + s * x:.1f}" cy="{y:.1f}" rx="{r + 1}" ry="{r * 1.16:.1f}" fill="{skin}" stroke="{line}" stroke-width="{w * .85:.1f}"/><path d="M{160 + s * x - r:.1f} {y + r * .3:.1f}q{r} {r * .55:.1f} {2 * r} 0" fill="none" stroke="{line}" stroke-width="3" stroke-linecap="round"/>' for s in (-1, 1))


CHICKEN = ('0 0 72 72', '<circle cx="36" cy="36" r="31" fill="#1D3E38"></circle><path d="M30 55l-2 7M41 55l2 7" stroke="#E3B95C" stroke-width="2.5" stroke-linecap="round"></path><path d="M14 30c5 1 8 5 12 6 7 1 10-4 12-11 1-6 5-9 10-8 5 1 7 5 6 11-1 5 0 9-1 14-2 9-9 15-18 15-12 0-20-9-21-27z" fill="#F4EFDC"></path><path d="M24 40c4 8 14 9 20 3-1 8-14 12-20-3z" fill="#CFC6A8"></path><path d="M43 18c-1-5 2-7 4-5 1-4 5-4 5 0 3-1 4 3 1 6z" fill="#D2553D"></path><path d="M54 23l8 4-8 3z" fill="#E3B95C"></path><path d="M54 31c3 2 3 6 0 7-2-1-2-5 0-7z" fill="#D2553D"></path><circle cx="48.5" cy="23.5" r="1.9" fill="#17241F"></circle>')

if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    draw = lambda state, lit=8: png(T.turtle("both", state, "a", lit, "ring", ring=False))
    for name, picture in {"ready": draw("ready"), "old": draw("old"), "dark": draw("working", 0), "gold": draw("working", 13), "done": draw("done"), "problem": draw("problem"), "test": draw("test"), "lids": png(lids())}.items():
        picture.save(OUT / f"{name}.png", optimize=True)
    png(CHICKEN[1], 512, CHICKEN[0]).save(OUT / "chicken.png", optimize=True)
    # the plates of the shell, in the order in which they turn gold
    lines = ["// Made by extra/window/make_art.py: the outline of each plate of the shell", "static const std::vector<std::vector<std::pair<float,float>>> PLATES={"]
    lines += ["  {" + ",".join(f"{{{p[0]:.1f}f,{p[1]:.1f}f}}" for p in shape(-.02)) + "}," for _, _, shape in T.plates()]
    (OUT / "plates.h").write_text("\n".join(lines) + "\n};\n")
    # the icon: the turtle in its circle
    big = png(T.turtle("both", "ready", "i", 8, "ring"), 1024)
    big.crop(big.getbbox()).resize((256, 256), Image.LANCZOS)
    box = big.getbbox(); side = max(box[2] - box[0], box[3] - box[1]); square = Image.new("RGBA", (side, side)); square.paste(big.crop(box), ((side - box[2] + box[0]) // 2, (side - box[3] + box[1]) // 2))
    square.save(OUT / "app.ico", sizes=[(n, n) for n in (16, 20, 24, 32, 40, 48, 64, 128, 256)])
    print(*(f"{p.name}: {p.stat().st_size // 1024} KB" for p in sorted(OUT.iterdir())), sep="\n")
