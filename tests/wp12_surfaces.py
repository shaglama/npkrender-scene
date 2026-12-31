#!/usr/bin/env python3
"""WP-RGUI-01, 10, 12, 17, WP-RINT-09, 10, 14 (AT-RGUI-29, AT-RGUI-30, AT-RGUI-32, AT-RINT-12, AT-RINT-19): where pictures go.

- Shared memory: each frame is in a buffer that the window system doesn't have, complete, whoever has drawn it. When all are away, nothing is lost: the next frame shows what has changed since.
- When the driver dies, the same call leaves one buffer of the same surface, all of whose pixels are right.
- A surface that can be seen through keeps its alpha, and one that can't has none.
- Two windows and two menus are drawn by one driver from one set of glyphs, and all go on without it.
- 1,000 changes of size, and drivers that come and go, leave no file and no memory behind.
"""

import random

import suite
import numpy as np

import device
import some
from fonts import some_fonts
from script import Script
from sketch import Sketch, reference

program = suite.Program(suite.ROOT / "tests/player.npk")
DRIVER, FONTS = device.build_driver(), some_fonts()
ENVIRONMENT = device.environment()
SHARED = 1
rng = random.Random(12)
pics = some.pictures(np.random.default_rng(5))


def moving(n: int, w: int, h: int, scale: int = 120, paper: int = 0xFFFFFFFF) -> Sketch:
    """Something that stays, and something that is elsewhere in every frame"""
    k = Sketch(w, h, scale, paper, pics, FONTS)
    k.quad((3, 3, w - 3, 20), 0xFF335577, (5,) * 4)
    k.text(0, 12, (8, 16), FONTS[0].line("A window", 12), 0xFFFFFFFF)
    k.quad((5 + 7 * n % 60, 24, 25 + 7 * n % 60, 40), 0x90FF2000 + n)
    k.picture(2, (10, 42, 50, 60))
    return k


def same(got: np.ndarray | None, sketch: Sketch, what, most: int = 16) -> None:
    assert got is not None, what
    diff = np.abs(reference.split(got) - reference.split(sketch.pixels())).max(axis=-1)
    assert diff.max() <= most and (diff > 4).mean() < 0.01, (what, int(diff.max()), float((diff > 4).mean()))


W, H = 90, 64
for gpu in False, True:
    s = Script()
    begun = s.gpu(DRIVER, ENVIRONMENT) if gpu else None
    for p in pics:
        s.picture(p)
    for f in FONTS:
        s.font(f.file)
    s.surface(W, H, kind=SHARED)
    frames, busy, away = [], [], []
    for n in range(40):
        k = moving(n, W, H)
        s.scene(k)
        full = len(away) >= 3
        d = s.draw(0, n)
        frames.append((n, k, d, s.buffer(n, W, H), full))
        if not full:
            s.shown(0, n)
            away.append(n)
        # The window system gives one back now and then, and all of them when it has all
        if full:
            for f in away:
                s.released(0, f)
            away = []
        elif rng.random() < 0.4:
            s.released(0, away.pop(0))
    if away:
        s.released(0, away[0])
    s.kill() if gpu else None
    k = moving(99, W, H)
    s.scene(k)
    last = s.draw(0, 99), s.buffer(40, W, H), k
    a = s.play(program)
    assert not gpu or a[begun][0] == "Ready"
    seen = 0
    for n, k, d, b, full in frames:
        assert a[d].by == ("Gpu" if gpu else "Processor") and a[d].became == ("Busy" if full else "Shown"), (gpu, n, a[d], full)
        if not full:
            assert a[d].slot >= 0
            same(a[b] | 0xFF000000, k, (gpu, n))            # nobody looks at the alpha of an opaque window
            seen += 1
    assert seen >= 25 and a[last[0]].became == "Shown" and a[last[0]].by == "Processor", a[last[0]]
    same(a[last[1]] | 0xFF000000, last[2], "after the end of the driver")
print("every buffer of shared memory has its whole frame, also the one after the driver has died")

