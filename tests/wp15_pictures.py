#!/usr/bin/env python3
"""WP-RGUI-15 (AT-RGUI-18): pictures as files, and next to each other.

- What a surface shows, saved as PNG and as QOI, is the same picture again when it is read: by npkimg, byte for byte, and by Pillow.
- How far two pictures are apart, in decibels, is what floating point says to a hundredth, and the map is bright exactly where they differ.
"""

import io
import random

import suite
import numpy as np
from PIL import Image

import some
from script import Script
from sketch import Sketch

program = suite.Program(suite.ROOT / "tests/player.npk")
rng, dice = np.random.default_rng(1), random.Random(1)
pics = some.pictures(rng)
s, jobs = Script(), []
for p in pics:
    s.picture(p)
for n in range(12):
    w, h = dice.randrange(1, 150), dice.randrange(1, 90)
    k = some.sketch(dice, w, h, pics, paper=dice.choice((0xFFFFFFFF, 0xFF102030)), slots=False)
    i = s.surface(w, h, see_through=False)
    s.scene(k)
    s.draw(n)
    jobs.append((w, h, s.pixels(w, h, n), s.file(n), s.file(n, qoi=True)))
files = s.play(program)
s2, again = Script(), []
for w, h, p, png, qoi in jobs:
    want = files[p]
    assert files[png][:8] == b"\x89PNG\r\n\x1a\n" and files[qoi][:4] == b"qoif"
    seen = np.asarray(Image.open(io.BytesIO(files[png])).convert("RGBA")).astype(np.uint32)
    assert ((seen[..., 3] << 24 | seen[..., 0] << 16 | seen[..., 1] << 8 | seen[..., 2]) == want).all()
    for file in png, qoi:
        n = s2.read_file(files[file])
        i = s2.surface(w, h)
        k = Sketch(w, h, 120, 0, [None] * len(again) + [np.zeros((h, w, 4))])
        k.picture(len(again), (0, 0, w, h), smooth=False)
        s2.scene(k)
        s2.draw(len(again))
        again.append((want, (w, h), n, s2.pixels(w, h, len(again)), s2.saved(len(again)), s2.saved(len(again), qoi=True)))
out = s2.play(program)
for want, size, n, p, png, qoi in again:
    assert out[n] == size and (out[p] == want).all()
    # A picture that is held, as a file: from either kind the same PNG, which is the one that the surface gave
    seen = np.asarray(Image.open(io.BytesIO(out[png])).convert("RGBA")).astype(np.uint32)
    assert ((seen[..., 3] << 24 | seen[..., 0] << 16 | seen[..., 1] << 8 | seen[..., 2]) == want).all() and out[qoi][:4] == b"qoif"
    assert (out[png], out[qoi]) in {(files[j[3]], files[j[4]]) for j in jobs}

s, jobs = Script(), []
for n in range(200):
    a = rng.integers(0, 256, (dice.randrange(1, 40), dice.randrange(1, 40), 4))
    b = np.clip(a + (rng.random(a.shape) < dice.choice((0, 0.001, 0.1, 1))) * rng.integers(-255, 256, a.shape) // dice.choice((1, 20, 200)), 0, 255)
    jobs.append((a, b, s.compare(a, b)))
out = s.play(program)
for a, b, i in jobs:
    most, pixels, psnr, heat = out[i]
    d = np.abs(a - b).reshape(-1, 4)
    assert (most, pixels) == (d.max(), d.any(axis=-1).sum())
    assert psnr == 1000000 if not d.any() else abs(psnr / 100 - 10 * np.log10(255**2 / (d**2).mean())) <= 0.0051, psnr
    assert ((heat[:, :3].any(axis=-1)) == d.any(axis=-1)).all() and (np.diff(heat[:, :3].sum(-1).astype(int)[np.argsort(d.max(-1), kind="stable")]) >= 0).all()
print(f"WP-15 PASS: {len(again)} files are read as what was drawn, and {len(jobs)} pairs of pictures are as far apart as floating point says")
