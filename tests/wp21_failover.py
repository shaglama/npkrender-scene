#!/usr/bin/env python3
"""WP-RGUI-13, 21, 22, WP-RINT-04, 11 (AT-RGUI-07, 15, 16, 21, AT-RINT-06, 13, 18): the GPU comes, goes and comes back.

- Without a driver, with one that can't be started, and with one that finds no device, everything is drawn by the processor, and nothing fails. A device that is a program itself is not taken unless one asks for it.
- The first frame is drawn by the processor without waiting; the GPU is begun in between, a step at a time, and has the same picture then.
- When the driver dies, before a frame or in the middle of one, or answers no more, the same call shows the whole frame, drawn by the processor, pictures and all. The GPU is begun again some time later; after three
  losses it isn't.
- Who is patient, as a test on a busy machine, gives the driver more time before it counts as lost.
- 200 frames whose driver is killed or stopped at any moment are all shown, and all right.
"""

import os
from pathlib import Path
import random
import signal
import struct
import tempfile
import threading
import time

import suite
import numpy as np

import device
import some
from fonts import some_fonts
from script import Script
from sketch import Sketch, reference

program = suite.Program(suite.ROOT / "tests/player.npk")
DRIVER, ENVIRONMENT, FONTS, PICS = device.build_driver(), device.environment(), some_fonts(), some.pictures(np.random.default_rng(5))
W, H = 120, 90


def begin() -> Script:
    s = Script()
    for p in PICS:
        s.picture(p)
    for f in FONTS:
        s.font(f.file)
    return s


def scene(n: int, w: int = W, h: int = H) -> Sketch:
    """Something of everything, another one for each `n`"""
    k = Sketch(w, h, 120, 0xFFF4F4F4, PICS, FONTS)
    k.shadow((20, 20, 90, 60), 0x80000000, 4, (6,) * 4, (0, 3))
    k.quad((20, 20, 90, 60), k.gradient(0, [(0, 0xFF3060C0), (1, 0xFF60C0F0)], (70, 0, 0, 70, 20, 20)), (6,) * 4, (1,) * 4, 0xFF203040)
    k.text(n % 3, 13, (24, 40), FONTS[n % 3].line(f"frame {n}", 13), 0xFFFFFFFF)
    k.picture(n % len(PICS), (30 + n % 20, 44, 60 + n % 20, 80), radii=(5,) * 4)
    k.open_layer(160)
    k.shape([(0, 64 * 80, 64 * 10), (1, 64 * 110, 64 * (30 + n % 30)), (1, 64 * 70, 64 * 70), (4,)], 0xFFE04040)
    k.close_layer()
    return k


def same(got: np.ndarray, k: Sketch, what, most: int = 13) -> None:
    diff = np.abs(reference.split(got) - reference.split(k.pixels())).max(axis=-1)
    assert diff.max() <= most, (what, int(diff.max()), int((diff > most).sum()))


# --- Nothing there
with tempfile.TemporaryDirectory() as folder:
    broken = Path(folder) / "broken"
    broken.write_bytes(b"\x7fELF nonsense")
    broken.chmod(0o755)
    nothing = "\n".join(line for line in ENVIRONMENT.split("\n") if "VK_DRIVER" not in line) + "\nVK_DRIVER_FILES=/nowhere.json"
    cases = {"no such file": (Path(folder) / "none", ENVIRONMENT, False), "no program": (broken, ENVIRONMENT, False), "another program": (Path("/bin/true"), ENVIRONMENT, False), "no device": (DRIVER, nothing, False),
             "only a program that plays a device": (DRIVER, ENVIRONMENT, True)}
    for what, (driver, environment, automatic) in cases.items():
        s = begin()
        s.surface(W, H)
        g, k = s.gpu(driver, environment, automatic), scene(1)
        s.scene(k)
        d, p = s.draw(), s.pixels(W, H)
        s.pause(1)
        later = s.pause(1000), s.pause(2000), s.pause(3000)
        s.scene(scene(2))
        e = s.draw()
        a = s.play(program)
        assert a[d].by == a[e].by == "Processor" and a[d].became == a[e].became == "Shown" and a[g][0] in ("Off", "Waiting") and a[later[-1]][0] == "Off", (what, a[g], [a[i] for i in later])
        same(a[p], k, what)

