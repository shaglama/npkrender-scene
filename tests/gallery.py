"""Sixteen scenes with what programs show: the reference scenes of the stack. `python3 tests/gallery.py FILE.png` draws them on the processor, next to each other."""

from __future__ import annotations

import math
import sys

import suite            # says where numpy is
import numpy as np

import device
from assets import asset
from script import Script
from sketch import CLOSE, CUBIC, LINE, MOVE, Sketch

W, H = 320, 240                 # logical units
FONTS = "notosans", "jetbrainsmono", "amiri", "notoserifhebrew", "notosansdevanagari", "notosanscjk", "emoji-colr"
SANS, MONO, ARABIC, HEBREW, DEVANAGARI, CJK, EMOJI = range(7)
ICONS = ("lucide", "package/icons", "folder-open house search settings bell calendar camera heart star trash-2 user wifi mail map-pin moon sun".split()), \
        ("tabler", "package/icons/filled", "alert-triangle bolt bookmark bulb circle-check flag flame folder".split())
INK, SOFT, LINE_COLOR, PAPER, BLUE = 0xFF1F2430, 0xFF667085, 0xFFD0D5DD, 0xFFFFFFFF, 0xFF2563EB
IN_ONE = (1, 0, 0, 1, 0, 0)     # outlines here are in logical units
SPIN, SLIDE, PULSE = 1, 2, 4


class Page(Sketch):
    """A sketch with really shaped text, which only the library can draw"""

    def say(self, text: str, x: float, y: float, size: float = 13, color: int = INK, font: int = SANS, bold: bool = False, right_to_left: bool = False, stripes: bool = False) -> None:
        q = lambda v: round(64 * v)
        self.call(24, font, q(size), q(x), q(y), color, right_to_left, stripes, bold, data=text.encode())

    def path(self, *steps: tuple, fill=INK, even_odd: bool = False) -> None:
        self.shape([(c, *(round(64 * v) for v in p)) for c, *p in steps], fill, even_odd=even_odd)

    def poly(self, points, fill=INK) -> None:
        self.path((MOVE, *points[0]), *((LINE, *p) for p in points[1:]), (CLOSE,), fill=fill)

    def stroke(self, points, width: float, fill=INK) -> None:
        """A line through points, by its two sides"""
        p, sides = np.array(points, float), ([], [])
        for i, q in enumerate(p):
            d = p[min(i + 1, len(p) - 1)] - p[max(i - 1, 0)]
            n = np.array([-d[1], d[0]]) / np.hypot(*d) * width / 2
            sides[0].append(tuple(q + n))
            sides[1].append(tuple(q - n))
        self.poly(sides[0] + sides[1][::-1], fill)

    def moved(self, x: float, y: float, cx: float = 0, cy: float = 0, angle: float = 0, size: float = 1) -> None:
        """Opens a slot: everything in it is turned and made larger around a point, and moved"""
        c, s, k = size * math.cos(angle), size * math.sin(angle), self.scale / 120
        self.open_slot(0, (c, -s, s, c, k * (x + cx - c * cx + s * cy), k * (y + cy - s * cx - c * cy)))

    def card(self, box: tuple, color: int = PAPER, r: float = 10, sigma: float = 6) -> None:
        self.shadow(box, 0x30101828, sigma, (r,) * 4, (0, 4))
        self.quad(box, color, (r,) * 4, (1,) * 4, 0x18101828)


def ring(cx: float, cy: float, out: float, inner: float, a: float, b: float) -> list:
    n = max(2, math.ceil(abs(b - a) / 0.05))
    at = lambda r, t: (cx + r * math.sin(t), cy - r * math.cos(t))
    return [at(out, a + (b - a) * i / n) for i in range(n + 1)] + [at(inner, b - (b - a) * i / n) for i in range(n + 1)]


