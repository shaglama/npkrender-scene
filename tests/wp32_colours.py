#!/usr/bin/env python3
"""WP-RGUI-32, 33, WP-RINT-05, 07 (AT-RGUI-25, 26, AT-RINT-07, 08, 10): glyphs with colours, next to cairo, which shares nothing with this library.

- COLR, both versions: 1,200 of Noto's emoji, and 180 glyphs that try every gradient, transform and way to mix, in several sizes and colours of text. Where cairo and the specification differ (colours between two stops
  that are translucent), it is left out; so are the glyphs that cairo doesn't survive, whose paint goes in circles: here they end.
- Drawings (SVG), packed or not, with a view box or without; pictures (sbix, CBDT) to half a pixel.
- A glyph that has only the colour of the text is made once for all colours; one that mixes it with its own, once for each.
- Turned and grown, on both renderers.
- Every glyph of 500 fonts that HarfBuzz's fuzzers have broken ends, with or without a picture.
"""

import io
import random

import suite
import numpy as np

from fontTools.ttLib import TTFont

import device
from by_cairo import ColourFont
from fonts import ASSETS
from script import Script
from sketch import HOST, Sketch, packed_affine, reference, turned

program = suite.Program(suite.ROOT / "tests/player.npk")
one_file = lambda folder: next(p for p in sorted((ASSETS / folder).iterdir()) if p.suffix in (".ttf", ".otf"))
EMOJI, TRIALS, HOSTILE = one_file("emoji-colr"), one_file("colr-tests"), ASSETS / "hostile"


def circular(font: TTFont) -> set[str]:
    """The glyphs from which a circle can be reached"""
    table = font["COLR"].table
    layers, roots = table.LayerList.Paint if table.LayerList else [], {r.BaseGlyph: r.Paint for r in table.BaseGlyphList.BaseGlyphPaintRecord}
    known = {}

    def go(kind: str, k, paint) -> bool:
        if (kind, k) not in known:
            known[kind, k] = True           # whoever comes back here before it is known to be otherwise has gone round
            known[kind, k] = walk(paint)
        return known[kind, k]

    def walk(p) -> bool:
        found = p.Format == 11 and p.Glyph in roots and go("glyph", p.Glyph, roots[p.Glyph])
        if p.Format == 1:
            found |= any([go("layer", k, layers[k]) for k in range(p.FirstLayerIndex, p.FirstLayerIndex + p.NumLayers)])
        return found | any([walk(getattr(p, n)) for n in ("Paint", "SourcePaint", "BackdropPaint") if hasattr(p, n)])
    return {g for g, p in roots.items() if go("glyph", g, p)}


