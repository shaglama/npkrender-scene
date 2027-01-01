#!/usr/bin/env python3
"""WP-RGUI-10, WP-RINT-09, 10 (AT-RGUI-12, 30, AT-RINT-12, 13): what the GPU shows without a copy.

- In a window of an X server is what the same scenes are in memory, through frames that draw only a part, and changes of size. When the driver dies, the same call leaves the whole picture in shared memory, for the same
  window; and when it has come back, it presents again. A window that goes costs only its surface.
- Images for a window system, as DMA-BUF: each frame is complete in the one that comes with it, also when they are used in turns and some are late, and another size is told by another number.
- What the GPU can't do for a window goes through shared memory, and is drawn by the GPU still.
"""

from concurrent.futures import ThreadPoolExecutor
import os
import random
import sys
import time

import suite
import numpy as np

import device
import some
from script import Script
from sketch import Sketch

sys.path.append(str(device.VULKAN / "tests"))
from x11 import Client, Server  # noqa: E402

program = suite.Program(suite.ROOT / "tests/player.npk")
PICS = some.pictures(np.random.default_rng(5))
SHARED, WINDOW, HANDED = 1, 1, 2
XRGB, ARGB, LINEAR = 0x34325258, 0x34325241, 0
DRIVER = device.build_driver()


def scenes(seed: int, w: int, h: int, n: int) -> list[Sketch]:
    """One, and what becomes of it when a box moves over it"""
    out = []
    for i in range(n):
        k = some.sketch(random.Random(seed), w, h, PICS, scale=120, paper=0xFFFFFFFF, turns=False)
        x = 9 * i % (w - 20)
        k.quad((x, 4 + i, x + 20, 24 + i), 0xFF00AA44, (5, 5, 5, 5))
        out.append(k)
    return out


def begin(server=None, visual: int = 0) -> Script:
    s = Script()
    if server:
        s.visual(visual)
    s.gpu(DRIVER, device.environment(**({"DISPLAY": server.display} if server else {})))
    for p in PICS:
        s.picture(p)
    return s