def controls(k: Page) -> None:
    k.quad((0, 0, W, H), 0xFFF5F7FA)
    k.say("Settings", 20, 34, 20, bold=True)
    for i, (name, on) in enumerate((("Automatic updates", True), ("Reduce motion", False), ("Share usage data", False))):
        y = 58 + 34 * i
        k.say(name, 20, y + 15)
        k.quad((250, y, 292, y + 22), BLUE if on else 0xFFCBD2DC, (11,) * 4)
        x = 272 if on else 252
        k.shadow((x, y + 2, x + 18, y + 20), 0x50000000, 1.5, (9,) * 4, (0, 1))
        k.quad((x, y + 2, x + 18, y + 20), PAPER, (9,) * 4)
    k.quad((17, 160, 227, 194), 0, (8,) * 4, (3,) * 4, 0x402563EB)
    k.quad((20, 163, 224, 191), PAPER, (6,) * 4, (1,) * 4, BLUE)
    k.say("Search in this folder", 32, 182, color=INK)
    k.quad((160, 169, 161, 185), INK)
    for x, name, fill, ink in ((20, "Cancel", PAPER, INK), (112, "Save", BLUE, PAPER)):
        k.quad((x, 204, x + 80, 230), fill, (6,) * 4, (1,) * 4, LINE_COLOR if fill == PAPER else fill)
        k.say(name, x + (18 if name == "Cancel" else 26), 221.5, color=ink, bold=True)


