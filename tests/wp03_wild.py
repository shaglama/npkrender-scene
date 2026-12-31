#!/usr/bin/env python3
"""WP-RGUI-03, 05: numbers that nobody means. Random scenes in which one number in ten, or in three, is replaced by one that is as large as numbers get, or by nothing, one, or an odd one; matrices, outlines, colour
lines and times, too. Both renderers draw what comes of it, or the scene says what is wrong with it. Nothing traps, and what is drawn afterwards is what it should be."""

import random
import struct

import suite
import numpy as np

import device
import some
from fonts import some_fonts
from script import Script
from sketch import Sketch, packed_affine, reference
from some_text import text

program = suite.Program(suite.ROOT / "tests/player.npk")
PICS, FONTS = some.pictures(np.random.default_rng(5)), some_fonts()
WILD = 0, 1, -1, 63, -65, 4096, 2**24, -2**24, 2**31 - 1, -2**31, 2**32, 2**47, -2**47, 2**53 + 1, 2**62, -2**62, 2**63 - 1, -2**63, -2**63 + 1
# What counts something of the program itself, and how many numbers there are before lists of others. A wrong one is the mistake of whoever wrote the program, and is told by types
NUMBERS_OF = {4: (0,), 8: (0,), 9: (0,), 20: (0,), 21: (0, 6), 22: (0,)}
FIXED = {4: 9, 5: 9, 7: 11, 11: 7}
TOGETHER = 12


def spoiled(rng: random.Random, calls: bytes) -> bytes:
    share, out, at = rng.choice((0.02, 0.1, 0.3)), bytearray(), 0
    while at < len(calls):
        what, size = struct.unpack_from("<2q", calls, at)
        body = calls[at + 16:at + 16 + size]
        at += 16 + size
        n = min(FIXED.get(what, len(body) // 8), len(body) // 8)
        numbers = list(struct.unpack_from(f"<{n}q", body))
        rest = bytearray(body[8 * n:])
        if what == 1:
            numbers[2] = rng.choice((numbers[2], numbers[2], *WILD))
        else:
            for i in range(n):
                if rng.random() < share and i not in NUMBERS_OF.get(what, ()):
                    numbers[i] = rng.choice(WILD) if rng.random() < 0.8 else rng.randrange(-2**63, 2**63)
            step = 4 if what in (5, 11) else 8
            for i in range(0, len(rest) - step + 1, step):
                if rng.random() < share / 2:
                    rest[i:i + step] = (rng.choice(WILD) & (2**(8 * step) - 1)).to_bytes(step, "little")
        if rng.random() < share / 10:
            continue                        # and some calls are missing
        out += struct.pack("<2q", what, 8 * n + len(rest)) + struct.pack(f"<{n}q", *numbers) + rest
    return bytes(out)


def wild(first: int) -> tuple:
    gpu = first % (4 * TOGETHER) == 0
    s, good = Script(), None
    if gpu:
        s.gpu(device.build_driver(), device.environment())
    for p in PICS:
        s.picture(p)
    for f in FONTS:
        s.font(f.file)
    draws = []
    for i, seed in enumerate(range(first, first + TOGETHER)):
        rng = random.Random(seed)
        w, h = rng.randrange(8, 120), rng.randrange(8, 80)
        k = some.sketch(rng, w, h, PICS, FONTS, paper=0xFFFFFFFF, text=text, blur=True)
        s.surface(w, h)
        for n in range(3):
            m = [rng.choice(WILD) if rng.random() < 0.2 else v for v in packed_affine((1, 0, 0, 1, rng.randrange(-30, 30), 0))]
            s.host(i, n, m, rng.choice((255, 128, *WILD)))
        for _ in range(3):
            s.data += spoiled(rng, bytes(k.calls))
            draws.append(s.draw(i, rng.choice((0, 1, 5e3, 9e9, -9e9))))
        s.close(i)
    # All is well afterwards
    w, h = 90, 60
    k = some.sketch(random.Random(first), w, h, PICS, FONTS, paper=0xFFFFFFFF, turns=False)
    s.surface(w, h)
    s.scene(k)
    s.draw(TOGETHER)
    p, state = s.pixels(w, h, TOGETHER), s.state()
    a = s.play(program)
    diff = np.abs(reference.split(a[p]) - reference.split(k.pixels(0, {}))).max(axis=-1)
    assert (diff > 13).sum() <= 4, (first, int(diff.max()))
    assert not gpu or a[state][0] == "Ready" and a[state][1] == 0 and a[state][4] == 0, (first, a[state])
    drawn = [a[d] for d in draws]
    return len(drawn), sum(d.fault == "None" for d in drawn), sum(d.by == "Gpu" and d.became == "Shown" for d in drawn), {d.fault for d in drawn}


if __name__ == "__main__":
    results = suite.spread(wild, list(range(0, suite.count(2400), TOGETHER)))
    total, fine, gpu = (sum(r[i] for r in results) for i in range(3))
    assert fine > total // 4 and gpu > total // 40, (total, fine, gpu)
    print(f"WP-03 PASS: of {total} scenes with absurd numbers {fine} are drawn, {gpu} of them by the GPU, the others say {', '.join(sorted(set().union(*(r[3] for r in results)) - {'None'}))}, and nothing traps")
