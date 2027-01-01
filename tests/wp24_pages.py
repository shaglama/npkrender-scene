#!/usr/bin/env python3
"""WP-RGUI-06, 07, 24, WP-RINT-04 (AT-RGUI-07, 08): what many glyphs and pictures need, and what happens when there is no room for them.

- 6,000 different glyphs in one frame are all there, on both renderers.
- With room for four pages, windows full of ever other glyphs are right, one after the other: pages that nobody draws from any more are emptied, what the frame needs stays, and there is never more than twice the memory.
- A frame that needs more than there is leaves something out, and does no harm; the next one is right again.
- 500 pictures that come and go leave their memory to the next, and after the end of a driver, the third of which is the last, every picture is there without being read again.
"""

import random

import suite
import numpy as np

import device
from fonts import some_fonts
from script import Script
from sketch import Sketch, reference

program = suite.Program(suite.ROOT / "tests/player.npk")
FONTS = some_fonts()
W, H = 1500, 1000


def window(first: int, count: int, w: int = W, h: int = H, size: float = 14, own: tuple | None = None) -> Sketch:
    """`count` glyphs of Noto Sans, from this one on, each once; with `own` only the lines from one to another"""
    k = Sketch(w, h, 120, 0xFFFFFFFF, [], FONTS)
    n, per = len(FONTS[0].order), w // 20 - 1
    for line in range((count + per - 1) // per):
        if own is None or own[0] <= line < own[1]:
            glyphs = [(1 + (first + line * per + i) % (n - 1), 20.0 * i, 0) for i in range(min(per, count - line * per))]
            k.text(0, size, (10, 30 + 20 * line), glyphs)
    return k


def begin(gpu: bool, limit: int = 0) -> Script:
    s = Script()
    if limit:
        s.limits(limit)
    if gpu:
        s.gpu(device.build_driver(), device.environment())
    s.font(FONTS[0].file)
    return s


assert len(FONTS[0].order) > 4000
for gpu in False, True:
    for attempt in range(4):
        s = begin(gpu)
        s.surface(W, 1700)
        s.scene(window(0, 4000, h=1700))
        s.draw()
        k = window(0, 6000, h=1700, size=15)        # every glyph, and 2,000 again at another quarter of a pixel
        s.scene(k)
        d, p, how = s.draw(), s.pixels(W, 1700), s.state()
        a = s.play(program)
        if not gpu or a[d].by == "Gpu":
            break
        # A GPU made of software can take too long for so much on a machine that others use as well, and then the processor draws it. Anything else is wrong
        assert a[how][3] == 0 and a[how][4] <= 0, a[how]
    assert a[d].by == ("Gpu" if gpu else "Processor") and a[d].made > 3000, (a[d], a[how])
    # The same lines in a program that has only these to draw
    lines = (6000 + W // 20 - 2) // (W // 20 - 1)
    for part in range(0, lines, 41):
        t = begin(gpu)
        t.surface(W, 1700)
        t.scene(window(0, 6000, h=1700, size=15, own=(part, part + 41)))
        t.draw()
        q = t.pixels(W, 1700)
        y0, y1 = 20 * part + 12, 20 * min(part + 41, lines) + 8
        b = t.play(program)[q]
        assert (b[y0 + 6:y1 - 6] == a[p][y0 + 6:y1 - 6]).mean() > 0.995, (gpu, part)            # high glyphs reach into the next line

# --- No more than four pages of 1,024 x 1,024
LIMIT = 4 << 20
rng = random.Random(3)
s = begin(False, LIMIT)
s.surface(600, 400)
jobs = []
for n in range(60):
    k = window(rng.randrange(4000), 500, 600, 400, rng.choice((22, 26, 31, 37)))
    s.scene(k)
    jobs.append((k, s.draw(), s.pixels(600, 400), s.pages()))
too_much = window(0, 4000, 2000, 1200, 90)
s.surface(2000, 1200)
s.scene(too_much)
bad = s.draw(1), s.pages()
s.scene(jobs[-1][0])
s.resize(0, 599, 400)
s.resize(0, 600, 400)
again = s.draw(), s.pixels(600, 400)
a = s.play(program)
for n, (k, d, p, pages) in enumerate(jobs):
    assert a[d].became == "Shown" and a[pages][0] <= 2 * LIMIT and a[pages][3] == 0, (n, a[pages])
    if n % 30 == 29:
        # As coverage: near black, one step of it is 13 of 255
        cover = lambda q: 255 * (1 - reference.light(np.array(reference.split(q)[..., 1], float)))
        off = np.abs(cover(a[p]) - cover(k.pixels()))
        assert off.max() < 16 and (off > 7).sum() <= 12, (n, off.max(), (off > 7).sum())
assert a[jobs[-1][3]][2] > 2 and a[bad[0]].became == "Shown" and a[bad[1]][3] > 0 and a[bad[1]][0] <= 2 * LIMIT, (a[jobs[-1][3]], a[bad[1]])
assert a[again[0]].became == "Shown" and (a[again[1]] == a[jobs[-1][2]]).all()

# --- Pictures
rows = np.random.default_rng(3)
picture = lambda: np.concatenate([rows.integers(0, 256, (48, 64, 3)), np.full((48, 64, 1), 255)], axis=-1).astype(np.uint8)
s = Script()
s.limits(LIMIT, 40 * 4 * 64 * 48)
s.gpu(device.build_driver(), device.environment())
s.surface(300, 120)
pictures, alive, jobs = [], [], []
for n in range(500):
    pictures.append(picture())
    s.picture(pictures[-1])
    alive.append(n)
    if len(alive) > 12:
        s.call(34, alive.pop(rng.randrange(10)))
    if n % 25 == 24:
        if n % 100 == 99:
            s.kill()
        k = Sketch(300, 120, 120, 0xFFFFFFFF, pictures)
        for i, m in enumerate(alive):
            k.picture(m, (4 + 48 * (i % 6), 4 + 38 * (i // 6), 44 + 48 * (i % 6), 34 + 38 * (i // 6)))
        s.scene(k)
        jobs.append((n, k, s.draw(now=n), s.pixels(300, 120), s.pages()))
        s.pause(1000 * n)
a = s.play(program)
for n, k, d, p, pages in jobs:
    assert a[d].by == ("Processor" if n % 100 == 99 or n > 299 else "Gpu"), (n, a[d])
    diff = np.abs(reference.split(a[p]) - reference.split(k.pixels())) if n % 100 in (24, 99) else np.zeros(1)
    assert diff.max() <= 13 and a[pages][0] <= 2 * LIMIT, (n, diff.max(), a[pages])
print(f"WP-24 PASS: 6,000 glyphs in one frame are there, {len(jobs)} windows of pictures and 60 of glyphs fit into {LIMIT >> 20} MiB, and more than fits does no harm")