def cards(k: Page) -> None:
    k.quad((0, 0, W, H), 0xFFEEF1F6)
    for i in range(6):
        x, y = 20 + 98 * (i % 3), 22 + 104 * (i // 3)
        k.shadow((x, y, x + 78, y + 78), 0x60101828, (1, 2, 4, 8, 12, 16)[i], (12,) * 4, (0, (1, 2, 3, 6, 9, 12)[i]))
        k.quad((x, y, x + 78, y + 78), PAPER, (12,) * 4)
        k.say(f"{(1, 2, 4, 8, 12, 16)[i]} px", x + 24, y + 44, 12, SOFT)
    k.quad((20, 210, 300, 232), 0xFFDCE2EA, (8,) * 4)
    k.shadow((20, 210, 300, 232), 0x70101828, 2, (8,) * 4, (0, 2), 0, True)


def gradients(k: Page) -> None:
    k.quad((0, 0, W, H), PAPER)
    warm, cool = [(0, 0xFFFF7A18), (0.5, 0xFFE0218A), (1, 0xFF5B21B6)], [(0, 0xFF00C6FF), (1, 0xFF0072FF)]
    fades = [(0, 0xFF111827), (1, 0x00111827)]
    place = lambda x, y, s: (s, 0, 0, s, x, y)
    for i, (kind, extend, stops, m, focal) in enumerate(((0, 0, warm, place(16, 16, 88), (0, 0)), (0, 1, cool, (20, 12, -12, 20, 120, 16), (0, 0)), (1, 0, warm, place(260, 60, 44), (-0.3, 0)),
                                                         (1, 2, cool, place(60, 164, 16), (0, 0)), (2, 0, warm + [(1, 0xFFFF7A18)], place(164, 164, 1), (0, 0)), (0, 0, fades, place(220, 120, 84), (0, 0)))):
        x, y = 16 + 104 * (i % 3), 16 + 104 * (i // 3)
        if i == 5:
            for n in range(64):
                if (n // 8 + n) % 2:
                    k.quad((x + 11 * (n % 8), y + 11 * (n // 8), x + 11 * (n % 8) + 11, y + 11 * (n // 8) + 11), 0xFFD5DAE3)
        fill = k.gradient(kind, stops, m, extend, focal)
        k.quad((x, y, x + 88, y + 88), fill, (10,) * 4)
    fill = k.gradient(0, [(i / 6, c) for i, c in enumerate((0xFFFF0000, 0xFFFFFF00, 0xFF00FF00, 0xFF00FFFF, 0xFF0000FF, 0xFFFF00FF, 0xFFFF0000))], (288, 0, 0, 1, 16, 0))
    k.quad((16, 216, 304, 230), fill, (7,) * 4)


def borders(k: Page) -> None:
    k.quad((0, 0, W, H), 0xFFFAFAF7)
    for i in range(12):
        x, y = 14 + 76 * (i % 4), 14 + 74 * (i // 4)
        r = ((0,) * 4, (6,) * 4, (30,) * 4, (0, 24, 0, 24), (16, 0, 16, 0), (30, 6, 30, 6))[i % 6]
        b = ((1,) * 4, (4,) * 4, (2, 2, 6, 2), (0, 0, 3, 0), (1, 5, 1, 5), (8, 1, 1, 1))[(i + i // 4) % 6]
        k.quad((x, y, x + 62, y + 60), (0xFFE7F0FF, 0x80FFD9A8, 0, 0xFFE8F8EE)[i % 4], r, b, (0xFF1D4ED8, 0xFFB45309, 0xC0111827, 0xFF15803D)[i % 4])


def lists(k: Page) -> None:
    k.quad((0, 0, W, H), 0xFFF2F4F7)
    k.card((20, 14, 300, 226))
    k.open_clip((20, 14, 300, 226), (10,) * 4)
    k.quad((20, 14, 300, 46), 0xFFF9FAFB, (0,) * 4, (0, 0, 1, 0), LINE_COLOR)
    k.say("Name", 34, 35, 12, SOFT)
    k.say("Size", 236, 35, 12, SOFT)
    k.open_clip((20, 46, 300, 226))
    k.moved(0, -11)
    for i in range(9):
        y = 46 + 26 * i
        if i == 3:
            k.quad((24, y + 1, 296, y + 25), 0xFFDBE7FF, (6,) * 4)
        elif i % 2:
            k.quad((20, y, 300, y + 26), 0xFFFAFBFC)
        k.quad((34, y + 6, 48, y + 20), (0xFFF59E0B, 0xFF3B82F6, 0xFF10B981)[i % 3], (3,) * 4)
        k.say(f"{('report', 'holiday', 'budget')[i % 3]}-{2019 + i}.{('pdf', 'jpg', 'ods')[i % 3]}", 58, y + 18)
        k.say(f"{(i * 37 + 12) % 90},{i} MB", 236, y + 18, color=SOFT)
    k.close_slot()
    k.close_clip()
    k.quad((289, 60, 294, 130), 0x60101828, (3,) * 4)
    k.close_clip()


def picture_of(w: int, h: int) -> np.ndarray:
    """A landscape at dusk, as anybody would paint it with three formulas"""
    y, x = np.mgrid[0:h, 0:w] / (h, w)[0]
    sky = np.stack([255 * np.clip(0.98 - 0.55 * y, 0, 1), 255 * np.clip(0.55 - 0.1 * y + 0.35 * y**2, 0, 1), 255 * np.clip(0.35 + 0.5 * (1 - y), 0, 1)], -1)
    d = np.hypot(x - w / h * 0.66, y - 0.42)
    sky = sky + (np.array([255, 236, 190]) - sky) * np.clip((0.12 - d) * 40, 0, 1)[..., None]
    for level, f, color in ((0.62, 5, (92, 84, 130)), (0.74, 9, (56, 62, 104)), (0.88, 14, (26, 34, 62))):
        hill = level + 0.07 * np.sin(f * x + f) + 0.03 * np.sin(2.7 * f * x)
        sky = sky + (np.array(color) - sky) * np.clip((y - hill) * h, 0, 1)[..., None]
    p = np.rint(np.clip(sky, 0, 255)).astype(np.uint8)
    return np.concatenate([p[..., ::-1], np.full((h, w, 1), 255, np.uint8)], -1)


def pictures(k: Page) -> None:
    k.quad((0, 0, W, H), 0xFFF4F1EC)
    k.picture(0, (14, 14, 204, 134), radii=(12,) * 4)
    k.picture(0, (216, 14, 306, 74), radii=(30,) * 4)
    k.picture(0, (216, 84, 306, 134), source=(80, 10, 170, 60), radii=(6, 20, 6, 20))
    k.picture(1, (14, 150, 62, 198), smooth=False)
    k.picture(1, (74, 150, 122, 198))
    k.picture(1, (134, 150, 182, 198), tint=0xFFB91C1C)
    k.picture(0, (194, 150, 306, 198), opacity=110)
    k.nine(1, (5, 5, 5, 5), (14, 208, 306, 230), (8,) * 4)


def layers(k: Page) -> None:
    k.quad((0, 0, W, H), 0xFFFDFDFD)
    fill = k.gradient(0, [(0, 0xFFFFB347), (1, 0xFF6A5ACD)], (288, 0, 0, 1, 16, 0))
    k.quad((16, 16, 304, 150), fill, (12,) * 4)
    for i, mode in enumerate(("Multiply", "Screen", "Overlay", "ColorDodge", "HardLight", "Difference", "Hue", "Luminosity")):
        x, y = 28 + 68 * (i % 4), 26 + 60 * (i // 4)
        k.open_layer(255, mode)
        k.quad((x, y, x + 40, y + 40), 0xFF2A9D8F, (20,) * 4)
        k.quad((x + 18, y + 10, x + 52, y + 44), 0xFFE76F51, (6,) * 4)
        k.close_layer()
    for i, opacity in enumerate((255, 170, 85)):
        x = 24 + 96 * i
        k.open_layer(opacity)
        k.quad((x, 166, x + 50, 216), 0xFF264653, (8,) * 4)
        k.quad((x + 26, 180, x + 76, 228), 0xFFE9C46A, (24,) * 4)
        k.close_layer()


def frosted(k: Page) -> None:
    k.picture(0, (0, 0, W, H))
    k.open_clip((40, 50, 280, 190), (18,) * 4)
    k.open_layer(255, "SrcOver", 9, 0xF0F4F1EC)
    k.quad((40, 50, 280, 190), 0x9CFFFFFF, (18,) * 4, (1,) * 4, 0xA0FFFFFF)
    k.close_layer()
    k.close_clip()
    k.say("17:42", 92, 128, 54, 0xFF1B1B2A)
    k.say("Thursday, 31 December", 94, 160, 14, 0xFF2D2D3F)
    k.quad((60, 204, 260, 228), 0x70101018, (12,) * 4)
    k.say("Slide to unlock", 116, 220.5, 12, PAPER)


def charts(k: Page) -> None:
    k.quad((0, 0, W, H), PAPER)
    k.say("Requests per minute", 16, 24, 13, bold=True)
    for i in range(5):
        k.quad((40, 40 + 24 * i, 304, 41 + 24 * i), 0xFFE5E7EB)
        k.say(str(400 - 100 * i), 14, 44 + 24 * i, 10, SOFT)
    line = [(40 + 6 * i, 118 - 40 * math.sin(i / 6) - 18 * math.sin(i / 2.3) - 0.3 * i) for i in range(45)]
    fill = k.gradient(0, [(0, 0x702563EB), (1, 0x002563EB)], (0, 96, 1, 0, 0, 40))
    k.poly(line + [(304, 137), (40, 137)], fill)
    k.stroke(line, 2, BLUE)
    for i in range(0, 45, 11):
        k.path(*circle(*line[i], 3.5), fill=PAPER)
        k.path(*circle(*line[i], 3.5), *circle(*line[i], 2), fill=BLUE, even_odd=True)
    a = 0
    for share, color in (0.42, BLUE), (0.27, 0xFF10B981), (0.19, 0xFFF59E0B), (0.12, 0xFFEF4444):
        k.poly(ring(74, 190, 40, 24, a + 0.02, a + share * 2 * math.pi - 0.02), color)
        a += share * 2 * math.pi
    for i, v in enumerate((30, 52, 41, 66, 58, 72, 49)):
        k.quad((150 + 22 * i, 230 - v, 166 + 22 * i, 230), 0xFF93B4F5 if i != 5 else BLUE, (3, 3, 0, 0))


def circle(x: float, y: float, r: float) -> list:
    c = 0.5522847 * r
    return [(MOVE, x + r, y), (CUBIC, x + r, y + c, x + c, y + r, x, y + r), (CUBIC, x - c, y + r, x - r, y + c, x - r, y), (CUBIC, x - r, y - c, x - c, y - r, x, y - r), (CUBIC, x + c, y - r, x + r, y - c, x + r, y),
            (CLOSE,)]


def icons(k: Page) -> None:
    k.quad((0, 0, W, H), 0xFF16181D)
    colors = 0xFFE5E7EB, 0xFF93C5FD, 0xFFFCA5A5, 0xFF86EFAC, 0xFFFDE68A
    for i in range(24):
        size = (32, 24, 16)[i // 8]
        x, y = 34 + 36 * (i % 8), (40, 92, 132)[i // 8]
        k.drawing(i, (x - size / 2, y - size / 2, x + size / 2, y + size / 2), colors[(i * 3 + i // 8) % 5])
    for i, size in enumerate((64, 48, 24, 16, 12)):
        x = (50, 118, 170, 208, 240)[i]
        k.drawing(1, (x - size / 2, 190 - size / 2, x + size / 2, 190 + size / 2), PAPER)
    k.drawing(0, (262, 168, 306, 212), 0xFFFBBF24)


CODE = [[("// How far apart two words are", 0)], [("fn ", 1), ("distance", 2), ("(a: ", 3), ("&str", 4), (", b: ", 3), ("&str", 4), (") -> ", 3), ("usize", 4), (" {", 3)],
        [("    let ", 1), ("mut row: ", 3), ("Vec", 4), ("<_> = (0..=b.len()).", 3), ("collect", 2), ("();", 3)], [("    for ", 1), ("(i, x) ", 3), ("in ", 1), ("a.bytes().", 3), ("enumerate", 2), ("() {", 3)],
        [("        let ", 1), ("mut last = i;", 3)], [("        row[", 3), ("0", 5), ("] = i + ", 3), ("1", 5), (";", 3)], [("        for ", 1), ("(j, y) ", 3), ("in ", 1), ("b.bytes().", 3), ("enumerate", 2), ("() {", 3)],
        [("            let ", 1), ("next = row[j + ", 3), ("1", 5), ("];", 3)], [("            // cheaper to change it?", 0)], [("            row[j + ", 3), ("1", 5), ("] = last.", 3), ("min", 2), ("(next) + ", 3), ("1", 5), (";", 3)],
        [("            last = next;", 3)], [("        }", 3)], [("    }", 3)]]


def editor(k: Page) -> None:
    colors = 0xFF6A9955, 0xFFC586C0, 0xFFDCDCAA, 0xFFD4D4D4, 0xFF4EC9B0, 0xFFB5CEA8
    k.quad((0, 0, W, H), 0xFF1E1E1E)
    k.quad((0, 0, W, 24), 0xFF252526)
    k.quad((8, 2, 98, 24), 0xFF1E1E1E, (5, 5, 0, 0))
    k.say("distance.rs", 20, 17, 11, 0xFFCCCCCC)
    k.quad((0, 106, W, 122), 0xFF2A2D2E)
    k.quad((106, 122, 184, 138), 0xFF264F78, (2,) * 4)
    for i, line in enumerate(CODE):
        y = 38 + 16 * i
        k.say(f"{i + 1:2}", 8, y, 11, 0xFF858585, MONO)
        x = 34.0
        for part, color in line:
            k.say(part, x, y, 11, colors[color], MONO)
            x += 6.6 * len(part)
    k.text_line(113, 146, 156, 1, 4, 0xFFF14C4C)
    k.quad((166, 107, 168, 121), 0xFFAEAFAD)


def scripts(k: Page) -> None:
    k.quad((0, 0, W, H), 0xFFFFFDF8)
    k.say("Good morning, office — fjord, façade", 14, 32, 16)
    k.say("Καλημέρα κόσμε · Доброе утро", 14, 60, 16)
    k.say("صباح الخير يا عالم", 180, 92, 22, 0xFF7C2D12, ARABIC, right_to_left=True)
    k.say("בוקר טוב עולם", 14, 92, 18, 0xFF1E3A8A, HEBREW, right_to_left=True)
    k.say("सुप्रभात दुनिया, क्षत्रिय", 14, 128, 20, 0xFF9D174D, DEVANAGARI)
    k.say("おはよう世界 · 早安 · 좋은 아침", 14, 164, 18, 0xFF065F46, CJK)
    k.say("👋🌍👩‍💻🎉", 14, 212, 26, INK, EMOJI)
    # Order that text only pretends to have (CVE-2021-42574): the control characters are shown, and the parts stay where they are
    k.say("if access == ", 164, 200, 11, INK, MONO)
    k.quad((251, 191, 276, 204), 0xFFFEE2E2, (3,) * 4, (1,) * 4, 0xFFDC2626)
    k.say("RLO", 255.5, 200.7, 9, 0xFFB91C1C, MONO)
    k.say('"user"', 164, 218, 11, 0xFF92400E, MONO)


def sizes(k: Page) -> None:
    k.quad((0, 0, W / 2, H), 0xFFFAFAFA)
    k.quad((W / 2, 0, W, H), 0xFF111111)
    y = 8.0
    for size in (8, 9, 10, 11, 12, 13, 14, 16, 18, 21, 24, 28):
        y += size * 1.18
        word = "Hamburgefonstiv" if size < 18 else "Hamburgef" if size < 24 else "Hamburg"
        k.say(word, 8, y, size, 0xFF111111)
        k.say(word, W / 2 + 8, y, size, 0xFFFAFAFA)
    k.quad((W / 2 - 1, 0, W / 2 + 1, H), 0xFF888888)


def emoji(k: Page) -> None:
    k.quad((0, 0, W, H), 0xFFEFF6FF)
    k.say("🦊🐙", 12, 92, 72, INK, EMOJI)
    k.say("🌈🚀", 176, 92, 60, INK, EMOJI)
    k.say("🍓🥑🧀🍕🍜🍣🍩", 14, 140, 32, INK, EMOJI)
    k.say("😀😎🤖👻🎃🦄🐳🦋🌵", 14, 178, 24, INK, EMOJI)
    k.say("🔔📌🔒🔑📎✅❌❤️⭐🎯", 14, 204, 16, INK, EMOJI)
    k.say("📁📄🖼️🎵🎬📦🗑️", 14, 226, 12, INK, EMOJI)


def turned(k: Page) -> None:
    k.quad((0, 0, W, H), 0xFFF8F5FF)
    for i in range(5):
        k.moved(14, 0, 84, 190, -0.5 + 0.25 * i)
        k.shadow((54, 40, 114, 124), 0x50000000, 3, (6,) * 4, (0, 2))
        k.quad((54, 40, 114, 124), PAPER, (6,) * 4, (1,) * 4, 0xFFD1D5DB)
        k.say(("7", "9", "J", "Q", "K")[i], 61, 60, 16, 0xFFDC2626 if i % 2 else INK, bold=True)
        k.close_slot()
    k.moved(0, 0, 238, 70, 0.22)
    k.picture(0, (188, 36, 288, 104), radii=(8,) * 4)
    k.close_slot()
    k.moved(0, 0, 230, 170, -0.16, 1.5)
    k.say("turned, and larger", 176, 176, 12, 0xFF5B21B6)
    k.close_slot()
    k.open_slot(SPIN, middle=(k.length(84), k.length(206)), period=2, phase=0.3)
    k.poly(ring(84, 206, 14, 10, 0.2, 5), BLUE)
    k.close_slot()


def desktop(k: Page) -> None:
    k.picture(0, (0, 0, W, H))
    k.card((24, 20, 236, 176), 0xFFFBFBFD, 9, 10)
    k.open_clip((24, 20, 236, 176), (9,) * 4)
    k.quad((24, 20, 236, 42), 0xFFE9ECF2, (0,) * 4, (0, 0, 1, 0), LINE_COLOR)
    for i, color in enumerate((0xFFEF4444, 0xFFF59E0B, 0xFF22C55E)):
        k.quad((32 + 14 * i, 27, 40 + 14 * i, 35), color, (4,) * 4)
    k.say("Notes", 116, 35, 11, INK, bold=True)
    k.quad((24, 42, 88, 176), 0xFFF1F3F8)
    for i, name in enumerate(("Today", "Ideas", "Shopping", "Trips")):
        if i == 1:
            k.quad((28, 66, 84, 84), BLUE, (4,) * 4)
        k.say(name, 34, 59 + 20 * i, 11, PAPER if i == 1 else INK)
    k.say("A lamp that dims", 98, 62, 13, bold=True)
    for i, line in enumerate(("It looks at the clock", "and at the sky. When", "the house is dark, it", "waits ten minutes.")):
        k.say(line, 98, 82 + 16 * i, 10.5, SOFT)
    for i in range(4):
        k.drawing(8 + i, (100 + 24 * i, 150, 116 + 24 * i, 166), SOFT)
    k.close_clip()
    k.card((170, 120, 300, 204), 0xF8FFFFFF, 10, 12)
    k.say("🎵", 180, 150, 22, INK, EMOJI)
    k.say("Night Drive", 210, 142, 12, bold=True)
    k.say("The Lanterns", 210, 157, 10.5, SOFT)
    k.quad((182, 172, 288, 176), 0xFFE5E7EB, (2,) * 4)
    k.quad((182, 172, 236, 176), BLUE, (2,) * 4)
    k.quad((231, 168, 243, 180), PAPER, (6,) * 4, (1,) * 4, LINE_COLOR)
    k.say("1:42", 182, 193, 9, SOFT)
    k.quad((60, 214, 260, 236), 0xB0FFFFFF, (11,) * 4)
    for i in range(8):
        k.drawing(i, (72 + 23 * i, 217, 88 + 23 * i, 233), INK)


SCENES = controls, cards, gradients, borders, lists, pictures, layers, frosted, charts, icons, editor, scripts, sizes, emoji, turned, desktop
SCALES = 120, 150, 180, 210
BUTTON = np.zeros((16, 16, 4), np.uint8)
BUTTON[...] = np.minimum(np.minimum(np.arange(16), 15 - np.arange(16))[:, None], np.minimum(np.arange(16), 15 - np.arange(16)))[..., None] * 24 + 60
BUTTON[..., 3] = 255
BUTTON[..., 0] = 200
BUTTON[[0, 0, 15, 15], [0, 15, 0, 15]] = 0


def drawings() -> list[bytes]:
    return [(asset(name) / folder / f"{icon}.svg").read_bytes() for name, folder, wanted in ICONS for icon in wanted]


def begin(gpu: bool = False) -> Script:
    s = Script()
    if gpu:
        s.gpu(device.build_driver(), device.environment())
    s.picture(picture_of(240, 160))
    s.picture(BUTTON)
    for name in FONTS:
        s.font(next(p for p in sorted(asset(name).rglob("*")) if p.suffix in (".ttf", ".otf")).read_bytes())
    for svg in drawings():
        s.drawing(svg)
    return s


def page(i: int, scale: int) -> Page:
    k = Page(W * scale // 120, H * scale // 120, scale, PAPER, [picture_of(240, 160), BUTTON])
    SCENES[i](k)
    return k


def sheet(program: suite.Program, scale: int = 120, gpu: bool = False) -> np.ndarray:
    """All of them next to each other, as 0xAARRGGBB"""
    s, shown = begin(gpu), []
    for i in range(16):
        k = page(i, scale)
        s.surface(k.w, k.h)
        s.scene(k)
        shown.append((s.draw(i), s.pixels(k.w, k.h, i)))
        s.close(i)
    a = s.play(program)
    assert all(a[d].became == "Shown" and a[d].fault == "None" for d, _ in shown), [(i, a[d]) for i, (d, _) in enumerate(shown) if a[d].became != "Shown"]
    return np.concatenate([np.concatenate([a[p] for _, p in shown[4 * row:4 * row + 4]], 1) for row in range(4)])


if __name__ == "__main__":
    from PIL import Image
    p = sheet(suite.Program(suite.ROOT / "tests/player.npk"), int(sys.argv[2]) if len(sys.argv) > 2 else 120, "gpu" in sys.argv)
    Image.fromarray(np.stack([p >> k & 255 for k in (16, 8, 0)], -1).astype(np.uint8)).save(sys.argv[1], optimize=True)