def in_window(server: Server, owner: Client, seed: int) -> int:
    w, h, w2, h2 = 200, 150, 120, 90
    name = owner.window(w, h)
    s = begin(server, owner.visual)
    s.surface(w, h, SHARED, WINDOW, window=name)
    s.surface(w, h)
    frames = []
    for k in scenes(seed, w, h, 6):
        s.scene(k)
        frames.append((s.draw(0), s.draw(1)))
    want = s.pixels(w, h, 1)
    s.sleep(300)
    s.pause(60)
    state = s.state()
    # The driver dies: the processor has the same window, by shared memory
    s.kill()
    [k] = scenes(seed + 1, w, h, 1)
    s.scene(k)
    lost = s.draw(0)
    handed = s.handed(0, 2 * len(frames), w, h)
    there = s.buffer(2 * len(frames), w, h)
    s.draw(1)
    alone = s.pixels(w, h, 1)
    for i in range(40):
        s.pause(i)
    back = s.state()
    s.scene(k)
    again = s.draw(0, 1)
    a = s.play(program)
    assert a[state][0] == "Ready" and a[state][4] == 0, a[state]
    assert all(a[one].became == a[two].became == "Shown" and a[one].by == "Gpu" for one, two in frames), [a[one] for one, _ in frames]
    # Only what has changed was drawn again
    assert all(sum((x1 - x0) * (y1 - y0) for x0, y0, x1, y1 in a[one].damage) < w * h // 3 for one, _ in frames[1:]), [a[one].damage for one, _ in frames]
    assert a[lost].by == "Processor" and a[lost].became == "Shown" and a[handed][0] == "Shared" and (a[there] == a[alone]).all(), (a[lost], a[handed])
    assert a[back][0] == "Ready" and a[back][1] == 1 and a[again].by == "Gpu" and a[again].became == "Shown", (a[back], a[again])

    # What the window has, while a program draws; another size; and then the window goes
    one, two = scenes(seed, w, h, 6)[-1], scenes(seed + 2, w2, h2, 1)[0]
    s = begin()
    s.surface(w, h)
    s.surface(w2, h2)
    s.scene(one)
    s.draw(0)
    s.scene(two)
    s.draw(1)
    first, second = s.pixels(w, h, 0), s.pixels(w2, h2, 1)
    b = s.play(program)
    first, second = b[first], b[second]
    assert (first == a[want]).all()
    s = begin(server, owner.visual)
    s.surface(w, h, SHARED, WINDOW, window=name)
    s.scene(one)
    draws = []
    for i in range(240):
        if i == 60:
            s.resize(0, w2, h2)
            s.scene(two)
        draws.append(s.draw(0, i))
        s.sleep(25)
    last = s.state()

    def wait(want: np.ndarray, w: int, h: int) -> bool:
        until = time.monotonic() + 20
        while time.monotonic() < until:
            if ((np.frombuffer(owner.pixels(name, w, h), "<u4").reshape(h, w) ^ want) & 0xFFFFFF == 0).all():
                return True
            time.sleep(0.02)
        return False

    with ThreadPoolExecutor(1) as jobs:
        running = jobs.submit(s.play, program)
        assert wait(first, w, h), "the X server has something else"
        owner.resize(name, w2, h2)
        assert wait(second, w2, h2), "the X server has something else after a change of size"
        owner.destroy(name)
        b = running.result()
    ends = [b[d].became for d in draws]
    assert set(ends) <= {"Shown", "Unchanged", "OtherSize", "Gone"} and b[last][0] == "Ready" and b[last][1] == 0, (ends, b[last])
    return len(frames) + len(draws)


def handed(seed: int) -> int:
    """Images in turns, as a window system has them: it keeps one or two"""
    rng = random.Random(seed)
    w, h = rng.randrange(40, 200), rng.randrange(30, 120)
    s = begin()
    s.surface(w, h, SHARED, HANDED, fourcc=XRGB, modifier=LINEAR)
    s.surface(w, h)
    todo, away, n = [], [], 0
    for size in range(2):
        if size:
            for f in away:
                s.released(0, f)
            away = []
            w, h = w + 13, h - 7
            s.resize(0, w, h)
            s.resize(1, w, h)
        for k in scenes(seed + size, w, h, 9):
            s.scene(k)
            d = s.draw(0)
            s.draw(1)
            todo.append((size, d, s.handed(0, n, w, h), s.pixels(w, h, 1)))
            s.shown(0, n)
            away.append(n)
            n += 2
            while len(away) > rng.choice((1, 2)):
                s.released(0, away.pop(0))
    state = s.state()
    a = s.play(program)
    assert a[state][0] == "Ready" and a[state][4] == 0, a[state]
    for size, d, image, p in todo:
        kind, slot, turn, file, fourcc, modifier, pixels = a[image]
        assert a[d].became == "Shown" and a[d].by == "Gpu" and kind == "Handed" and file >= 0 and (fourcc, modifier) == (XRGB, LINEAR), (a[d], a[image][:6])
        assert (pixels & 0xFFFFFF == a[p] & 0xFFFFFF).all(), (seed, d, np.argwhere((pixels ^ a[p]) & 0xFFFFFF)[:3])
    turns = [{a[i][2] for size, _, i, _ in todo if size == n} for n in (0, 1)]
    assert len(turns[0]) == len(turns[1]) == 1 and turns[0] != turns[1], turns
    assert len({a[i][1] for _, _, i, _ in todo}) > 1, "always the same image"
    return len(todo)


s = Script()
s.gpu(DRIVER, device.environment())
[k] = scenes(3, 90, 60, 1)
for p in PICS:
    s.picture(p)
jobs = []
for way, how in (WINDOW, dict(window=0x7777)), (HANDED, dict(fourcc=0x12345678, modifier=5)):
    n = s.surface(90, 60, SHARED, way, **how)
    s.surface(90, 60)
    s.scene(k)
    i = 2 * len(jobs)
    d = s.draw(i)
    s.draw(i + 1)
    jobs.append((d, s.buffer(i, 90, 60), s.pixels(90, 60, i + 1)))
state = s.state()
a = s.play(program)
assert all(a[d].by == "Gpu" and a[d].became == "Shown" and (a[b] & 0xFFFFFF == a[p] & 0xFFFFFF).all() for d, b, p in jobs) and a[state][0] == "Ready", ([a[d] for d, *_ in jobs], a[state])

# Mesa's software renderer needs this device to hand out memory that isn't a graphics card's; without it images go through shared memory, which the jobs above have seen
images = sum(suite.spread(handed, list(range(6)), 4)) if os.access("/dev/udmabuf", os.W_OK) else 0
server = Server()
try:
    owner = Client(server)
    frames = in_window(server, owner, 40)
finally:
    server.close()
print(f"WP-13 PASS: {frames} frames in a window are what the X server has, {f"{images} images for a window system have their pictures" if images else "images for a window system are SKIPPED without /dev/udmabuf"}, and what a window can't have goes through shared memory")
