#!/usr/bin/env python3
"""WP-RGUI-09, 10, 20, WP-RINT-12 (AT-RGUI-10, 11, 12, 20, AT-RINT-14, 15, 17): scenes on the GPU, for which lavapipe stands in, with Khronos' validation layer listening.

- 1,000 random scenes on opaque paper, with text in every third, look like the formulas: within 13 of 255, but for pixels with one step of coverage more or less where light is mixed on dark ground. So both renderers
  look like the same formulas.
- With things that turn, whose edges the GPU finds in its own way, and pictures that it makes smaller by itself, no more than 2 of 1,000 pixels of all scenes together are farther off than that.
- What is opaque is drawn first: it changes no pixel, whether there are layers, masks, blurs or clips around.
- Blurs are those of the processor, nearly. Where nothing is blurred there is the colour that stands in for it, on both.
- The device is told the same at -O0 and at -O2, takes every description, and the validation layer has nothing to say.
"""

import random

import suite
import numpy as np

import device
import some
from fonts import some_fonts
from script import Script
from sketch import packed_affine, reference
from some_text import text

program = suite.Program(suite.ROOT / "tests/player.npk")
DRIVER, ENVIRONMENT, FONTS, PICS = device.build_driver(), device.environment(), some_fonts(), some.pictures(np.random.default_rng(5))
TOGETHER = 20                   # scenes for each driver, which takes longer to start than they do


def begin(gpu: bool = True) -> Script:
    s = Script()
    if gpu:
        s.gpu(DRIVER, ENVIRONMENT)
    for p in PICS:
        s.picture(p)
    for f in FONTS:
        s.font(f.file)
    return s


def random_scene(seed: int, turns: bool, blur: bool = False, modes=some.EASY) -> tuple:
    rng = random.Random(seed)
    words = seed % 3 == 0
    w, h = rng.randrange(40, 200), rng.randrange(30, 100)
    k = some.sketch(rng, w, h, PICS, FONTS, paper=rng.choice((0xFFFFFFFF, 0xFF202830, 0xFF808080)), turns=turns, text=text if words else None, blur=blur, modes=modes)
    return k, some.hosts(rng, w, h, turns), rng.uniform(0, 5)


def put(s: Script, surface: int, k, hosts: dict, now: float, see_through: bool = False) -> tuple[int, int]:
    s.surface(k.w, k.h, see_through=see_through)
    for n, (m, o) in hosts.items():
        s.host(surface, n, packed_affine(m), o)
    s.scene(k)
    return s.draw(surface, now), s.pixels(k.w, k.h, surface)


def many(job: tuple) -> list:
    first, turns = job
    s, jobs = begin(), []
    for i, seed in enumerate(range(first, first + TOGETHER)):
        k, hosts, now = random_scene(seed, turns)
        d, p = put(s, i, k, hosts, now)
        jobs.append((seed, k, hosts, now, d, p, s.description()))
        s.close(i)
    state = s.state()
    a = s.play(program)
    assert a[state][:5] == ("Ready", 0, 0, 0, 0), a[state]
    if first % 100 == 0:
        o0 = s.play(program, "O0")
        assert all(a[w] == o0[w] and (a[p] == o0[p]).all() for *_, p, w in jobs), f"another description at -O0, from {first} on"
    out = []
    for seed, k, hosts, now, d, p, _ in jobs:
        assert a[d].became == "Shown" and a[d].by == "Gpu", (seed, a[d])
        diff = np.abs(reference.split(a[p]) - reference.split(k.pixels(now, hosts))).max(axis=-1)
        out.append((seed, int(diff.max()), int((diff > 13).sum()), diff.size))
    return out


for turns, n in (False, suite.count(1000)), (True, suite.count(500)):
    start = 100000 if turns else 0
    results = [r for part in suite.spread(many, [(start + i, turns) for i in range(0, n, TOGETHER)], 4) for r in part]
    beyond, pixels = sum(r[2] for r in results), sum(r[3] for r in results)
    if turns:
        assert beyond <= 0.002 * pixels, (beyond, pixels)
    else:
        assert sum(r[2] > 0 for r in results) <= len(results) // 200 and all(r[2] <= 4 for r in results), [r for r in results if r[2]][:5]
    print(f"{len(results)} scenes{' in which things turn' if turns else ''}: {beyond} of {pixels:,} pixels are more than 13 of 255 off, the worst scene without counting them {np.percentile([r[1] for r in results], 90):.0f}")


def twice(first: int) -> int:
    """Every scene with and without the opaque things first, and blurred ones on both renderers"""
    s, jobs = begin(), []
    t = begin(False)
    for i, seed in enumerate(range(first, first + TOGETHER)):
        k, hosts, now = random_scene(seed, seed % 2 == 0, blur=True, modes=("SrcOver", "Multiply", "Screen", "Plus"))
        surfaces = []
        for hides in True, False:
            s.hides(hides)
            surfaces.append(put(s, len(jobs) * 2 + len(surfaces), k, hosts, now))
        s.close(2 * len(jobs))
        s.close(2 * len(jobs) + 1)
        jobs.append((seed, surfaces, put(t, i, k, hosts, now)[1], any(i[0] == "layer" and i[5] > 0 for i in k.items)))
    state = s.state()
    a, b = s.play(program), t.play(program)
    assert a[state][:5] == ("Ready", 0, 0, 0, 0), a[state]
    blurred = 0
    for seed, ((d, p), (e, q)), other, blur in jobs:
        assert a[d].became == a[e].became == "Shown" and (a[p] == a[q]).all(), f"scene {seed}: what is opaque shows"
        if blur and seed % 2:
            diff = np.abs(reference.split(a[p]) - reference.split(b[other])).max(axis=-1)
            assert (diff > 12).mean() < 0.02 and diff.mean() < 1.5, (seed, float((diff > 12).mean()), float(diff.mean()))
            blurred += 1
    return blurred


parts = suite.spread(twice, list(range(200000, 200000 + suite.count(300), TOGETHER)), 4)
print(f"WP-20 PASS: the GPU draws what the formulas say; what is opaque comes first without a trace in {TOGETHER * len(parts)} scenes, and {sum(parts)} with blurs look like those of the processor")