def compare(job: tuple) -> list:
    """Of each glyph: its name, its form, how many of its pixels are more than 24 of 255 off, and how many there are"""
    path, ids, size, colour = job
    file = path.read_bytes()
    names = TTFont(io.BytesIO(file), lazy=True).getGlyphOrder()
    s = Script()
    s.font(file)
    g = s.glyphs([(0, size, i, 0, False, False, False, colour) for i in ids])
    a = s.play(program)[g]
    cairo, out = ColourFont(file), []
    m = int(1.5 * size) + 4
    for i, (form, left, top, p) in zip(ids, a):
        want = cairo.glyph(i, size, colour, (-m, -2 * m, 2 * m, m))
        got = np.zeros_like(want)
        if p is not None:
            if form == "Cover":
                k = (p.astype(np.uint32) * (colour >> 24) + 127) // 255
                p = sum((((colour >> n & 255) * k + 127) // 255 if n < 24 else k) << n for n in (0, 8, 16, 24)).astype(np.uint32)
            got[top + 2 * m:top + 2 * m + p.shape[0], left + m:left + m + p.shape[1]] = p
        d = np.abs(reference.split(got) - reference.split(want)).max(axis=-1)
        out.append((names[i], form, int((d > 24).sum()), int((((got | want) >> 24) > 0).sum())))
    return out


def run(what: str, path, ids: list[int], sizes: tuple, most: float, colours: tuple = (0xFF000000,)) -> None:
    """`most` is the share of a glyph's pixels that may be off, but for one glyph of a hundred, or two"""
    jobs = [(path, ids[i:i + 40], size, colour) for size in sizes for colour in colours for i in range(0, len(ids), 40)]
    found = [g for part in suite.spread(compare, jobs) for g in part]
    bad = [g for g in found if g[2] > max(2, most * g[3])]
    assert len(bad) <= max(2, len(found) // 100), (what, len(bad), bad[:8])
    print(f"{what}: {len(found)} glyphs, {sum(g[2] for g in found)} of {sum(g[3] for g in found):,} pixels more than 24 of 255 from cairo")


rng = random.Random(4)
font = TTFont(EMOJI, lazy=True)
roots = [font.getGlyphID(r.BaseGlyph) for r in font["COLR"].table.BaseGlyphList.BaseGlyphPaintRecord]
some_emoji = rng.sample(roots, suite.count(400))
run("emoji", EMOJI, some_emoji, (64, 131), 0.02)
# The box around a glyph has soft edges in cairo, which makes those of what is in it soft twice
run("small emoji", EMOJI, some_emoji, (20,), 0.2)

font = TTFont(TRIALS)
rounds = circular(font)
assert len(rounds) == 2
names = [r.BaseGlyph for r in font["COLR"].table.BaseGlyphList.BaseGlyphPaintRecord]
# cairo mixes the colours of stops before they are multiplied by alpha, and never ends where two stops of a sweep that repeats are at one place
number = lambda wanted: [font.getGlyphID(n) for n in names if n not in rounds and wanted(n)]
never = lambda n: n.startswith("sweep_coincident") and n.endswith(("repeat", "reflect"))
run("everything that COLR has", TRIALS, number(lambda n: not n.startswith(("foreground_color", "sweep"))), (48, 96), 0.06)
# The circle of the sweeps is made of four quarters that go against each other: where they meet there is a line without coverage. And every seam between two colours is one of pixels
sweep = ColourFont(TRIALS.read_bytes()).glyph(font.getGlyphID("sweep_0_360_pad_narrow"), 96, 0xFF000000, (-148, -296, 192, 148))
filled = int((sweep >> 24 == 255).sum())
if filled > 3000:           # it is 3,418
    run("its sweeps", TRIALS, number(lambda n: n.startswith("sweep") and not never(n)), (96, 180), 0.4)
else:
    print(f"its sweeps: SKIPPED, cairo fills {filled} pixels where 3,418 should be. On GitHub's machines cairo 1.18.4 draws only some lines of a sweep, nobody knows why")
run("the colour of the text", TRIALS, [font.getGlyphID(n) for n in names if n.startswith("foreground_color_") and n.endswith("alpha_1")], (96,), 0.05, (0xFF000000, 0xFFCC3300))

for name, folder in ("noto_handwriting-picosvg.ttf", HOSTILE), ("noto_handwriting-untouchedsvgz.ttf", HOSTILE), ("noto_handwriting-cff_colr_1.otf", HOSTILE), (one_file("svg-font").name, ASSETS / "svg-font"):
    run(name, folder / name, list(range(1, len(TTFont(folder / name, lazy=True).getGlyphOrder()))), (23, 64), 0.02)
for name in "NotoColorEmoji.subset.ttf", "noto_handwriting-sbix.ttf":
    run(name, HOSTILE / name, list(range(1, len(TTFont(HOSTILE / name, lazy=True).getGlyphOrder()))), (40, 64, 128), 0.25)

# --- One for all colours, or one for each
s = Script()
s.font(TRIALS.read_bytes())
s.surface(200, 80)
jobs = []
for name in "foreground_color_solid_alpha_1", "foreground_color_linear_alpha_1", "linear_repeat_0_1":
    for colour in 0xFF000000, 0xFFCC3300, 0xFF00AA00:
        k = Sketch(200, 80, 120, 0xFFFFFFFF)
        k.text(0, 60, (10, 60), [(font.getGlyphID(name), 0, 0)], colour)
        s.scene(k)
        jobs.append((name, s.draw(), s.pixels(200, 80)))
a = s.play(program)
made = [a[d].made for _, d, _ in jobs]
assert made == [1, 0, 0, 1, 1, 1, 1, 0, 0], made
assert (a[jobs[0][2]] != a[jobs[1][2]]).any() and (a[jobs[6][2]] == a[jobs[7][2]]).all()

# --- Turned, and grown
file = EMOJI.read_bytes()
ids = rng.sample(roots, 12)
pictures = []
for gpu in False, True:
    s = Script()
    if gpu:
        s.gpu(device.build_driver(), device.environment())
    s.font(file)
    s.surface(240, 160)
    jobs = []
    for i in ids:
        for m in (1, 0, 0, 1, 60, 100), (2, 0, 0, 2, 40, 130), (0.6, 0, 0, 0.6, 60, 100), turned(0.13, 60, 60), turned(0.5, 60, 60):
            k = Sketch(240, 160, 120, 0xFFFFFFFF)
            s.host(0, 0, packed_affine(m), 255)
            k.open_slot(HOST, host=0, turns=True)
            k.text(0, 40, (0, 0) if m[1] == 0 and m[0] > 0 else (50, 70), [(i, 0, 0)])
            k.close_slot()
            s.scene(k)
            jobs.append((i, m, s.draw(), s.pixels(240, 160)))
    a = s.play(program)
    pictures.append([a[p] for *_, p in jobs])
    for i, m, d, p in jobs:
        assert a[d].by == ("Gpu" if gpu else "Processor") and (a[p] != 0xFFFFFFFF).sum() > 60, (gpu, i, m)
for (i, m, *_), p, q in zip(jobs, *pictures):
    assert (np.abs(reference.split(p) - reference.split(q)).max(axis=-1) > 8).sum() == 0, (i, m)
# As large as it is, turned by nothing and grown by two: the same as a glyph of that size
s = Script()
s.font(file)
g = s.glyphs([(0, 80, ids[0], 0, False, False, False, 0xFF000000)])
form, left, top, p = s.play(program)[g][0]
whole = np.zeros((160, 240), np.uint32)
whole[130 + top:130 + top + p.shape[0], 40 + left:40 + left + p.shape[1]] = p
blank = np.full((160, 240), 0xFFFFFFFF, np.uint32)
over = reference.over(reference.split(blank), reference.split(whole))
assert (np.abs(over - reference.split(pictures[0][1])).max(axis=-1) > 40).mean() < 0.01


# --- Broken fonts
def broken(path) -> int:
    s = Script()
    s.call(58, data=path.read_bytes(), read=s.number)
    return s.play(program)[0]


files = [p for p in sorted(HOSTILE.iterdir()) if p.is_file() and p.name[0] != "."]
drawn = suite.spread(broken, files)
print(f"WP-32 PASS: glyphs with colours are what cairo makes of them, turned or not, and {len(files)} fonts that somebody has broken, {sum(d > 0 for d in drawn)} of which still have something to show, do no harm")
