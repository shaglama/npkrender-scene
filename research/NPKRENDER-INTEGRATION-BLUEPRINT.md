Model: Neon (plan), Opus 5.6 (as built, 2026-12-31)
Date: 2026-12-27
Project: how the libraries of the Nitpick rendering stack meet
Repositories: `npkcompress`, `npkimg`, `npktext-bidi`, `npktext-shape`, `npksvg`, `npkvulkan`, `npkrender-gpu`, `npkrender-fb`, `npkrender-scene`; `npkshader` makes what widgets hand to the GPU
Downstream Consumer: `shaglama/npkgui`
Mandate: `safety > correctness > performance > all else` (`100% --extra-picky=no-wildx`, one process of C, which may die, both renderers by the same formulas, NIKOS `SAFE`)
Scope: `20` Work Packages (`WP-RINT-01..20`), `10` Ports (`PORT-RINT-01..10`), `20` Acceptance Gates (`AT-RINT-01..20`)

# Nitpick Rendering Stack: Integration Blueprint

The plan had a folder `integration/` with bridges between the libraries. There is none: `npkrender-scene` **is** where they meet, and its tests are the tests of the whole stack. This document says what each library hands to the next, by which formulas both renderers draw, and which test shows it.

## 1. The Map

| Layer | Repository | What it hands on |
| :--- | :--- | :--- |
| 1 | `npkcompress` | Deflate, Brotli, Zstandard, LZ4 and checksums, for files of pictures and fonts |
| 1 | `npktext-bidi` | Directions of text, for the host |
| 2 | `npkimg` | Pixels multiplied by alpha from PNG, JPEG, WebP, GIF, QOI, BMP and ICO; packing in shelves |
| 2 | `npktext-shape` | Fonts, shaped runs, outlines, paint of colour glyphs |
| 2 | `npksvg` | Drawings as assets that can be replayed at any size and theme |
| 3 | `npkvulkan` | Vulkan, in a process of its own |
| 4 | `npkrender-gpu`, `npkrender-fb` | Frames |
| 5 | `npkrender-scene` | Scenes, on whichever of the two works |

No library imports one of a later layer.

## 2. What May Be Hostile

1. **Files of pictures, fonts and drawings** are read by libraries in Nitpick that check every index and count their work. Nothing of them reaches the driver but pixels, coverage and numbers that were made here: no compressed byte, no table of a font.
2. **The driver** of the graphics card runs in `npkvk_drv`, a child process without files and without a way back into this one. Whatever happens in it, a crash, a hang, nonsense in the ring, or a lost device, is `EGpuLost` for `npkrender-gpu`, and the processor's frame in the same call for the host.
3. **The host itself** may give any number to a scene. None traps.

## 3. The Same Picture on Both

Both renderers draw by the same formulas, one in SPIR-V with floating point, the other in whole numbers. Random scenes on each are compared with a third implementation in Python, `tests/reference.py` of `npkrender-fb` and `tests/sketch.py` here.

| What | How | How far apart |
| :--- | :--- | :--- |
| Edges | Worked out once, before either renderer: `pixel_edge` | the same bits |
| Mixing | On the numbers as they are stored, multiplied by alpha. Coverage of text on opaque ground is mixed as light | 1 of 255; for text on nearly black ground one step of coverage is up to 13 |
| Corners | The distance to a rounded rectangle, half a pixel to each side. An inner corner of a border is an ellipse when the lines differ in width | 1 |
| Borders | The colour of the line; where two lines meet, both have the same colour, so there is no seam | 1 |
| Shadows | A Gaussian curve in x, worked out exactly, and in y by a sum within 15/8 of its width | 2 |
| Gradients | 1,024 colours made once, here, for both. `t` picks one | 2, but for the pixel in which two stops meet at one place |
| Glyphs, outlines | Coverage made once, here, for both. The GPU draws from the curves what turns or grows | the same bits where nothing turns; curves are 38 decibels from exact coverage |
| Pictures | Sampled between the four nearest pixels, on the stored numbers. Small ones are scaled once, here, for both | 1; 2 where the GPU samples itself |
| Layers | 16 ways of CSS Compositing 1 and `Plus`, on the stored numbers | 2 |
| Text in layers | On the stored numbers, since what is behind it isn't known. Stripes become the coverage of the middle one | 1 |
| Masks | By alpha, or by `0.2126 R + 0.7152 G + 0.0722 B` | 1 |
| Blurs | Three boxes on the processor, a curve with up to 32 taps on the GPU. Beyond the edge of the picture it is mirrored | 6 |

- Whether text is mixed as light is decided for each run on the GPU, and for each pixel on the processor. They differ where a run lies half on opaque ground.
- What is opaque comes first on the GPU. That makes no difference to any bit.

## 4. Ports (`PORT-RINT-01..10`)

