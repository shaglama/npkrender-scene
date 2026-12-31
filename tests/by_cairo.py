"""Glyphs with colours as cairo draws them, for which FreeType reads the fonts: COLR, SVG, CBDT and sbix. The library shares nothing with them."""

from __future__ import annotations

import ctypes
from ctypes import POINTER, byref, c_char_p, c_double, c_int, c_long, c_ubyte, c_ulong, c_void_p

import numpy as np

# The system's, before freetype-py brings its own, which reads no PNG: cairo takes the one that is there already. So this is imported before fonts.py
freetype, cairo = ctypes.CDLL("libfreetype.so.6"), ctypes.CDLL("libcairo.so.2")
for name in "image_surface_create", "create", "ft_font_face_create_for_ft_face", "image_surface_get_data", "font_options_create":
    getattr(cairo, "cairo_" + name).restype = c_void_p


class GlyphPlace(ctypes.Structure):
    _fields_ = ("index", c_ulong), ("x", c_double), ("y", c_double)


class ColourFont:
    def __init__(self, file: bytes):
        self.file, self.library, self.face = file, c_void_p(), c_void_p()
        assert freetype.FT_Init_FreeType(byref(self.library)) == 0
        assert freetype.FT_New_Memory_Face(self.library, c_char_p(file), c_long(len(file)), c_long(0), byref(self.face)) == 0
        self.cairo = c_void_p(cairo.cairo_ft_font_face_create_for_ft_face(self.face, 0))

    def glyph(self, glyph: int, size: float, colour: int, box: tuple[int, int, int, int]) -> np.ndarray:
        """The pixels of `box` around the origin of the glyph, as words 0xAARRGGBB with premultiplied colours"""
        x0, y0, x1, y1 = box
        surface = c_void_p(cairo.cairo_image_surface_create(0, x1 - x0, y1 - y0))
        c = c_void_p(cairo.cairo_create(surface))
        options = c_void_p(cairo.cairo_font_options_create())
        cairo.cairo_font_options_set_antialias(options, 2)          # grey
        cairo.cairo_font_options_set_hint_style(options, 1)         # none
        cairo.cairo_font_options_set_hint_metrics(options, 1)       # off
        cairo.cairo_set_font_options(c, options)
        cairo.cairo_set_font_face(c, self.cairo)
        cairo.cairo_set_font_size(c, c_double(size))
        cairo.cairo_set_source_rgba(c, *(c_double((colour >> n & 255) / 255) for n in (16, 8, 0, 24)))
        cairo.cairo_show_glyphs(c, byref(GlyphPlace(glyph, -x0, -y0)), c_int(1))
        status = cairo.cairo_status(c)
        cairo.cairo_surface_flush(surface)
        data = cairo.cairo_image_surface_get_data(surface)
        pixels = np.frombuffer(ctypes.string_at(data, 4 * (x1 - x0) * (y1 - y0)), "<u4").reshape(y1 - y0, x1 - x0).copy()
        cairo.cairo_font_options_destroy(options)
        cairo.cairo_destroy(c)
        cairo.cairo_surface_destroy(surface)
        assert status == 0, status
        return pixels
