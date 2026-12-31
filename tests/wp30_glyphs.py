#!/usr/bin/env python3
"""WP-RGUI-29, 30, 31, 36, WP-RINT-06 (AT-RGUI-23, 24, 26, 28, AT-RINT-08, 09): what glyphs are made of.

- 5,000 glyphs of three fonts from 4 to 144 pixels, at each quarter of a pixel, have the coverage that their outlines have, also where strokes cross: to a sixteenth of 255ths on average, and all but one pixel of
  10,000 to 8 of 255. FreeType's own is farther off, up to 50 where curves are large.
- Coverage for the three stripes of a pixel is the mean of five thirds, 8 : 77 : 86 : 77 : 8; slanted glyphs have the slant of FreeType's, and bold ones its weight.
- Dark text on light ground and light text on dark have the same weight: light is mixed, and not numbers.
- Text that grows or turns on the GPU is drawn from its curves: at least 34 decibels from exact coverage at every size from a half to eight times its own, 38 for most, and nothing is made anew for it.
"""

import math
import random

import suite
import numpy as np

import device
from fonts import some_fonts
from script import Script
from sketch import HOST, Sketch, packed_affine, reference, turned

program = suite.Program(suite.ROOT / "tests/player.npk")
FONTS = some_fonts()


def both(p: np.ndarray, pl: int, pt: int, q: np.ndarray, ql: int, qt: int) -> tuple[np.ndarray, np.ndarray]:
    """Two masks on the same ground"""
    x0, y0 = min(pl, ql), min(pt, qt)
    a = np.zeros((max(pt + p.shape[0], qt + q.shape[0]) - y0, max(pl + p.shape[1], ql + q.shape[1]) - x0), int)
    b = a.copy()
    a[pt - y0:pt - y0 + p.shape[0], pl - x0:pl - x0 + p.shape[1]] = p
    b[qt - y0:qt - y0 + q.shape[0], ql - x0:ql - x0 + q.shape[1]] = q
    return a, b


def exact(wish: tuple):
    f, size, glyph, part, stripes, bold, slanted, _ = wish
    return FONTS[f].cover([(c, *(v + part / 4 * (i % 2 == 0) for i, v in enumerate(p))) for c, *p in FONTS[f].path(glyph, size, False, slanted)], stripes)


def freetype(wish: tuple):
    f, size, glyph, part, stripes, bold, slanted, _ = wish
    return FONTS[f].by_freetype(glyph, size, part, stripes, bold, slanted)


def compare(job: tuple) -> tuple[int, np.ndarray, int]:
    """Glyphs at random against a reference: the largest difference, how often there is which, and how many had no pixels"""
    seed, n, how, low, high, stripes, bold, slanted = job
    rng = random.Random(seed)
    wishes = [(f, round(64 * rng.choice((rng.uniform(low, min(24, high)), rng.uniform(low, high)))) / 64, rng.randrange(1, len(FONTS[f].order)), rng.randrange(4), stripes, bold, slanted, 0xFF000000)
              for f in (rng.randrange(3) for _ in range(n))]
    s = Script()
    for f in FONTS:
        s.font(f.file)
    g = s.glyphs(wishes)
    a = s.play(program)[g]
    seen, blank = np.zeros(256, int), 0
    for wish, (form, left, top, p) in zip(wishes, a):
        other = {"exact": exact, "FreeType": freetype}[how](wish)
        if p is None or other is None:
            assert p is None and (other is None or other[0].max() < 8), (wish, form)
            blank += 1
            continue
        a, b = both(p, left, top, *other)
        d = np.abs(reference.split(a) - reference.split(b)) if stripes else np.abs(a - b)
        seen += np.bincount(d.ravel(), minlength=256)
    return int(np.nonzero(seen)[0][-1]), seen, blank


