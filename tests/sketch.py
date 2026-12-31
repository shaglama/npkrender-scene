"""Scenes for tests/player.npk, made in Python with the calls of the library's scene builder, and what they should look like: a Sketch writes down every call for the player, and keeps for itself what the call
means, worked out here in floating point. The formulas of pixels are those of npkrender-fb's tests (tests/reference.py there), which both renderers are tested with."""

from __future__ import annotations

from dataclasses import replace
import math
from pathlib import Path
import struct
import sys

import suite            # says where numpy is
import numpy as np

sys.path.append(str(suite.ROOT.parent / "npkrender-fb/tests"))
import reference  # noqa: E402
from scene import BLENDS, EVERYWHERE, Cmd, Scene  # noqa: E402

MOVE, LINE, QUAD, CUBIC, CLOSE = range(5)                            # as the library has them
TO_REFERENCE = {MOVE: reference.MOVE, LINE: reference.LINE, QUAD: reference.QUAD, CUBIC: reference.CUBIC, CLOSE: reference.CLOSE}
FROM_REFERENCE = {v: k for k, v in TO_REFERENCE.items()}
LINEAR, RADIAL, CONIC = range(3)
PAD, REPEAT, REFLECT = range(3)
SOLID, DOUBLE, DASHED, DOTTED, WAVY = range(5)
STILL, SPIN, SLIDE, MARCH, PULSE, BLINK, HOST = range(7)
SQUARE = (0, 0, 0, 0)
q6 = lambda values: [round(v * 64) for v in values]
Matrix = tuple                      # xx, yx, xy, yy, dx, dy: (xx x + yx y + dx, xy x + yy y + dy)
SAME: Matrix = (1, 0, 0, 1, 0, 0)


def then(a: Matrix, b: Matrix) -> Matrix:
    """First a, and then b"""
    return (b[0] * a[0] + b[1] * a[2], b[0] * a[1] + b[1] * a[3], b[2] * a[0] + b[3] * a[2], b[2] * a[1] + b[3] * a[3], b[0] * a[4] + b[1] * a[5] + b[4], b[2] * a[4] + b[3] * a[5] + b[5])


def back(m: Matrix) -> Matrix:
    det = m[0] * m[3] - m[1] * m[2]
    xx, yx, xy, yy = m[3] / det, -m[1] / det, -m[2] / det, m[0] / det
    return xx, yx, xy, yy, -(xx * m[4] + yx * m[5]), -(xy * m[4] + yy * m[5])


at = lambda m, x, y: (m[0] * x + m[1] * y + m[4], m[2] * x + m[3] * y + m[5])
packed_affine = lambda m: [round(v * 2**32) for v in m[:4]] + [round(v * 65536) for v in m[4:]]
only_moves = lambda m: tuple(m[:4]) == (1, 0, 0, 1)
turned = lambda turn, x, y: then(then((1, 0, 0, 1, -x, -y), (math.cos(turn * 2 * math.pi), -math.sin(turn * 2 * math.pi), math.sin(turn * 2 * math.pi), math.cos(turn * 2 * math.pi), 0, 0)), (1, 0, 0, 1, x, y))
times255 = lambda c, k: (c * k + 127) // 255


def premultiplied(c: int) -> int:
    a = c >> 24
    return a << 24 | sum(round((c >> k & 255) * a / 255) << k for k in (16, 8, 0))


def faded(c: int, opacity: int) -> int:
    return sum(round((c >> k & 255) * opacity / 255) << k for k in (24, 16, 8, 0))


def ramp(stops: list[tuple[float, int]], linear_light: bool = False, opacity: int = 255) -> list[int]:
    """The colours at (i + 0.5) / 1024, mixed after they were multiplied by alpha"""
    offsets, last = [], 0.0
    for o, _ in stops:
        last = min(max(o, last), 1)
        offsets.append(last)
    c = np.array([[v >> k & 255 for k in (24, 16, 8, 0)] for _, v in stops], float)
    t = (np.arange(1024) + 0.5) / 1024
    i = np.clip(np.searchsorted(offsets, t, side="right") - 1, 0, len(stops) - 1)
    j = np.minimum(i + 1, len(stops) - 1)
    o = np.array(offsets)
    gap = o[j] - o[i]
    share = np.where((t >= o[0]) & (gap > 0), (t - o[i]) / np.where(gap > 0, gap, 1), 0)[:, None]
    if linear_light:
        c[:, 1:] = reference.light(c[:, 1:])
    many = c[:, :1] / 255
    if linear_light:
        mixed = c[i] * (1 - share) + c[j] * share
        mixed[:, 1:] = reference.code(mixed[:, 1:])
        mixed[:, 1:] *= mixed[:, :1] / 255
    else:
        p = np.concatenate([c[:, :1], c[:, 1:] * many], axis=1)
        mixed = p[i] * (1 - share) + p[j] * share
    v = np.rint(np.rint(mixed) * opacity / 255).astype(int)
    v[:, 1:] = np.minimum(v[:, 1:], v[:, :1])
    return [int(a) << 24 | int(r) << 16 | int(g) << 8 | int(b) for a, r, g, b in v]


