"""Makes the text font of the window from Alegreya Sans (OFL): only the letters it needs, and numbers that stand on the line.

usage: make_fonts.py FOLDER      (the folder with AlegreyaSans-Regular.ttf, -Medium.ttf and -Bold.ttf, needs fonttools)
"""
import pathlib
import sys

from fontTools import subset
from fontTools.ttLib import TTFont

OUT = pathlib.Path(__file__).resolve().parents[2] / "src/window/fonts"
for style in ("Regular", "Medium", "Bold"):
    font = TTFont(pathlib.Path(sys.argv[1]) / f"AlegreyaSans-{style}.ttf")
    names = set(font.getGlyphOrder())
    for table in font["cmap"].tables:
        for digit in range(48, 58):
            if digit in table.cmap and table.cmap[digit].split(".")[0] + ".lf" in names:
                table.cmap[digit] = table.cmap[digit].split(".")[0] + ".lf"
    options = subset.Options(layout_features=["kern"], hinting=True, name_IDs=["*"], legacy_kern=True)
    tool = subset.Subsetter(options)
    tool.populate(unicodes=[*range(32, 127), *range(160, 256), 0x2013, 0x2014, 0x2018, 0x2019, 0x201C, 0x201D, 0x2026])
    tool.subset(font)
    family = "Raid Visuals Sans" + (" Medium" if style == "Medium" else "")
    for r in font["name"].names:
        if r.nameID in (1, 3, 4, 6, 16):
            text = {1: family, 16: "Raid Visuals Sans", 6: f"RaidVisualsSans-{style}"}.get(r.nameID, f"Raid Visuals Sans {style}")
            font["name"].setName(text, r.nameID, r.platformID, r.platEncID, r.langID)
    font.save(OUT / f"RaidVisualsSans-{style}.ttf")
