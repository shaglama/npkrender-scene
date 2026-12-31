"""Scenes of everything a little, at random."""

from __future__ import annotations

import math
import random

import suite            # says where numpy is
import numpy as np

from sketch import BLINK, CLOSE, CONIC, CUBIC, HOST, LINE, LINEAR, MARCH, MOVE, PULSE, QUAD, RADIAL, SLIDE, SPIN, SQUARE, STILL, Sketch, turned

EASY = "SrcOver", "SrcOver", "SrcOver", "Multiply", "Screen", "Darken", "Lighten", "Difference", "Exclusion", "Plus", "HardLight"      # those that a small difference stays small in


WORDS = "The quick brown fox", "Hamburgefonstiv 0123", "if (x != nil) { pass; }", "ÄÖü ß fi—", "iiiillllWWW", "@"


def color(rng: random.Random) -> int:
    a = rng.choice((255, 255, 255, 128, rng.randrange(256)))
    return a << 24 | sum(rng.choice((0, 255, rng.randrange(256))) << k for k in (16, 8, 0))


def pictures(rng: np.random.Generator) -> list[np.ndarray]:
    """Bytes blue, green, red and alpha, multiplied: smooth ones, and one with sharp edges"""
    out = []
    for w, h, solid in (40, 25, False), (16, 16, False), (130, 90, True), (7, 9, False):
        y, x = np.mgrid[0:h, 0:w]
        c = np.stack([127 + 120 * np.sin(rng.uniform(0.05, 0.4) * x + rng.uniform(0.05, 0.4) * y + rng.uniform(0, 6)) for _ in range(4)], axis=-1)
        if solid:
            c[..., 3] = 255
        out.append(np.rint(np.concatenate([np.rint(c[..., :3]) * np.rint(c[..., 3:]) / 255, c[..., 3:]], axis=-1)).astype(np.uint8))
    p = np.zeros((12, 12, 4), np.uint8)
    p[2:10, 2:10] = (30, 200, 90, 255)
    p[4:8, 4:8] = (0, 0, 60, 60)
    return out + [p]


def path(rng: random.Random, box: tuple) -> list[tuple]:
    """In 64ths of a unit"""
    point = lambda: (round(64 * rng.uniform(box[0], box[2])), round(64 * rng.uniform(box[1], box[3])))
    out = [(MOVE, *point())]
    for _ in range(rng.randrange(2, 6)):
        kind = rng.choice((LINE, LINE, QUAD, CUBIC))
        out.append((kind, *(v for _ in range({LINE: 1, QUAD: 2, CUBIC: 3}[kind]) for v in point())))
    return out + [(CLOSE,)]


def sketch(rng: random.Random, w: int, h: int, pics: list, fonts: list = [], scale: int | None = None, paper: int | None = None, **more) -> Sketch:
    """`more` is what `fill` takes"""
    scale = scale or rng.choice((120, 120, 150, 180, 210, 240, 90, 137))
    paper = paper if paper is not None else rng.choice((0xFFFFFFFF, 0xFF202830, 0x80FFFFFF, 0))
    k = Sketch(w, h, scale, paper, pics, fonts)
    fill(rng, k, **more)
    return k


