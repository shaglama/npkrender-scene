#!/usr/bin/env python3
"""WP-RGUI-23, 12, 05 (AT-RGUI-05, 14, 22): one frame after another.

- Sequences of scenes that are changed at random - something is other, new, gone, elsewhere, in front instead of behind; lists scroll, slots move, time goes by - on both renderers: every frame that is drawn in part
  is, byte for byte, what a new surface shows that draws all of it. What it says has changed has everything that has.
- A frame in which nothing is different is none. The cursor that blinks costs its own tile, a list that is scrolled only what comes into view, and what goes by the clock says when it will look different.
"""

import random

import suite
import numpy as np

import device
import some
from fonts import some_fonts
from script import Script
from sketch import BLINK, HOST, SPIN, Sketch, packed_affine
from some_text import text

program = suite.Program(suite.ROOT / "tests/player.npk")
DRIVER, ENVIRONMENT, FONTS, PICS = device.build_driver(), device.environment(), some_fonts(), some.pictures(np.random.default_rng(5))
FRAMES = 6


def begin(gpu: bool) -> Script:
    s = Script()
    if gpu:
        s.gpu(DRIVER, ENVIRONMENT)
    for p in PICS:
        s.picture(p)
    for f in FONTS:
        s.font(f.file)
    return s


def sequence(job: tuple) -> dict:
    seed, gpu = job
    rng = random.Random(seed)
    w, h, scale, paper = rng.randrange(40, 220), rng.randrange(30, 160), rng.choice((120, 150, 180, 240)), rng.choice((0xFFFFFFFF, 0xFF202830, 0))
    new = lambda: rng.randrange(1 << 30)
    parts, rows = [new() for _ in range(rng.randrange(1, 6))], [new() for _ in range(12)]
    x, y = rng.uniform(0, 40), rng.uniform(0, 30)
    pane, at, now = (x, y, x + rng.uniform(20, 120), y + rng.uniform(20, 90)), 0.0, rng.uniform(0, 2)
    has_list, slides, ground, turns = rng.random() < 0.6, rng.random() < 0.6, rng.random() < 0.8, rng.random() < 0.5
    hosts = some.hosts(rng, w, h, turns)
    s = begin(gpu)
    s.surface(w, h, see_through=paper >> 24 != 255)
    frames = []
    for frame in range(FRAMES):
        k = Sketch(w, h, scale, paper, PICS, FONTS)
        for j, part in enumerate(parts):
            some.fill(random.Random(part), k, many=4, turns=turns, text=text, blur=part % 3 == 0)
            if has_list and j == 0:
                if ground:
                    k.quad(pane, 0xFFE0E0F0)
                k.open_clip(pane)
                if slides:
                    k.open_slot(HOST, host=3, turns=False)
                for i, row in enumerate(rows):
                    top = pane[1] + 14 * i - (0 if slides else at)
                    if slides or pane[1] - 19 < top < pane[3] + 5:
                        own = random.Random(row)
                        k.set_origin(0, top)
                        if row % 2:
                            k.quad((pane[0], 0, pane[2], 13), some.color(own))
                        text(own, k, (pane[0] + own.uniform(0, 9), 0, 0, 11))
                        k.set_origin(0, 0)
                if slides:
                    k.close_slot()
                k.close_clip()
        s.surface(w, h, see_through=paper >> 24 != 255)
        for i, (m, o) in {**hosts, 3: ((1, 0, 0, 1, 0, -round(at * scale / 120)), 255)}.items():
            s.host(0, i, packed_affine(m), o)
            s.host(frame + 1, i, packed_affine(m), o)
        s.scene(k)
        frames.append((s.draw(0, now), s.pixels(w, h), s.draw(frame + 1, now), s.pixels(w, h, frame + 1)))
        for _ in range(rng.choice((0, 1, 1, 1, 2))):
            what = rng.choice(("change", "add", "drop", "scroll", "scroll", "scroll", "time", "host", "swap", "row"))
            if what == "change":
                parts[rng.randrange(len(parts))] = new()
            elif what == "add":
                parts.insert(rng.randrange(len(parts) + 1), new())
            elif what == "drop" and len(parts) > 1:
                parts.pop(rng.randrange(len(parts)))
            elif what == "scroll":
                at = max(0, at + rng.choice((-14, 3, 7, 14, 16, 28, 0.5)))
            elif what == "time":
                now += rng.uniform(0, 0.4)
            elif what == "host":
                hosts = some.hosts(rng, w, h, turns)
            elif what == "swap":
                rng.shuffle(parts)
            elif what == "row":
                rows[rng.randrange(12)] = new()
    state = s.state() if gpu else None
    a = s.play(program)
    assert not gpu or a[state][:5] == ("Ready", 0, 0, 0, 0), (seed, a[state])
    last, found = None, dict(frames=0, same=0, scrolled=0, area=0.0, drawn=0)
    for n, (d, p, _, whole) in enumerate(frames):
        d, p, whole = a[d], a[p], a[whole]
        assert d.became in ("Shown", "Unchanged") and d.by == ("Gpu" if gpu else "Processor"), (seed, n, d)
        changed = np.zeros((h, w), bool)
        for x0, y0, x1, y1 in d.damage:
            changed[y0:y1, x0:x1] = True
        assert (p == whole).all(), (job, n, int((p != whole).sum()), d)
        assert last is None or not ((p != last) & ~changed).any(), (job, n, "more has changed than it says", d)
        last = p
        found["frames"] += 1
        found["same"] += d.became == "Unchanged"
        found["scrolled"] += d.scrolled
        if d.became == "Shown" and n:
            found["drawn"] += 1
            found["area"] += changed.mean()
    return found


