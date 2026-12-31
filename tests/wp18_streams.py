#!/usr/bin/env python3
"""WP-RGUI-18, WP-RGUI-37 (AT-RGUI-31, AT-RGUI-33): frames that come from elsewhere, and widgets with shaders of their own, on both renderers.

- Frames of pixels and of video, 8 and 10 bits, every matrix, both ranges and all places for colours, at any size, with corners, turned and see-through: within 3 of 255 of ITU's formulas where they are drawn as
  large as they are. No frame draws nothing, and one that makes no sense leaves the one before.
- A new frame changes the picture although the scene is the same, and only where it is.
- A widget is drawn by its shader as soon as the device has it, and by the picture that stands in for it before, on the processor, and when the shader is refused.
- When the driver dies, the same frame shows the same video and the widget's picture.
"""

import random
import struct
import sys

import suite
import numpy as np

sys.path.append(str(suite.ROOT.parent / "npkrender-gpu/tests"))
from picture import video_colours  # noqa: E402
from shaders_tool import widget  # noqa: E402

import device  # noqa: E402
import some  # noqa: E402
from script import Script  # noqa: E402
from sketch import HOST, Sketch, packed_affine, reference, turned  # noqa: E402

program = suite.Program(suite.ROOT / "tests/player.npk")
DRIVER = device.build_driver()
MATRICES = "Bt601", "Bt709", "Bt2020"