def outline_words(path: list[tuple]) -> bytes:
    return b"".join(struct.pack(f"<{len(c)}i", *c) for c in path)


def round_box_path(box: tuple, radii: tuple) -> list[tuple]:
    """In pixels"""
    x0, y0, x1, y1 = box
    half = math.floor(min(x1 - x0, y1 - y0) * 32) / 64
    tl, tr, br, bl = (min(max(r, 0), half) for r in radii)
    k = 1 - 0.5522847
    path = [(MOVE, x0 + tl, y0), (LINE, x1 - tr, y0), (CUBIC, x1 - k * tr, y0, x1, y0 + k * tr, x1, y0 + tr), (LINE, x1, y1 - br), (CUBIC, x1, y1 - k * br, x1 - k * br, y1, x1 - br, y1),
            (LINE, x0 + bl, y1), (CUBIC, x0 + k * bl, y1, x0, y1 - k * bl, x0, y1 - bl), (LINE, x0, y0 + tl), (CUBIC, x0, y0 + k * tl, x0 + k * tl, y0, x0 + tl, y0), (CLOSE,)]
    return path


def moved_path(path: list[tuple], m: Matrix) -> list[tuple]:
    return [(c, *(v for k in range(0, len(p), 2) for v in at(m, p[k], p[k + 1]))) for c, *p in path]


for_reference = lambda path: [(TO_REFERENCE[c], *p) for c, *p in path]


FINE = 16


def covered(path: list[tuple], even_odd: bool, x0: int, y0: int, x1: int, y1: int, wide: int = 1) -> np.ndarray:
    """How much of each pixel a path covers, 0 to 255; with `wide` 3 of each third of one. What its edges cover is added up, which is exact where they don't overlap; where they do, that is done for the parts
    of a pixel, 256 of them"""
    polygons = reference.lines(for_reference(path))

    def by_parts(n: int) -> np.ndarray:
        fine = reference.by_rule(reference.summed([p * (n * wide, n) for p in polygons], n * x0, n * y0, n * x1, n * y1), even_odd)
        return fine.reshape(y1 - y0, n, x1 - x0, n).mean(axis=(1, 3))

    whole = by_parts(1)
    return np.rint(whole if np.abs(whole - by_parts(4)).max(initial=0) < 1 else by_parts(FINE)).astype(int)


# What a pixel that is covered once has in reference.summed
WHOLE = np.abs(reference.summed([np.array([(0.0, 0.0), (4.0, 0.0), (4.0, 4.0), (0.0, 4.0), (0.0, 0.0)])], 0, 0, 4, 4)).max()


class Picture(reference.Picture):
    """npkrender-fb's model, but for outlines whose parts overlap"""

    def outline(self, i: int) -> np.ndarray:
        even_odd, path = self.paths[i]
        return covered([(FROM_REFERENCE[c], *p) for c, *p in path], bool(even_odd), 0, 0, self.w, self.h)


def halved(p: np.ndarray, times: int) -> np.ndarray:
    """A picture (h, w, 4: blue, green, red, alpha, multiplied) made smaller by 2 to the power of `times`, in linear light"""
    h, w = p.shape[:2]
    nh, nw = max(h >> times, 1), max(w >> times, 1)
    a = p[..., 3:].astype(float)
    straight = np.where(a > 0, p[..., :3] * 255.0 / np.where(a > 0, a, 1), 0)
    lit = np.concatenate([reference.light(np.minimum(straight, 255)) * a / 255, a / 255], axis=-1)

    def along(v: np.ndarray, n: int) -> np.ndarray:
        size = v.shape[0]
        edges = np.arange(n + 1) * size / n
        total = np.concatenate([np.zeros((1, *v.shape[1:])), np.cumsum(v, axis=0)])
        cut = np.array([total[int(e)] + (e - int(e)) * (v[min(int(e), size - 1)]) for e in edges])
        return (cut[1:] - cut[:-1]) * n / size
    lit = np.swapaxes(along(np.swapaxes(along(lit, nh), 0, 1), nw), 0, 1)
    alpha = lit[..., 3:]
    c = np.where(alpha > 0, lit[..., :3] / np.where(alpha > 0, alpha, 1), 0)
    return np.rint(np.concatenate([reference.code(np.clip(c, 0, 1)) * alpha, 255 * alpha], axis=-1))


def sampled(p: np.ndarray, u: np.ndarray, v: np.ndarray, part: tuple, smooth: bool) -> np.ndarray:
    """At points of a picture, in its pixels: between the four nearest ones. Beyond the part there is its edge again"""
    x0, y0, x1, y1 = part
    if smooth:
        u, v = u - 0.5, v - 0.5
    i, j = np.floor(u).astype(int), np.floor(v).astype(int)
    fu, fv = ((u - i)[..., None], (v - j)[..., None]) if smooth else (0, 0)

    def pixel(i: np.ndarray, j: np.ndarray) -> np.ndarray:
        return p[np.clip(j, y0, y1 - 1), np.clip(i, x0, x1 - 1)].astype(float)
    return (pixel(i, j) * (1 - fu) + pixel(i + 1, j) * fu) * (1 - fv) + (pixel(i, j + 1) * (1 - fu) + pixel(i + 1, j + 1) * fu) * fv


