Model: Neon (plan), Opus 5.6 (as built, 2026-12-31)
Date: 2026-12-27
Project: `npkrender-scene` (the scene layer of the Nitpick rendering stack: one scene as plain data, fonts and pictures of its own, and two renderers underneath, one of which always works)
Target Repository: `https://github.com/shaglama/npkrender-scene` (initial commit `c3dab1eb6b59f70cea3b9003b92f18dfb9e5fe73`, `Apache-2.0`)
Renderers Underneath: `npkrender-gpu` (Vulkan, through `npkvulkan`), `npkrender-fb` (the processor, and screens by DRM/KMS)
Foundation Dependencies: `npkimg`, `npkcompress`, `npktext-shape`, `npktext-bidi`, `npksvg`
Mandate: `safety > correctness > performance > all else` (`100% --extra-picky=no-wildx`, no floating point, no pointer in a scene, a frame on every call whatever becomes of the driver, numbers of any size without a trap, NIKOS `SAFE`)
Scope: `35` Work Packages (`WP-RGUI-01..37`; `WP-RGUI-14` and `WP-RGUI-35` moved to `npkrender-gpu`), `12` Ports, `33` Acceptance Gates; the integration blueprint beside it adds `20` / `10` / `20`

# `npkrender-scene` Master Architecture & Parallel Implementation Blueprint

Name: this repository was `npkrender-gui` until 2026-12-27. Identifiers keep the `RGUI` prefix, because ids are never renumbered.

This document describes what was built. Section 3.13 lists where that is not what was planned, and why. Where another repository names something of the plan, section 4 says what it is called now.

## 1. Role

`npkrender-scene` stands between a toolkit and the two renderers. A host makes a **scene**: a flat list of commands in physical pixels, made with calls in logical units. This library draws it with the renderer that works, and gives back a picture that the host shows.

What it is:

1. **The scene.** Quads with corners and borders, shadows, glyphs, outlines, pictures, streams, widgets with shaders, layers and masks, in clips and in slots that move them. Plain data, without a pointer, that can be kept and drawn again.
2. **The owner of what scenes show.** Fonts, pictures, streams and shaders are here in full, and so are the pages of pixels that things share. A renderer has copies. When one is lost, no file is read again.
3. **The one who decides who draws.** The processor at first, the GPU as soon as it is ready, the processor again in the same call when the driver dies, and the GPU once more some time later, unless it was lost three times in ten minutes.
4. **The one who knows what has changed.** From one scene to the next it finds the boxes that differ, and what has only scrolled.

What it is not:

- It draws no pixel of a frame itself, but for the coverage of glyphs and outlines and the pictures that its caches keep. It names no Vulkan type and imports nothing of `npkvulkan`.
- It speaks to no display server, and opens no socket. A frame leaves as a `FrameBuffer`, and the host attaches that.
- It knows nothing of widgets, layout, paragraphs or themes.

## 2. Where the Lines Are

| Question | Who |
| :--- | :--- |
| What a widget looks like, where text breaks, which run has which font | the host (`npkgui`) |
| Which pixels an edge is on, what is cut away, what moves, what has changed | this library |
| Coverage of glyphs and outlines, where they lie on pages, when they may go | this library, with the strips of `npkrender-fb` and the packer of `npkimg` |
| How a command becomes pixels | `npkrender-gpu`, `npkrender-fb`, by the same formulas (integration blueprint, section 3) |
| What a driver's death means | this library. The renderers only say that it has happened |
| Which buffer the window system has, and when it gives it back | the host says so (`surface_shown`, `surface_released`), and this library doesn't touch it meanwhile |

## 3. Technical Specification

### 3.1 Numbers (`PORT-RGUI-01`)

Places are 64-bit integers. Names that end in `Q6` have 6 fractional bits. Logical units become pixels by `scale_120 / 120`, from 30 to 1,920. A matrix (`Transform`) has 32 fractional bits, and moves by pixels with 16.

- **Edges go to whole pixels, each by itself** (`pixel_edge`): the nearest, and the lower one of two that are as near. What is the same place before is the same after, so boxes that touch go on touching at every scale, without a gap and without a pixel that both have. Lines are at least one pixel wide.
- **Whatever a caller gives is brought near enough before anything is added to it**: 262,144 pixels, factors up to 32,768, times up to 73 years either way. After that no number here can get too large for its type. NIKOS proves the accesses and divisions of this arithmetic for any numbers, and `tests/wp03_wild.py` draws thousands of scenes with absurd ones.

### 3.2 The scene (`PORT-RGUI-02`, `PORT-RGUI-03`)

