# npkrender-scene

[![CI](https://github.com/shaglama/npkrender-scene/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/shaglama/npkrender-scene/actions/workflows/ci.yml)

What a program shows, as one scene, drawn by the GPU or by the processor, whichever works right now. In [Nitpick](https://github.com/alternative-intelligence-cp/nitpick), without a line of C. It is the layer between a toolkit and
the two renderers of the [npkgui](https://github.com/shaglama/npkgui) stack, [npkrender-gpu](https://github.com/shaglama/npkrender-gpu) and [npkrender-fb](https://github.com/shaglama/npkrender-fb).

![Sixteen scenes: controls, cards, gradients, borders, a list, pictures, blending, frosted glass, charts, icons, a code editor, six scripts, text sizes, emoji, turned cards and a desktop](docs/gallery.png)

*The sixteen reference scenes. On the processor they are the same to the last bit everywhere, and on the GPU at least 45 decibels from that.*

- **The frame is there, also when the driver crashes.** The GPU's driver runs in a process of its own. When that dies in the middle of a frame, the same call shows the whole picture, drawn by the processor; a little later
  the GPU is back.
- **Nobody waits for the GPU to start.** The first windows are drawn by the processor, while the GPU is made ready in small steps.
- **Text as it should be**: exact coverage, mixed in linear light, so that dark on light and light on dark have the same weight; stripes of the screen's pixels; colour glyphs of every kind; and straight from its curves while
  it grows or turns.
- **Icons and drawings** of [npksvg](https://github.com/shaglama/npksvg), in the colours of any theme, 43 to 54 decibels from what they are, where resvg is at 35.
- **Only what has changed is drawn**, byte for byte as if everything were: a caret costs its own tile, a list that is scrolled only what comes into view.
- **500 things become 8 draws.** An editor's window with 4,600 glyphs takes 0.9 ms of the program's time for the GPU, or 0.5 ms in all on the processor while somebody types: what lies beside the changed tiles isn't even looked up.
- **No number is too absurd.** Coordinates, matrices and times of any size draw something or nothing, but never trap and never stall.

## Use

Check out this repository next to [npkrender-gpu](https://github.com/shaglama/npkrender-gpu), [npkrender-fb](https://github.com/shaglama/npkrender-fb), [npkvulkan](https://github.com/shaglama/npkvulkan),
[npktext-shape](https://github.com/shaglama/npktext-shape), [npktext-bidi](https://github.com/shaglama/npktext-bidi), [npksvg](https://github.com/shaglama/npksvg), [npkimg](https://github.com/shaglama/npkimg),
[npkcompress](https://github.com/shaglama/npkcompress) and [Nitpick](https://github.com/alternative-intelligence-cp/nitpick), and import its one public file by a relative path. This draws a card with a line of text, and gives
it back as a PNG file:

```nitpick
use "../../npkrender-scene/src/api/npkrender_scene_api.npk".*;
use "../../npktext-shape/src/api/npktext_shape_api.npk".{FaceId, FontId, Direction, VariationAxisCoord, face_open, font_create};

func:units = int64(int64:n) pure never fails { pass n << 6i64; };                               // logical units have 6 fractional bits

async func:hello = PictureFile(move buffer:font_file) {
    SceneRenderer:r = raw scene_renderer(RendererPolicy.Automatic, DEFAULT_ASSET_LIMITS);
    // With `drop use_gpu(@r, raw gpu_setup("/path/of/npkvk_drv"));` here, and work_ahead between frames, the GPU takes over as soon as it is ready
    SurfaceId:window = relay (await open_surface(@r, raw surface_desc(SurfaceKind.Memory, 480i64, 300i64)));
    FaceId:face = relay face_open(@r.assets.fonts, move(font_file), 0i32);
    VariationAxisCoord[1]:usual = [];
    FontId:font = relay font_create(@r.assets.fonts, face, usual[0i64...0i64]);

    Scene:s = raw new_scene();
    drop begin_scene(@s, 480i64, 300i64, 180i64, 4293914607u32);                                // pixels, 180 for 120 units, and what is under everything: 0xFFEFEFEF
    BoxQ6:card = BoxQ6{ x0: raw units(40i64), y0: raw units(40i64), x1: raw units(280i64), y1: raw units(160i64) };
    drop draw_shadow(@s, card, ShadowStyle{ radii: raw all_corners(raw units(12i64)), dx: 0i64, dy: raw units(4i64), spread: 0i64, sigma: raw units(8i64), color: 1610612736u32, inset: false });
    drop draw_quad(@s, card, QuadStyle{ fill: raw plain(4280391411u32), radii: raw all_corners(raw units(12i64)), border: NO_EDGES, border_color: 0u32 });

    List<RunGlyph>:line = raw list_init::<RunGlyph>(16i64);
    int64:size = raw units(24i64);
    int64:width = relay shape_line(@r.assets.fonts, font, string_bytes("Hello, world"), size, Direction.Ltr, @line);
    PointQ6:at = PointQ6{ x: raw units(160i64) - (width / 2i64), y: raw units(108i64) };        // where its line begins
    drop draw_glyphs(@s, font.i, size, at, line[0i64...line.count], 2i64 * size, TextStyle{ color: 4294967295u32, stripes: false, bold: false, slanted: false });
    discard(raw end_scene(@s));                                                                 // says what is wrong with it, if anything is

    discard(relay (await draw_scene(@r, window, @s, 0i64)));                                    // the moment that it shows, for what moves by the clock
    PictureFile:png = relay (await surface_as_file(@r, window, FileKind.Png));
    relay (await end_renderer(@r));
    pass move(png);
};
```

A scene is made anew whenever something is different, and the same scene can be drawn again and again: what moves by the clock, or by numbers that the program changes, is in slots.

| | |
| :--- | :--- |
| A scene | `new_scene`, `begin_scene`, `end_scene`, `set_origin`, `set_node` |
| Things | `draw_quad`, `draw_shadow`, `draw_glyphs`, `draw_shape`, `draw_text_line`, `draw_picture`, `draw_nine`, `draw_svg`, `draw_stream`, `draw_widget` |
| Colours | `plain`, `add_gradient`, `linear_between`, `radial_between`, `sweep_around` |
| Groups | `open_clip`, `open_shape_clip`, `open_layer` with opacity, 17 ways to blend and a blur of what is behind, `open_mask`, and their `close_...` |
| What moves | `open_slot`, `host_slot`: still, spinning, sliding, marching, pulsing, blinking, or where the program says with `set_host_slot` and `move_by` |
| Outlines | `put_move`, `put_line`, `put_quad`, `put_cubic`, `put_close`, `round_box_outline` |
| Text | `shape_line`, for labels; whole paragraphs come from npktext-shape and npktext-bidi |
| Pictures | `read_picture`, `add_picture`, `change_picture`, `drop_picture`, `picture_info`, `read_svg_pictures` |
| Video | `open_stream`, `show_video`, `show_pixels`, `show_nothing`, `close_stream` |
| Shaders | `add_shader`, `drop_shader`: what [npkshader](https://github.com/shaglama/npkshader) makes of a `@gui_fragment` |
| The renderer | `scene_renderer`, `use_gpu`, `work_ahead`, `draw_scene`, `end_renderer` |
| Surfaces | `open_surface`, `resize_surface`, `surface_size`, `close_surface`; `surface_shown`, `surface_released`, `surface_image` for a window system; `screen_file`, `screen_events`, `pause_screen`, `resume_screen` for a screen without one |
| Captures | `read_surface`, `surface_as_file`, `compare_pictures`, `heat_map` |

What to know before relying on it:

- **`FrameResult.became` says what happened.** `Unchanged`: nothing is different, show nothing. `Busy`: the window system has all buffers, draw again when it gives one back. `Refused`: `s.fault` says what is wrong with the scene.
- **A surface's picture goes** into memory, into buffers for `wl_shm` or MIT-SHM, to a window of an X server, into DMA-BUF images, or to a screen by DRM/KMS. No protocol is spoken here: `FrameResult.picture` is what the host attaches.
- **Screens without a window system are drawn by the processor.** For windows, `GpuWay` says how the GPU's pictures get there; what the GPU can't do goes through shared memory.
- **After three losses in ten minutes** the GPU stays off. A `lavapipe`, which is a program itself, is only used with `OnlyGpu`.
- **Boxes stand on whole pixels**, and what touches before touches after, at every scale. Outlines and text go between them.
- **Fonts, pictures, streams and shaders** belong to `r.assets`, in full, so that no file is read again when a renderer is lost. A picture that is dropped may still be named: it draws nothing.
- **A blur takes time.** When frames take too long, blurs are left out, and `stand_in` is drawn there.
- **A mask of an SVG document with `color-interpolation: linearRGB`** is taken as if it had none.

## How it is tested

On Mesa's `lavapipe` under Khronos' validation layer, and on the processor. No physical GPU has been used yet.

| | |
| :--- | :--- |
| 2,000 random scenes, 15.6 million pixels | Every command, matrix, clip, mask, layer and slot on the processor next to a model in floating point: 95 % of the scenes within 6 of 255 everywhere, 600 pixels beyond |
| 1,500 random scenes on the GPU | Within 13 of 255, but for a few pixels at the edges of what turns |
| Partial frames | Thousands, in random sequences of scenes that change, scroll and move, byte for byte what drawing everything gives |
| Reference scenes | 16 at 4 scales: the processor's to the last bit, the GPU's at least 42 decibels from them |
| Glyphs | 5,000 next to the exact coverage of their outlines; 1,380 colour glyphs next to cairo; 542 fonts from HarfBuzz's fuzzers do no harm |
| Drawings | 250 icons and 21 diagrams next to resvg at eight times the size |
| The driver | 200 frames whose driver is killed or stopped at any moment, all shown and all right; 1,000 changes of size leave no file behind |
| Windows | What an X server has in a window is what was drawn; images for a window system have their pictures |
| Absurd numbers | 7,200 scenes with coordinates, matrices and times up to 2^63 |
| Proofs | NIKOS: the arithmetic of matrices, places, outlines and scaling does no undefined operation and reads nothing outside, for any numbers |

```sh
python3 tests/assets.py                 # fonts and icons, into ~/.cache/npkrender-scene
python3 tests/suite.py --references     # numpy, FreeType, resvg and others, and the validation layer where it isn't installed
scripts/ci.sh                           # every gate
```

It needs Linux on x86-64, LLVM 20.1.8, a C compiler for npkvulkan's driver, Python 3.14, `gdb`, `mesa-vulkan-drivers`, `Xvfb`, `libcairo2`, and the repositories above. The proofs need NIKOS; without it
`NPKRENDER_SCENE_ALLOW_NO_NIKOS=1` leaves them out.

| | |
| :--- | :--- |
| `src/api` | The file to import, the renderer, captures and numbers about frames |
| `src/contracts` | Places and matrices, the scene as data, and what a host and the renderer have to agree on |
| `src/scene` | Making a scene, where everything is at a moment, and what has changed since the last one |
| `src/assets` | Pictures, pages of pixels that things share, outlines as coverage, video, shaders |
| `src/glyph` | Glyphs from their outlines, colours and curves |
| `src/adapters` | A scene as commands of each renderer, and each renderer as this library uses it |
| [Blueprint](research/NPKRENDER-SCENE-MASTER-BLUEPRINT.md), [integration](research/NPKRENDER-INTEGRATION-BLUEPRINT.md) | The design, the interfaces that others rely on, the work packages and their acceptance tests |
| [Milestones](roadmap/MILESTONES.md) | Where it stands, and what was measured |

Not here: layout, events and widgets, which are [npkgui](https://github.com/shaglama/npkgui)'s.

## License

Apache-2.0. See [LICENSE](LICENSE). The pictures in `docs` show glyphs of the Noto fonts, Amiri and JetBrains Mono (SIL Open Font License 1.1) and icons of Lucide (ISC) and Tabler (MIT).