def words_of(p: np.ndarray) -> np.ndarray:
    v = np.clip(np.rint(p), 0, 255).astype(np.uint32)
    v[..., :3] = np.minimum(v[..., :3], v[..., 3:])
    return v[..., 3] << 24 | v[..., 2] << 16 | v[..., 1] << 8 | v[..., 0]


class Sketch:
    """One scene. `pictures` are arrays (h, w, 4) of bytes as the player has them, and `fonts` see tests/fonts.py"""

    def __init__(self, width: int, height: int, scale: int = 120, paper: int = 0xFFFFFFFF, pictures: list = [], fonts: list = [], streams: list = []):
        # `streams` are the frames that they have, as pictures, or None
        self.calls = bytearray()
        self.w, self.h, self.scale, self.paper, self.pictures, self.fonts, self.streams = width, height, scale, paper, pictures, fonts, streams
        self.items: list = []           # what is drawn: functions of the moment
        self.gradients: list = []
        self.origin = (0.0, 0.0)
        self.slots: list = [None]
        self.clips: list = [(None, 0, (0, 0, width, height), None)]
        self.clip = self.slot = 0
        self.open: list = []
        self.layers = 0
        self.call(1, width, height, scale, paper)

    def call(self, what: int, *numbers, data: bytes = b"") -> None:
        body = struct.pack(f"<{len(numbers)}q", *(int(v) for v in numbers)) + data
        self.calls += struct.pack("<2q", what, len(body)) + body

    # --- What logical units are in pixels
    def edge(self, v: float) -> int:
        return math.floor(round(v * 64) * self.scale / 7680 + 0.5)

    def snapped(self, box: tuple) -> tuple:
        ox, oy = self.origin
        return self.edge(box[0] + ox), self.edge(box[1] + oy), self.edge(box[2] + ox), self.edge(box[3] + oy)

    def length(self, v: float) -> float:
        return round(round(v * 64) * self.scale / 120) / 64

    def line(self, v: float) -> int:
        return 0 if v <= 0 else max(math.floor(self.length(v) + 31 / 64), 1)

    def to_pixels(self, m: Matrix) -> Matrix:
        k = self.scale / 120
        return then(m, (k, 0, 0, k, self.origin[0] * k, self.origin[1] * k))

    def paint(self, p) -> tuple[int, int]:
        """A colour, or what `gradient` gave"""
        return (p[0], 0) if isinstance(p, tuple) else (-1, p)

    # --- The calls
    def set_origin(self, x: float, y: float) -> None:
        self.call(19, *q6((x, y)))
        self.origin = round(64 * x) / 64, round(64 * y) / 64

    def quad(self, box: tuple, fill=0, radii: tuple = SQUARE, border: tuple = SQUARE, border_color: int = 0) -> None:
        g, c = self.paint(fill)
        self.call(2, *q6(box), g, c, *q6(radii), *q6(border), border_color)
        self.items.append(("quad", self.clip, self.slot, self.snapped(box), tuple(max(self.length(r), 0) for r in radii), tuple(self.line(b) for b in border) if border_color >> 24 else SQUARE, g, premultiplied(c), premultiplied(border_color)))

    def shadow(self, box: tuple, color: int, sigma: float, radii: tuple = SQUARE, move: tuple = (0, 0), spread: float = 0, inset: bool = False) -> None:
        self.call(3, *q6(box), *q6(radii), *q6(move), *q6((spread, sigma)), color, inset)
        self.items.append(("shadow", self.clip, self.slot, self.snapped(box), tuple(max(self.length(r), 0) for r in radii), tuple(self.length(v) for v in move), self.length(spread), min(self.length(sigma), 256), premultiplied(color), inset))

    def text(self, font: int, size: float, place: tuple, glyphs: list[tuple[int, float, float]], color: int = 0xFF000000, stripes: bool = False, bold: bool = False, slanted: bool = False, reach: float | None = None) -> None:
        self.call(4, font, *q6((size, *place, 2 * size if reach is None else reach)), color, stripes, bold, slanted, 0, data=b"".join(struct.pack("<3q", g, *q6((x, y))) for g, x, y in glyphs))
        stripes = stripes and self.layers == 0 and self.paper >> 24 == 255
        ox, oy = self.origin
        n = lambda v: round(v * 64) / 64
        placed = [(g, self.length(n(place[0]) + n(x) + n(ox)), self.edge(n(place[1]) + n(y) + n(oy))) for g, x, y in glyphs]
        self.items.append(("text", self.clip, self.slot, self.fonts[font] if self.fonts else None, self.length(size), placed, color, stripes, bold, slanted))

    def shape(self, path: list[tuple], fill, m: Matrix = (1 / 64, 0, 0, 1 / 64, 0, 0), even_odd: bool = False) -> None:
        """A path in whole numbers of any unit, which m brings to logical ones"""
        g, c = self.paint(fill)
        self.call(5, *packed_affine(m), even_odd, g, c, data=outline_words(path))
        self.items.append(("shape", self.clip, self.slot, moved_path(path, self.to_pixels(m)), even_odd, g, premultiplied(c)))

    def text_line(self, x0: float, x1: float, y: float, thick: float, style: int, color: int) -> None:
        self.call(6, *q6((x0, x1, y, thick)), style, color)
        h, ox, oy = self.line(thick), *self.origin
        a, b, top, c = self.edge(x0 + ox), self.edge(x1 + ox), self.edge(y + oy), premultiplied(color)
        if a >= b or h == 0:
            return
        path = []
        if style in (SOLID, DOUBLE):
            for n in ([1, 0] if style == DOUBLE else [0]):
                self.items.append(("quad", self.clip, self.slot, (a, top + 2 * h * n, b, top + 2 * h * n + h), SQUARE, SQUARE, -1, c, 0))
            return
        if style == DASHED:
            for x in range(a, b, 5 * h):
                path += round_box_path((x, top, min(x + 3 * h, b), top + h), SQUARE)
        elif style == DOTTED:
            for x in range(a, b - h + 1, 2 * h):
                path += round_box_path((x, top, x + h, top + h), (0,) * 4 if h < 3 else (h / 2,) * 4)
        else:
            step, n = 3 * h, math.ceil((b - a) / (3 * h))
            y = lambda i: top + (2 * h if i % 2 == 0 else 0)
            path = [(MOVE, a, y(0))] + [(CUBIC, a + (i + 0.375) * step, y(i), a + (i + 0.625) * step, y(i + 1), a + (i + 1) * step, y(i + 1)) for i in range(n)] + [(LINE, a + n * step, y(n) + h)]
            path += [(CUBIC, a + (i + 0.625) * step, y(i + 1) + h, a + (i + 0.375) * step, y(i) + h, a + i * step, y(i) + h) for i in reversed(range(n))] + [(CLOSE,)]
        self.items.append(("shape", self.clip, self.slot, path, False, -1, c))

    def gradient(self, kind: int, stops: list[tuple[float, int]], space: Matrix, extend: int = PAD, focal: tuple = (0, 0), linear_light: bool = False) -> tuple:
        """`space` brings the gradient's own coordinates to logical ones"""
        self.call(7, kind, extend, *packed_affine(space), *(round(v * 65536) for v in focal), linear_light, data=b"".join(struct.pack("<2q", round(o * 65536), c) for o, c in stops))
        self.gradients.append((kind, extend, stops, self.to_pixels(space), focal, linear_light))
        return (len(self.gradients) - 1,)

    def picture(self, number: int, box: tuple, source: tuple = SQUARE, radii: tuple = SQUARE, opacity: int = 255, smooth: bool = True, tint: int | None = None) -> None:
        self.call(8, number, *q6(box), *self.style(source, radii, opacity, smooth, tint))
        self.items.append(("picture", self.clip, self.slot, number, self.snapped(box), source, tuple(self.length(r) for r in radii), opacity, smooth, tint))

    def stream(self, number: int, box: tuple, source: tuple = SQUARE, radii: tuple = SQUARE, opacity: int = 255, smooth: bool = True) -> None:
        """`source` are parts of the frame, from 0 to 1"""
        self.call(20, number, *q6(box), *(round(v * 65536) for v in source), *q6(radii), opacity, smooth, False, 0)
        self.items.append(("picture", self.clip, self.slot, ("stream", number, tuple(round(v * 65536) / 65536 for v in source)), self.snapped(box), SQUARE, tuple(self.length(r) for r in radii), opacity, smooth, None))

    def drawing(self, number: int, box: tuple, color: int = 0xFF000000) -> None:
        """Only for the library: here nobody knows what it looks like"""
        self.call(22, number, *q6(box), color)

    def widget(self, shader: int, box: tuple, params: bytes = b"", time_us: int = 0, fallback: int = -1, drawn=None) -> None:
        """`drawn(w, h, time_s)` is what the shader gives for all pixels of a widget of this size, or None for a device that hasn't got it: then the picture stands in for it"""
        self.call(21, shader, *q6(box), time_us, fallback, data=params)
        b = self.snapped(box)
        if drawn and b[0] < b[2] and b[1] < b[3]:
            self.items.append(("picture", self.clip, self.slot, words_of(drawn(b[2] - b[0], b[3] - b[1], time_us / 1e6)), b, SQUARE, SQUARE, 255, False, None))
        elif fallback >= 0:
            self.items.append(("picture", self.clip, self.slot, fallback, b, SQUARE, SQUARE, 255, True, None))

    def style(self, source, radii, opacity, smooth, tint) -> list:
        return [*(round(v * 65536) for v in source), *q6(radii), opacity, smooth, tint is not None, tint or 0]

    def nine(self, number: int, cut: tuple, box: tuple, edge: tuple, opacity: int = 255, smooth: bool = True) -> None:
        ph, pw = self.pictures[number].shape[:2]
        self.call(9, number, pw, ph, *cut, *q6(box), *q6(edge), *self.style(SQUARE, SQUARE, opacity, smooth, None))
        x0, y0, x1, y1 = self.snapped(box)
        t, r, b, l = (self.line(e) for e in edge)
        if l + r > x1 - x0:
            l = l * (x1 - x0) // (l + r)
            r = x1 - x0 - l
        if t + b > y1 - y0:
            t = t * (y1 - y0) // (t + b)
            b = y1 - y0 - t
        xs, ys, us, vs = (x0, x0 + l, x1 - r, x1), (y0, y0 + t, y1 - b, y1), (0, cut[3], pw - cut[1], pw), (0, cut[0], ph - cut[2], ph)
        for j in range(3):
            for i in range(3):
                if xs[i] < xs[i + 1] and ys[j] < ys[j + 1] and us[i] < us[i + 1] and vs[j] < vs[j + 1]:
                    self.items.append(("picture", self.clip, self.slot, number, (xs[i], ys[j], xs[i + 1], ys[j + 1]), (us[i], vs[j], us[i + 1], vs[j + 1]), SQUARE, opacity, smooth, None))

    # --- Groups
    def chain(self, clip: int):
        while clip:
            yield self.clips[clip]
            clip = self.clips[clip][0]

    def moves_only(self) -> bool:
        s = self.slot
        while s:
            kind, parent, m, *_, turns = self.slots[s]
            if kind == SPIN or kind == HOST and turns or kind == STILL and not only_moves(m):
                return False
            s = parent
        return True

    def open_clip(self, box: tuple, radii: tuple = SQUARE) -> None:
        self.call(10, *q6(box), *q6(radii))
        b, r = self.snapped(box), tuple(max(self.length(v), 0) for v in radii)
        if b[0] >= b[2] or b[1] >= b[3]:
            b = (0, 0, 0, 0)
        if self.moves_only() and (not any(r) or not any(c[3] for c in self.chain(self.clip))):
            self.open.append(("clip", self.clip))
            self.clips.append((self.clip, self.slot, b, (b, r) if any(r) else None))
            self.clip = len(self.clips) - 1
        else:
            self.shape_clip(round_box_path(b, r) if b[0] < b[2] else [], False)

    def open_box_clip(self, box: tuple) -> None:
        """In pixels, and not brought to whole ones"""
        self.call(23, *q6(box))
        b = tuple(v / 64 for v in q6(box))
        if b[0] >= b[2] or b[1] >= b[3]:
            b = (0, 0, 0, 0)
        whole = all(v == int(v) for v in b)
        around = next((c for c in self.chain(self.clip) if c[3]), None)
        merged = not whole and around and around[1] == self.slot and not any(around[3][1])
        if merged:
            b = reference.both(b, around[3][0])
            if b[0] >= b[2] or b[1] >= b[3]:
                b = (0, 0, 0, 0)
        if self.moves_only() and (whole or merged or not around):
            self.open.append(("clip", self.clip))
            self.clips.append((self.clip, self.slot, (math.floor(b[0]), math.floor(b[1]), math.ceil(b[2]), math.ceil(b[3])), None if whole else (b, SQUARE)))
            self.clip = len(self.clips) - 1
        else:
            self.shape_clip(round_box_path(b, SQUARE) if b[0] < b[2] else [], False)

    def open_shape_clip(self, path: list[tuple], m: Matrix = (1 / 64, 0, 0, 1 / 64, 0, 0), even_odd: bool = False) -> None:
        self.call(11, *packed_affine(m), even_odd, data=outline_words(path))
        self.shape_clip(moved_path(path, self.to_pixels(m)), even_odd)

    def shape_clip(self, path: list[tuple], even_odd: bool) -> None:
        self.open.append(("shape clip", self.clip, path, even_odd, self.slot))
        self.items.append(("layer", self.clip, self.slot, 255, "SrcOver", 0, 0))

    def end_shape_clip(self, clip: int, path: list[tuple], even_odd: bool, slot: int) -> None:
        self.items += [("mask", clip, slot, False), ("shape", clip, slot, path, even_odd, -1, 0xFFFFFFFF), ("pop",), ("pop",)]

    def close_clip(self) -> None:
        self.call(12)
        what, clip, *more = self.open.pop()
        self.clip = clip
        if what == "shape clip":
            self.end_shape_clip(clip, *more)

    def around(self) -> list:
        """The clips with outlines that are open since the last layer or mask, from the outer to the inner ones"""
        inner = next((i for i, o in reversed(list(enumerate(self.open))) if o[0] in ("layer", "mask")), -1)
        return [o for o in self.open[inner + 1 :] if o[0] == "shape clip"]

    def open_layer(self, opacity: int = 255, blend: str = "SrcOver", blur: float = 0, stand_in: int = 0) -> None:
        self.call(13, opacity, BLENDS.index(blend), *q6((blur,)), stand_in)
        # A clip with an outline is a layer: one that needs what is behind it stands next to it, and has the clip inside
        clips = self.around() if blend != "SrcOver" or self.length(blur) > 0 else []
        for _, *more in reversed(clips):
            self.end_shape_clip(*more)
        self.items.append(("layer", self.clip, self.slot, opacity, blend, max(self.length(blur), 0), premultiplied(stand_in)))
        self.items += [("layer", clip, slot, 255, "SrcOver", 0, 0) for _, clip, _, _, slot in clips]
        self.open.append(("layer", self.clip, clips))
        self.layers += 1

    def close_group(self) -> None:
        _, self.clip, clips = self.open.pop()
        for _, *more in reversed(clips):
            self.end_shape_clip(*more)
        self.items.append(("pop",))
        self.items += [("layer", clip, slot, 255, "SrcOver", 0, 0) for _, clip, _, _, slot in clips]

    def close_layer(self) -> None:
        self.call(14)
        self.close_group()
        self.layers -= 1

    def open_mask(self, luminance: bool = False) -> None:
        self.call(15, luminance)
        clips = self.around()
        for _, *more in reversed(clips):
            self.end_shape_clip(*more)
        self.items.append(("mask", self.clip, self.slot, luminance))
        self.items += [("layer", clip, slot, 255, "SrcOver", 0, 0) for _, clip, _, _, slot in clips]
        self.open.append(("mask", self.clip, clips))

    def close_mask(self) -> None:
        self.call(16)
        self.close_group()

    def open_slot(self, kind: int, m: Matrix = SAME, middle: tuple = (0, 0), period: float = 1, phase: float = 0, amount: tuple = (0, 0), low: int = 0, high: int = 255, host: int = 0, turns: bool = False) -> None:
        """`middle` and `amount` are pixels, and times are seconds"""
        self.call(17, kind, *packed_affine(m), *q6(middle), round(period * 1e9), round(phase * 1e9), *q6(amount), low, high, host, turns)
        self.open.append(("slot", self.slot))
        near = lambda p: tuple(v / 64 for v in q6(p))
        self.slots.append((kind, self.slot, m, near(middle), period, phase, near(amount), low, high, host, turns))
        self.slot = len(self.slots) - 1

    def close_slot(self) -> None:
        self.call(18)
        self.slot = self.open.pop()[1]

    # --- What it looks like
    def places(self, now: float, hosts: dict) -> list[tuple[Matrix, int]]:
        out = [(SAME, 255)]
        for kind, parent, m, middle, period, phase, amount, low, high, host, turns in self.slots[1:]:
            t = ((now + phase) / period) % 1
            soft = (1 - math.cos(2 * math.pi * t)) / 2
            own, opacity = SAME, 255
            if kind == STILL:
                own = m
            elif kind == SPIN:
                own = turned(t, *middle)
            elif kind in (SLIDE, MARCH):
                k = soft if kind == SLIDE else t
                own = (1, 0, 0, 1, amount[0] * k, amount[1] * k)
            elif kind == PULSE:
                opacity = round(high - (high - low) * soft)
            elif kind == BLINK:
                opacity = high if t < 0.5 else low
            elif host in hosts:
                own, opacity = hosts[host]
                own = own if turns else (1, 0, 0, 1, *own[4:])
            pm, po = out[parent]
            own, opacity = then(own, pm), times255(opacity, po)
            if only_moves(own):
                own = (1, 0, 0, 1, math.floor(own[4] + 0.5), math.floor(own[5] + 0.5))
            out.append((own, opacity))
        return out

    def seen_clips(self, places: list) -> list[tuple]:
        """Of each clip what is left, and its corners: a box and radii, or None"""
        out = []
        for parent, slot, box, corners in self.clips:
            dx, dy = (math.floor(v + 0.5) for v in places[slot][0][4:])
            moved = lambda b: (b[0] + dx, b[1] + dy, b[2] + dx, b[3] + dy)
            box, corners = moved(box), corners and (moved(corners[0]), corners[1])
            if parent is not None:
                around, more = out[parent]
                box = reference.both(box, around)
                corners = corners or more
            out.append((box, corners))
        return out

    def reference(self, now: float = 0, hosts: dict = {}) -> tuple[Scene, list]:
        """The same picture in the commands of npkrender-fb's model, and its pages"""
        places = self.places(now, hosts)
        clips = self.seen_clips(places)
        s, pages, cut = Scene(), [], [None]             # `cut`: the corners that each group around has been cut by as a whole
        if self.paper >> 24:
            s.cmds.append(Cmd("OpaqueRect", box=(0, 0, self.w, self.h), color=premultiplied(self.paper)))

        def round_clip(corners) -> int:
            if corners is None or corners == cut[-1]:
                return -1
            if corners not in s.round_clips:
                s.round_clips.append(corners)
            return s.round_clips.index(corners)

        def gradient(g: int, m: Matrix, opacity: int) -> dict:
            kind, extend, stops, space, focal, linear = self.gradients[g]
            xx, yx, xy, yy, dx, dy = back(then(space, m))
            s.gradients.append((kind, extend, len(s.ramps), 0, *(round(v * 2**32) for v in (xx, yx, dx, xy, yy, dy)), *(round(v * 65536) for v in focal)))
            s.ramps += ramp(stops, linear, opacity)
            return dict(gradient=len(s.gradients) - 1)

        def outline(path: list, even_odd: bool, how: dict) -> None:
            s.paths.append((len(s.cmds), int(even_odd), for_reference(path)))
            s.cmds.append(Cmd("SparseStripSpan", **how))

        def pixels(kind: str, p: np.ndarray, x: int, y: int, how: dict) -> None:
            pages.append((kind, p))
            s.cmds.append(Cmd({"Bgra8Premul": "AtlasBlit"}.get(kind, "GlyphMaskBlit"), box=(x, y, x + p.shape[1], y + p.shape[0]), page=len(pages) - 1, **how))

        ends = []                                       # how many Pops each group needs
        for what, *more in self.items:
            if what == "pop":
                s.cmds += [Cmd("Pop")] * ends.pop()
                cut.pop()
                continue
            clip, slot, *more = more
            (box, corners), (m, opacity) = clips[clip], places[slot]
            box = box if box[0] < box[2] and box[1] < box[3] else (0, 0, 0, 0)
            moves, (dx, dy) = only_moves(m), m[4:]
            if what in ("layer", "mask"):
                wrap = what == "layer" and round_clip(corners) >= 0
                if wrap:
                    s.cmds.append(Cmd("PushClip", box=corners[0], radii=corners[1], clip=box))
                if what == "layer":
                    s.cmds.append(Cmd("PushLayer", clip=box, opacity=times255(more[0], opacity), blend=more[1], sigma=more[2], color=more[3]))
                else:
                    s.cmds.append(Cmd("PushMask", clip=box, luminance=more[0]))
                ends.append(1 + wrap)
                cut.append(corners if what == "layer" else cut[-1])
                continue
            if opacity == 0:
                continue
            how = dict(clip=box, round_clip=round_clip(corners))
            shift = lambda b: (b[0] + dx, b[1] + dy, b[2] + dx, b[3] + dy)
            if what == "quad":
                b, radii, border, g, c, bc = more
                if b[0] >= b[2] or b[1] >= b[3]:
                    continue
                fill = gradient(g, m, opacity) if g >= 0 else dict(color=faded(c, opacity))
                line = faded(bc, opacity) if any(border) else 0
                if moves:
                    kind = "RRectSdf" if any(radii) or line else "OpaqueRect"
                    s.cmds.append(Cmd(kind, box=shift(b), radii=radii, border=border, border_color=line, **fill, **how))
                    continue
                around = round_box_path(b, radii)
                t, r, u, l = border
                if g >= 0 or c:
                    # Under an opaque border it ends in the middle of that
                    T, R, U, L = (v / 2 for v in border) if line >> 24 == 255 else (0,) * 4
                    outline(moved_path(round_box_path((b[0] + L, b[1] + T, b[2] - R, b[3] - U), tuple(max(radii[i] - max(v), 0) for i, v in enumerate(((T, L), (T, R), (U, R), (U, L))))), m), False, how | fill)
                if line:
                    inner = b[0] + l, b[1] + t, b[2] - r, b[3] - u
                    less = tuple(max(radii[i] - max(v), 0) for i, v in enumerate(((t, l), (t, r), (u, r), (u, l))))
                    outline(moved_path(around + (round_box_path(inner, less) if inner[0] < inner[2] and inner[1] < inner[3] else []), m), True, how | dict(color=line))
            elif what == "shadow":
                b, radii, move, spread, sigma, c, inset = more
                if b[0] < b[2] and b[1] < b[3] and not moves:
                    # What the upright one has at the point that is turned to each pixel
                    i = back(m)
                    px, py = np.meshgrid(np.arange(self.w) + 0.5, np.arange(self.h) + 0.5)
                    px, py = i[0] * px + i[1] * py + i[4], i[2] * px + i[3] * py + i[5]
                    whole = lambda box, radii: reference.coverage(reference.distance(px, py, *(shaped := reference.shaped(box, radii)), shaped[1]))
                    around, round_ = reference.grown(b, radii, sigma, *move, spread, inset)
                    cov = whole(around, round_) if sigma < 20 / 64 else reference.shadow(px, py, around, round_, sigma)
                    if inset:
                        cov = (255 - cov) * whole(b, radii) / 255
                    q = reference.times(np.broadcast_to(np.array(reference.split(np.array(faded(c, opacity)))), (self.h, self.w, 4)), np.rint(cov).astype(int))
                    pixels("Bgra8Premul", reference.joined(q), 0, 0, how)
                elif b[0] < b[2] and b[1] < b[3]:
                    s.cmds.append(Cmd("BoxShadowLut", box=shift(b), radii=radii, move=move, spread=spread, sigma=sigma, color=faded(c, opacity), inset=inset, **how))
            elif what == "shape":
                path, even_odd, g, c = more
                outline(moved_path(path, m), even_odd, how | (gradient(g, m, opacity) if g >= 0 else dict(color=faded(c, opacity))))
            elif what == "text":
                font, size, glyphs, c, stripes, bold, slanted = more
                color = c & 0xFFFFFF | times255(c >> 24, opacity) << 24
                for g, x, y in glyphs:
                    if moves:
                        place = font.placed(g, size, x, stripes, bold, slanted)
                        if place:
                            kind, p, left, top = place
                            pixels(kind, p, left + dx, y + top + dy, how | (dict(opacity=color >> 24) if kind == "Bgra8Premul" else dict(color=color)))
                    else:
                        # Its outline is turned, but it is mixed with what is behind it as text is
                        place = font.cover(moved_path(font.path(g, size, bold, slanted), then((1, 0, 0, 1, x, y), m)), False)
                        if place:
                            pixels("R8Unorm", *place, how | dict(color=color))
            elif what == "picture":
                number, b, source, radii, alpha, smooth, tint = more
                if isinstance(number, tuple):
                    _, stream, part = number
                    p = self.streams[stream]
                    if p is None:
                        continue
                    source = part[0] * p.shape[1], part[1] * p.shape[0], part[2] * p.shape[1], part[3] * p.shape[0]
                elif isinstance(number, np.ndarray):
                    p = np.stack([number >> k & 255 for k in (0, 8, 16, 24)], axis=-1).astype(np.uint8)
                else:
                    p = self.pictures[number]
                w, h, (ph, pw) = b[2] - b[0], b[3] - b[1], p.shape[:2]
                if w <= 0 or h <= 0:
                    continue
                x0, y0, x1, y1 = source if source[0] != source[2] and source[1] != source[3] else (0, 0, pw, ph)
                times = 0
                while smooth and math.ceil(abs(x1 - x0)) >> times >= 2 * w and math.ceil(abs(y1 - y0)) >> times >= 2 * h:
                    times += 1
                small = halved(p, times) if times else p
                kx, ky = small.shape[1] / pw, small.shape[0] / ph
                x0, y0, x1, y1 = x0 * kx, y0 * ky, x1 * kx, y1 * ky
                part = math.floor(min(x0, x1)), math.floor(min(y0, y1)), math.ceil(max(x0, x1)), math.ceil(max(y0, y1))
                u, v = np.meshgrid(x0 + (np.arange(w) + 0.5) * (x1 - x0) / w, y0 + (np.arange(h) + 0.5) * (y1 - y0) / h)
                made = np.rint(sampled(small, u, v, part, smooth))
                x, y = b[:2]
                if not moves:
                    corners_ = [at(m, a, c) for a in (b[0], b[2]) for c in (b[1], b[3])]
                    x, y = max(math.floor(min(a for a, _ in corners_)), 0), max(math.floor(min(c for _, c in corners_)), 0)
                    x1, y1 = min(math.ceil(max(a for a, _ in corners_)), self.w), min(math.ceil(max(c for _, c in corners_)), self.h)
                    if x >= x1 or y >= y1:
                        continue
                    i = back(m)
                    px, py = np.meshgrid(np.arange(x, x1) + 0.5, np.arange(y, y1) + 0.5)
                    made = sampled(made, i[0] * px + i[1] * py + i[4] - b[0], i[2] * px + i[3] * py + i[5] - b[1], (0, 0, w, h), smooth)
                    # Its edges are those of the outline
                    edge = moved_path(round_box_path(b, radii), then(m, (1, 0, 0, 1, -x, -y)))
                    made = np.rint(made * covered(edge, False, 0, 0, x1 - x, y1 - y)[..., None] / 255)
                x, y = x + (dx if moves else 0), y + (dy if moves else 0)
                alpha = times255(alpha, opacity)
                if tint is not None:
                    # Coverage filled with a colour: as an opaque page of that colour, times the coverage
                    c = np.array(reference.split(np.array(faded(premultiplied(tint), opacity))))
                    q = reference.times(np.broadcast_to(c, (*made.shape[:2], 4)), made[..., 3].astype(int))
                    pixels("Bgra8Premul", reference.joined(q), x, y, how)
                    continue
                pixels("Bgra8Premul", words_of(made), x, y, how | dict(opacity=alpha, radii=radii if moves else SQUARE))
        return s, pages

    def pixels(self, now: float = 0, hosts: dict = {}, quality: str = "Full", backdrop=None) -> np.ndarray:
        s, pages = self.reference(now, hosts)
        return Picture(s, pages, self.w, self.h, quality, backdrop).pixels()
