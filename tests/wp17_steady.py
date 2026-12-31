#!/usr/bin/env python3
"""WP-RGUI-17 (AT-RGUI-19): frames of an editor ask the system for no memory once they have what they need: gdb counts every block that the program takes, for a few frames and for some more. What is left are
the frames of asynchronous calls, small blocks that go again at once: one for a frame of the processor, and about 50 for one of the GPU, whose driver is another process."""

import os
import re
import shutil
import subprocess
import sys
import tempfile

import suite
import device
from assets import asset

COUNT = """
import gdb
class Count(gdb.Breakpoint):
    n = 0
    def stop(self):
        Count.n += 1
        return False
gdb.execute("set pagination off")
for name in "npk_alloc_impl", "npk_ralloc", "npk_calloc", "npk_aalloc":
    Count(name, internal=True)
gdb.execute("run")
print("blocks", Count.n)
"""
KINDS = 4                       # what tests/bench.npk does one after the other: a caret that blinks, typing, scrolling, and everything anew
if not shutil.which("gdb"):
    sys.exit("gdb is needed to count what is allocated")
program = suite.Program(suite.ROOT / "tests/bench.npk")
font = lambda name: next(asset(name).rglob("*.ttf"))


def blocks(job: tuple[int, bool]) -> int:
    frames, gpu = job
    how = (device.build_driver(), device.environment(), suite.CACHE / "compiled") if gpu else ("", "", "")
    with tempfile.NamedTemporaryFile("w", suffix=".py") as script:
        script.write(COUNT)
        script.flush()
        out = subprocess.run(["gdb", "-q", "-nx", "-batch", "-x", script.name, "--args", f"{program.prefix}.O2", str(frames), font("jetbrainsmono"), font("notosans"), *how], capture_output=True, text=True, errors="replace",
                             env={k: v for k, v in os.environ.items() if k != "DEBUGINFOD_URLS"}).stdout
    assert "exited normally" in out, out[-500:]
    return int(re.search(r"^blocks (\d+)", out, re.M)[1])


# The bench writes down its times, too: 7 lists for each kind, which have to grow now and then
few, many, few_gpu, many_gpu = suite.spread(blocks, [(8, False), (32, False), (8, True), (32, True)], 4)
processor, gpu = ((b - a) / (KINDS * 24) for a, b in ((few, many), (few_gpu, many_gpu)))
assert processor < 3.5 and gpu < 75, (processor, gpu, few, many, few_gpu, many_gpu)
print(f"WP-17 PASS: a frame takes {processor:.1f} blocks of memory on the processor, those of the measuring among them, and {gpu:.0f} small ones for the calls to the driver on the GPU")