`Scene` has lists: commands, clips, slots, gradients and their stops, glyphs, words of outlines, and bytes of widgets. A command has bounds in pixels, a clip, a slot, and a key of 64 bits made of everything that decides what is seen of it.

- **What can't be seen makes no command.** Boxes are cut on the way in, and what is empty or outside of its clip is left out at once.
- **A mistake is a value.** `end_scene` says `NotClosed`, `NotOpen`, `TooDeep`, `TooMuch` or `BadNumber`; a scene with one is `Refused`.
- **Outlines** are words: `OUT_MOVE`, `OUT_LINE`, `OUT_QUAD`, `OUT_CUBIC`, `OUT_CLOSE` and coordinates of 32 bits, with a matrix that brings them to pixels.
- **Gradients** are linear, radial with a focal circle, or conic, in a space of their own, with stops that are mixed as numbers or as light. `linear_between`, `radial_between` and `sweep_around` make them from points, also for the cases that SVG and COLR have and CSS doesn't.
- **Text** is a run of glyphs of one font at one size. Its line stands on a whole pixel, and glyphs begin at a quarter of one, up to 48 pixels.

### 3.3 Clips, layers and masks

- **A clip** is a box, which may have corners and edges between pixels, or an outline. Boxes cost nothing: they are cut together on the way in. Of those with corners, or edges between pixels, a renderer cuts each command by one itself.
- **A clip with an outline**, and a second one with corners in another, is a layer that a mask cuts. That is an implementation, and no scene can tell: a layer that takes in what is behind it, by a way to blend or a blur, and a mask, step out of such clips, which are opened again inside of them. So a blended layer in a clip always sees what is behind the clip.
- **A layer** has an opacity, one of 17 ways to be put onto the rest (CSS Compositing 1, and `Plus`), and a blur of what is behind it, with a colour that stands in for that.
- **A mask** in a layer says how much is left of what the layer has already, by its alpha or its luminance. Outside of what the mask draws nothing is left.

### 3.4 Slots

Everything is in a slot, and slots are in slots. A slot has a matrix, or moves by the clock: `Spin`, `Slide`, `March`, `Pulse`, `Blink`; or it is where the program says (`Host`, `set_host_slot`). So a caret blinks, a list scrolls and a wheel turns without the scene being made again. A slot that only moves goes to whole pixels, so that text and edges stay as sharp as they are. `next_change` says when a scene looks different by itself.

### 3.5 A frame (`PORT-RGUI-10`, `PORT-RGUI-11`)

`draw_scene(r, surface, scene, now)`:

1. **Look** (`frame_view.npk`): where slots, clips and commands are now, and a key for each command with its place.
2. **Compare** (`scene_changes.npk`) with the frame that the surface had: the boxes of commands that are new, gone or other, in the order in which they lie; and, where all of a clip has moved by whole pixels up or down, a scroll instead of that. When nothing is different, the answer is `Unchanged`.
3. **Supply** (`assets.npk`): every glyph, outline and picture that the frame shows gets its place on a page, or has it already.
4. **Lower** to the commands of one renderer, and draw. For the GPU the pages are brought up to date first.
5. **Hand over**: a buffer in shared memory that the window system doesn't have, an image of the GPU, or nothing when the picture is in its window already.

The time of each step is in `FrameStats`. When frames take longer than `most_ns` in a row, blurs are left out until they don't.

### 3.6 Pages (`PORT-RGUI-05`)

Coverage (a byte for each pixel), coverage for stripes, and colours are on pages of 1,024 x 1,024, packed in shelves. Whatever is larger than 256 pixels has a page of its own. Whoever has asked for a place keeps an `AtlasSpot`; when room is needed, a page that neither this frame nor the one before has drawn from is emptied as a whole, and its spots are void. If there is none, one goes that this frame doesn't need; and if there is none of these either, the frame may have up to twice the memory. A frame never loses what it has asked for. For each renderer a page knows which part it lacks.

### 3.7 Glyphs and outlines (`PORT-RGUI-06`)

