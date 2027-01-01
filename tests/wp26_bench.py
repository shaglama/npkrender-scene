#!/usr/bin/env python3
"""WP-RGUI-26 (AT-RGUI-06, 22): what frames of an editor cost at 2560 x 1440: a window with tabs, a tree of files, 68 lines of code, a list, a menu with a shadow, and about 4,600 glyphs in all. The caret blinks, somebody
types, the code goes up by three lines, and everything is another colour. Limits are in times that copying such a frame takes in the same run, and in batches, so that they say the same on every machine. Where a
copy is faster than memory usually is, as on some servers, it counts as a usual one.

What is measured for the GPU is what the program itself does until its driver has the frame: making the scene, looking at what changed, getting glyphs, and writing what to draw. `--all` prints every number."""

from pathlib import Path
import platform
import sys
import time

import suite            # says where numpy is
import numpy as np

import device
from assets import asset

program = suite.Program(suite.ROOT / "tests/bench.npk")
FRAMES = 60
WHAT = "build", "look", "supply", "lower", "draw", "all"
# Whole frames of the processor, and what the program does for those of the GPU
LIMITS = {("blink", "Processor"): 0.8, ("type", "Processor"): 1.2, ("slide", "Processor"): 5, ("everything", "Processor"): 12, ("type", "Gpu"): 0.6, ("slide", "Gpu"): 0.5, ("everything", "Gpu"): 0.7}
MOST_BATCHES = 8


USUAL = 900_000                 # ns for a copy of 2560 x 1440 pixels


def copy_ns() -> float:
    a, b = np.full((1440, 2560), 7, np.uint32), np.zeros((1440, 2560), np.uint32)
    times = []
    for _ in range(80):
        began = time.perf_counter_ns()
        np.copyto(b, a)
        times.append(time.perf_counter_ns() - began)
    return float(np.median(times[20:]))


def measured(gpu: bool) -> dict:
    font = lambda name: next(asset(name).rglob("*.ttf"))
    how = (device.build_driver(), device.environment(), suite.CACHE / "compiled") if gpu else ("", "", "")
    out = {}
    for line in program.run(FRAMES, font("jetbrainsmono"), font("notosans"), *how).decode().splitlines():
        name, by, *v = line.split()
        v = [int(n) for n in v]
        out[name, by] = dict(zip(WHAT, v[0:12:2])), dict(zip(WHAT, v[1:12:2])), *v[12:]
    return out


for attempt in range(4):                # another program may have had the machine
    copy, found = copy_ns(), measured(False) | measured(True)
    lines, slow = [], []
    for (name, by), (median, late, batches, commands, glyphs, unchanged, damage) in found.items():
        lines.append(f"{name:10} {by:9} " + "  ".join(f"{w} {median[w] / 1e6:6.2f}/{late[w] / 1e6:<6.2f}" for w in WHAT) + f" ms, {median['all'] / copy:5.2f} copies, {batches} batches, {commands} commands, {glyphs} glyphs")
        cost = median["all"] if by == "Processor" else median["all"] - median["draw"]
        limit = LIMITS.get((name, by))
        if limit and cost > limit * max(copy, USUAL):
            slow.append(f"{name} on the {by} takes {cost / max(copy, USUAL):.2f} copies of a frame, and not {limit}")
        if by != "Processor" and batches == 0:
            slow.append(f"{name}: the processor had to draw the last frame, for the GPU wasn't ready in time")
        assert batches <= MOST_BATCHES, (name, batches)
        assert commands > 400 and glyphs > 4000 and unchanged < FRAMES
    if not slow:
        break
if "--all" in sys.argv or slow:
    model = next((line.partition(":")[2].strip() for line in Path("/proc/cpuinfo").read_text().splitlines() if line.startswith("model name")), "?")
    print(f"{model}, Linux {platform.release()}, {FRAMES} frames each: median/99th of a hundred; a copy takes {copy / 1e6:.2f} ms", *lines, sep="\n")
if slow:
    sys.exit("\n".join(slow))
ms = lambda name, by, *what: sum(found[name, by][0][w] for w in what or ("all",)) / 1e6
print(f"WP-26 PASS: with 4,600 glyphs at 2560 x 1440 typing takes {ms('type', 'Processor'):.2f} ms, scrolling {ms('slide', 'Processor'):.1f} and everything {ms('everything', 'Processor'):.1f} on the processor. For the GPU a whole frame is "
      f"{found['everything', 'Gpu'][2]} batches, made in {ms('everything', 'Gpu', 'build', 'look', 'supply', 'lower'):.2f} ms")
