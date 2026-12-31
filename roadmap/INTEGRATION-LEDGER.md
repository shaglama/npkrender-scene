# The stack, put together

What was tested together, on 2026-12-31. The commits are those of [.github/ci/pins.env](../.github/ci/pins.env), which the hosted machines check out; the [integration blueprint](../research/NPKRENDER-INTEGRATION-BLUEPRINT.md) says what each library hands to the next.

| Gate | Result | Where |
| :--- | :--- | :--- |
| `AT-RINT-01` | Nine libraries in one program; no name of a type that lists hold is used twice in eleven | every program, `tests/check_npkrender_scene_plan.py` |
| `AT-RINT-02` | The harnesses of each repository are a part of its own gates, and all `SAFE` | `scripts/ci.sh` of each |
| `AT-RINT-03`, `AT-RINT-14` | 16 scenes at 4 scales: on the processor the recorded bits, at `-O0` and `-O2`; on the GPU the same bits at both | `tests/wp25_gallery.py` |
| `AT-RINT-04` | 167 files with something wrong are not taken | `npkvulkan`, `tests/wp19_pipelines.py` |
| `AT-RINT-05` | 24 files are read as what was drawn | `tests/wp15_pictures.py` |
| `AT-RINT-06`, `AT-RINT-18` | 200 frames with a driver that is killed or stopped: every one shown, with its pictures | `tests/wp21_failover.py` |
| `AT-RINT-07` | 542 fonts from HarfBuzz's fuzzers here; 30 million damaged pictures, 100,300 fonts and four million drawings in their own repositories | `tests/wp32_colours.py` |
| `AT-RINT-08`, `AT-RINT-09` | Glyphs, colour glyphs and pictures of glyphs to half a pixel; text that grows makes nothing anew | `tests/wp30_glyphs.py`, `tests/wp32_colours.py` |
| `AT-RINT-10` | Another colour makes nothing anew, but for glyphs that mix it | `tests/wp32_colours.py`, `tests/wp08_drawings.py` |
| `AT-RINT-11`, `AT-RINT-17` | Six scripts, emoji and code with a control character shown: at least 45.7 decibels between both renderers | `tests/wp25_gallery.py` |
| `AT-RINT-12`, `AT-RINT-13` | 108 images for a window system, 246 frames in a window of an X server; shared memory for the same surface after a driver's death. Screens: 240 sessions with a mock of the kernel, 70 frames on Linux 7.0 in a virtual machine | `tests/wp13_windows.py`; `npkrender-fb` |
| `AT-RINT-15` | At least 61.5 decibels between both renderers without text | `tests/wp25_gallery.py` |
| `AT-RINT-16` | No gap at 85 scales | `tests/wp11_processor.py` |
| `AT-RINT-19` | 1,000 changes of size and four drivers leave nothing behind | `tests/wp12_surfaces.py` |
| `AT-RINT-20` | An editor's window with 4,600 glyphs: typing 0.9 ms on the processor, 0.9 ms of the program's time for the GPU. Open: a physical GPU | `tests/wp26_bench.py` |

## Milestones

`R1` to `R4` are reached. `R5` is, as far as it goes without a real window system: images, windows of `Xvfb` and shared memory. The rest is `npkgui`'s.