| Port | From | To | What |
| :--- | :--- | :--- | :--- |
| **`PORT-RINT-01`** | `npkvulkan` | a folder of the host's (`GpuSetup.cache_dir`) | Compiled pipelines, with a checksum. A spoiled file is thrown away before the driver sees it. The plan wanted them compressed; they are a few hundred kilobytes, and `npkvulkan` needs no other library so |
| **`PORT-RINT-02`** | `npkimg` | `src/assets/pictures.npk` | `decode_auto`, `import_raw`, `mip_level`, `encode_png`, `encode_qoi`; `Bgra8Premul` |
| **`PORT-RINT-03`** | `npktext-shape` | `src/glyph/glyph_outline.npk`, `src/glyph/color_glyph.npk` | `glyph_outline`, `glyph_paint`, `glyph_svg_document`, `glyph_bitmap`. In font units with y upwards; turned over once, in `glyph_matrix` |
| **`PORT-RINT-04`** | `src/glyph/slug_packer.npk` | `npkrender-gpu` | Curves and bands in the layout of its `PORT-GPU-03` |
| **`PORT-RINT-05`** | `src/assets/atlas.npk` | both renderers | Pages, and which part of each a renderer lacks |
| **`PORT-RINT-06`** | `src/adapters/gpu_lowering.npk` | `npkrender-gpu` | One `GpuFrameDesc` for each frame, taken as a whole or not at all |
| **`PORT-RINT-07`** | `src/adapters/fb_lowering.npk` | `npkrender-fb` | A list of `FbPrimCmd`, and the boxes that have changed |
| **`PORT-RINT-08`** | `npkvulkan`, `npkrender-gpu` | `src/api/scene_renderer.npk` | Every end of a driver as `EGpuLost`, with a seed for the next one |
| **`PORT-RINT-09`** | `npkrender-gpu`, `npkrender-fb` | the host | One surface, whose pictures come from either: `FrameBuffer` |
| **`PORT-RINT-10`** | `npksvg` | `src/scene/svg_scene.npk` | `emit_svg`: records for a size and a palette |

## 5. Work Packages (`20`)

What is in parentheses belongs to `NPKRENDER-SCENE-MASTER-BLUEPRINT.md`, or to another repository.

| WP | What | Files | Needs | Gates |
| :--- | :--- | :--- | :--- | :--- |
| **`WP-RINT-01`** | One set of versions, built together | `.github/ci/{pins.env,requirements.txt,setup-tools.sh}`, `tests/assets.lock` | — | `AT-RINT-01`, `AT-RINT-02` |
| **`WP-RINT-02`** | Sixteen reference scenes | (`tests/gallery.py`) | `WP-RINT-01` | `AT-RINT-03` |
| **`WP-RINT-03`** | Compiled pipelines on disk | (`npkvulkan`: `src/encode/pipeline_cache.npk`, `tests/wp19_pipelines.py`) | — | `AT-RINT-04` |
| **`WP-RINT-04`** | Pictures from files to both renderers | (`src/assets/pictures.npk`, `tests/wp24_pages.py`) | — | `AT-RINT-05`, `AT-RINT-06` |
| **`WP-RINT-05`** | Files that mean harm | (`tests/wp32_colours.py`, and the fuzzers of `npkimg`, `npktext-shape` and `npksvg`) | `WP-RINT-04` | `AT-RINT-07` |
| **`WP-RINT-06`** | Outlines to both renderers | (`src/glyph/glyph_outline.npk`, `tests/wp30_glyphs.py`) | — | `AT-RINT-08`, `AT-RINT-09` |
| **`WP-RINT-07`** | Colour glyphs to both renderers | (`src/glyph/color_glyph.npk`, `tests/wp32_colours.py`) | `WP-RINT-06` | `AT-RINT-08`, `AT-RINT-10` |
| **`WP-RINT-08`** | Text in six scripts, and text that pretends | (`tests/gallery.py`: `scripts`) | `WP-RINT-07` | `AT-RINT-11`, `AT-RINT-17` |
| **`WP-RINT-09`** | Images for a window system, and shared memory after them | (`tests/wp13_windows.py`, `tests/wp12_surfaces.py`) | — | `AT-RINT-12` |
| **`WP-RINT-10`** | Windows of an X server, and screens | (`tests/wp13_windows.py`; `npkrender-fb`: `tests/wp14_screens.py`) | — | `AT-RINT-13` |
| **`WP-RINT-11`** | A driver that is shot at | (`tests/wp21_failover.py`) | `WP-RINT-09`, `WP-RINT-10` | `AT-RINT-06`, `AT-RINT-18` |
| **`WP-RINT-12`** | Both renderers next to each other | (`tests/wp25_gallery.py`, `tests/wp20_gpu.py`) | `WP-RINT-02` | `AT-RINT-14`, `AT-RINT-15`, `AT-RINT-17` |
| **`WP-RINT-13`** | Scales between whole numbers | (`tests/wp01_contracts.py`, `tests/wp11_processor.py`) | `WP-RINT-12` | `AT-RINT-16` |
| **`WP-RINT-14`** | Files and memory | (`tests/wp12_surfaces.py`) | `WP-RINT-11` | `AT-RINT-19` |
| **`WP-RINT-15`** | An editor from end to end | (`tests/bench.npk`, `tests/wp26_bench.py`) | `WP-RINT-12` | `AT-RINT-20` |
| **`WP-RINT-16`** | Proofs of every library | (`scripts/verify_nikos.sh` of each) | — | `AT-RINT-02` |
| **`WP-RINT-17`** | One file for the host | (`src/api/npkrender_scene_api.npk`) | — | `AT-RINT-01` |
| **`WP-RINT-18`** | Everything on hosted machines | `.github/workflows/ci.yml` | all | `AT-RINT-01..20` |
| **`WP-RINT-19`** | The ledger | `roadmap/INTEGRATION-LEDGER.md` | `WP-RINT-18` | `AT-RINT-01..20` |
| **`WP-RINT-20`** | How to use the stack | (`README.md`) | `WP-RINT-19` | `AT-RINT-01` |