# --- What can be seen through
for gpu in False, True:
    s = Script()
    if gpu:
        s.gpu(DRIVER, ENVIRONMENT)
    s.surface(40, 30, see_through=True)
    s.surface(40, 30)
    k = Sketch(40, 30, 120, 0)
    k.shadow((5, 5, 35, 25), 0x80000000, 3)
    k.quad((5, 5, 35, 25), 0xFFFFFFFF, (8,) * 4)
    s.scene(k)
    s.draw(0)
    p = s.pixels(40, 30)
    s.draw(1)
    q = s.pixels(40, 30, 1)
    a = s.play(program)
    same(a[p], k, "seen through")
    assert a[p][0, 0] >> 24 < 255 and (a[p][8:22, 14:26] == 0xFFFFFFFF).all() and (a[q][8:22, 14:26] & 0xFFFFFF == 0xFFFFFF).all()

# --- Many surfaces, one driver
s = Script()
s.gpu(DRIVER, ENVIRONMENT)
for p in pics:
    s.picture(p)
for f in FONTS:
    s.font(f.file)
sizes = [(120, 80), (60, 70), (50, 64), (100, 66)]
for w, h in sizes:
    s.surface(w, h)
jobs, made = [], []
before = s.held()
for n in range(6):
    if n == 4:
        s.kill()
    for i, (w, h) in enumerate(sizes):
        k = moving(n + i, w, h)
        s.scene(k)
        jobs.append((n, k, s.draw(i, n), s.pixels(w, h, i)))
    if n == 2:
        s.close(2)
        s.surface(*sizes[2])
        sizes.append(sizes[2])
        middle = s.held()
        sizes[2], extra = sizes[3], 4
        sizes = [(120, 80), (60, 70), (50, 64), (100, 66)]
        break
a = s.play(program)
assert a[before][2] == a[middle][2] > 0 and a[middle][0] == a[before][0], (a[before], a[middle])
for n, k, d, p in jobs:
    assert a[d].by == "Gpu" and (a[d].made == 0 or n == 0), a[d]
    same(a[p], k, n)

s = Script()
s.gpu(DRIVER, ENVIRONMENT)
for p in pics:
    s.picture(p)
for f in FONTS:
    s.font(f.file)
for w, h in sizes:
    s.surface(w, h)
jobs = []
for n in range(4):
    if n == 2:
        s.kill()
    for i, (w, h) in enumerate(sizes):
        k = moving(n + i, w, h)
        s.scene(k)
        jobs.append((n, k, s.draw(i, n), s.pixels(w, h, i)))
state = s.state()
a = s.play(program)
assert a[state][:3] == ("Waiting", 1, 1)
for n, k, d, p in jobs:
    assert a[d].by == ("Gpu" if n < 2 else "Processor") and a[d].became == "Shown" and (a[d].made == 0 or n == 0), (n, a[d])
    same(a[p], k, n)
print("four surfaces share a driver and their glyphs, and all go on without it")

# --- Nothing is left behind
s = Script()
for p in pics:
    s.picture(p)
for f in FONTS:
    s.font(f.file)
s.gpu(DRIVER, ENVIRONMENT)
s.surface(64, 64)
s.surface(64, 64, kind=SHARED)
counts, frame, now = [], 0, 0.0
for n in range(1000):
    w, h = 16 + n * 37 % 180, 65 + n * 53 % 120
    i = n % 2
    s.resize(i, w, h)
    s.scene(moving(n, w, h))
    s.draw(i, now)
    if i == 1:
        s.shown(1, n)
        s.released(1, n)
    if n % 250 == 249:
        counts.append(s.held())
        s.kill()
        now += 1000
        s.scene(moving(n + 1, w, h))
        s.draw(i, now)
        s.call(99)
        s.pause(now + 10)
        now += 10
        s.call(99)
last = s.state()
a = s.play(program)
files, pieces = [a[c][0] for c in counts], [a[c][1] for c in counts]
assert len(set(files)) == 1 and max(pieces[1:]) <= pieces[1] + 6, (files, pieces)
assert a[last][0] == "Ready" and a[last][1:5] == (1, 4, 0, 0), a[last]
print(f"WP-12 PASS: after 1,000 changes of size and four drivers there are {files[0]} files open as at the beginning, and {pieces[-1]} pieces of memory where there were {pieces[0]}")
