#!/usr/bin/env python3
"""WP-RGUI-08, 19, and WP-18 of npksvg (AT-RGUI-09, AT-SVG-15): drawings that npksvg has compiled, in scenes on both renderers, next to resvg, which shares nothing with them.

- 250 icons of four sets, at 16 to 256 pixels, and the diagrams of npksvg's corpus, next to what resvg makes of them eight times as large: at least 42 decibels from it, or, where shapes that meet are only a pixel or
  two wide and every renderer that blends one after the other shows it, no farther than resvg itself when it draws them as large as they are. But for those that npksvg draws otherwise on purpose.
- An icon takes the colour that it is given, without being compiled again; at the same size in the same colour nothing is made anew for it.
- Scenes in a row, for which the outlines of drawings are kept, are the same pixels as each of them alone.
"""

import io
import math
import re

import suite
import numpy as np
from PIL import Image
import resvg_py

import device
from assets import asset
from script import Script
from sketch import Sketch, reference

program = suite.Program(suite.ROOT / "tests/player.npk")
CORPUS = suite.ROOT.parent / "npksvg/tests/corpus"
DRIVER, ENVIRONMENT = device.build_driver(), device.environment()

icons = []
for name, inside in ("lucide", "package/icons"), ("tabler", "package/icons"), ("codicons", "package/src/icons"), ("mdi", "package/svg"):
    every = sorted((asset(name) / inside).rglob("*.svg"))
    icons += every[::max(1, len(every) // 63)][:63]
icons = icons[:suite.count(250)]
SIZES = 16, 24, 33, 64, 256
# Labels are checked elsewhere, and resvg knows no colours for a light and a dark page, and no variables
without_text = lambda t: re.sub(r"<text\b[^>]*/>|<text\b.*?</text>|background-color: white;", "", t, flags=re.S)
ARGUMENT = r"((?:[^(),]|\([^()]*\))*)"
plain = lambda t: re.sub(rf"light-dark\({ARGUMENT},{ARGUMENT}\)|var\(--[\w-]+,\s*{ARGUMENT}\)", lambda m: m[1] or m[3], t)
FILTER = 1                                 # SVG_HAS_FILTER: drawn without it
HOLES = {"calendar-day-first"}             # a dot whose line is wider than it: resvg leaves a hole in it


def by_resvg(text: str, width: int, height: int, k: int, natural: tuple[float, float]) -> np.ndarray:
    """On white, `k` times as large and made smaller. By a factor: resvg rounds the size of a document before it makes that as large as it is told. The other side is a little off then"""
    p = np.asarray(Image.open(io.BytesIO(bytes(resvg_py.svg_to_bytes(svg_string=text, zoom=k * max(width, height) / max(natural), skip_system_fonts=True, dpi=96.0)))).convert("RGBA")).astype(float)
    a = p[..., 3:] / 255
    p = p[..., :3] * a + 255 * (1 - a)
    p = np.pad(p, ((0, max(k * height - p.shape[0], 0)), (0, max(k * width - p.shape[1], 0)), (0, 0)), constant_values=255)
    return p[:k * height, :k * width].reshape(height, k, width, k, 3).mean(axis=(1, 3))


def decibels(got: np.ndarray, want: np.ndarray) -> float:
    return 10 * math.log10(255**2 / max(((got.astype(float) - want) ** 2).mean(), 1e-9))


def size_of(width: float, height: float, longer: int) -> tuple[int, int]:
    """Whole numbers of pixels with nearly the same shape, about so large: half a pixel too much on one side moves everything in the picture"""
    whole = lambda v: abs(v - round(v))
    k = longer if longer < 400 else min(range(longer - 60, longer + 61), key=lambda n: whole(n * min(width, height) / max(width, height)))
    return max(1, round(k * width / max(width, height))), max(1, round(k * height / max(width, height)))


def compare(job: tuple) -> list:
    paths, gpu = job
    texts = [without_text(p.read_text()) if p.parent == CORPUS else p.read_text() for p in paths]
    sizes = Script()
    n = [sizes.drawing(t.encode()) for t in texts]
    a = sizes.play(program)
    s, jobs = Script(), []
    if gpu:
        s.gpu(DRIVER, ENVIRONMENT)
    for i, (path, text) in enumerate(zip(paths, texts)):
        assert a[n[i]][0] == 0, (path, a[n[i]])
        width, height, has = a[n[i]][1]
        s.drawing(text.encode())
        longer = 480 if path.parent == CORPUS else SIZES[i % len(SIZES)]
        w, h = size_of(width, height, longer)
        s.surface(w, h)
        k = Sketch(w, h, 120, 0xFFFFFFFF)
        k.drawing(i, (0, 0, w, h))
        s.scene(k)
        jobs.append((path, text, w, h, (width, height), has, s.draw(i), s.pixels(w, h, i)))
        s.close(i)
    b = s.play(program)
    out = []
    for path, text, w, h, natural, has, d, p in jobs:
        assert b[d].became == "Shown" and b[d].by == ("Gpu" if gpu else "Processor") and b[d].fault == "None", (path, b[d])
        if has & FILTER:
            continue
        fine = by_resvg(plain(text), w, h, 8, natural)
        own = decibels(by_resvg(plain(text), w, h, 1, natural), fine)
        out.append((path.stem, w, h, decibels(np.stack([b[p] >> k & 255 for k in (16, 8, 0)], axis=-1), fine), own))
    return out


diagrams = sorted(CORPUS.glob("*.svg"))
for gpu in False, True:
    found = [r for part in suite.spread(compare, [(icons[i:i + 10], gpu) for i in range(0, len(icons), 10)], 4) for r in part]
    bad = [r for r in found if r[3] < min(42, r[4]) and r[0] not in HOLES]
    assert not bad, (gpu, len(bad), sorted(bad, key=lambda r: r[3])[:8])
    worst = min(r[3] for r in found if r[0] not in HOLES)
    more = [r for part in suite.spread(compare, [(diagrams[i:i + 4], gpu) for i in range(0, len(diagrams), 4)], 4) for r in part]
    # A line that is drawn many times at the same place gets darker edges in every renderer, one a little more than the other
    bad = [r for r in more if r[3] < min(42, r[4] - 0.3)]
    assert not bad and len(more) > 15, (gpu, bad)
    print(f"{'Gpu' if gpu else 'Processor'}: {len(found)} icons from {worst:.1f} decibels on, {np.median([r[3] for r in found]):.1f} in the middle, where resvg has {np.median([r[4] for r in found]):.1f}; {len(more)} diagrams from {min(r[3] for r in more):.1f} on, {np.median([r[3] for r in more]):.1f} in the middle")

# --- The colour that it is given
s = Script()
text = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10"><circle cx="5" cy="5" r="4" fill="currentColor"/><path d="M2 5h6" stroke="#0a0" stroke-width="2"/></svg>'
s.drawing(text.encode())
s.surface(40, 40)
jobs = []
for color in 0xFF000000, 0xFFCC3300, 0x8000AAFF, 0xFF000000:
    k = Sketch(40, 40, 120, 0xFFFFFFFF)
    k.drawing(0, (0, 0, 40, 40), color)
    s.scene(k)
    jobs.append((color, s.draw(), s.pixels(40, 40)))
a = s.play(program)
assert [a[d].made for _, d, _ in jobs] == [2, 0, 0, 0], [a[d].made for _, d, _ in jobs]
for color, _, p in jobs:
    alpha = color >> 24
    want = [round((c * alpha + 255 * (255 - alpha)) / 255) for c in (color >> 16 & 255, color >> 8 & 255, color & 255)]
    assert all(abs((int(a[p][10, 20]) >> k & 255) - v) <= 1 for k, v in zip((16, 8, 0), want)) and a[p][20, 20] == 0xFF00AA00, hex(a[p][10, 20])

# --- Scene after scene. The outlines of a drawing stay in the scene, until it hasn't been shown for 240 of them
def one_scene(rng: np.random.Generator, drawings: int) -> Sketch:
    k = Sketch(300, 200, 120, 0xFFFFFFFF)
    for n in rng.permutation(drawings)[:rng.integers(1, drawings + 1)]:
        size = float(rng.choice([16, 24, 40.5, 90, 220]))
        x, y = rng.uniform(-size, 300), rng.uniform(-size, 200)             # many are outside at first, in part or wholly
        k.drawing(int(n), (x, y, x + size, y + size * rng.choice([1, 0.8])), int(rng.choice([0xFF000000, 0xFFCC3300, 0x8000AAFF])))
    return k


def one_after_another(job: tuple) -> int:
    seed, gpu = job
    rng = np.random.default_rng(seed)
    texts = [icons[int(i)].read_text() for i in rng.integers(0, len(icons), 9)] + [without_text(diagrams[int(i)].read_text()) for i in rng.integers(0, len(diagrams), 3)]
    scenes = [one_scene(rng, len(texts)) for _ in range(12)]
    empty = Sketch(300, 200, 120, 0xFFFFFFFF)

    def begun() -> Script:
        s = Script()
        if gpu:
            s.gpu(DRIVER, ENVIRONMENT)
        for t in texts:
            s.drawing(t.encode())
        s.surface(300, 200)
        return s

    many, jobs, alone = begun(), [], []
    for i, k in enumerate(scenes):
        if i in (5, 9):                     # all are forgotten, or some
            for _ in range(600 if i == 5 else 230):
                many.scene(empty)
        many.scene(k)
        jobs.append((many.draw(), many.pixels(300, 200)))
        s = begun()
        s.scene(k)
        alone.append((s, s.draw(), s.pixels(300, 200)))
    a = many.play(program)
    for i, ((d, p), (s, e, q)) in enumerate(zip(jobs, alone)):
        b = s.play(program)
        assert a[d].became == b[e].became == "Shown" and a[d].cmds == b[e].cmds and (a[p] != b[q]).sum() == 0, (seed, gpu, i, a[d], b[e], int((a[p] != b[q]).sum()))
    return len(scenes)


n = sum(suite.spread(one_after_another, [(i, i % 4 == 0) for i in range(suite.count(16))], 4))
print(f"{n} scenes in a row are the same pixels as each by itself")
print("WP-08 PASS: drawings are what resvg makes of them, on both renderers, and take the colour that they are given; whatever was shown before changes none of them")