- **Coverage is exact**: the areas that the lines of an outline leave in each pixel, by `npkrender-fb`'s strips, to 1/255. Where parts of an outline lie over each other, that sum is too much; then it is drawn 8 times as large in both directions, or 4 times, and made smaller. FreeType adds up, too, and is up to 50 of 255 off there.
- **Stripes** are the mean of five thirds of a pixel, `8 : 77 : 86 : 77 : 8` of 256, for windows that nothing shines through, and outside of layers.
- **Text is mixed in linear light** where what is behind it is opaque, so that dark on light and light on dark have the same weight.
- **Bold and slanted** may be made up: outlines grow by 1/24 of the size, or lean by 0.2126, as FreeType does it.
- **Text that turns or grows**, or is larger than 512 pixels, is drawn from its outlines: on the processor for each moment and only where it is seen, and on the GPU from its curves (`slug_packer.npk`, in the layout of `npkrender-gpu`'s `PORT-GPU-03`), without anything being made anew.
- **Colour glyphs** (`color_glyph.npk`): COLR 0 and 1 with every gradient, transform and way to mix, paint in circles ended; SVG documents through `npksvg`; pictures of `CBDT` and `sbix` through `npkimg`. They are small scenes that the processor draws once. A glyph that has only the colour of the text is kept as coverage, for all colours.
- **Drawings** of `npksvg` are replayed into the scene (`svg_scene.npk`) for any size and theme. The scene keeps the outlines of each drawing, with the box around them and their key, from one frame to the next, and forgets them when the drawing hasn't been there for 240 frames: a large diagram costs as many steps as it has shapes, and not as many as it has points.

### 3.8 Pictures (`PORT-RGUI-05`)

`Pictures` keeps every picture in full, multiplied by alpha, with halves of halves that are made when they are needed. The processor gets a copy in the size that is drawn, from the nearest larger half; so does the GPU for small ones, and large ones it samples itself. A picture that turns has edges as sharp as an outline's.

### 3.9 Streams and shaders

- **A stream** (`streams.npk`) shows frames that come one after the other: pixels, or video as `NV12` and `P010` with the matrices of BT.601, BT.709 and BT.2020, both ranges and both places for colour. The scene stays the same; a new frame changes the picture only where the stream is. The GPU gets the planes as they are, and the processor pixels.
- **A widget** has a shader of its own, SPIR-V that `npkshader` made of a `@gui_fragment`, and parameters. It is compiled between frames. Until then, on the processor, and when the device refuses it, a picture stands in for it, which the widget's processor kernel fills.

### 3.10 The two renderers (`PORT-RGUI-07` to `PORT-RGUI-09`)

- **`fb_lowering.npk`** makes a list of `FbPrimCmd`: nearly one for each command, and one for each glyph.
- **`gpu_lowering.npk`** makes a `GpuFrameDesc`. Opaque quads come first, from the front to the back, and hide what is behind them. The rest is sorted into batches: an item goes into the earliest batch of its kind that nothing between draws over. An editor's window with 500 commands and 4,600 glyphs is 8 batches. What has to stay in order does; whether opaque quads come first makes no difference to any bit.
- **`gpu_backend.npk`** has the device: it begins it a step at a time, brings pages, curves, streams and shaders up to date, draws, and says when it is lost. What the GPU can't draw, more than 64 layers or 4,096 batches, it leaves to the processor, frame by frame.

### 3.11 When the driver dies (`PORT-RGUI-10`)

`EGpuLost` in any call makes the same `draw_scene` start over with the processor, for the whole picture, into another buffer of the same surface. The GPU is begun again after a quarter of a second, and the second time after a whole one; after three losses within ten minutes it stays off. A driver that hangs costs its deadline once. A description that `npkrender-gpu` refuses costs that surface the GPU, and nothing else. A Vulkan device that is a program itself is only taken with `OnlyGpu`.

### 3.12 Surfaces (`PORT-RGUI-01`)

`SurfaceDesc` says where pictures go: `Memory`, `Shared` or `Screen`; and for the GPU `Copied`, `XWindow` or `Handed`. Shared memory has three buffers for each surface; `Busy` when all of them are away. A buffer or image has a `turn`, another number whenever the file behind its `slot` is another. When the GPU can't show a window by itself, its pictures go through shared memory. A `Screen` is drawn by the processor alone, with `npkrender-fb`'s DRM/KMS.

### 3.13 What is different from the plan

| Planned | Built | Why |
| :--- | :--- | :--- |
| An R-tree of bounds for batches | Rows of 16 boxes in the lowering, each with a box around all | With a few hundred commands a tree costs more than it saves; the whole lowering takes 0.35 ms for 4,600 glyphs |
| `trait:RenderBackend`, and a supervisor with a trait object | Two structs, and one function that calls either | They have little in common beyond `draw`, and one step that waits is easier to read than a trait of asynchronous calls |
| `trait:SurfaceTransport`, which the library calls | `FrameBuffer` in the answer, and three calls of the host | No call back into the host in the middle of a frame, and nothing to be recorded by a mock |
| Rounded rectangles split into an opaque core and a rim | Opaque quads first; a rounded one's inner rectangle hides what is behind it | The same saving, without two records for one thing |
| Masks from FreeType's rasterizer (`ftgrays`) written anew | The strips of `npkrender-fb`, finer where parts overlap | One rasterizer in the stack, and one that is right where FreeType isn't |
| Encodings of glyphs chosen by size: curves above 18 pixels | Coverage for text that stands still, curves for what turns or grows | Coverage is exact and is made once; curves are 38 decibels from it |
| Bare screens may get images of the GPU | The processor draws them | Nothing without a window system needs more, and a driver's death can't take the console with it |
| `RGBA8` heat maps and PSNR in a module for tests | `picture_diff.npk`, for hosts, too | `npktest-ui` compares windows with it |
| Font instances kept by axis coordinates | The host makes `FontId`s with `npktext-shape`, and the caches go by them | The host lays text out with the same instances |

## 4. Repository Layout & 12-Port Contract (`PORT-RGUI-01..12`)

```
npkrender-scene/
├── LICENSE
├── README.md
├── nitpick.toml
├── docs/
│   └── gallery.png
├── research/
│   ├── NPKRENDER-INTEGRATION-BLUEPRINT.md
│   └── NPKRENDER-SCENE-MASTER-BLUEPRINT.md
├── roadmap/
│   ├── INTEGRATION-LEDGER.md
│   ├── MILESTONES.md
│   └── PHASE0-CHECKLIST.md
├── scripts/
│   ├── build.sh                          # a program at -O0 and -O2
│   ├── ci.sh                             # every gate
│   ├── nikos_gate.py                     # makes IR ready for NIKOS, and judges
│   ├── verify_nikos.sh
│   └── verify_seed.sh
├── src/
│   ├── adapters/
│   │   ├── fb_backend.npk                # npkrender-fb, its buffers and screens
│   │   ├── fb_lowering.npk               # a scene as its commands
│   │   ├── gpu_backend.npk               # npkrender-gpu: begun, fed, drawn with, and lost
│   │   ├── gpu_lowering.npk              # a scene as one description of a frame
│   │   └── lowering.npk                  # what both have in common
│   ├── api/
│   │   ├── frame_stats.npk               # what frames cost, and when blurs are too much
│   │   ├── npkrender_scene_api.npk       # the file to import
│   │   ├── picture_diff.npk              # how far two pictures are apart
│   │   ├── scene_renderer.npk            # surfaces, who draws, and what happens when nobody can
│   │   └── text_line.npk                 # labels
│   ├── assets/
│   │   ├── assets.npk                    # what a frame needs, on its pages
│   │   ├── atlas.npk                     # pages
│   │   ├── ink.npk                       # outlines as coverage
│   │   ├── keys.npk                      # numbers that stand for contents
│   │   ├── pictures.npk
│   │   ├── ramp_spots.npk                # where the colours of gradients lie
│   │   ├── ramps.npk                     # and what they are
│   │   ├── scaling.npk                   # pictures at other sizes, and turned
│   │   ├── shaders.npk
│   │   ├── shape_cache.npk               # outlines that were drawn before
│   │   ├── small_canvas.npk              # small scenes that the caches draw
│   │   ├── spot_table.npk                # what lies where
│   │   ├── streams.npk
│   │   ├── supplies.npk                  # what a frame takes from pages
│   │   └── turned_shadow.npk
│   ├── contracts/
│   │   ├── geometry.npk
│   │   ├── renderer_types.npk            # what a host and the renderer agree on
│   │   └── scene.npk
│   ├── glyph/
│   │   ├── color_glyph.npk
│   │   ├── glyph_cache.npk
│   │   ├── glyph_outline.npk
│   │   └── slug_packer.npk               # curves for the GPU
│   ├── scene/
│   │   ├── composites.npk                # the ways to mix of COLR that no renderer has
│   │   ├── frame_view.npk                # where everything is at a moment
│   │   ├── gradient_shapes.npk
│   │   ├── outline_words.npk
│   │   ├── scene_builder.npk
│   │   ├── scene_changes.npk
│   │   └── svg_scene.npk
│   └── seed/
│       ├── npkrender_glyph_seed.npk
│       ├── npkrender_integration_seed.npk
│       └── npkrender_scene_seed.npk
└── tools/
    └── files.npk                         # files, for programs of the tests
```

| Port | Where | What | Named by |
| :--- | :--- | :--- | :--- |
| **`PORT-RGUI-01`** | `src/contracts/geometry.npk`, `src/contracts/renderer_types.npk` | `PointQ6`, `BoxQ6`, `PixelBox`, `Corners`, `Edges`, `Transform`, `pixel_edge`; `SurfaceId`, `SurfaceDesc`, `SurfaceKind`, `GpuWay`, `FrameBuffer`, `FrameResult`, `FrameEnd` | `npkgui` (the plan's `RectQ26_6`, `SurfaceTransport` and `PresentBuffer`) |
| **`PORT-RGUI-02`** | `src/contracts/scene.npk` | `Scene`, `SceneCmd`, `SceneSlot`, `SlotKind`, `SceneFault`, `Paint`, `Blend`, `PictureId`, `StreamId`, `ShaderId` | `npkgui`, `npktest-ui` (the plan's `SceneIR`, `PaintSpec`, `TimedTransform`) |
| **`PORT-RGUI-03`** | `src/scene/scene_builder.npk`, `src/scene/gradient_shapes.npk`, `src/scene/svg_scene.npk` | `begin_scene`, `end_scene`, `draw_quad`, `draw_shadow`, `draw_glyphs`, `draw_shape`, `draw_picture`, `draw_nine`, `draw_text_line`, `draw_stream`, `draw_widget`, `add_gradient`, `open_clip`, `open_layer`, `open_mask`, `open_slot`, `linear_between`, `draw_svg` | `npkgui`'s painting, `npkdocview`, `npkterm` |
| **`PORT-RGUI-04`** | `src/scene/frame_view.npk`, `src/scene/scene_changes.npk` | `look_at`, `next_change`, `find_changes`, `keep_past` | `PORT-RGUI-08`, `PORT-RGUI-09` |
| **`PORT-RGUI-05`** | `src/assets/assets.npk`, `src/assets/atlas.npk`, `src/assets/pictures.npk` | `Assets`, `AssetLimits`, `supply_frame`, `atlas_place`, `atlas_has`, `read_picture`, `add_picture`, `change_picture`, `drop_picture` | `PORT-RGUI-08..11`, `npkgui` |
| **`PORT-RGUI-06`** | `src/glyph/glyph_cache.npk`, `src/glyph/color_glyph.npk`, `src/glyph/slug_packer.npk`, `src/assets/ink.npk` | `find_glyph`, `find_turned_glyph`, `find_turned_colours`, `draw_color_glyph`, `pack_slug`, `ink_outline`, `ink_cover`, `ink_stripes` | `PORT-RGUI-05` |
| **`PORT-RGUI-07`** | `src/contracts/renderer_types.npk`, `src/api/scene_renderer.npk` | `RendererPolicy`, `RendererKind`, `GpuSetup` (also how many times longer than usual the driver may take before it counts as lost), `GpuState` | `npkgui`, `npktest-ui` |
| **`PORT-RGUI-08`** | `src/adapters/gpu_backend.npk`, `src/adapters/gpu_lowering.npk` | `GpuBackend`, `gpu_start`, `gpu_step`, `gpu_draw`, `sort_for_gpu`, `write_for_gpu` | `PORT-RGUI-10` |
| **`PORT-RGUI-09`** | `src/adapters/fb_backend.npk`, `src/adapters/fb_lowering.npk` | `FbBackend`, `fb_attach`, `fb_draw`, `fb_hand_over`, `lower_to_fb` | `PORT-RGUI-10` |
| **`PORT-RGUI-10`** | `src/api/scene_renderer.npk` | `draw_scene`, `work_ahead` | `npkgui` |
| **`PORT-RGUI-11`** | `src/api/scene_renderer.npk`, `src/assets/streams.npk`, `src/assets/shaders.npk`, `src/api/text_line.npk` | `SceneRenderer`, `scene_renderer`, `use_gpu`, `open_surface`, `close_surface`, `resize_surface`, `surface_size`, `set_host_slot`, `read_surface`, `surface_as_file`, `surface_shown`, `surface_released`, `surface_image`, `end_renderer`, `open_stream`, `show_video`, `show_pixels`, `add_shader`, `shape_line` | `npkgui`, `npkvideo`, `npktest-ui` (the plan's `GuiRenderer`) |
| **`PORT-RGUI-12`** | `src/api/picture_diff.npk`, `src/api/frame_stats.npk` | `PictureDiff`, `compare_pictures`, `heat_map`, `FrameStats`, `FrameTimes` | `npktest-ui` |

Everything that a host needs is in `src/api/npkrender_scene_api.npk`.

## 5. Work Packages (`35`)

What is in parentheses belongs to another package.

| WP | What | Files | Needs | Gates |
| :--- | :--- | :--- | :--- | :--- |
| **`WP-RGUI-01`** | Numbers, the scene as data, surfaces | `nitpick.toml`, `src/contracts/{geometry,scene,renderer_types}.npk`, `src/assets/keys.npk`, `tests/wp01_contracts.{npk,py}` | — | `AT-RGUI-01`, `AT-RGUI-02`, `AT-RGUI-30` |
| **`WP-RGUI-02`** | Building, proofs, seeds, and what tests share | `scripts/{build,ci,verify_nikos,verify_seed}.sh`, `scripts/nikos_gate.py`, `src/seed/npkrender_{glyph,integration,scene}_seed.npk`, `tools/files.npk`, `tests/{suite,assets,device,script,nikos_gate,npkc_prepared}.py`, `tests/{batch,words,veil,player}.npk`, `tests/nikos_unproven.json` | — | `AT-RGUI-03`, `AT-RGUI-17` |
| **`WP-RGUI-03`** | Making a scene | `src/scene/{scene_builder,outline_words,gradient_shapes}.npk`, `tests/wp03_wild.py` | `WP-RGUI-01` | `AT-RGUI-04`, `AT-RGUI-05` |
| **`WP-RGUI-04`** | Where everything is at a moment | `src/scene/frame_view.npk` | `WP-RGUI-03` | `AT-RGUI-05`, `AT-RGUI-06` |
| **`WP-RGUI-05`** | What has changed | `src/scene/scene_changes.npk` | `WP-RGUI-04` | `AT-RGUI-05` |
| **`WP-RGUI-06`** | Pages, and what lies where | `src/assets/{atlas,spot_table,supplies,ramps,ramp_spots}.npk` | `WP-RGUI-01` | `AT-RGUI-07`, `AT-RGUI-08` |
| **`WP-RGUI-07`** | What a frame needs | `src/assets/{assets,ink,shape_cache}.npk` | `WP-RGUI-06`, `WP-RGUI-36` | `AT-RGUI-08`, `AT-RGUI-09` |
| **`WP-RGUI-08`** | Drawings of `npksvg` | `src/scene/svg_scene.npk`, `tests/wp08_drawings.py` | `WP-RGUI-03` | `AT-RGUI-09` |
| **`WP-RGUI-09`** | A scene for the GPU | `src/adapters/{lowering,gpu_lowering}.npk` | `WP-RGUI-04` | `AT-RGUI-06`, `AT-RGUI-10`, `AT-RGUI-11` |
| **`WP-RGUI-10`** | The GPU, and what it shows without a copy | `src/adapters/gpu_backend.npk`, `tests/wp13_windows.py` | `WP-RGUI-09` | `AT-RGUI-11`, `AT-RGUI-12` |
| **`WP-RGUI-11`** | A scene for the processor, and the model that both are compared with | `src/adapters/fb_lowering.npk`, `tests/{sketch,some,wp11_processor}.py` | `WP-RGUI-04` | `AT-RGUI-13` |
| **`WP-RGUI-12`** | The processor, shared memory and screens | `src/adapters/fb_backend.npk`, `tests/wp12_surfaces.py` | `WP-RGUI-11` | `AT-RGUI-12`, `AT-RGUI-14`, `AT-RGUI-29` |
| **`WP-RGUI-13`** | Who draws, and what happens when nobody can | `src/api/scene_renderer.npk` | `WP-RGUI-10`, `WP-RGUI-12` | `AT-RGUI-15`, `AT-RGUI-16` |
| **`WP-RGUI-15`** | Pictures next to each other, and as files | `src/api/picture_diff.npk`, `tests/wp15_pictures.py` | `WP-RGUI-01` | `AT-RGUI-18` |
| **`WP-RGUI-16`** | What frames cost | `src/api/frame_stats.npk` | `WP-RGUI-01` | `AT-RGUI-19` |
| **`WP-RGUI-17`** | The file to import, labels, and frames that take no memory | `src/api/{npkrender_scene_api,text_line}.npk`, `tests/wp17_steady.py` | `WP-RGUI-13` | `AT-RGUI-19`, `AT-RGUI-29` |
| **`WP-RGUI-18`** | Streams | `src/assets/streams.npk`, `tests/wp18_streams.py` | `WP-RGUI-19` | `AT-RGUI-31` |
| **`WP-RGUI-19`** | Pictures | `src/assets/{pictures,scaling}.npk` | `WP-RGUI-06` | `AT-RGUI-07`, `AT-RGUI-09` |
| **`WP-RGUI-20`** | Both renderers next to a model, and to each other | `tests/{wp20_gpu,gallery,wp25_gallery}.py`, `tests/gallery.json`, `docs/gallery.png` | `WP-RGUI-13` | `AT-RGUI-18`, `AT-RGUI-20` |
| **`WP-RGUI-21`** | Drivers that die | `tests/wp21_failover.py` | `WP-RGUI-13` | `AT-RGUI-15`, `AT-RGUI-16`, `AT-RGUI-21` |
| **`WP-RGUI-22`** | Machines without a GPU | (`tests/wp21_failover.py`) | `WP-RGUI-13` | `AT-RGUI-15` |
| **`WP-RGUI-23`** | One frame after another | `tests/wp23_frames.py` | `WP-RGUI-05` | `AT-RGUI-05`, `AT-RGUI-14`, `AT-RGUI-22` |
| **`WP-RGUI-24`** | More than there is room for | `tests/wp24_pages.py` | `WP-RGUI-07` | `AT-RGUI-07`, `AT-RGUI-08` |
| **`WP-RGUI-25`** | Windows that one can see through | (`tests/wp12_surfaces.py`) | `WP-RGUI-12` | `AT-RGUI-32` |
| **`WP-RGUI-26`** | An editor's window, and what it costs | `tests/bench.npk`, `tests/wp26_bench.py` | `WP-RGUI-13` | `AT-RGUI-06`, `AT-RGUI-22` |
| **`WP-RGUI-27`** | Where it stands | `roadmap/MILESTONES.md`, `tests/check_npkrender_scene_plan.py` | all | `AT-RGUI-01..33` |
| **`WP-RGUI-28`** | The README | `README.md`, `tests/wp28_readme.py` | all | `AT-RGUI-22` |
| **`WP-RGUI-29`** | Outlines of glyphs | `src/glyph/glyph_outline.npk` | `WP-RGUI-01` | `AT-RGUI-23` |
| **`WP-RGUI-30`** | Their coverage, next to the exact one | `tests/{wp30_glyphs,fonts,some_text}.py` | `WP-RGUI-29` | `AT-RGUI-23` |
| **`WP-RGUI-31`** | Stripes | (`src/assets/ink.npk`) | `WP-RGUI-30` | `AT-RGUI-24` |
| **`WP-RGUI-32`** | Glyphs with colours | `src/glyph/color_glyph.npk`, `src/scene/composites.npk`, `tests/{wp32_colours,by_cairo}.py` | `WP-RGUI-29` | `AT-RGUI-25` |
| **`WP-RGUI-33`** | Glyphs that are pictures, and small scenes for caches | `src/assets/{small_canvas,turned_shadow}.npk` | `WP-RGUI-32` | `AT-RGUI-25`, `AT-RGUI-26` |
| **`WP-RGUI-34`** | Curves for the GPU | `src/glyph/slug_packer.npk` | `WP-RGUI-29` | `AT-RGUI-27` |
| **`WP-RGUI-36`** | Glyphs that were drawn before | `src/glyph/glyph_cache.npk` | `WP-RGUI-30`, `WP-RGUI-32` | `AT-RGUI-08`, `AT-RGUI-28` |
| **`WP-RGUI-37`** | Shaders of widgets | `src/assets/shaders.npk` | `WP-RGUI-10` | `AT-RGUI-33` |

## 6. Acceptance Gates (`AT-RGUI-01..33`)

1. **`AT-RGUI-01` (No Pointers)**: Everything compiles with `npkc --extra-picky=no-wildx`; no struct of `src/contracts` has a pointer, and nothing under `src` works with floating point.
2. **`AT-RGUI-02` (No Seams)**: At every scale from a quarter to 16, places that are the same before are the same after, the nearest edge of a pixel. Boxes that touch leave no gap and share no pixel, in numbers and as they are drawn.
3. **`AT-RGUI-03` (Proofs)**: NIKOS finds places, matrices and their way back, outlines of any words and pictures after any matrix `SAFE` for any numbers, and the three seeds for theirs.
4. **`AT-RGUI-04` (Clips on the Way In)**: Nested clips are one box, and what is outside of it makes no command.
5. **`AT-RGUI-05` (Only What Has Changed)**: Frames in random sequences, drawn in part, are byte for byte what drawing everything gives, on both renderers. Slots move things without the scene being made again. Numbers of any size draw something or nothing.
6. **`AT-RGUI-06` (Batches)**: An editor's window at 2560 x 1440 is at most 8 batches, and no order that shows is changed.
7. **`AT-RGUI-07` (Nothing Is Lost with a Renderer)**: After the end of a driver every font and picture is there without a file being read again.
8. **`AT-RGUI-08` (Room on the Pages)**: 6,000 different glyphs in one frame are all there, on both renderers; with room for four pages every frame that fits is right, and one that doesn't does no harm.
9. **`AT-RGUI-09` (Any Size, Any Colour)**: Drawings are at least 42 decibels from what resvg makes at 8 times the size, or no farther than resvg itself; another colour makes nothing anew; and text that grows makes nothing anew on the GPU.
10. **`AT-RGUI-10` (Descriptions)**: What the GPU is told is the same at `-O0` and `-O2`, `npkrender-gpu` refuses none of it, and Khronos' validation layer is silent.
11. **`AT-RGUI-11` (Opaque First)**: Whether opaque quads come first makes no difference to any byte.
12. **`AT-RGUI-12` (Every End Has a Name)**: Whatever a renderer can answer or fail with is a `FrameEnd`, or the other renderer draws. A window that goes is `Gone`; one that the GPU can't show goes through shared memory.
13. **`AT-RGUI-13` (The Processor)**: Random scenes are within 6 of 255 of a model in floating point, but for 1 in 10,000 pixels, and the same at `-O0` and `-O2`.
14. **`AT-RGUI-14` (Small Things Cost Little)**: A caret that blinks costs its own tile.
15. **`AT-RGUI-15` (Without a GPU)**: Without a driver, with one that isn't one, and without a device everything is drawn by the processor, and nothing fails. The first frame waits for nothing.
16. **`AT-RGUI-16` (Three Losses)**: After three losses in ten minutes the GPU isn't begun again.
17. **`AT-RGUI-17` (Who Imports What)**: Nothing imports `npkvulkan`. Only `src/adapters/gpu_*.npk` and the renderer import `npkrender-gpu`; `src/contracts` and `src/scene` import no renderer.
18. **`AT-RGUI-18` (Captures)**: A surface as PNG or QOI is the same picture when it is read; distances in decibels are right to a hundredth, and maps are bright where pictures differ.
19. **`AT-RGUI-19` (No Memory in a Steady Frame)**: Frames of an editor take no blocks of memory but those of asynchronous calls: one on the processor.
20. **`AT-RGUI-20` (Both the Same)**: Random scenes on the GPU are within 13 of 255 of the model but for single pixels. Of the 16 reference scenes, those without text are at least 55 decibels apart on both renderers, and the others 42.
21. **`AT-RGUI-21` (In the Same Call)**: A driver that dies, stops or lies, before a frame or in it: the same call shows the whole frame.
22. **`AT-RGUI-22` (Time)**: At 2560 x 1440 with 4,600 glyphs: what the program does for the GPU takes at most 0.7 of the time that copying a frame takes, typing on the processor 1.2 of it, and everything 12.
23. **`AT-RGUI-23` (Coverage)**: 5,000 glyphs from 4 to 144 pixels are within 8 of 255 of their exact coverage but for 1 in 10,000 pixels, also where strokes cross. No floating point.
24. **`AT-RGUI-24` (Stripes)**: They are the filter of the exact thirds.
25. **`AT-RGUI-25` (Colours)**: Glyphs of COLR 0 and 1 and of SVG are what cairo makes of them, but for what cairo does otherwise than the specification; paint in circles ends.
26. **`AT-RGUI-26` (Pictures as Glyphs)**: `CBDT` and `sbix` stand where they belong, to half a pixel.
27. **`AT-RGUI-27` (Curves)**: Text drawn from its curves is at least 34 decibels from exact coverage at every size, and 38 for most.
28. **`AT-RGUI-28` (Weight)**: Dark text on light ground and light text on dark have the same weight.
29. **`AT-RGUI-29` (Many Surfaces)**: Two windows and two menus have one driver and one set of glyphs, all go on without it, and 1,000 changes of size leave no file behind.
30. **`AT-RGUI-30` (No Protocol)**: Nothing here opens a socket or names a request of Wayland or X11.
31. **`AT-RGUI-31` (Streams)**: Pixels and video in 48 forms are within 3 of 255 of their formulas on both renderers, and still shown in the frame in which the driver dies.
32. **`AT-RGUI-32` (See-Through)**: A surface that can be seen through keeps its alpha, and one that can't has none.
33. **`AT-RGUI-33` (Shaders)**: A widget is drawn by its shader when the device has it, and by the picture that stands in for it before, after, on the processor, and when the shader is refused.

## 7. The Seeds

`src/seed` has the three programs that pinned down the arithmetic of the plan before anything was built. They compile with `npkc --extra-picky=no-wildx`, end with 0 at `-O0` and `-O2`, and NIKOS finds them `SAFE` for the numbers in them: `npkrender_scene_seed.npk` (`182` checks), `npkrender_integration_seed.npk` (`58`) and `npkrender_glyph_seed.npk` (`124`). `scripts/verify_seed.sh` runs them. What they state is stated by the library and its tests now; they stay as they were.