## 6. Acceptance Gates (`AT-RINT-01..20`)

1. **`AT-RINT-01` (One Build)**: All libraries at the pinned commits compile into one program with `--extra-picky=no-wildx`. No library imports a later one, and no two have types of the same name in lists, which the compiler would take for one.
2. **`AT-RINT-02` (Proofs)**: The harnesses of every repository are `SAFE` in its own gates, and the driver is the one that `npkvulkan` was built for: another one is refused.
3. **`AT-RINT-03` (The Same Scenes)**: The reference scenes are the same at `-O0` and `-O2`.
4. **`AT-RINT-04` (Compiled Pipelines)**: A file with one other bit is thrown away, and the driver never sees it (`npkvulkan`, `AT-VK-17`).
5. **`AT-RINT-05` (Pictures)**: What is read from a file shows on both renderers as it was drawn, without dark edges where it is translucent.
6. **`AT-RINT-06` (Pictures Survive)**: After the end of a driver every picture shows in the same call, without a file being read.
7. **`AT-RINT-07` (Files That Mean Harm)**: 542 fonts from HarfBuzz's fuzzers end, with or without a picture; 30 million damaged pictures, 100,000 fonts and four million drawings did in the repositories that read them.
8. **`AT-RINT-08` (Up and Down)**: Outlines, colour glyphs and pictures of glyphs stand on the same line, to half a pixel, on both renderers.
9. **`AT-RINT-09` (Growing Text)**: Text that grows to eight times its size makes nothing anew on the GPU.
10. **`AT-RINT-10` (Another Theme)**: Another colour of text makes nothing anew, but for glyphs that mix it with colours of their own.
11. **`AT-RINT-11` (Text That Pretends)**: Control characters for direction are shown, and the order of code stays what it is, on both renderers.
12. **`AT-RINT-12` (From Images to Shared Memory)**: When the driver dies, the same call gives a buffer in shared memory with the whole picture for the same surface, and no buffer that the window system still has.
13. **`AT-RINT-13` (X Servers and Screens)**: The same for a window that the driver presented to. Screens are drawn by the processor, before a mock of the kernel and before Linux in a virtual machine (`npkrender-fb`).
14. **`AT-RINT-14` (Bits)**: Each renderer gives the same bits at `-O0` and `-O2`; the processor's are recorded.
15. **`AT-RINT-15` (Both the Same)**: Reference scenes without text are at least 55 decibels apart.
16. **`AT-RINT-16` (No Seams)**: At every scale boxes that touch leave no gap.
17. **`AT-RINT-17` (Text)**: Reference scenes with text, in six scripts and with emoji, are at least 42 decibels apart.
18. **`AT-RINT-18` (200 Frames)**: With a driver that is killed or stopped at any moment every frame is shown, and right.
19. **`AT-RINT-19` (Nothing Is Left)**: 1,000 changes of size and four drivers leave no file and no memory behind.
20. **`AT-RINT-20` (An Editor)**: At 2560 x 1440, 4,600 glyphs: typing, scrolling and everything anew within the limits of `AT-RGUI-22`. On a physical GPU nothing has been measured yet.

## 7. Milestones

| | |
| :--- | :--- |
| `R1` | The processor draws the reference scenes, and they are saved as PNG and QOI: `tests/wp25_gallery.py`, `tests/wp15_pictures.py` |
| `R2` | The GPU draws them on `lavapipe`: `tests/wp25_gallery.py` |
| `R3` | Six scripts and emoji on both: `tests/wp25_gallery.py`, `tests/wp30_glyphs.py`, `tests/wp32_colours.py` |
| `R4` | Both the same, and a driver that dies in a frame: `tests/wp20_gpu.py`, `tests/wp21_failover.py` |
| `R5` | From images and windows to shared memory: `tests/wp13_windows.py`. With real window systems it is `npkgui`'s (`AT-TK-04`, `AT-TK-07`, `AT-TK-08`) |

## 8. The Seed

`src/seed/npkrender_integration_seed.npk` states the arithmetic that the plan of this document rested on. It ends with 0 at `-O0` and `-O2`, and NIKOS finds it `SAFE` for the numbers in it (`58` checks).
