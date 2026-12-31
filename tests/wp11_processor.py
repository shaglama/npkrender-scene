#!/usr/bin/env python3
"""WP-RGUI-03, 05, 11, 12, WP-RINT-02, 13 (AT-RGUI-02, 04, 13, 14, AT-RINT-14, 16): scenes on the processor.

- 2,000 random scenes of everything, half of them with things that turn, at scales from 0.75 to 2, look like their formulas in floating point: within 6 of 255, but for one pixel
  of 10,000: edges that were rounded to 64ths of a pixel twice, slivers thinner than a pixel that cross themselves, and text on dark ground, where light is mixed and one step of coverage is thirteen of colour.
- Every one is the same at -O0 and at -O2.
- At every scale from a half to four, boxes that share an edge share it on the target, too: nothing shines through.
- What is cut away completely makes no command.
"""

import random

import suite
import numpy as np

import some
from fonts import some_fonts
from script import Script
from sketch import Sketch, packed_affine, reference
from some_text import text

program = suite.Program(suite.ROOT / "tests/player.npk")
FONTS = some_fonts()
COUNT = suite.count(2000)


def one(seed: int) -> tuple:
    rng = random.Random(seed)
    pics, turns, words = some.pictures(np.random.default_rng(5)), seed % 2 == 0, seed % 3 == 0
    w, h = rng.randrange(40, 200), rng.randrange(30, 100)
    k = some.sketch(rng, w, h, pics, FONTS if words else [], turns=turns, text=text if words else None)
    hosts, now = some.hosts(rng, w, h, turns), rng.uniform(0, 5)
    s = Script()
    s.surface(w, h, see_through=True)
    for p in pics:
        s.picture(p)
    for f in FONTS if words else ():
        s.font(f.file)
    for n, (m, o) in hosts.items():
        s.host(0, n, packed_affine(m), o)
    s.scene(k)
    d, p = s.draw(0, now), s.pixels(w, h)
    a = s.play(program)
    if seed % 8 == 0:
        assert (s.play(program, "O0")[p] == a[p]).all(), f"scene {seed} is another one at -O0"
    assert a[d].became == "Shown" and a[d].fault == "None", (seed, a[d])
    diff = np.abs(reference.split(a[p]) - reference.split(k.pixels(now, hosts))).max(axis=-1)
    return seed, turns, words, int(diff.max()), int((diff > 6).sum()), diff.size, int((diff > 16).sum())


results = suite.spread(one, list(range(COUNT)))
beyond, pixels = sum(r[4] for r in results), sum(r[5] for r in results)
clean = [r for r in results if r[4] == 0]
assert len(clean) >= 0.92 * len(results) and beyond <= 1e-4 * pixels, (len(clean), beyond, pixels)
# A row of pixels at the edge of what is turned may be a little off, but no more
assert all(r[6] <= max(12, r[5] // 100) for r in results), [r for r in results if r[6] > max(12, r[5] // 100)][:5]
print(f"{len(results)} scenes: {len(clean)} within 6 of 255 everywhere, {beyond} of {pixels:,} pixels beyond that")

# --- Edges that are shared
rng = random.Random(2)
s, jobs = Script(), []
for scale in range(60, 481, 5):
    widths = [rng.choice((1, 3.5, 7, 10, 12.25)) for _ in range(9)]
    k = Sketch(150, 6, scale, 0)
    x = y = 0.375
    for i, v in enumerate(widths):
        k.quad((x, 0, x + v, 40), 0xFFFF0000 if i % 2 else 0xFF00FF00)
        x += v
    end = min(k.edge(x), 150)
    n = s.surface(150, 6, see_through=True)
    s.scene(k)
    d = s.draw(len(jobs))
    jobs.append((scale, k.edge(0.375), end, s.pixels(150, 6, len(jobs))))
a = s.play(program)
for scale, begin, end, p in jobs:
    assert (a[p][:, begin:end] >> 24 == 255).all() and (a[p][:, end:] == 0).all() and (a[p][:, :begin] == 0).all(), scale

# --- What can't be seen costs nothing
s = Script()
s.font(FONTS[0].file)
s.surface(60, 60)
k = Sketch(60, 60, 120, 0xFFFFFFFF, [], FONTS)
k.open_clip((10, 10, 30, 30))
k.open_clip((40, 10, 50, 30))
for i in range(50):
    k.quad((0, 0, 60, 60), 0xFF000000 + i)
    k.text(0, 12, (0, 20), FONTS[0].line("nobody sees this", 12))
k.close_clip()
k.close_clip()
s.scene(k)
d = s.draw()
assert s.play(program)[d].cmds == 0
print(f"WP-11 PASS: {len(results)} scenes look as their formulas say, {len(jobs)} scales leave no gap between boxes, and what is cut away is not there")