def run(name: str, n: int, how: str, low: float, high: float, stripes: bool = False, bold: bool = False, slanted: bool = False) -> tuple[int, float]:
    parts = suite.spread(compare, [(i, 100, how, low, high, stripes, bold, slanted) for i in range(max(1, n // 100))])
    seen = sum(p[1] for p in parts)
    print(f"{100 * len(parts)} glyphs, {name}: at most {max(p[0] for p in parts)} of 255 from {how}, {(seen * np.arange(256)).sum() / seen.sum():.3f} on average, {sum(p[2] for p in parts)} without pixels")
    return max(p[0] for p in parts), seen[9:].sum() / seen.sum()


n = suite.count
for name, many, low, high, how in ("grey", 5000, 4, 144, {}), ("for stripes", 1500, 6, 60, dict(stripes=True)), ("slanted", 1500, 6, 60, dict(slanted=True)):
    most, share = run(name, n(many), "exact", low, high, **how)
    assert most <= 90 and share < 1e-4, (most, share)
for name, how in ("grey", {}), ("bold", dict(bold=True)), ("slanted", dict(slanted=True)):
    most, share = run(name, n(1000), "FreeType", 8, 30, **how)
    assert most <= 140 and share < 0.1, (most, share)

# --- The same weight, dark or light
W, H = 420, 40
s = Script()
for f in FONTS:
    s.font(f.file)
s.surface(W, H)
jobs = []
for f in range(3):
    for size in 12, 15, 20:
        for ink, paper in (0xFF111111, 0xFFFAFAFA), (0xFFFAFAFA, 0xFF111111):
            k = Sketch(W, H, 120, paper, [], FONTS)
            k.text(f, size, (5, 28), FONTS[f].line("The quick brown fox jumps over it", size), ink)
            s.scene(k)
            s.draw()
            jobs.append((ink, paper, s.pixels(W, H)))
a = s.play(program)
weights = []
for ink, paper, p in jobs:
    lit = reference.light(np.array(reference.split(a[p])[..., 1], float))
    low, high = (reference.light(np.array(float(c & 255))) for c in (paper, ink))
    weights.append(((lit - low) / (high - low)).sum())
for dark, light in zip(weights[::2], weights[1::2]):
    assert abs(dark / light - 1) < 0.02, (dark, light)

# --- From curves
W, H = 460, 150
s = Script()
begun = s.gpu(device.build_driver(), device.environment())
for f in FONTS:
    s.font(f.file)
s.surface(W, H)
jobs = []
for f in range(3):
    for m in *((z, 0, 0, z, 10.3, 100.2) for z in (0.5, 0.7, 1.05, 1.5, 2.2, 3, 5, 8)), *(turned(t, 200, 80) for t in (0.02, 0.1, 0.24)):
        for bold, slanted in (False, False), (False, True):
            k = Sketch(W, H, 120, 0xFFFFFFFF, [], FONTS)
            s.host(0, 0, packed_affine(m), 255)
            k.open_slot(HOST, host=0, turns=True)
            k.text(f, 14, (0, 0) if m[1] == 0 else (60, 80), FONTS[f].line("Hamburg @&g 08 fi", 14), 0xFF000000, slanted=slanted)
            k.close_slot()
            s.scene(k)
            jobs.append((f, m, k, s.draw(), s.pixels(W, H)))
state = s.state()
a = s.play(program)
assert a[begun][0] == "Ready" and a[state][:5] == ("Ready", 0, 0, 0, 0), a[state]
found = []
for f, m, k, d, p in jobs:
    assert a[d].by == "Gpu" and a[d].made == 0, a[d]
    e = reference.split(a[p]).astype(float) - reference.split(k.pixels(hosts={0: (m, 255)}))
    found.append(10 * math.log10(255**2 / max((e**2).mean(), 1e-9)))
assert min(found) >= 34 and np.median(found) >= 38, sorted(found)[:5]
print(f"WP-30 PASS: glyphs have the coverage of their outlines, and from their curves the GPU draws them at {min(found):.1f} to {max(found):.1f} decibels, {np.median(found):.1f} in the middle")