def fill(rng: random.Random, k: Sketch, many: int = 8, modes: tuple = EASY, blur: bool = False, slots: bool = True, turns: bool = True, text=None) -> None:
    """`text(rng, sketch, box)` draws some text, when there are fonts"""
    w, h, scale, pics = k.w, k.h, k.scale, k.pictures
    lw, lh = w * 120 / scale, h * 120 / scale
    corners = lambda: rng.choice((SQUARE, SQUARE, (4,) * 4, tuple(rng.choice((0, 3, 9.5, 30)) for _ in range(4))))

    def rect() -> tuple:
        size = lambda: rng.choice((6, 20, 45, 45, max(lw, lh))) * rng.uniform(0.2, 1)
        x, y = rng.uniform(-15, lw), rng.uniform(-15, lh)
        whole = rng.random() < 0.4
        return tuple(round(v) if whole else v for v in (x, y, x + size(), y + size()))

    def paint():
        if rng.random() > 0.3:
            return color(rng)
        kind = rng.choice((LINEAR, RADIAL, CONIC))
        size, turn, x, y = rng.uniform(8, 1.2 * max(lw, lh)), rng.uniform(0, 6.3), rng.uniform(0, lw), rng.uniform(0, lh)
        space = size * math.cos(turn), -size * math.sin(turn) * rng.uniform(0.5, 1), size * math.sin(turn), size * math.cos(turn), x, y
        # Nowhere do two colours meet at a line: which of them the pixel on it has is a matter of the last bit
        extend = 0 if kind == CONIC else rng.randrange(3)
        stops = [(o, color(rng)) for o in (0.0, *sorted(rng.sample([0.25, 0.4, 0.6, 0.85], rng.randrange(0, 3))), 1.0)]
        if kind == CONIC or extend == 1:
            stops[-1] = 1.0, stops[0][1]
        focal = (rng.uniform(-0.5, 0.5), rng.choice((0, 0.2))) if kind == RADIAL and rng.random() < 0.5 else (0, 0)
        return k.gradient(kind, stops, space, extend, focal, rng.random() < 0.2)

    def slot() -> None:
        kind = rng.choice((STILL, SPIN, SLIDE, MARCH, PULSE, BLINK, HOST, HOST) if turns else (SLIDE, MARCH, PULSE, BLINK, HOST, HOST))
        more = {}
        if kind == STILL:
            m = turned(rng.uniform(0, 1), w / 2, h / 2)
            s = rng.uniform(0.6, 1.6)
            more = dict(m=rng.choice(((1, 0, 0, 1, rng.randrange(-20, 20), rng.uniform(-20, 20)), m, (s, 0, 0, s, rng.uniform(-20, 20), rng.uniform(-20, 20)))))
        k.open_slot(kind, middle=(rng.uniform(0, w), rng.uniform(0, h)), period=rng.uniform(0.5, 3), phase=rng.uniform(-1, 2), amount=(rng.uniform(-30, 30), rng.uniform(-30, 30)), low=rng.randrange(256),
                    high=rng.randrange(100, 256), host=rng.randrange(3), turns=turns and rng.random() < 0.3, **more)

    def add(depth: int, layer: bool) -> None:
        for _ in range(rng.randrange(1, many)):
            what = rng.choice(["quad"] * 4 + ["shadow", "shape", "shape", "line", "picture", "picture", "nine", "group", "group", "group"] + ["text"] * (3 if text else 0))
            box = rect()
            if what == "quad":
                border = rng.choice((SQUARE, (1,) * 4, (2,) * 4, tuple(rng.choice((0, 1, 3.5)) for _ in range(4)))) if rng.random() < 0.6 else SQUARE
                k.quad(box, paint(), corners(), border, color(rng) if any(border) else 0)
            elif what == "shadow" and (turns or k.moves_only()):
                k.shadow(box, color(rng), rng.choice((0.2, 1, 3, 6)), corners(), (rng.randrange(-4, 5), rng.randrange(-2, 6)), rng.choice((0, 0, 2, -3)), rng.random() < 0.3)
            elif what == "shape":
                k.shape(path(rng, box), paint(), even_odd=rng.random() < 0.5)
            elif what == "line":
                k.text_line(box[0], box[2], box[1], rng.choice((0.6, 1, 2, 4)), rng.randrange(5), color(rng))
            elif what == "picture":
                n = rng.randrange(len(pics))
                ph, pw = pics[n].shape[:2]
                source = SQUARE
                if rng.random() < 0.4:
                    a, b, c, d = sorted(rng.uniform(0, pw) for _ in range(2)), sorted(rng.uniform(0, ph) for _ in range(2)), 0, 0
                    source = a[0], b[0], min(a[1] + 0.01, pw), min(b[1] + 0.01, ph)
                    if rng.random() < 0.3:
                        source = source[2], source[1], source[0], source[3]
                if rng.random() < 0.3 and k.moves_only():
                    box = round(box[0]), round(box[1]), round(box[0]) + pw * 120 / scale, round(box[1]) + ph * 120 / scale
                k.picture(n, box, source, corners() if rng.random() < 0.4 else SQUARE, rng.choice((255, 255, 90)), rng.random() < 0.8, color(rng) if rng.random() < 0.2 else None)
            elif what == "nine":
                k.nine(rng.randrange(len(pics)), tuple(rng.randrange(0, 4) for _ in range(4)), box, tuple(rng.choice((0, 2, 5)) for _ in range(4)))
            elif what == "text":
                text(rng, k, box)
            elif what == "group" and depth < 4:
                kind = rng.choice(["clip", "clip", "box clip", "shape clip", "layer", "origin"] + ["mask"] * layer + ["slot"] * (2 * slots))
                if kind == "clip":
                    k.open_clip(box, corners())
                elif kind == "box clip":
                    k.open_box_clip(tuple(v * scale / 120 for v in box))
                elif kind == "shape clip":
                    k.open_shape_clip(path(rng, box), even_odd=rng.random() < 0.5)
                elif kind == "layer":
                    sigma = rng.choice((1.5, 4, 10)) if blur and rng.random() < 0.6 else 0
                    k.open_layer(rng.choice((255, 255, 100)), "SrcOver" if sigma else rng.choice(modes), sigma, color(rng))
                elif kind == "mask":
                    k.open_mask(rng.random() < 0.5)
                elif kind == "slot":
                    slot()
                else:
                    was = k.origin
                    k.set_origin(rng.uniform(-10, 10), rng.uniform(-10, 10))
                add(depth + 1, kind == "layer" or layer and kind != "mask")
                {"clip": k.close_clip, "box clip": k.close_clip, "shape clip": k.close_clip, "layer": k.close_layer, "mask": k.close_mask, "slot": k.close_slot, "origin": lambda: k.set_origin(*was)}[kind]()
    add(0, False)


def hosts(rng: random.Random, w: int, h: int, turns: bool = True) -> dict:
    """What the caller says of its slots: matrices in pixels, and opacities"""
    out = {}
    for n in range(3):
        m = (1, 0, 0, 1, rng.randrange(-30, 30), rng.randrange(-30, 30)) if not turns or rng.random() < 0.6 else turned(rng.uniform(0, 1), w / 2, h / 2)
        out[n] = m, rng.choice((255, 255, 128, 0))
    return out