# --- It comes, dies, is gone for a while, and at last for good
for sign in signal.SIGKILL, signal.SIGSEGV, signal.SIGSTOP:
    s = begin()
    s.surface(W, H)
    jobs, now = [], 0.0
    for n in range(13):
        if n == 1:
            s.gpu(DRIVER, ENVIRONMENT)
        lost = n in (3, 6, 9)
        if lost:
            s.kill(sign)
        k = scene(n)
        s.scene(k)
        jobs.append((n, k, "Gpu" if 1 <= n < 9 and not lost else "Processor", s.draw(now=now), s.pixels(W, H), s.state()))
        soon = s.pause(now + 0.05)          # not at once
        now += 20
        s.pause(now)
        jobs[-1] += (soon,)
    a = s.play(program)
    for n, k, by, d, p, state, soon in jobs:
        assert a[d].became == "Shown" and a[d].by == by, (sign, n, a[d], a[state])
        same(a[p], k, (sign, n))
        losses = (n >= 3) + (n >= 6) + (n >= 9)
        assert a[state][0] == ("Off" if n in (0,) or n >= 9 else "Waiting" if n in (3, 6) else "Ready") and a[state][1:4] == (losses, losses, 0), (sign, n, a[state])
        if n in (3, 6):
            assert a[soon][0] == "Waiting"
# --- Who is patient waits longer for it, and has the same frame in the end
s = begin()
s.surface(W, H)
s.gpu(DRIVER, ENVIRONMENT, patience=3)
s.kill(signal.SIGSTOP)
k = scene(1)
s.scene(k)
d, p, began = s.draw(), s.pixels(W, H), time.monotonic()
a = s.play(program)
assert time.monotonic() - began > 3 * 2 and a[d].became == "Shown" and a[d].by == "Processor", a[d]
same(a[p], k, "patient")
print("without a GPU nothing is missing; one that dies or stops is replaced in the same frame, and begun again twice")


# --- At any moment: somebody else looks for the driver, and shoots
def chaos(seed: int) -> tuple[int, int]:
    rng = random.Random(seed)
    s = begin()
    s.surface(W, H)
    s.gpu(DRIVER, device.environment(validation=False))
    jobs = []
    for n in range(40):
        k = scene(seed * 100 + n)
        s.scene(k)
        jobs.append((k, s.draw(now=1000 * n), s.pixels(W, H)))
        s.pause(1000 * (n + 1))             # so long that no loss counts any more
    state = s.state()
    over = threading.Event()

    def shoot() -> None:
        me = os.getpid()
        while not over.is_set():
            time.sleep(rng.uniform(0.02, 0.4))
            for path in Path("/proc").glob("[0-9]*/stat"):
                try:
                    text = path.read_text()
                    pid, parent = int(path.parent.name), int(text.rsplit(")", 1)[1].split()[1])
                    if "npkvk_drv" in text and int((Path("/proc") / str(parent) / "stat").read_text().rsplit(")", 1)[1].split()[1]) == me:
                        os.kill(pid, rng.choice((signal.SIGKILL, signal.SIGKILL, signal.SIGSEGV, signal.SIGSTOP)))
                except (OSError, IndexError, ValueError):
                    pass
    thread = threading.Thread(target=shoot)
    thread.start()
    try:
        a = s.play(program)
    finally:
        over.set()
        thread.join()
    by = {"Gpu": 0, "Processor": 0}
    for n, (k, d, p) in enumerate(jobs):
        assert a[d].became == "Shown", (seed, n, a[d])
        by[a[d].by] += 1
        same(a[p], k, (seed, n)) if a[p] is not None else None
        assert a[p] is not None or a[d].by == "Gpu"             # it died after the frame, before anybody could look at that
    return by["Gpu"], a[state][2]


runs = suite.spread(chaos, list(range(suite.count(5))), 3)
print(f"WP-21 PASS: of {40 * len(runs)} frames with a driver that is shot at, {sum(r[0] for r in runs)} are the GPU's and {sum(r[1] for r in runs)} had to be drawn again by the processor, and all of them are right")