for gpu, n in (False, suite.count(1200)), (True, suite.count(300)):
    results = suite.spread(sequence, [(seed, gpu) for seed in range(n)], 4 if gpu else 6)
    total = {k: sum(r[k] for r in results) for k in results[0]}
    assert total["scrolled"] > 0 or gpu or n < 200
    print(f"{'Gpu' if gpu else 'Processor'}: {total['frames']} frames, {total['same']} of them unchanged, {total['scrolled']} scrolled; the others drew {100 * total['area'] / max(1, total['drawn']):.0f}% of the surface")

# --- What small things cost
W, H = 320, 240
s = begin(False)
s.surface(W, H)
k = Sketch(W, H, 120, 0xFFFFFFFF, PICS, FONTS)
k.quad((0, 0, W, 20), 0xFF335577)
for i in range(8):
    k.text(0, 13, (6, 40 + 20 * i), FONTS[0].line(f"line {i} of some text", 13))
k.open_slot(BLINK, period=1.0)
k.quad((101, 34, 103, 46), 0xFF000000)
k.close_slot()
s.scene(k)
first, on, still, off = s.draw(now=0.1), s.stats(), s.draw(now=0.2), s.draw(now=0.6)
k = Sketch(W, H, 120, 0xFFFFFFFF, PICS, FONTS)
k.quad((20, 20, 300, 220), 0xFFF0F0F0)
k.open_clip((20, 20, 300, 220))
k.open_slot(HOST, host=0)
for i in range(60):
    k.text(0, 13, (26, 36 + 20 * i), FONTS[0].line(f"line {i} of some text", 13))
k.close_slot()
k.close_clip()
s.scene(k)
s.draw(now=1)
scrolls = []
for n in range(1, 30):
    s.host(0, 0, packed_affine((1, 0, 0, 1, 0, -3 * n)), 255)
    scrolls.append(s.draw(now=1))
k = Sketch(W, H, 120, 0xFFFFFFFF)
k.open_slot(SPIN, middle=(50, 50), period=1)
k.quad((40, 40, 60, 60), 0xFF00AA00)
k.close_slot()
s.scene(k)
wheel = s.draw(now=2), s.draw(now=2.1)
a = s.play(program)
assert a[first].next == 500_000_000 and a[still].became == "Unchanged" and a[off].became == "Shown" and a[off].damage == [(101, 34, 103, 46)], (a[first], a[still], a[off])
assert all(a[d].scrolled and a[d].damage == [(20, 20, 300, 220)] for d in scrolls) and sum(a[d].made for d in scrolls) <= 10, [a[d] for d in scrolls][:2]
assert a[wheel[0]].next in (0, 2_000_000_000) and a[wheel[1]].became == "Shown" and sum((x1 - x0) * (y1 - y0) for x0, y0, x1, y1 in a[wheel[1]].damage) < 1200, (a[wheel[0]], a[wheel[1]])
print("WP-23 PASS: frames that are drawn in part are the same as whole ones on both renderers, and small things cost little")