def video(rng: np.random.Generator, w: int, h: int, ten: bool, full: bool) -> tuple[np.ndarray, np.ndarray]:
    """Smooth, but for some stripes: numbers that a video may have"""
    y, x = np.mgrid[0:h, 0:w]
    wave = lambda n, m: (np.sin(rng.uniform(0.02, 0.3) * x[:n, :m] + rng.uniform(0.02, 0.3) * y[:n, :m] + rng.uniform(0, 6)) + 1) / 2
    low, high, c_low, c_high = (0, 255, 0, 255) if full else (16, 235, 16, 240)
    k = 4 if ten else 1
    a = low * k + wave(h, w) * (high - low) * k
    a[:, ::7] = high * k
    c = np.stack([c_low * k + wave(h // 2, w // 2) * (c_high - c_low) * k for _ in range(2)], axis=-1)
    kind = np.uint16 if ten else np.uint8
    return np.rint(a).astype(kind), np.rint(c).astype(kind)


def as_pixels(y: np.ndarray, tones: np.ndarray, matrix: int, full: bool, center: tuple[bool, bool]) -> np.ndarray:
    """By the formulas: blue, green, red and 255"""
    h, w = y.shape
    n, m = h // 2, w // 2
    at = lambda i, middle, count: ((i + 0.5) / 2 - 0.5 if middle else i / 2, count)

    def along(p: np.ndarray, size: int, middle: bool, axis: int) -> np.ndarray:
        where, count = at(np.arange(size), middle, p.shape[axis])
        i = np.floor(where).astype(int)
        part = (where - i).reshape([-1 if k == axis else 1 for k in range(p.ndim)])
        pick = lambda j: np.take(p, np.clip(j, 0, count - 1), axis=axis)
        return pick(i) * (1 - part) + pick(i + 1) * part
    c = along(along(tones.astype(float), h, center[1], 0), w, center[0], 1)
    rgb = video_colours(y.astype(float), c, MATRICES[matrix], full, y.dtype == np.uint16)
    return np.concatenate([np.rint(255 * rgb[..., ::-1]), np.full((h, w, 1), 255)], axis=-1).astype(np.uint8)


def compare(got: np.ndarray, sketch: Sketch, most: int, what, share: float = 0, **how) -> int:
    diff = np.abs(reference.split(got) - reference.split(sketch.pixels(**how))).max(axis=-1)
    assert (diff > most).mean() <= share, (what, int(diff.max()), float((diff > most).mean()))
    return int(diff.max())


# --- Every kind of video, as large as it is, and pixels
W, H = 96, 64
rng, dice = np.random.default_rng(3), random.Random(3)
kinds = [(ten, matrix, full, (cx, cy)) for ten in (False, True) for matrix in range(3) for full in (False, True) for cx in (False, True) for cy in (False, True)]
worst = {}
for gpu in False, True:
    s = Script()
    begun = s.gpu(DRIVER, device.environment()) if gpu else None
    s.surface(W, H)
    s.stream()
    jobs = []
    for ten, matrix, full, center in kinds:
        y, tones = video(rng, 80, 48, ten, full)
        s.show_video(0, y, tones, matrix, full, center)
        k = Sketch(W, H, streams=[as_pixels(y, tones, matrix, full, center)])
        k.stream(0, (5, 7, 85, 55))
        s.scene(k)
        jobs.append((k, (ten, matrix, full, center), s.draw(), s.pixels(W, H)))
    state = s.state()
    a = s.play(program)
    assert not gpu or a[begun][0] == "Ready" and a[state][1:5] == (0, 0, 0, 0), (a[begun], a[state])
    for k, what, d, p in jobs:
        assert a[d].became == "Shown" and a[d].by == ("Gpu" if gpu else "Processor") and a[d].damage in ([(5, 7, 85, 55)], [(0, 0, W, H)]), a[d]
        worst[gpu] = max(worst.get(gpu, 0), compare(a[p], k, 3 if gpu else 2, (gpu, what)))
print(f"{len(kinds)} kinds of video are within {worst[False]} of 255 on the processor and {worst[True]} on the GPU")

# --- At any size, turned, cut, with corners; a picture at one time, a video at another. Both renderers, and the model
for gpu in False, True:
    s = Script()
    if gpu:
        s.gpu(DRIVER, device.environment())
    s.surface(W, H, see_through=True)
    for _ in range(3):
        s.stream()
    frames, jobs, turns = [None] * 3, [], 0
    for n in range(120):
        i = dice.randrange(3)
        what = dice.random()
        if what < 0.15:
            frames[i] = None
            s.show(i, None)
        elif what < 0.5:
            p = some.pictures(rng)[dice.randrange(3)]
            frames[i] = p
            s.show(i, p)
        else:
            w, h, ten, full, center = 2 * dice.randrange(8, 60), 2 * dice.randrange(8, 40), dice.random() < 0.5, dice.random() < 0.5, (dice.random() < 0.5, dice.random() < 0.5)
            y, tones = video(rng, w, h, ten, full)
            y[:, ::7] = y[:, 1::7][:, :1]
            s.show_video(i, y, tones, n % 3, full, center)
            frames[i] = as_pixels(y, tones, n % 3, full, center)
        k = Sketch(W, H, 120, dice.choice((0xFFFFFFFF, 0xFF203040)), streams=list(frames))
        turn = dice.random() < 0.3
        if turn:
            k.open_slot(HOST, host=0, turns=True)
            m = turned(dice.random(), W / 2, H / 2)
            s.host(0, 0, packed_affine(m), 255)
        for j in range(3):
            x, y = dice.randrange(-10, 60), dice.randrange(-10, 40)
            part = (0, 0, 0, 0) if dice.random() < 0.6 else (0.25, 0, 0.75, 0.5)
            k.stream(j, (x, y, x + dice.randrange(10, 90), y + dice.randrange(8, 60)), part, (dice.choice((0, 0, 6)),) * 4, dice.choice((255, 255, 120)), dice.random() < 0.8)
        if turn:
            k.close_slot()
        s.scene(k)
        jobs.append((k, turn, {0: (m, 255)} if turn else {}, s.draw(), s.pixels(W, H)))
    a = s.play(program)
    for n, (k, turn, hosts, d, p) in enumerate(jobs):
        # A device makes a picture that is drawn smaller of the nearest of its pixels only, and a video isn't made smaller before
        compare(a[p], k, 24 if turn or gpu else 6, (gpu, n), 0.25 if gpu else 0.02 if turn else 0, hosts=hosts)

# --- Nonsense leaves the frame that there was; a stream that is closed shows nothing; the same scene shows the next frame
s = Script()
s.surface(W, H)
s.stream()
p, q = some.pictures(rng)[:2]
k = Sketch(W, H, streams=[p])
k.stream(0, (10, 10, 50, 35))
s.scene(k)
first = s.show(0, p), s.draw(), s.pixels(W, H), s.draw()
bad = s.call(42, 0, 40, 25, data=b"\0" * 100, read=s.number), s.call(43, 0, 3, 8, 0, 0, 0, 0, 0, data=b"\0" * 99, read=s.number), s.draw()
second = s.show(0, q), s.draw(), s.pixels(W, H)
s.close_stream(0)
gone = s.draw(), s.pixels(W, H)
a = s.play(program)
assert (a[first[0]], a[first[1]].became, a[first[3]].became) == (1, "Shown", "Unchanged") and (a[bad[0]], a[bad[1]], a[bad[2]].became) == (0, 0, "Unchanged")
assert a[second[1]].became == "Shown" and a[second[1]].damage == [(10, 10, 50, 35)] and a[gone[0]].became == "Shown"
compare(a[first[2]], k, 6, "the first frame")
k.streams = [q]
compare(a[second[2]], k, 6, "the second")
k.streams = [None]
compare(a[gone[1]], k, 0, "none")

# --- Widgets
DISC = """
struct Disc { @range(0.0, 1.0) color: vec4<f32>, @range(1.0, 64.0) radius: f32, @range(0.0, 1.0) speed: f32, };
@gui_fragment
fn disc(in_uv: vec2<f32>, rect_px: vec2<f32>, time_s: f32, params: Disc) -> vec4<f32> {
    let d = length((in_uv - 0.5) * rect_px) - params.radius - time_s * params.speed;
    return params.color * saturate(0.5 - d);
}
"""
disc = widget("disc", DISC)


def disc_of(color: tuple, radius: float, speed: float):
    def drawn(w: int, h: int, time_s: float) -> np.ndarray:
        x, y = np.meshgrid(np.arange(w) + 0.5 - w / 2, np.arange(h) + 0.5 - h / 2)
        return np.clip(0.5 - np.hypot(x, y) + radius + speed * time_s, 0, 1)[..., None] * np.array(color)[[2, 1, 0, 3]] * 255
    return struct.pack("<6f", *color, radius, speed), drawn


pics = some.pictures(np.random.default_rng(5))


def scene_with(there: bool, time_us: int = 0) -> Sketch:
    k = Sketch(W, H, 120, 0xFF203040, pics, streams=[video_frame])
    k.quad((4, 4, 40, 40), 0xFFFF8000)
    k.stream(0, (50, 4, 90, 30))
    for n, (shader, box, radii) in enumerate(((0, (8, 8, 60, 58), None), (1, (60, 34, 90, 60), None), (0, (30, 30, 70, 64), (9,) * 4))):
        params, drawn = disc_of(((0.8, 0.1, 0, 0.8), (0, 0.2, 1, 1), (0.1, 0.5, 0.1, 0.6))[n], 14 + n, 4)
        if radii:
            k.open_clip(box, radii)
        k.widget(shader, box, params, time_us, 0, drawn if there and shader == 0 else None)
        if radii:
            k.close_clip()
    k.quad((20, 20, 36, 28), 0xFFFFFFFF)
    return k


y, tones = video(rng, 40, 26, False, False)
video_frame = as_pixels(y, tones, 1, False, (False, True))
s = Script()
for p in pics:
    s.picture(p)
s.surface(W, H)
s.stream()
s.show_video(0, y, tones, 1, False, (False, True))
s.shader(disc, 24)
s.shader(b"nonsense" * 9, 24)
jobs = []


def frame(there: bool, by: str, time_us: int = 0) -> None:
    k = scene_with(there, time_us)
    s.scene(k)
    jobs.append((k, by, s.draw(), s.pixels(W, H)))


frame(False, "Processor")
ready = s.gpu(DRIVER, device.environment())
frame(True, "Gpu")
frame(True, "Gpu", 1_500_000)
s.kill()
frame(False, "Processor", 1_600_000)
back = s.pause(5)
frame(True, "Gpu", 500_000)
s.drop_shader(0)
s.pause(5)
frame(False, "Gpu", 500_000)
state = s.state()
a = s.play(program)
assert a[ready][0] == a[back][0] == "Ready" and a[state][:5] == ("Ready", 1, 1, 0, 0), (a[ready], a[back], a[state])
for n, (k, by, d, p) in enumerate(jobs):
    assert a[d].became == "Shown" and a[d].by == by, (n, a[d])
    compare(a[p], k, 6, ("widgets", n), 0.01)
print("WP-18, WP-37 PASS: video and pixels that come one after the other are drawn as the formulas have them on both renderers, and widgets by their shaders or by what stands in for them, also when the driver dies")
