# What was measured

The numbers behind the gates of the [blueprint](../research/NPKRENDER-SCENE-MASTER-BLUEPRINT.md), section 6, on 2026-12-31, with Mesa 26.2.4 (`lavapipe`) and Khronos' validation layer 1.4.341. Each is asserted by
the test that is named; `tests/check_npkrender_scene_plan.py` compares the list of gates with the blueprint. No physical GPU has been used yet. The gates of the integration are in the [ledger](INTEGRATION-LEDGER.md).

| Gate | Result | Test |
| :--- | :--- | :--- |
| `AT-RGUI-01`, `AT-RGUI-17`, `AT-RGUI-30` | Every file compiles with `--extra-picky=no-wildx`; no C, no floating point, no pointer in the contracts, nothing of `npkvulkan`, no name of a window system | all, `check_npkrender_scene_plan.py` |
| `AT-RGUI-02` | 208,310 places at 563 scales, 22,761 numbers of matrices, 5,905 ways back and 20,091 turns are right; boxes at 85 scales leave no gap as they are drawn | `wp01_contracts.py`, `wp11_processor.py` |
| `AT-RGUI-03` | NIKOS: 7,693 checks of three harnesses that take any numbers, and three seeds, all `SAFE` | `wp01_contracts.py`, `verify_seed.sh` |
| `AT-RGUI-04` | 100 things in a clip that lies outside of another are no command | `wp11_processor.py` |
| `AT-RGUI-05`, `AT-RGUI-14` | Random sequences on both renderers: thousands of frames that draw only a part are byte for byte the full ones. A caret costs its own tile. Of 7,200 frames with absurd numbers 6,219 are drawn and the others say why not | `wp23_frames.py`, `wp03_wild.py` |
| `AT-RGUI-06`, `AT-RGUI-22` | An editor's window at 2560 x 1440, 500 commands and 4,600 glyphs: 8 batches. On the processor a caret takes 0.1 ms, typing 0.5, scrolling 7 and everything 16; what the program does for the GPU 0.9 ms (Xeon Gold 6146, where copying such a frame takes 2.1 ms) | `wp26_bench.py` |
| `AT-RGUI-07`, `AT-RGUI-08` | 6,000 glyphs in one frame on both renderers; windows full of other glyphs with room for four pages; three drivers after which every picture is there | `wp24_pages.py` |
| `AT-RGUI-09` | 250 icons, 54 decibels in the middle from resvg at 8 times the size, where resvg itself has 35; 21 diagrams, 48 in the middle; another colour makes nothing anew; 192 scenes in a row, for which outlines are kept, are the same pixels as each by itself | `wp08_drawings.py` |
| `AT-RGUI-10`, `AT-RGUI-11`, `AT-RGUI-20` | 1,000 random scenes on the GPU, 7.8 million pixels, within 13 of 255 of the model but for single pixels in a few of them; 500 in which things turn, 1 pixel in 3,000 beyond. Opaque quads first or not: the same bytes. The sixteen reference scenes: at least 61.5 decibels between both renderers without text, 45.7 with it | `wp20_gpu.py`, `wp25_gallery.py` |
| `AT-RGUI-12` | Windows that go, windows that the GPU can't show, and images that a window system wouldn't take: a frame every time | `wp13_windows.py`, `wp12_surfaces.py` |
| `AT-RGUI-13` | 2,000 random scenes on the processor, 15.6 million pixels: 95 % of them within 6 of 255 everywhere, 600 pixels beyond | `wp11_processor.py` |
| `AT-RGUI-15`, `AT-RGUI-16`, `AT-RGUI-21` | No driver, one that isn't one, no device: the processor draws. 200 frames with a driver that is killed or stopped at any moment: all shown, all right. After three losses it stays off | `wp21_failover.py` |
| `AT-RGUI-18` | PNG and QOI of 24 pictures are the same when they are read; 200 distances in decibels right to a hundredth | `wp15_pictures.py` |
| `AT-RGUI-19` | One block of memory for each frame of the processor, and 52 for one of the GPU, all of asynchronous calls | `wp17_steady.py` |
| `AT-RGUI-23`, `AT-RGUI-24`, `AT-RGUI-27`, `AT-RGUI-28` | 5,000 glyphs from 4 to 144 pixels within 8 of 255 of their exact coverage but for one pixel in 10,000; FreeType's own is up to 50 off. From their curves 37.5 to 52.4 decibels, 42 in the middle | `wp30_glyphs.py` |
| `AT-RGUI-25`, `AT-RGUI-26` | 1,380 glyphs of COLR next to cairo, drawings and pictures; 542 fonts that mean harm | `wp32_colours.py` |
| `AT-RGUI-29`, `AT-RGUI-32` | Two windows and two menus on one driver; 1,000 changes of size and four drivers leave no file; alpha is kept where one can see through | `wp12_surfaces.py` |
| `AT-RGUI-31`, `AT-RGUI-33` | 48 kinds of video within 3 of 255 on both renderers; widgets by their shaders or by what stands in for them | `wp18_streams.py` |

## Found on the way

- In `npkimg`, `npktext-shape` and `npkbus`: types of the same name in lists of two libraries are one type for the compiler. They have other names now, and a check looks for more.
- In `npksvg`: a group with a clip and a way to blend inside saw what was behind it, which CSS forbids.
- In `npkrender-fb`: a frame with a blur didn't say all that it had changed. Outlines with parts over each other had too much coverage at the edges they share, as with FreeType.
- In `npkvulkan`: a struct with three arrays of images made programs that import it take 230 seconds to compile; now 95.
- cairo 1.18.4 mixes the colours of stops as if they weren't translucent, softens edges of clips twice, and never ends with glyphs whose paint goes in circles. FreeType adds up coverage where strokes cross. resvg blends hue, saturation, colour and
  luminosity otherwise than CSS says when a colour gets below 0, and leaves holes in dots with wide lines.
- Glyphs of 4,000 pixels were drawn whole, though a corner was seen: a scene with one took seconds. They are cut like any outline now.
