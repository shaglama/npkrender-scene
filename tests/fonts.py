"""Fonts for the tests, read with fontTools and drawn by FreeType: neither shares a line with the library."""

from __future__ import annotations

import ctypes
from functools import lru_cache
import io
import math
from pathlib import Path

import suite            # says where fontTools and FreeType are
import numpy as np

from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.pens.basePen import decomposeQuadraticSegment
from fontTools.ttLib import TTFont
import freetype

from sketch import CLOSE, CUBIC, LINE, MOVE, QUAD, covered

ASSETS = suite.CACHE / "assets"
SLANT = 13930 / 65536


class Font:
    def __init__(self, path: str, glyphs: str = ""):
        self.file = (ASSETS / path).read_bytes()
        self.ttf = TTFont(io.BytesIO(self.file), lazy=True)
        self.set, self.order, self.units = self.ttf.getGlyphSet(), self.ttf.getGlyphOrder(), self.ttf["head"].unitsPerEm
        self.face = freetype.Face(io.BytesIO(self.file))
        self.chars = self.ttf.getBestCmap()
        self.number = {name: i for i, name in enumerate(self.order)}

    def glyph(self, char: str) -> int:
        return self.number[self.chars[ord(char)]]

    def advance(self, glyph: int, size: float) -> float:
        return self.set[self.order[glyph]].width * size / self.units

    def line(self, text: str, size: float) -> list[tuple]:
        """Glyphs one after the other, as a run for Sketch.text"""
        out, x = [], 0.0
        for c in text:
            g = self.glyph(c)
            out.append((g, round(x * 64) / 64, 0))
            x += self.advance(g, size)
        return out

    @lru_cache(maxsize=4096)
    def outline(self, glyph: int) -> tuple:
        """In font units, y upwards"""
        pen = DecomposingRecordingPen(self.set)
        self.set[self.order[glyph]].draw(pen)
        out, start = [], None
        for what, points in pen.value:
            if what == "moveTo":
                out.append((MOVE, *points[0]))
            elif what == "lineTo":
                out.append((LINE, *points[0]))
            elif what == "curveTo":
                out.append((CUBIC, *(v for p in points for v in p)))
            elif what == "qCurveTo":
                if points[-1] is None:              # no point of the contour is on the curve
                    first = tuple((a + b) / 2 for a, b in zip(points[-2], points[0]))
                    out.append((MOVE, *first))
                    points = (*points[:-1], first)
                out += [(QUAD, *c, *p) for c, p in decomposeQuadraticSegment(points)]
            else:
                out.append((CLOSE,))
        return tuple(out)

    def path(self, glyph: int, size: float, bold: bool = False, slanted: bool = False) -> list[tuple]:
        """In pixels from its origin, y downwards"""
        assert not bold
        k = size / self.units
        move = lambda x, y: ((x + (SLANT * y if slanted else 0)) * k, -y * k)
        return [(c, *(v for i in range(0, len(p), 2) for v in move(p[i], p[i + 1]))) for c, *p in self.outline(glyph)]

    def cover(self, path: list[tuple], stripes: bool) -> tuple | None:
        """Its coverage, and the pixel where that begins"""
        points = [(p[i], p[i + 1]) for _, *p in path for i in range(0, len(p), 2)]
        if not points:
            return None
        left, top = math.floor(min(x for x, _ in points)) - 1, math.floor(min(y for _, y in points))
        right, bottom = math.ceil(max(x for x, _ in points)) + 1, math.ceil(max(y for _, y in points))
        wide = 3 if stripes else 1
        more = 2 * (wide == 3)
        cov = covered(path, False, wide * left - more, top, wide * right + more, bottom, wide)
        if not stripes:
            return cov.astype(np.uint8), left, top
        taps = np.array([8, 77, 86, 77, 8])
        v = sum(t * cov[:, i:cov.shape[1] - 4 + i] for i, t in enumerate(taps)) >> 8
        return (v[:, 0::3] << 16 | v[:, 1::3] << 8 | v[:, 2::3]).astype(np.uint32), left, top

    def placed(self, glyph: int, size: float, x: float, stripes: bool, bold: bool, slanted: bool) -> tuple | None:
        """A page with its pixels, and where these begin: its origin goes to the nearest quarter of a pixel, or, for a large one, to a whole one"""
        quarters = math.floor((x * 64 + 8) / 16) if size <= 48 else 4 * math.floor((x * 64 + 32) / 64)
        part = (quarters & 3) / 4
        made = self.cover([(c, *(v + part * (i % 2 == 0) for i, v in enumerate(p))) for c, *p in self.path(glyph, size, bold, slanted)], stripes)
        return made and ("LcdBgra8" if stripes else "R8Unorm", made[0], (quarters >> 2) + made[1], made[2])

    def by_freetype(self, glyph: int, size: float, part: int = 0, stripes: bool = False, bold: bool = False, slanted: bool = False) -> tuple | None:
        """Its mask from FreeType, without hints: pixels, left, top"""
        face = self.face
        face.set_char_size(round(size * 64), round(size * 64), 72, 72)
        face.load_glyph(glyph, freetype.FT_LOAD_NO_HINTING | freetype.FT_LOAD_NO_BITMAP | freetype.FT_LOAD_NO_AUTOHINT)
        o = face.glyph.outline
        if not o.points:
            return None
        if bold:
            freetype.FT_Outline_Embolden(ctypes.byref(o._FT_Outline), round(size * 64 / 24))
            b = round(size * 64 / 24)
            freetype.FT_Outline_Translate(ctypes.byref(o._FT_Outline), -(b // 2), -(b // 2))
        if slanted:
            freetype.FT_Outline_Transform(ctypes.byref(o._FT_Outline), ctypes.byref(freetype.FT_Matrix(65536, 13930, 0, 65536)))
        freetype.FT_Outline_Translate(ctypes.byref(o._FT_Outline), 16 * part, 0)
        face.glyph.render(freetype.FT_RENDER_MODE_LCD if stripes else freetype.FT_RENDER_MODE_NORMAL)
        b = face.glyph.bitmap
        if not b.rows or not b.width:
            return None
        p = np.array(b.buffer, np.uint8).reshape(b.rows, b.pitch)[:, :b.width]
        return p, face.glyph.bitmap_left, -face.glyph.bitmap_top


@lru_cache
def some_fonts() -> list[Font]:
    return [Font(next((ASSETS / folder).glob(pattern)).relative_to(ASSETS)) for folder, pattern in (("notosans", "*.ttf"), ("sourcesans3", "*.otf"), ("jetbrainsmono", "*.ttf"))]
