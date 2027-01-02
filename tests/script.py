"""Runs tests/player.npk: scripts with scenes and with calls of the renderer, and what it answers."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import struct
import tempfile

import suite            # says where numpy is
import numpy as np

ENDS = suite.enum("FrameEnd", "contracts/renderer_types.npk")
FORMS = suite.enum("GlyphForm", "glyph/glyph_cache.npk")
STATES = suite.enum("GpuState", "api/scene_renderer.npk")
FAULTS = suite.enum("SceneFault", "contracts/scene.npk")


@dataclass
class Drawn:
    became: str
    by: str
    fault: str
    made: int                   # glyphs and outlines that were drawn for it
    cmds: int
    next: int                   # when the scene looks different by itself, or -1
    scrolled: bool
    slot: int
    damage: list


class Script:
    def __init__(self):
        self.data, self.readers = bytearray(), []

    def call(self, what: int, *numbers, data: bytes = b"", read=None) -> int:
        """`read` makes something of the answer. The number of that in what `play` gives"""
        body = struct.pack(f"<{len(numbers)}q", *(int(v) for v in numbers)) + data
        self.data += struct.pack("<2q", what, len(body)) + body
        self.readers.append(read or (lambda b: b))
        return len(self.readers) - 1

    number = staticmethod(lambda b: struct.unpack("<q", b)[0])

    def gpu(self, driver: Path, environment: str, automatic: bool = False, patience: int = 1) -> int:
        """Begins the GPU, until it is ready or can't be. How it is then, and how many steps that took. Its driver may take `patience` times as long as usual"""
        cache = suite.CACHE / "compiled"
        cache.mkdir(parents=True, exist_ok=True)
        return self.call(29, automatic | patience << 1, data=f"{driver}\0{environment}\0{cache}".encode(), read=lambda b: (STATES[struct.unpack_from("<q", b)[0]], struct.unpack_from("<q", b, 8)[0]))

    def pause(self, until: float) -> int:
        """Whatever can be done ahead is done. How the GPU is then, and how many steps that took"""
        return self.call(26, round(until * 1e9), read=lambda b: (STATES[struct.unpack_from("<q", b)[0]], struct.unpack_from("<q", b, 8)[0]))

    def kill(self, signal: int = 9) -> int:
        """The driver of the GPU gets this signal. The number of its process"""
        return self.call(27, signal, read=self.number)

    def state(self) -> int:
        """How the GPU is, how often it was lost, how many frames the processor has drawn instead, how many descriptions it has refused, what the validation layer has said, and why the last one was refused"""
        return self.call(28, read=lambda b: (STATES[struct.unpack_from("<q", b)[0]], *struct.unpack_from("<4q", b, 8), b[40:].decode()))

    def surface(self, width: int, height: int, kind: int = 0, way: int = 0, see_through: bool = False, window: int = 0, fourcc: int = 0, modifier: int = 0) -> int:
        """`kind` and `way` are the numbers of SurfaceKind and GpuWay"""
        return self.call(30, kind, way, width, height, see_through, window, fourcc, modifier, read=self.number)

    def visual(self, visual: int) -> int:
        """Of the windows of an X server, before the GPU begins"""
        return self.call(62, visual)

    def sleep(self, ms: int) -> int:
        return self.call(64, ms)

    def handed(self, surface: int, frame: int, width: int, height: int) -> int:
        """How a frame was handed over: kind, slot, turn, file, format, modifier; and its pixels, read from the image, or None"""
        def read(b: bytes) -> tuple:
            kind, slot, turn, file, fourcc, modifier, offset, pitch = struct.unpack_from("<8q", b)
            p = b[64 + offset:]
            return ["None", "Shared", "Handed"][kind], slot, turn, file, fourcc, modifier, np.stack([np.frombuffer(p, "<u4", width, y * pitch) for y in range(height)]) if len(p) >= height * pitch > 0 else None
        return self.call(63, surface, frame, read=read)

    def resize(self, surface: int, width: int, height: int) -> int:
        return self.call(31, surface, width, height, read=self.number)

    def picture(self, p: np.ndarray) -> int:
        return self.call(32, p.shape[1], p.shape[0], data=p.astype(np.uint8).tobytes(), read=self.number)

    def change_picture(self, number: int, x: int, y: int, p: np.ndarray) -> int:
        return self.call(33, number, x, y, p.shape[1], p.shape[0], data=p.astype(np.uint8).tobytes(), read=self.number)

    def stream(self) -> int:
        return self.call(41, read=self.number)

    def show(self, stream: int, p: np.ndarray | None) -> int:
        """The next frame, as a picture is given; or none"""
        h, w = p.shape[:2] if p is not None else (0, 0)
        return self.call(42, stream, w, h, data=p.astype(np.uint8).tobytes() if w else b"", read=self.number)

    def show_video(self, stream: int, y: np.ndarray, tones: np.ndarray, matrix: int, full: bool, center: tuple[bool, bool]) -> int:
        """`y` (h, w) and `tones` (h / 2, w / 2, 2), numbers of 8 bits, or of 10 in 16"""
        ten = y.dtype == np.uint16
        planes = b"".join((p << 6 if ten else p).tobytes() for p in (y, tones))
        return self.call(43, stream, y.shape[1], y.shape[0], ten, matrix, full, *center, data=planes, read=self.number)

    def close_stream(self, stream: int) -> int:
        return self.call(44, stream)

    def shader(self, spirv: bytes, params_bytes: int) -> int:
        return self.call(45, params_bytes, data=spirv)

    def drop_shader(self, shader: int) -> int:
        return self.call(46, shader)

    def drawing(self, svg: bytes) -> int:
        """The number of what is wrong with it, or 0, and how large it wants to be, and what it has that isn't drawn"""
        return self.call(61, data=svg, read=lambda b: (struct.unpack_from("<q", b)[0], *((w / 2**24, h / 2**24, f) for w, h, f in ([struct.unpack_from("<3q", b, 8)] if len(b) > 8 else []))))

    def font(self, file: bytes) -> int:
        return self.call(35, data=file)

    def glyphs(self, wishes: list[tuple]) -> int:
        """Of each: font, size in pixels, glyph, quarter of a pixel, stripes, bold, slanted, colour. The form, left, top and pixels of each"""
        def read(b: bytes) -> list:
            out, at = [], 0
            while at < len(b):
                form, left, top, w, h = struct.unpack_from("<5q", b, at)
                at += 40
                size = (0, 1, 4, 4)[form]
                out.append((FORMS[form], left, top, np.frombuffer(b, "u1" if size == 1 else "<u4", w * h, at).reshape(h, w) if size else None))
                at += size * w * h
            return out
        return self.call(40, data=b"".join(struct.pack("<8q", f, round(64 * size), *more) for f, size, *more in wishes), read=read)

    def host(self, surface: int, n: int, affine: list[int], opacity: int) -> int:
        return self.call(36, surface, n, *affine, opacity)

    # --- What a window system does. Buffers are called by the frames that they came with, counted from 0
    def shown(self, surface: int, frame: int) -> int:
        return self.call(47, surface, frame)

    def released(self, surface: int, frame: int) -> int:
        return self.call(48, surface, frame)

    def buffer(self, frame: int, width: int, height: int) -> int:
        """What is in one, read from its file: as words 0xAARRGGBB"""
        return self.call(49, frame, read=lambda b: np.frombuffer(b, "<u4").reshape(height, width) if b else None)

    def close(self, surface: int) -> int:
        return self.call(39, surface)

    # --- Captures and numbers
    def hides(self, first: bool) -> int:
        """Whether the GPU draws what is opaque first"""
        return self.call(56, first)

    def description(self) -> int:
        """What the GPU was told for the last frame, but for the numbers of its pages"""
        return self.call(57)

    def limits(self, page_bytes: int, picture_bytes: int = 1 << 28) -> int:
        """Before anything else"""
        return self.call(59, page_bytes, picture_bytes)

    def pages(self) -> int:
        """Their bytes, how many there are, how often one was emptied, and how often there was no room"""
        return self.call(60, read=lambda b: struct.unpack("<4q", b))

    def stats(self) -> int:
        names = "look_ns", "supply_ns", "draw_ns", "commands", "made", "damage", "batches", "middle_ns", "plain"
        return self.call(50, read=lambda b: dict(zip(names, struct.unpack("<9q", b))))

    def held(self) -> int:
        """How many files are open, how many pieces of memory there are, and the process of the driver"""
        return self.call(55, read=lambda b: struct.unpack("<3q", b))

    def most(self, ns: int) -> int:
        """What a frame may take before nothing is blurred any more"""
        return self.call(53, ns)

    def file(self, surface: int, qoi: bool = False) -> int:
        return self.call(51, surface, qoi)

    def compare(self, a: np.ndarray, b: np.ndarray) -> int:
        """The largest difference, how many pixels differ, decibels, and a map of it"""
        return self.call(52, data=a.astype(np.uint8).tobytes() + b.astype(np.uint8).tobytes(), read=lambda c: (*struct.unpack_from("<3q", c), np.frombuffer(c, np.uint8, offset=24).reshape(-1, 4)))

    def read_file(self, file: bytes) -> int:
        """A picture from a file: its width and height"""
        return self.call(54, data=file, read=lambda b: struct.unpack("<2q", b))

    def saved(self, picture: int, qoi: bool = False) -> int:
        """A picture that the renderer holds, as a file again"""
        return self.call(65, picture, qoi)

    def scene(self, sketch) -> None:
        self.data += sketch.calls

    def draw(self, surface: int = 0, now: float = 0) -> int:
        def read(b: bytes) -> Drawn:
            n = struct.unpack(f"<{len(b) // 8}q", b)
            return Drawn(ENDS[n[0]], ["Processor", "Gpu"][n[1]], FAULTS[n[2]], n[3], n[4], n[5], bool(n[6]), n[7], [n[9 + 4 * i:13 + 4 * i] for i in range(n[8])])
        return self.call(37, surface, round(now * 1e9), read=read)

    def pixels(self, width: int, height: int, surface: int = 0) -> int:
        """As words 0xAARRGGBB"""
        return self.call(38, surface, 4 * width * height, read=lambda b: np.frombuffer(b, "<u4").reshape(height, width) if b else None)

    def play(self, program: suite.Program, level: str = "O2") -> list:
        with tempfile.NamedTemporaryFile(dir=program.folder) as file:
            file.write(self.data)
            file.flush()
            out = program.run(file.name, level=level)
        answers, at = [], 0
        for read in self.readers:
            size = struct.unpack_from("<q", out, at)[0]
            answers.append(read(out[at + 8:at + 8 + size]))
            at += 8 + size
        assert at == len(out), (at, len(out))
        return answers
