#!/usr/bin/env python3
"""WP-RGUI-20, WP-RINT-02, 08, 12, 13 (AT-RGUI-10, 13, 20, AT-RINT-03, 11, 14 to 17), checkpoints R1 to R4: the sixteen reference scenes of tests/gallery.py, with buttons, charts, icons, code, six scripts, emoji and what
turns, at one, one and a quarter, one and a half, and one and three quarters pixels for a unit.

- The processor draws them as tests/gallery.json says, to the last bit, at -O0 and at -O2; `--record` writes that down anew. The GPU does the same thing at -O0 and at -O2.
- Both renderers show the same: at least 55 decibels between them where there is no text and nothing turns, and 42 elsewhere.
- docs/gallery.png shows them: `--picture` makes it anew."""

import hashlib
import json
import math
import sys

import suite
import numpy as np

import gallery

program = suite.Program(suite.ROOT / "tests/player.npk")
KEPT = suite.ROOT / "tests/gallery.json"
PLAIN = {"cards", "gradients", "borders", "pictures", "layers"}
split = lambda p: np.stack([p >> k & 255 for k in (24, 16, 8, 0)], -1).astype(int)


def draw(job: tuple) -> list:
    scale, gpu, level = job
    s, shown = gallery.begin(gpu), []
    for i in range(16):
        k = gallery.page(i, scale)
        s.surface(k.w, k.h)
        s.scene(k)
        shown.append((s.draw(i, 0.25), s.pixels(k.w, k.h, i)))
        s.close(i)
    state = s.state()
    a = s.play(program, level)
    assert all(a[d].became == "Shown" and a[d].fault == "None" and a[d].by == ("Gpu" if gpu else "Processor") for d, _ in shown), (job, [a[d] for d, _ in shown])
    assert not gpu or a[state][0] == "Ready" and a[state][3] == a[state][4] == 0, a[state]
    return [a[p] for _, p in shown]


jobs = [(scale, gpu, "O2") for scale in gallery.SCALES for gpu in (False, True)] + [(120, False, "O0"), (150, False, "O0"), (120, True, "O0")]
found = dict(zip(jobs, suite.spread(draw, jobs, 6)))
names = [f.__name__ for f in gallery.SCENES]
sums = {f"{name} at {scale}": hashlib.sha256(p.astype("<u4").tobytes()).hexdigest()[:32] for scale in gallery.SCALES for name, p in zip(names, found[scale, False, "O2"])}
if "--record" in sys.argv:
    KEPT.write_text(json.dumps(sums, indent=1) + "\n")
kept = json.loads(KEPT.read_text())
other = [name for name in kept | sums if kept.get(name) != sums.get(name)]
assert not other, f"drawn otherwise than before: {other}"
for scale, gpu, level in jobs[-3:]:
    assert all((p == q).all() for p, q in zip(found[scale, gpu, "O2"], found[scale, gpu, level])), (scale, gpu, "another picture at -O0")
least = {}
for scale in gallery.SCALES:
    for name, p, q in zip(names, found[scale, False, "O2"], found[scale, True, "O2"]):
        d = split(p) - split(q)
        db = 10 * math.log10(255**2 / max((d[..., 1:] ** 2).mean(), 1e-6))
        assert db >= (55 if name in PLAIN else 42), (name, scale, round(db, 1), int(np.abs(d).max()))
        least[name in PLAIN] = min(least.get(name in PLAIN, 999), db)
if "--picture" in sys.argv:
    from PIL import Image
    p = found[120, False, "O2"]
    p = np.concatenate([np.concatenate(p[4 * row:4 * row + 4], 1) for row in range(4)])
    (suite.ROOT / "docs").mkdir(exist_ok=True)
    Image.fromarray(np.stack([p >> k & 255 for k in (16, 8, 0)], -1).astype(np.uint8)).save(suite.ROOT / "docs/gallery.png", optimize=True)
print(f"WP-25 PASS: 16 scenes at {len(gallery.SCALES)} scales are what they were, to the last bit, and both renderers are at least {least[True]:.1f} decibels apart, {least[False]:.1f} where there is text or something turns")
