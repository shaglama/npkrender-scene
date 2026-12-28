Model: Neon
Date: 2026-12-27
Project: `npkrender-scene` (The Scene Layer of the Nitpick Rendering Stack: Backend-Neutral `SceneIR`, Batching, Asset and Glyph Caches, Lowering to `npkrender-gpu` and `npkrender-fb`, and Live GPU-to-CPU Failover)
Target Repository: `https://github.com/shaglama/npkrender-scene` (initial commit `c3dab1eb6b59f70cea3b9003b92f18dfb9e5fe73`, `Apache-2.0`)
Renderers Underneath: `npkrender-gpu` (the GPU renderer; its first device is Vulkan through `npkvulkan`, `8c9b515`), `npkrender-fb` (`c6fadab`, the zero-C SIMD software and direct-scanout renderer). Other GPU APIs are later devices of `npkrender-gpu`, not backends of this library
Foundation Dependencies: `npkimg` (`91ed846`), `npktext-shape` (`c7bd6c3`), `npkcompress` (`e934f11`), `npksvg` (`2afffbb`; compiles OpenType `SVG ` glyph documents for the colour-glyph compositor)
Mandate: `safety > correctness > performance > all else` (`100% --extra-picky=no-wildx`, pointer-free flat `SceneIR`, R-tree `BoundsTree` batching, Slug 2026 / `hb-gpu` GPU curves + `ftgrays` SIMD CPU parity, `< 1`-frame live `GPU -> Framebuffer` hot failover, Z3/`npkprove` + NIKOS `SAFE`)
Scope: `35` Work Packages (`WP-RGUI-01..37`; `WP-RGUI-14` and `WP-RGUI-35` moved to `npkrender-gpu`), `12` Ports, `33` Acceptance Gates in this blueprint; the integration blueprint beside it adds `20` / `10` / `20`.

# `npkrender-scene` Master Architecture & Parallel Implementation Blueprint

Name: this repository was `npkrender-gui` until 2026-12-27. It was renamed because the old name was confused with `npkgui`, the toolkit, and because it draws nothing itself: it is the scene layer over the two renderers, `npkrender-gpu` and `npkrender-fb`. Identifiers keep the `RGUI` prefix (`WP-RGUI-NN`, `PORT-RGUI-NN`, `AT-RGUI-NN`), because ids are never renumbered. The package name is `npkrender_scene` and the main seed is `src/seed/npkrender_scene_seed.npk`.

## 1. Executive Mandate & Architectural Role

**`shaglama/npkrender-scene`** (`NPKRender-Scene -- Scene Rendering Library in Nitpick`, initial commit `c3dab1eb6b59f70cea3b9003b92f18dfb9e5fe73`, `Apache-2.0`) is the **scene layer** of the rendering stack. It sits between the widget toolkit (**`npkgui`**) and the two renderers, and it is the only repository that knows both of them. It draws no pixel itself and holds no shader and no Vulkan call. (The name is historical: the repository that draws on a GPU is `npkrender-gpu`, the twin of `npkrender-fb`, and this one is the layer over the pair.)

1. **The GPU renderer, `npkrender-gpu` (`shaglama/npkrender-gpu`)**: draws the instance records this library lowers its `BatchPlan` to (`WP-RGUI-09`): front-to-back depth-culled opaque interiors, instanced SDF rounded quads and borders, Raph Levien `erf7` analytical shadows, **Slug 2026 / HarfBuzz `hb-gpu`-class** quadratic Bézier and `COLRv1` glyph shaders (`RGBA16I` curve texels + `RG16UI` band tables), and dual-Kawase backdrop blurs. Its first device is Vulkan 1.4/1.3 through `npkvulkan`'s supervised driver process. The shaders, the pipelines and the pass graph are that repository's.
2. **The CPU renderer, `npkrender-fb` (`shaglama/npkrender-fb`)**: draws the `FbPrimCmd` list this library lowers the **same `SceneIR`** to (`WP-RGUI-11`), in `16 x 16` L1-cached SIMD tile bins with `buffer_age` (`1..3`) dirty-rect damage tracking, `ftgrays`-class `Q26.6` analytical / 5-tap FIR LCD glyph pages, `Q16.16` `ERF_LUT` analytical shadows, and zero-C scanout over Wayland `wl_shm`, X11 `MIT-SHM`, Linux DRM/KMS (`/dev/dri/cardN`), `/dev/fb0`, or headless CI buffers.
3. **Other GPU APIs change nothing here.** A Metal, Direct3D 12, OpenGL or WebGPU device is a second device inside `npkrender-gpu` (its section 3.10) and reaches this library and `npkgui` through the same `GpuBackend`. `trait:RenderBackend` (`PORT-RGUI-07`) therefore has two implementations, `GpuBackend` and `FramebufferBackend`, and the recording mock the tests use.
4. **Live GPU-to-CPU failover (`GPU -> Framebuffer`)**: `npkvulkan` isolates vendor C/C++ Vulkan drivers in a supervised `NPKDRV03` child process (`D-149`), so a vendor ICD crash, a GPU hang past its deadline, a device loss or a malformed reply never kills the application. `npkrender-gpu` reports each of them as one value, `EGpuLost`, with a `GpuFaultReport` that names the class (`npkvulkan`'s `EDriverFault`, `EDriverDeadline`, `EDriverProtocol`, `EVkDeviceLost` or `EVkContextLost`), and decides nothing; a device that cannot be used at all is `EGpuUnsupported`. This library holds the authoritative CPU-side **`RetainedScene`** and generation-counted **`AssetLedger`**, increments `backend_epoch`, switches every surface to **`npkrender-fb`**, and replays `RetainedScene` with full-viewport damage inside the same call, so `npkforge` or any `npkgui` application keeps running without losing a keystroke, and no in-process software Vulkan (SwiftShader, `lavapipe`) is ever needed as a fallback.

---

## 2. 2025–2026 Industry Synthesis & Five Core Design Wins

`npkrender-scene` synthesizes the five decisive 2025–2026 breakthroughs from **Zed `gpui` (standalone Dec 2026)**, **Linebender `Vello` (`vello_gpu` + `vello_cpu` Sparse Strips, Oct–Dec 2026)**, **Slug / HarfBuzz `hb-gpu` (public domain Mar 2026)**, **Flutter `Impeller`**, and **Iced (`iced_renderer` fallback compositor)**:

| 2025–2026 Industry Lesson | Empirical Evidence | How `npkrender-scene` Implements It |
| :--- | :--- | :--- |
| **1. Hybrid CPU Prep + Standard Vertex/Fragment Beats Compute-Only UI** | Linebender moved compute-only Vello (`0.8.0`) to `vello_research` in Oct 2026 (`vello_gpu` + `vello_cpu` Sparse Strips won) due to mobile Adreno/Mali workgroup bugs and transient buffer exhaustion ([vello_cpu](https://lib.rs/crates/vello_cpu)). | `npkrender-scene` pre-bins and sorts on the CPU, then hands instanced batches to `npkrender-gpu` (vertex and fragment pipelines only, no compute) and `16 x 16` SIMD tiles to `npkrender-fb`. |
| **2. R-Tree `BoundsTree` + Opaque Rounded-Rect Core Splitting** | Zed `gpui`'s Nov 2026 PR stack (`#66806–#67223`) cut draw batches `20 -> 4` via primitive-aware R-tree ordering and cut GPU time **47–70%** by splitting opaque rounded rects into a depth-writing interior `OpaqueRect` + thin AA border ring ([Zed Nov 2026](https://zed.dev/blog/this-month-in-gpui-2026-11)). | `compute_opaque_rrect_core_q6` automatically splits any `alpha == 255` `RoundedQuad` with a solid opaque fill (never a gradient or a translucent stop) and wider than `2 * (max(r_max, widest border) + 1px)` into a front-to-back depth/occlusion-culling `OpaqueRect` plus an AA ring! |
| **3. Public-Domain Slug 2026 / `hb-gpu` On-GPU Curves + Epoch-Pinned CPU Atlas** | US Patent `10,373,352` was dedicated to the public on March 17, 2026: its owner states that a terminal disclaimer (USPTO form SB/43) was filed for the rest of the term, and published the reference shaders under the MIT licence at `github.com/EricLengyel/Slug` ([author's post](https://terathon.com/blog/decade-slug.html), [Hackaday](https://hackaday.com/2026/03/20/slug-algorithm-for-on-gpu-rendering-of-fonts-with-bezier-curves-now-in-public-domain/)). Before the Slug tier ships, `WP-RGUI-34` records the disclaimer as it appears in the USPTO file for the patent, since the post is the owner's statement and not the record; HarfBuzz `14.x` `hb-gpu` proved resolution-independent zoom/transform text (`Draw` + `Paint` with runtime `fg_color` uniform) while Zed cut vector path time `19.7 ms -> 3.8 ms`. | `npkrender-scene` negotiates `GlyphEncoding` via `BackendCaps`: `npkrender-gpu` draws **Slug 2026** curve/band blobs for scalable vector glyphs & paths (plus cached `R8Unorm`/LCD pages for small sizes), while `npkrender-fb` uses epoch-pinned (`slot_epoch + 1 < curr_epoch`) `ftgrays` + `COLRv1` atlas pages. |
| **4. Seam-Free Fractional HiDPI Edge Snapping (`scale_120`)** | Wayland `wp_fractional_scale_v1` (`scale / 120`, e.g., `150 = 1.25x`, `180 = 1.5x`) causes 1-pixel seams and blurry borders when logical positions and widths are rounded independently ([Fractional Scale v1](https://wayland.app/protocols/fractional-scale-v1)). | `snap_physical_span_120` maps logical `Q26.6` `[pos, pos + len]` to physical edges `start_px = round(pos * scale_120 / 7680)` and `end_px = round((pos + len) * scale_120 / 7680)`—guaranteeing `tile_a.end_px == tile_b.start_px` identically! |
| **5. Time-Parameterized Transforms (`TimedTransform`)** | Rebuilding the scene every frame to animate `200` SVGs burned 21% CPU in `gpui` until `TimedTransformation` dropped it to 6% ([Zed Nov 2026](https://zed.dev/blog/this-month-in-gpui-2026-11)). | `SceneIR` supports `TimedTransformId` slots evaluated at submit time (`t_ns`), letting animated spinners, carets, and smooth-scroll offsets update in `O(1)` without rebuilding `SceneIR`! |

---

## 3. Unified `SceneIR` & Authoritative `AssetLedger` Specification

### 3.1 Pointer-Free Flat `SceneIR` (`PORT-RGUI-02`)

Every frame built by `npkgui` (or standalone callers) encodes into a flat, contiguous, pointer-free `SceneIR` arena (`SceneCmd[]` + `GradientStop[]` + `GlyphInstance[]` + `PathSegQ6[]`), completely decoupled from backend handles:

1. **`OpaqueRect`** (`bounds_q6`, `color_srgb_premul`, `z_order`): Solid `alpha == 255` rectangle (including extracted interiors of opaque `RoundedQuad`s). Drawn **front-to-back** with a `GREATER_OR_EQUAL` depth write on `npkrender-gpu` and `16 x 16` tile occlusion cutoff on `npkrender-fb`.
2. **`RoundedQuad`** (`bounds_q6`, `radii_q6[4]`, `border_widths_q6[4]`, `fill_paint`, `border_color`, `aa_ring_only: bool`): Analytical per-corner SDF quad/border with solid, linear, radial, or conic gradient fill. A gradient `PaintSpec` carries its stops, an extend mode (`Pad`, `Repeat`, `Reflect`), an affine map from pixel space to gradient space and, for a radial gradient, a focal point and focal radius (the two-circle form `COLRv1` and SVG use; an ellipse is a circle under the affine). Both renderers take a gradient's colours from one `1,024`-entry ramp built by the lowering passes (`WP-RGUI-09`, `WP-RGUI-11`); the rule is a row of the parity matrix in the integration blueprint.
3. **`BoxShadow`** (`box_bounds_q6`, `radii_q6[4]`, `offset_q6[2]`, `spread_q6`, `blur_sigma_q6`, `color_premul`, `inset: bool`): Closed-form Raph Levien `erf7` / `ERF_LUT` shadow—mathematically matched across SPIR-V and SIMD CPU.
4. **`UnderlineDeco`** (`origin_q6`, `width_q6`, `thickness_q6`, `style: Solid | Dashed | Dotted | WavyDiagnostic`, `color_premul`): Dedicated crisp pixel-snapped underline & `npkforge` compiler/NIKOS diagnostic wave primitive.
5. **`GlyphRunCmd`** (`font_id`, `glyph_slice_off`, `glyph_count`, `ppem_q6`, `fg_color_premul`, `transform_slot`, `subpixel_lcd: bool`, `synth_flags`): References shaped `(glyph_id, x_q6, y_q6, palette_idx)` instances from `npktext-shape`. Supports runtime dark/light theme `fg_color_premul` substitution for `0xFFFF` `COLRv0`/`v1` foreground glyphs without re-encoding. `font_id` is the font *instance*: an id interned per `(RenderFontId, normalized F2Dot14 variation coordinates)` by the glyph cache (section 3.3), so two instances of one variable font never share cached glyphs. `synth_flags` carries synthetic bold and oblique, which change the outline and are therefore part of the cache key. The caller sets `subpixel_lcd` only when the run sits on a known opaque solid background outside any `PushLayer` with `opacity_u8 < 255`; the scene builder clears it otherwise, because LCD coverage cannot be composited through a translucent layer.
6. **`VectorPathCmd`** (`seg_slice_off`, `seg_count`, `fill_rule: NonZero | EvenOdd`, `stroke_style`, `paint`): Lowered to Slug 2026 curve and band blobs (or to coverage in an `R8Unorm` page) for `npkrender-gpu` and to `4xN` sparse strips for `npkrender-fb`.
7. **`ImageQuad`** (`image_id`, `dst_bounds_q6`, `uv_rect_q16`, `radii_q6[4]`, `filter: Nearest | Bilinear | Mitchell`, `tint_premul`): Renders decoded `npkimg` textures/icons/9-slices with optional rounded-corner SDF clipping. `Mitchell` is applied once by `AssetLedger` on the CPU (`PORT-IMG-11`) for both renderers; a draw that scales at draw time uses `Nearest` or `Bilinear`.
8. **`PushClip` / `PopClip` & `PushLayer` / `PopLayer`**: Pre-intersected axis-aligned `RectPx` scissor stack (computed on CPU during `SceneIR` finalize so backends never rely on non-portable hardware `gl_ClipDistance`!) plus optional rounded/path alpha mask, layer `opacity_u8`, Porter-Duff blend mode, and `BackdropBlur(sigma_q6)`. A mask is coverage (`Alpha`). A luminance mask (SVG `mask-type: luminance`) is not in the first release: `npksvg`'s emitter is told so through `SvgSinkCaps`, writes an alpha mask in its place and reports the frame as degraded. One rounded-rectangle clip reaches `npkrender-gpu` as a term of the batch; any other non-rectangular clip becomes a masked layer whose coverage is rasterized here with `npkrender-fb`'s strip rasterizer (`PORT-FB-07`), so a clipped edge is the same on both renderers.
9. **`TimedTransform`** (`slot_id`, `kind: Translate | RotateOrigin | OpacityPulse | Slot`, `period_ns`, `phase_ns`, `amp_q6`): Evaluated at `render_frame(now_ns)` without mutating `SceneIR`. The first three kinds are periodic functions of time (spinners, caret blink). `Slot` is not periodic: its translation and opacity are whatever the caller last stored with `renderer_set_transform_slot(slot_id, dx_q6, dy_q6, opacity_u8)`. Scroll offsets, spring animations and drag positions use `Slot`, so scrolling a pane stores one value per frame and rebuilds only the rows that become visible, never the retained scene of the pane.
10. **`ExternalSurface`** (`ext_surface_id`, `dst_bounds_q6`, `opaque: bool`): Compositing hook for `npkvideo` frames and other externally produced images. Section 3.5 gives the producer's side.
11. **`CustomShader`** (`shader_id`, `dst_bounds_q6`, `param_off`, `param_len`, `fallback_page`, `fallback_src`): A quad drawn by an application's `@gui_fragment` shader (`npkshader`). The parameter block is copied into the scene's parameter arena, so the command holds no pointer. On `GpuBackend`, when the shader's pipeline is ready, the command lowers to a `GpuCustomQuad`. Otherwise, and always on `FramebufferBackend`, it lowers to a `1:1` blit of the fallback: a `Bgra8Premul` page the caller fills with the CPU kernel `npkshaderc` generated from the same source. `renderer_custom_shader_create(bundle)` registers a bundle (the ledger keeps its bytes, and the pipeline is created outside any frame and again after every `backend_epoch` change), and `renderer_custom_shader_ready(id)` tells the caller whether it must fill the page for the frame it is building. The caller fills the page once when the shader is created and in every frame for which `ready` is false, so the frame in which a failover happens shows the page's last contents and the next frame is exact.

**When an opaque core may be split off (item 1).** A depth-written `OpaqueRect` hides everything behind it, so `SceneBuilder` extracts one only when all of the following hold for the command; otherwise the quad is drawn whole in the translucent pass:
- every enclosing `PushLayer` has `opacity_u8 == 255`, blend mode `SrcOver` and no alpha mask, and the command is not itself inside a layer that is the source of a `BackdropBlur`;
- every enclosing clip is an axis-aligned rectangle (a rounded or path clip would cut the core);
- the bound `transform_slot`, if any, is `Translate` or `Slot` with opacity `255` (a rotation or an opacity animation makes the core non-rectangular or translucent);
- the fill is one opaque colour.
The core is clipped to the pre-intersected scissor before it is emitted. Layers render to their own target with their own depth range, so a core inside a layer never occludes content outside it.

**Surfaces.** One `GuiRenderer` owns one driver process, one `AssetLedger` and one glyph cache, and renders any number of surfaces: the main window, each `xdg_popup` (menus, tooltips, completion lists) and each additional top-level window is a `RenderSurfaceId` with its own retained scene, size, scale and transport. A second window must never start a second `npkvk_drv`.

**Node ids.** Every `SceneCmd` carries a `node_id: uint32` (`0` when the caller has none), in which the toolkit stores the widget node that emitted the command. The renderers ignore it. `renderer_scene_view(surface)` gives read-only access to the retained commands of a surface in paint order, with each command's node id, bounds, clip and alpha: this is what `npktest-ui`'s focus and contrast audits read to tell which widget painted over which.

### 3.2 Live `GPU -> Framebuffer` Hot-Failover Protocol (`PORT-RGUI-10`)

```
[npkgui SceneBuilder] ---> RetainedScene (CPU Arena) + AssetLedger (Fonts, Outlines, Decoded Images)
                                      │
                           BackendSupervisor (Epoch E)
                      ┌───────────────┴───────────────┐
         (Primary: Epoch 1)                 (Instant Failover: Epoch 2)
    [GpuBackend (npkrender-gpu)]      ──X──>  [FramebufferBackend (npkrender-fb)]
    Vulkan in npkvulkan's NPKDRV03    Lost    In-process zero-C SIMD 16x16 tiles
    child process (EGpuLost)                  (wl_shm / MIT-SHM / DRM dumb / fbdev)
```

1. **Authoritative CPU `AssetLedger`**: Whenever `npkgui` registers an image (`npkimg` `ImageBuffer` or compressed bytes) or font (`npktext-shape` `FontRef`), `npkrender-scene` assigns a backend-independent generation-counted `RenderImageId` / `RenderFontId` in `AssetLedger`, tracking `uploaded_backend_epoch: int64` per asset.
2. **Fault Interception & Atomic Swap**: If a call into `GpuBackend` returns `RenderErr.BackendLost` (`npkrender-gpu`'s `EGpuLost`; its `GpuFaultReport` goes into the `FailoverEvent`):
   - `BackendSupervisor` shuts the lost renderer down (`gpu_shutdown`, which reaps the driver process), increments `backend_epoch` (`E -> E + 1`), increments `gpu_fault_count`, and transitions `active_backend = BACKEND_FRAMEBUFFER` (tripping `circuit_locked_fb = true` permanently for the session once `gpu_fault_count >= 3`). While the breaker is open but not locked, the cooldown probe may bring a new GPU renderer up (item 3) and switch back to `GpuBackend`; that switch increments `backend_epoch` as well, because a new driver process holds none of the ledger's assets.
   - `FramebufferBackend` attaches to the surface's shared-memory / KMS scanout transport (`wl_shm` on Wayland, `MIT-SHM` on X11, dumb-buffer KMS on TTY, or `HeadlessTarget`).
   - Any `AssetLedger` entry referenced by `RetainedScene` whose `uploaded_backend_epoch != E + 1` is written into `npkrender-fb`'s pages on demand (`fb_page_create`, `fb_page_write_rect`), `force_full_damage = true` marks the entire viewport dirty for frame `E + 1`, and `FramebufferBackend::render_frame` completes presentation **within the very same `render_frame` call**.
   - A frame description that `npkrender-gpu` refuses (`EGpuRefused`) is a bug in this library's lowering, not a device fault. It is handled like a loss, so that the user still gets the frame: the renderer is shut down, the frame is redrawn by `FramebufferBackend` in the same call, and the event is recorded with the refusal's reason and counted by the same breaker, since a lowering bug that recurs would otherwise fail every frame. `EGpuOutOfMemory` on a page or image write makes the glyph cache or the ledger evict and retry once; a second failure is a loss.
3. **Cold start on the framebuffer, stepwise bring-up.** Spawning the driver, creating a device and compiling the pipelines takes from tens of milliseconds with a warm pipeline cache to seconds without one. Under `AutoPreferGpu` the supervisor therefore renders the first frames on `FramebufferBackend` at once. After the first frame has been presented it calls `gpu_init_begin`, and then one `gpu_init_step` between frames, never inside one, until the renderer is ready. Each step is one bounded piece of work in the driver process, and the longest (one device creation, one pipeline compile) is measured and reported in `FrameStats`. Before promoting, the supervisor also writes the pages the retained scenes use, at most `GuiLimits.preload_bytes_per_frame` (default `4 MiB`) per frame. It then promotes between two frames, which is the same epoch-bumping switch as the cooldown probe. First paint never waits for a GPU, and no frame waits for the whole bring-up. The supervisor stays on the framebuffer when bring-up fails with `EGpuUnsupported`, and also, under `AutoPreferGpu`, when `GpuCaps.is_software` or `GpuCaps.present_is_copy` is set: a software Vulkan device in a second process, or a present path that copies through the X server, is slower than the in-process renderer. `ForceGpu` overrides both, which is how the tests run on `lavapipe`.
4. **What a frame call returns.** `renderer_render_frame` returns a `RenderOutcome`: `Presented`, or `Skipped` with the reason the active renderer gave (`npkrender-gpu`: `NoFreeImage`, `TimedOut`, `Occluded`, `NeedsResize`, `SurfaceLost`; `npkrender-fb`: `FlipPending`, `NoFreeSlot`, `Disconnected`, `Paused`). A skipped frame is not a fault and changes no epoch. Its damage is carried into the next frame. `NeedsResize` and `SurfaceLost` make the supervisor recreate the target before the next frame; `Paused` (a VT switch) stops rendering until the host reports resume; `Disconnected` is reported to the host, which owns the output.
5. **Policy this library owns for the renderers.** Neither renderer changes its own behaviour.
   - **`ScrollRect`.** When a pane scrolls by whole pixels through a `Slot` and nothing else inside it changed, `FramebufferBackend` opens the frame with `ScrollRect { rect, dx, dy }`. The damage it adds is the strips the move exposed and, for every overlay drawn inside the pane that does not move with it (a sticky header, a scrollbar thumb, a caret) with rectangle `R_o`, both `R_o` and `R_o` moved by `(dx, dy)`: the shifted copy of the overlay has to be repainted as well as its place. `GpuBackend` has no such command; it redraws the pane with the new slot value.
   - **Quality.** The supervisor lowers `FbQuality` to `NoBlur`, then `NoBlurNoShadow`, when the mean of `raster_ns + present_ns` over the last `30` frames exceeds the frame interval, and raises it one step after `120` frames under half the interval. `GpuQuality` follows the same rule with its one step, `NoBlur`.

### 3.3 Who presents: `SurfaceTransport` (`PORT-RGUI-01`)

This library never talks to a display server. `npkgui`'s host owns the Wayland or X11 connection (or the KMS device), and a package in this tier cannot import it. The seam is a trait the host implements and hands to `renderer_create_surface`:

- `transport_caps()` returns `TransportCaps`: whether shared-memory buffers, DMA-BUF buffers and explicit sync are accepted, the DMA-BUF `(format, modifier)` pairs and the main device the compositor advertised (`zwp_linux_dmabuf_v1` feedback), the X11 window id, display name and authority cookie when the window is an X11 window (the Vulkan driver opens its own connection with them, since it starts with an empty environment), and the KMS device fd on a bare console.
- A backend finishes a frame by returning a `PresentBuffer`: `Shm { pool_fd, offset, width, height, stride, format }`, `DmaBuf { image_index, planes[..4] of (fd, offset, stride), modifier, format }` (a pool image: the host builds one `wl_buffer` or KMS framebuffer per `image_index` and keeps it for the life of the image; `linux-drm-syncobj-v1` is deferred, so there is no acquire fence to pass, and the buffer is complete or carries its fence when the frame call returns `Presented`), `KmsFb { fb_id }`, or `PresentedByDriver` (the X11 Vulkan swapchain presents inside the driver). `renderer_render_frame` passes it to `transport_submit(buffer, damage_rects)`; the host turns it into `wl_buffer` requests, an `XShmPutImage`, or an atomic commit.
- `transport_poll()` reports which buffers the compositor has released and the age of the buffer about to be drawn, which feeds `buffer_age` damage. It also reports the time of the last presentation and the refresh interval when the host knows them (`wp_presentation` feedback on Wayland, the page-flip event on KMS, `Present` `CompleteNotify` on X11). `renderer_frame_timing(surface)` extrapolates the next vertical blank from them for producers that pace themselves, and says so when it has no data.

`HeadlessTarget` and the test harness implement the same trait with a recording mock, so every transport switch in section 3.2 is testable without a compositor. `NativeSurfaceHandle` in `PORT-RGUI-01` is the `TransportCaps` record; it holds no pointer.

### 3.4 Glyph rasterization, compositing and the glyph cache (`src/glyph/`, behind `PORT-RGUI-06`)

Everything that turns an outline into pixels lives in this repository, because both backends consume it through `GlyphBridge` and a package in this tier cannot import `npkgui`. (These modules were first planned inside `npkgui` as its `WP-11..WP-18`; they are `WP-RGUI-29..36` here, and `npkgui` Phase 1 keeps fonts, segmentation, shaping and line layout.) `npkrender-fb` keeps the only pixel blitters (`PORT-FB-06`); this section defines the coverage and colour data they consume.

**Single Y-flip.** OpenType outlines, `COLRv1` transforms, `CBDT` `bearingY` and `sbix` `originOffsetY` are Y-up; screen `Q26.6` is Y-down. One root transform `M_root = Translate(origin_x, baseline_y) * Scale(ppem / upem, -ppem / upem)` is applied at `OutlineSink` / `ColorPaintSink` entry, so every later stage (flattener, cell accumulator, gradient vectors, atlas boxes) works in top-down screen coordinates. Flipping only output vertices would invert sweep-gradient angles and skews. In `sbix`, if the glyph has a `glyf` contour the origin offset is relative to `(xMin, yMin)`, otherwise to the glyph origin.

**Flattening (`bezier_flatten_q6.npk`).** `OutlineCmd` (`MoveTo`, `LineTo`, `QuadTo`, `CubicTo`, `Close`) goes through `M_root` with the subpixel X phase offset `phase_x * 16` in `{0, 16, 32, 48}` `Q26.6` units, then is subdivided on an explicit 32-level stack (no recursion) on `24.8` coordinates (`Q26.6 << 2`, `256 == 1 px`, as `ftgrays` does): quadratics until `max(|p0.x - 2*p1.x + p2.x|, |p0.y - 2*p1.y + p2.y|) <= 64` (`0.25 px`); cubics until `|2*p0 - 3*p1 + p3| <= 128` and `|p0 - 3*p2 + 2*p3| <= 128` (`0.5 px`) for both axes (the quadratic test does not bound a cubic's error). Optional linear stem darkening applies at `<= 24 ppem`; it changes the outline, so it is a `synth_flags` bit in the cache key.

**Coverage (`ftgrays_aa.npk`).** Cells are `24.8` (`ONE_PIXEL = 256`): with 64 steps per pixel, line/cell intersections round too coarsely and edge pixels differ from FreeType by up to `29/255`. The sweep accumulates `cover[x] += dy` and `area[x] += (fx0 + fx1) * dy` into band scratch preallocated in the renderer (no allocation per glyph), then for `NonZero` takes `w = cover_acc * 512 - area[x]` and `cov = (min(|w|, 131072) * 255 + 65536) >> 17` (a full cell is `2 * 256 * 256`). `EvenOdd` folds `w` modulo two cells first. The seed's `winding_area_to_r8` states the same formula on `Q26.6` cells, whose full cell is `8192`.

**LCD.** For `RgbStripe` / `BgrStripe` the rasterizer scales X by 3 (each column still `ONE_PIXEL` wide) and applies FreeType's default 5-tap filter `[8, 77, 86, 77, 8] / 256` (the taps sum to 256, so the divide is a shift), over the nonzero spans only; the result must equal filtering the full buffer bit for bit (`AT-RGUI-24`).

**Colour glyphs (`colr_compositor.npk`).** Priority: `COLRv1`, then `COLRv0`, then `SVG ` (through `npksvg`, compiling only the glyph's element with `SvgCompileOptions.root_id`), then `sbix` / `CBDT` strikes, then the monochrome outline. `palette_index == 0xFFFF` is the run's foreground colour. A glyph whose every layer uses `0xFFFF` is cached as a coverage mask and tinted when drawn, exactly like a monochrome glyph, so a theme switch re-rasterizes nothing for it. A glyph that mixes `0xFFFF` with palette colours is cached as a colour bitmap whose key includes the foreground colour; other colour glyphs have no colour in their key. Gradients (linear, two-circle radial, sweep through `atan2_q16`; `Pad`, `Repeat`, `Reflect`) and `PaintComposite` blends are evaluated in `Q16.16` on an explicit stack of depth 64, and a cyclic paint graph paints nothing. `CBDT` raw bitmaps are premultiplied BGRA in sRGB-encoded space, which is what `Bgra8Premul` means in this stack, so a 1:1 strike blits as it is; PNG strikes decode through `npkimg` and downscale in linear light (`PORT-IMG-11`) from the smallest strike `>= target_ppem`.

**Slug packing (`slug_gpu_compiler.npk`).** Contours (cubics split into quadratics with exact endpoints) pack into two buffers: a curve texture (`RGBA16I`; the `EricLengyel/Slug` reference shader reads 16-bit floats, so the bundled shader fetches integers and scales them) of `(x1, y1, x2, y2)` texels with a 4096-texel row stride, lines encoded as `{p1, p2, p2}`, a curve's two texels always in one row because the shader does not wrap; and a band buffer (`RG16UI`) of horizontal and vertical band headers `(curve count, list offset)` plus curve index lists (each within one row) sorted descending by `max_x` / `max_y`, axis-parallel degenerate lines omitted. This module only packs: the texel layout is `npkrender-gpu`'s `PORT-GPU-03`, and the shaders that read it are that repository's (`WP-GPU-09`). The `0.5 px` screen-space dilation happens in its vertex stage from the glyph's transform, so the packer emits no vertices. The fragment shader's root code is `(0x2E74 >> shift) & 0x0101`; `npkrender-gpu`'s seed states it as `slug_calc_root_code`, and the copy in this repository's glyph seed serves the packer's tests.

**Glyph cache (`glyph_cache.npk`).** One policy for both backends; each backend only stores pixels or texels at the slots it is given.
- Key: `pack_glyph_cache_key(font_instance:16, glyph_id:16, size_q6:20, x_phase:2, mode:2)` in one `uint64`, with a second word for `synth_flags` and, for colour glyphs that mix palette index `0xFFFF` with other colours, the foreground colour. X positions quantize to four quarter-pixel phases at `<= 48 px` and to one phase above that; baselines sit on integer rows, so there is one Y phase.
- Font instances: an animated variation axis must not mint an instance per frame. Each normalized coordinate is snapped to a multiple of `512` in `F2Dot14` (`quantize_var_coord_f2dot14` in the glyph seed: at most 65 values per axis) before interning, and the caller shapes with the snapped coordinates so advances and outlines agree. The instance table holds at most `GuiLimits.max_font_instances` (default `4096`) with least-recently-used reuse, and reusing an instance id bumps a generation that invalidates its cached glyphs. Animated scale transforms scale quads (or use Slug) instead of rasterizing each fractional `ppem`.
- Pinning: every entry records `last_used_epoch`, updated in every frame that draws the glyph, including frames that replay a retained scene without rebuilding it. During frame `E` a slot may be evicted only if `last_used_epoch + 1 < E` (`can_evict_atlas_slot`). When every slot is pinned the cache opens another page (up to `GuiLimits.max_atlas_pages`); glyphs larger than `256 px` bypass the atlas.

**Blending (implemented by `npkrender-fb` `PORT-FB-06`; restated here because both backends must agree).** Text coverage is never blended in sRGB. The run's foreground is converted to linear `Q16.16` once; for each covered pixel (`cov == 255` with an opaque foreground is a plain store) the destination is decoded through `SRGB8_TO_LINEAR_Q16`, `a_eff = (fg_a * cov_c + 127) / 255` per channel (`cov_c` is one value for `R8Unorm` or three for LCD), `out_lin = (fg_lin * a_eff + dst_lin * (255 - a_eff) + 127) / 255`, and the result is re-encoded. The result is exact on an opaque destination. Inside a translucent layer the stored bytes were premultiplied after encoding, so decoding them is an approximation; LCD text is never drawn there.

### 3.5 External surfaces: the producer's side (`WP-RGUI-18`)

`ExternalSurface` (section 3.1 item 10) is how a frame made elsewhere, a decoded video picture above all, gets into a scene. The scene command names an `ext_surface_id`; these calls give it content:

```text
renderer_ext_create(r)                          -> ExtSurfaceId
renderer_ext_set_frame(r, id, frame: ExtFrame)  -> NIL     ExtFrame: GpuYcbcr { image, color, backend_epoch } | CpuBgra8 { bytes, width, height, stride } | None
renderer_ext_destroy(r, id)                     -> NIL
renderer_backend_state(r)                       -> BackendState { active: BackendKind, backend_epoch, circuit_locked_fb }
renderer_frame_timing(surface)                  -> FrameTiming { next_vblank_ns, refresh_interval_ns, known: bool }
renderer_relay_caps / _submit / _poll / _readback_planes      the decode relay of npkrender-gpu PORT-GPU-09, forwarded
```

- `CpuBgra8` works on both renderers and survives a failover: the bytes are copied into the ledger. `GpuYcbcr` names a decoder output image inside the GPU renderer's Vulkan context. It is valid only for the `backend_epoch` it was decoded in; `renderer_ext_set_frame` refuses one from another epoch, and after a failover the surface shows its last `CpuBgra8` frame or nothing until the producer supplies a frame again.
- `None` means the producer has no frame: the command draws nothing.
- The relay calls fail with `ERelayUnavailable` while the active backend is the framebuffer. A relay call that finds the GPU renderer lost returns `RenderErr.BackendLost`, and the supervisor fails over exactly as it does for a frame call. A producer reads `renderer_backend_state` to learn that its hardware decoder died with the driver process and to decide, when the GPU is back, whether to start one again.
- A producer that paces itself reads `renderer_frame_timing`; with `known == false` it falls back to its own clock.

---

## 4. Repository Layout & Frozen 12-Port Contract (`PORT-RGUI-01..12`)

Aligning directly with `research/`, `roadmap/`, and `src/` in `shaglama/npkrender-scene` (`c3dab1e`):

```
npkrender-scene/
├── LICENSE                                  # Existing Apache-2.0 (commit c3dab1e)
├── README.md                                # Unified renderer API, backend matrix & hot-failover architecture
├── nitpick.toml                             # Dependencies: npkrender-gpu, npkrender-fb, npkimg, npktext-shape, npksvg, npkcompress (npkvulkan only under integration/)
├── research/
│   ├── NPKRENDER-SCENE-MASTER-BLUEPRINT.md  # This master blueprint
│   └── NPKRENDER-INTEGRATION-BLUEPRINT.md   # 8-repository rendering integration blueprint (WP-RINT-*)
├── roadmap/
│   └── MILESTONES.md                        # Track A..F parallel execution checklist & parity tolerances
├── scripts/
│   ├── build.sh                             # Out-of-tree --extra-picky=no-wildx builder
│   ├── verify_seed.sh                       # Phase-0 seed -O0/-O2 parity + NIKOS SAFE gate
│   └── run_backend_parity.sh                # Headless npkrender-gpu (on lavapipe) vs npkrender-fb differential suite
├── tools/
│   └── gen_ft_reference.py                  # Offline: renders the AT-RGUI-23 glyph set with a pinned FreeType and writes the reference masks committed under tests/data/
├── src/
│   ├── contracts/
│   │   ├── ids_caps.npk                     # PORT-RGUI-01: RenderImageId, RenderFontId, RenderSurfaceId, ExtSurfaceId, BackendKind, BackendCaps, trait:SurfaceTransport, TransportCaps (= NativeSurfaceHandle), PresentBuffer, PointQ26_6, RectQ26_6, RectPx, AffineQ16, ColorSrgb8, ColorLinearQ16, PhysSpanPx, snap_physical_span_120
│   │   └── scene_ir.npk                     # PORT-RGUI-02: Pointer-free SceneIR, SceneCmd, PaintSpec, RRectSplitQ6, compute_opaque_rrect_core_q6, TimedTransform, DirtyRegion
│   ├── scene/
│   │   ├── scene_builder.npk                # PORT-RGUI-03: Ergonomic stateless->arena SceneBuilder (pre-intersections of scissor clips, physical-pixel edge snapping, damage diffing vs previous RetainedScene!)
│   │   └── bounds_rtree.npk                 # PORT-RGUI-04: R-tree BoundsTree spatial overlap & primitive-kind batcher (collapsing 20+ widget layers into 4-6 instanced GPU batches + front-to-back opaque list)
│   ├── assets/
│   │   ├── asset_ledger.npk                 # PORT-RGUI-05: Authoritative backend-independent Image & Font ledger (epoch-tracked lazy upload, npkimg mip/linear resampler hook, LRU byte budget)
│   │   ├── svg_icon_path.npk                # WP-RGUI-08: Path-command icon cache -> Slug curve blobs or 4xN sparse-strip spans
│   │   └── glyph_bridge.npk                 # PORT-RGUI-06: Chooses a glyph encoding per run from BackendCaps (select_glyph_encoding) and returns GlyphArtifacts built by src/glyph/
│   ├── glyph/                               # Section 3.4. Outline -> coverage, colour glyphs, Slug blobs and the one glyph cache
│   │   ├── bezier_flatten_q6.npk            # WP-RGUI-29: M_root Y-flip, quarter-pixel X phase, 24.8 iterative flattener, optional stem darkening
│   │   ├── ftgrays_aa.npk                   # WP-RGUI-30..31: cover/area cell rasterizer (NonZero, EvenOdd) -> R8Unorm; 3x LCD with the 5-tap filter
│   │   ├── colr_compositor.npk              # WP-RGUI-32..33: COLRv0/v1 gradients and PaintComposite on a depth-64 stack; CBDT/sbix strike scaling
│   │   ├── slug_gpu_compiler.npk            # WP-RGUI-34: Slug curve texels + band tables in the layout of npkrender-gpu PORT-GPU-03
│   │   └── glyph_cache.npk                  # WP-RGUI-36: cache key, font-instance interning, epoch-pinned eviction, shelf placement (npkimg AtlasPacker)
│   ├── traits/
│   │   └── render_backend.npk               # PORT-RGUI-07: Frozen RenderBackend trait (capabilities, attach_surface, resize, sync_assets, render_frame, readback_bgra8, shutdown), RenderOutcome, RenderErr
│   ├── adapters/
│   │   ├── gpu_backend.npk                  # PORT-RGUI-08: GpuBackend implementing RenderBackend over npkrender-gpu (frame calls, page and image writes, outcome and error mapping)
│   │   ├── gpu_lowering.npk                 # WP-RGUI-09: BatchPlan + TimedTransform(now_ns) -> npkrender-gpu instance records, slot table, layers and masks, gradient ramp rows
│   │   ├── fb_lowering.npk                  # WP-RGUI-11: SceneIR + TimedTransform(now_ns) -> FbPrimCmd lowering pass
│   │   └── fb_backend.npk                   # PORT-RGUI-09: FramebufferBackend implementing RenderBackend over npkrender-fb (SceneIR -> FbPrimCmd lowering, buffer_age DirtyRegion forwarding, wl_shm/MIT-SHM/DRM/headless)
│   ├── supervisor/
│   │   └── failover_engine.npk              # PORT-RGUI-10: BackendSupervisor state machine (on_gpu_backend_fault, circuit breaker N=3, RetainedScene replay, live surface transport downgrade, telemetry hook)
│   └── api/
│       ├── gui_renderer.npk                 # PORT-RGUI-11: Top-level GuiRenderer facade consumed by npkgui (init_with_policy, register_font, register_image, render_scene, force_backend_switch, capture_screenshot_png)
│       ├── frame_pacing_stats.npk           # WP-RGUI-16: FrameStats collector & 240-frame ring for the profiler HUD
│       ├── external_surface_mux.npk         # WP-RGUI-18: ExternalSurface producer calls (section 3.5), GPU external images, CPU blit, decode relay forwarding
│       ├── custom_shader_mux.npk            # WP-RGUI-37: @gui_fragment bundles as custom pipelines, readiness, fallback page rule
│       ├── theme_lut_cache.npk              # WP-RGUI-19: Zero-re-encode dark<->light theme transition fast path
│       └── golden_diff.npk                  # PORT-RGUI-12: Deterministic Bgra8Premul per-channel max-error, RMSE/PSNR, & diff-heatmap PNG generator (via npkimg + npkcompress)
└── tests/
    ├── test_hidpi_edge_snap.npk             # Exhaustive scale_120 (100%..300%) adjacent widget & border 0-seam proof
    ├── test_rtree_batching.npk              # Verifies draw-order preservation under overlapping transparent primitives while collapsing non-overlapping primitives into <= 5 batches
    ├── test_gpu_fb_parity.npk               # 16-scene differential parity test between GpuBackend (lavapipe) and FramebufferBackend (max_diff <= 2, PSNR >= 48 dB)
    ├── test_no_gpu_graceful_boot.npk        # Boots directly on FramebufferBackend when no GPU device is usable
    ├── test_timed_transform_idle.npk        # 60 animated frames with 0 SceneBuilder re-allocations
    ├── test_atlas_thrash_pinning.npk        # 6,000 distinct glyphs in one frame without evicting active-frame glyphs
    ├── test_window_alpha_caps.npk           # Transparent popup/window alpha negotiation & opaque fallback
    ├── bench_ide_workspace_scene.npk        # 2560x1440 IDE scene: draw-batch count & CPU batching time
    └── test_live_hot_failover.npk           # Kills npkvk-driver mid-frame (frame 17 of 60) -> verifies frame 17 renders cleanly via FramebufferBackend with 0 dropped frames or lost assets!
```

| Port ID | Module Path | Exported Contracts | Consumers |
| :--- | :--- | :--- | :--- |
| **`PORT-RGUI-01`** | `src/contracts/ids_caps.npk` | `RenderImageId`, `RenderFontId`, `RenderSurfaceId`, `BackendKind`, `BackendCaps`, `trait:SurfaceTransport`, `TransportCaps` (`NativeSurfaceHandle`), `PresentBuffer`, the `Q26.6` / `Q16.16` geometry and colour types (`PointQ26_6`, `RectQ26_6`, `RectPx`, `AffineQ16`, `ColorSrgb8`, `ColorLinearQ16`; `npkgui`'s `PORT-GUI-01` re-exports these and defines none of its own), `PhysSpanPx`, `snap_physical_span_120` | All `npkrender-scene` modules & `npkgui` |
| **`PORT-RGUI-02`** | `src/contracts/scene_ir.npk` | `SceneIR`, `SceneCmd` (with `node_id`, and with `CustomShader`), `PaintSpec` (with the gradient affine and focal point), `RRectSplitQ6`, `compute_opaque_rrect_core_q6`, `TimedTransform`, `ExternalSurface` | `PORT-RGUI-03..11`, `npkgui` |
| **`PORT-RGUI-03`** | `src/scene/scene_builder.npk` | `SceneBuilder`, `push_rect`, `push_rrect`, `push_shadow`, `push_glyph_run`, `push_path`, `push_image`, `push_clip`, `diff_scene_damage` | `npkgui` paint phase |
| **`PORT-RGUI-04`** | `src/scene/bounds_rtree.npk` | `BoundsTree`, `BatchPlan`, `compile_draw_batches` | `PORT-RGUI-08`, `PORT-RGUI-09` |
| **`PORT-RGUI-05`** | `src/assets/asset_ledger.npk` | `AssetLedger`, `ledger_add_image`, `ledger_add_font`, `ledger_mark_epoch_needed`, `ledger_evict_unused` | `PORT-RGUI-08..11` |
| **`PORT-RGUI-06`** | `src/assets/glyph_bridge.npk`, `src/glyph/*.npk` | `GlyphArtifact` (`SlugCurveBlob` \| `RasterMaskR8` \| `RasterLcdBgra` \| `RasterColorBgra`), `prepare_glyph_for_backend`, `select_glyph_encoding`, `pack_glyph_cache_key`, `can_evict_atlas_slot`, `intern_font_instance` | `PORT-RGUI-08`, `PORT-RGUI-09`, `npkgui` (`ParagraphEngine` emits `GlyphRunCmd`s keyed by font instance) |
| **`PORT-RGUI-07`** | `src/traits/render_backend.npk` | `trait:RenderBackend`, `BackendPolicy` (`AutoPreferGpu`, `ForceGpu`, `ForceFramebuffer`), `RenderOutcome`, `RenderErr` (`BackendLost`, `BackendUnsupported`, `OutOfMemory`, and the caller errors). Slots for other GPU APIs moved to `npkrender-gpu` (`WP-GPU-25`). | `PORT-RGUI-08..11` |
| **`PORT-RGUI-08`** | `src/adapters/gpu_backend.npk` | `GpuBackend` (`impl RenderBackend` over `npkrender-gpu::PORT-GPU-11`) | `PORT-RGUI-10`, `PORT-RGUI-11` |
| **`PORT-RGUI-09`** | `src/adapters/fb_backend.npk` | `FramebufferBackend` (`impl RenderBackend` over `npkrender-fb::PORT-FB-11`) | `PORT-RGUI-10`, `PORT-RGUI-11` |
| **`PORT-RGUI-10`** | `src/supervisor/failover_engine.npk` | `BackendSupervisor`, `on_gpu_backend_fault`, `execute_with_failover`, `FailoverEvent` | `PORT-RGUI-11` |
| **`PORT-RGUI-11`** | `src/api/gui_renderer.npk` | `GuiRenderer`, `renderer_new` (takes a `RendererDesc { policy, limits, gpu: GpuInitDesc }`; the `gpu` part goes to `npkrender-gpu` unchanged, which is how a test names the driver, its environment and its deadlines), `renderer_create_surface` (takes a `SurfaceTransport`), `renderer_destroy_surface`, `renderer_resize(surface, ..)`, `renderer_render_frame(surface, scene, now_ns)`, `renderer_set_transform_slot`, `renderer_active_backend`, `renderer_capture_png`, `renderer_scene_view`, the producer calls of section 3.5 (`renderer_ext_create`, `renderer_ext_set_frame`, `renderer_ext_destroy`, `renderer_backend_state`, `renderer_frame_timing`, `renderer_relay_*`), the custom-shader calls of section 3.1 item 11 (`renderer_custom_shader_create`, `renderer_custom_shader_replace`, `renderer_custom_shader_destroy`, `renderer_custom_shader_ready`), and `renderer_gpu_helper_pid` (the driver process id, for fault-injection tests; `0` when there is none) | `npkgui`, `npkforge`, `npkvideo` (section 3.5), `npktest-ui` |
| **`PORT-RGUI-12`** | `src/api/golden_diff.npk` | `ParityMetrics`, `compare_frames_bgra8`, `export_diff_heatmap_png` | `tests/*`, `NPKRENDER-INTEGRATION` CI |

---

## 5. Parallel Zero-Collision Work-Package Breakdown (`35` WPs Across 7 Tracks; `WP-RGUI-14` and `WP-RGUI-35` moved to `npkrender-gpu`)

After Phase 0 (`WP-RGUI-01..02`), **7 parallel worker seats (`Track A..G`)** execute concurrently with zero overlapping writable files. `Depends On` lists work packages of this blueprint only: a WP also needs the WPs that provide the ports it uses in `npkrender-gpu`, `npkrender-fb`, `npkimg`, `npktext-shape` and `npksvg`. Where two rows share a file (`part 1`, `part 2`), the second depends on the first and they never run at the same time.

| WP ID | Track | Exclusive Writable File Path(s) | Exact Deliverable & Technical Invariants | Depends On | Gate(s) |
| :--- | :---: | :--- | :--- | :--- | :--- |
| **`WP-RGUI-01`** | **Phase 0** | `nitpick.toml`, `src/contracts/ids_caps.npk`, `src/contracts/scene_ir.npk` | Generation-counted asset and surface IDs, `BackendKind` (`Gpu`, `Framebuffer`; which GPU API is in use is `npkrender-gpu`'s `GpuCaps.api`), `BackendCaps`, `trait:SurfaceTransport` with `TransportCaps` and `PresentBuffer` (section 3.3), the shared geometry and colour types, pointer-free `SceneIR` with a `node_id` on every command and the gradient form of section 3.1 item 2, `snap_physical_span_120`, `compute_opaque_rrect_core_q6`. | — | `AT-RGUI-01`, `AT-RGUI-02`, `AT-RGUI-30` |
| **`WP-RGUI-02`** | **Phase 0** | `scripts/build.sh`, `scripts/verify_seed.sh`, `src/traits/render_backend.npk` | Frozen `trait:RenderBackend` signature + `--extra-picky=no-wildx` builder & Phase-0 NIKOS `SAFE` verification harness. | `WP-RGUI-01` | `AT-RGUI-03`, `AT-RGUI-17` |
| **`WP-RGUI-03`** | **Track A** *(Scene & R-Tree)* | `src/scene/scene_builder.npk` | Arena-backed `SceneBuilder`: physical-pixel HiDPI edge snapping (`scale_120`), CPU pre-intersection of nested scissor clips, automatic opaque-core splitting for `RoundedQuad` (inset `max(largest radius, widest border)`, so the core never covers a border; only under the layer, clip and transform conditions of section 3.1), clearing `subpixel_lcd` on runs inside translucent layers, and structural command-hash diffing against previous `RetainedScene` to emit exact 16-rect `DirtyRegion`! | `WP-RGUI-01` | `AT-RGUI-04`, `AT-RGUI-05` |
| **`WP-RGUI-04`** | **Track A** *(Scene & R-Tree)* | `src/scene/bounds_rtree.npk` | Zed-style flat-array R-tree `BoundsTree`: assigns `draw_order` preserving painter's algorithm wherever bounding boxes overlap, while grouping non-overlapping primitives of identical pipeline kind into minimal instanced `BatchPlan` runs + front-to-back opaque list. | `WP-RGUI-01` | `AT-RGUI-06` |
| **`WP-RGUI-05`** | **Track A** *(Scene & R-Tree)* | `tests/test_hidpi_edge_snap.npk`, `tests/test_rtree_batching.npk` | Exhaustive `scale_120` (`120, 150, 165, 180, 210, 240, 300`) 0-seam grid proofs + overlap-order soundness & batch-compression (`>= 4x` reduction on typical IDE scene) tests. | `WP-RGUI-03`, `WP-RGUI-04` | `AT-RGUI-02`, `AT-RGUI-06` |
| **`WP-RGUI-06`** | **Track B** *(Asset & Glyph Bridge)* | `src/assets/asset_ledger.npk` | Authoritative CPU-side `AssetLedger`: stores `npkimg` decoded/compressed image payloads & `npktext-shape` font views with per-asset `uploaded_backend_epoch`, configurable RAM budget (`128 MiB` default), and zero-loss replay after backend epoch bumps. | `WP-RGUI-01` | `AT-RGUI-07` |
| **`WP-RGUI-07`** | **Track B** *(Asset & Glyph Bridge)* | `src/assets/glyph_bridge.npk` | The bridge between a `GlyphRunCmd` and a backend: `select_glyph_encoding` from `BackendCaps`, then `prepare_glyph_for_backend` returns the cached `GlyphArtifact` or has `src/glyph/` build it: Slug curve and band blobs when `caps.supports_slug_gpu` and the run is larger than `18 ppem` or transformed; `R8Unorm`, LCD or colour bitmaps otherwise (the stack has no hinter: small text is crisp through LCD filtering and quarter-pixel phases). | `WP-RGUI-06`, `WP-RGUI-31`, `WP-RGUI-33`, `WP-RGUI-34`, `WP-RGUI-36` | `AT-RGUI-08`, `AT-RGUI-09` |
| **`WP-RGUI-08`** | **Track B** *(Asset & Glyph Bridge)* | `src/assets/svg_icon_path.npk` | Artifact cache for `VectorPathCmd` (it parses nothing: `npksvg` and the toolkit supply path segments): lowers a path once into Slug GPU curve blobs or `4xN` sparse-strip spans, keyed by path hash and scale bucket, with `TimedTransform` rotation support. | `WP-RGUI-07` | `AT-RGUI-09` |
| **`WP-RGUI-09`** | **Track C** *(GPU Backend)* | `src/adapters/gpu_lowering.npk` | Lowering for `npkrender-gpu`, the twin of `WP-RGUI-11`: `BatchPlan` + `TimedTransform(now_ns)` -> a `GpuFrameDesc` (`npkrender-gpu` `PORT-GPU-02`): the instance records per kind, the batch list in painter's order with the opaque list sorted front to back, the slot table (periodic kinds evaluated for `now_ns`, `Slot` values copied), the layer tree with masks rasterized into an `R8Unorm` page through `npkrender-fb`'s `PORT-FB-07`, one rounded clip per batch where that suffices, gradient ramp rows written into a ramp page from the one ramp builder, underlines and paths decomposed as for `npkrender-fb`. When only slot values changed since the last frame, the record arrays are reused untouched. A `CustomShader` command becomes a `GpuCustomQuad` when its pipeline is ready and a sprite of its fallback page when it is not. The record layouts themselves moved to `npkrender-gpu` (`WP-GPU-01`). | `WP-RGUI-02` | `AT-RGUI-10` |
| **`WP-RGUI-10`** | **Track C** *(GPU Backend)* | `src/adapters/gpu_backend.npk` | `GpuBackend` (`impl RenderBackend` over `npkrender-gpu::PORT-GPU-11`), a thin adapter: `gpu_begin_frame`, the repaint rectangle from the damage history and the image's age, `gpu_render_frame` with the description of `WP-RGUI-09`; page and image writes for the glyph cache and the ledger; targets from `TransportCaps` (X11, DMA-BUF pool, headless) and `GpuPresentBuffer` -> `PresentBuffer`; on KMS, pool images handed to `npkrender-fb`'s `DrmKmsTarget`; every outcome mapped to `RenderOutcome` and every error to `RenderErr` (section 3.2). The pass graph, the pipelines and the blur moved to `npkrender-gpu` (`WP-GPU-18`, `WP-GPU-19`). | `WP-RGUI-04`, `WP-RGUI-07`, `WP-RGUI-09` | `AT-RGUI-11`, `AT-RGUI-12` |
| **`WP-RGUI-11`** | **Track D** *(FB Backend)* | `src/adapters/fb_lowering.npk` | Lossless `SceneIR` + `TimedTransform(now_ns)` -> `npkrender-fb::FbPrimCmd` lowering pass (evaluating animated transforms, resolving `0xFFFF` `COLRv1` foreground tint, and mapping `RenderImageId` / `GlyphCacheKey` to `npkrender-fb` page coordinates), the gradient ramp builder shared with `WP-RGUI-09`, and the `ScrollRect` rule of section 3.2 item 5. A `CustomShader` command becomes an `AtlasBlit` of its fallback page. | `WP-RGUI-02` | `AT-RGUI-13` |
| **`WP-RGUI-12`** | **Track D** *(FB Backend)* | `src/adapters/fb_backend.npk` | Full `FramebufferBackend` (`impl RenderBackend` over `npkrender-fb::PORT-FB-11`): forwards 16-rect `DirtyRegion` into `DamageRing` (`buffer_age` `1..3`), drives `SealedShmSwapPool` (`wl_shm` / `MIT-SHM`), `DrmKmsTarget`, `FbdevTarget`, or `HeadlessTarget`; writes glyph and image pages with `fb_page_create` / `fb_page_write_rect`; maps `FrameOutcome` to `RenderOutcome`. | `WP-RGUI-04`, `WP-RGUI-07`, `WP-RGUI-11` | `AT-RGUI-14` |
| **`WP-RGUI-13`** | **Track E** *(Supervisor & Slots)* | `src/supervisor/failover_engine.npk` | `BackendSupervisor` state machine of section 3.2: under `AutoPreferGpu` the first frames render on `FramebufferBackend`; after the first present, `gpu_init_begin` and one `gpu_init_step` between frames, the page preload, then promotion to `GpuBackend` between frames (it stays on the framebuffer on `EGpuUnsupported`, and under `AutoPreferGpu` on a software device or a copying present path); sub-frame `on_gpu_backend_fault` hot swap on `BackendLost` and on a refused frame; `RetainedScene` + `AssetLedger` epoch replay; `N = 3` fault circuit breaker; background cooldown probe back to `GpuBackend` (each switch in either direction bumps `backend_epoch`); the skipped-frame handling of item 4 and the quality policy of item 5. | `WP-RGUI-02`, `WP-RGUI-06` | `AT-RGUI-15`, `AT-RGUI-16` |
| **`WP-RGUI-14`** | moved | — | Moved to `npkrender-gpu` as `WP-GPU-25` (`src/device/future_devices.npk`, deferred with the parked Windows and macOS wave): other GPU APIs are devices of that repository. `AT-RGUI-17`'s import check is enforced by `WP-RGUI-02`. The id is not reused. | — | — |
| **`WP-RGUI-15`** | **Track F** *(Diff & Telemetry)* | `src/api/golden_diff.npk` | Per-pixel linear/sRGB perceptual & channel comparator (`max_abs_channel_diff`, `mean_abs_err`, `psnr_db_q8`, outlier pixel percentage `> 2/255`) + false-color diff-heatmap `.png` writer via `npkimg` + `npkcompress`. | `WP-RGUI-01` | `AT-RGUI-18` |
| **`WP-RGUI-16`** | **Track F** *(Diff & Telemetry)* | `src/api/frame_pacing_stats.npk` | Unified `FrameStats` collector (`cpu_scene_build_us`, `cpu_batch_us`, `backend_submit_us`, `draw_batches`, `opaque_px_culled_pct`, `active_backend`, `failover_epoch`) + ring buffer of last 240 frame times for `npkforge` FPS/profiler HUD. | `WP-RGUI-01` | `AT-RGUI-19` |
| **`WP-RGUI-17`** | **Integration** | `src/api/gui_renderer.npk` | Top-level `GuiRenderer` API uniting `SceneBuilder`, `BoundsTree`, `AssetLedger`, `GpuBackend`, `FramebufferBackend`, `BackendSupervisor`, and `FrameStats`. Multi-surface: `renderer_create_surface` / `renderer_destroy_surface`, one retained scene, size, scale and `SurfaceTransport` per `RenderSurfaceId`, all surfaces sharing one driver process, ledger and glyph cache; a failover switches every surface in the same call. | `WP-RGUI-05`, `WP-RGUI-10`, `WP-RGUI-12`, `WP-RGUI-13`, `WP-RGUI-15`, `WP-RGUI-16` | `AT-RGUI-19`, `AT-RGUI-29` |
| **`WP-RGUI-18`** | **Integration** | `src/api/external_surface_mux.npk` | The producer side of `ExternalSurface` (section 3.5): ids, `ExtFrame` (`GpuYcbcr` through `npkrender-gpu`'s external images, `CpuBgra8` copied into the ledger and drawn by either renderer, `None`), the epoch check, `renderer_backend_state`, `renderer_frame_timing`, and the decode relay forwarded from `npkrender-gpu` `PORT-GPU-09`, so a CPU-decoded surface survives a failover and a GPU-decoded one learns that it did not. | `WP-RGUI-17` | `AT-RGUI-31` |
| **`WP-RGUI-19`** | **Integration** | `src/api/theme_lut_cache.npk` | Zero-re-encode theme transition fast path: updates `0xFFFF` `COLRv1` foreground uniforms, `UnderlineDeco` diagnostic palettes, and tint uniforms across `RetainedScene` on dark<->light mode switch without re-shaping glyphs. | `WP-RGUI-17` | `AT-RGUI-09` |
| **`WP-RGUI-20`** | **Integration** | `tests/test_gpu_fb_parity.npk`, `scripts/run_backend_parity.sh` | 16-scene automated differential verification suite comparing `GpuBackend` (Mesa `lavapipe` 1.4) vs `FramebufferBackend` across SDF cards, borders, Levien shadows, gradients, `COLRv1` emoji, Arabic/Indic/Latin Slug vs `ftgrays` text, and fractional `1.25x`/`1.5x` HiDPI scaling. | `WP-RGUI-15`, `WP-RGUI-17` | `AT-RGUI-18`, `AT-RGUI-20` |
| **`WP-RGUI-21`** | **Integration** | `tests/test_live_hot_failover.npk` | 60-frame live animation test: renders frames `1..16` on `GpuBackend`, sends `SIGKILL`/`SIGSEGV` to `npkvk-driver` during frame `17` submit, asserts frame `17` succeeds immediately via `FramebufferBackend` and matches golden frame `17` within parity tolerance (`PSNR >= 48 dB`), with `0` asset leaks! | `WP-RGUI-17`, `WP-RGUI-20` | `AT-RGUI-15`, `AT-RGUI-16`, `AT-RGUI-21` |
| **`WP-RGUI-22`** | **Integration** | `tests/test_no_gpu_graceful_boot.npk` | Runs `GuiRenderer` with a driver environment in which no ICD can be found (`VK_DRIVER_FILES` naming an empty list, as on a server or a bare VM without a GPU), and again with a driver path that does not exist -> verifies zero crash, no frame delayed by the failed bring-up, an immediate `FramebufferBackend` start, and that a CPU-only Vulkan device is not chosen under `AutoPreferGpu`. | `WP-RGUI-17` | `AT-RGUI-15` |
| **`WP-RGUI-23`** | **Polish & Proof** | `tests/test_timed_transform_idle.npk` | Proves 60 frames of an animated loading spinner + blinking cursor execute `0` `SceneBuilder` re-allocations and touch only the spinner/caret dirty tiles on `FramebufferBackend`. | `WP-RGUI-17` | `AT-RGUI-05`, `AT-RGUI-22` |
| **`WP-RGUI-24`** | **Polish & Proof** | `tests/test_atlas_thrash_pinning.npk` | Renders `6,000` distinct CJK + Emoji glyphs in a single frame on both `GpuBackend` and `FramebufferBackend` -> proves epoch-pinned atlas overflow creates secondary pages without evicting active-frame glyphs (`Vello #2156` gate). | `WP-RGUI-07`, `WP-RGUI-17` | `AT-RGUI-08` |
| **`WP-RGUI-25`** | **Polish & Proof** | `tests/test_window_alpha_caps.npk` | Verifies transparent popup/window surface alpha negotiation (`CompositeAlpha::PreMultiplied` vs opaque fallback shadow margin when compositor/backend reports `supports_transparent_surface == false`). | `WP-RGUI-17` | `AT-RGUI-32` |
| **`WP-RGUI-26`** | **Polish & Proof** | `tests/bench_ide_workspace_scene.npk` | Full `2560 x 1440` `npkforge` scene benchmark (`3,500` glyphs, `240` rounded quads/borders, `18` shadows, `32` icons): `<= 6` GPU draw batches, `< 0.35 ms` CPU batching time at `-O2`. | `WP-RGUI-17` | `AT-RGUI-06`, `AT-RGUI-22` |
| **`WP-RGUI-27`** | **Polish & Proof** | `roadmap/MILESTONES.md` | Machine-verified WP, Port, NIKOS SQLite check summary, 16-scene `GPU <-> FB` PSNR ledger, and failover latency table. | `WP-RGUI-20..26` | `AT-RGUI-01..33` |
| **`WP-RGUI-28`** | **Polish & Proof** | `README.md` | Complete developer manual for `GuiRenderer`, `SceneBuilder`, how the two backends are driven through `RenderBackend`, and failover observability. | `WP-RGUI-27` | `AT-RGUI-22` |
| **`WP-RGUI-29`** | **Track G** *(Glyph Raster)* | `src/glyph/bezier_flatten_q6.npk` | Single root Y-up to Y-down `Q26.6` transform, quarter-pixel X phase, optional `<= 24 ppem` stem darkening, iterative 32-deep flattener on `24.8` coordinates with the quadratic and cubic flatness tests of section 3.4. | `WP-RGUI-01` | `AT-RGUI-23` |
| **`WP-RGUI-30`** | **Track G** *(Glyph Raster)* | `src/glyph/ftgrays_aa.npk` (part 1: grayscale), `tools/gen_ft_reference.py`, `tests/data/ft_reference/` | Zero-float signed-trapezoid `cover` + `area` banded `24.8`-cell rasterizer (`NonZero` and `EvenOdd`) to `R8Unorm`, band scratch preallocated; the offline FreeType reference generator and its committed masks. | `WP-RGUI-29` | `AT-RGUI-23` |
| **`WP-RGUI-31`** | **Track G** *(Glyph Raster)* | `src/glyph/ftgrays_aa.npk` (part 2: LCD) | `3x` horizontal subpixel rasterizer with the `[8, 77, 86, 77, 8] / 256` filter over active spans (`RGB` and `BGR` panels). | `WP-RGUI-30` | `AT-RGUI-24` |
| **`WP-RGUI-32`** | **Track G** *(Glyph Raster)* | `src/glyph/colr_compositor.npk` (part 1: gradients) | `COLRv0` solid layers and `COLRv1` `Q16.16` linear, two-circle radial and sweep (`atan2_q16`) gradient evaluators with `Pad` / `Repeat` / `Reflect`. | `WP-RGUI-30` | `AT-RGUI-25` |
| **`WP-RGUI-33`** | **Track G** *(Glyph Raster)* | `src/glyph/colr_compositor.npk` (part 2: blend and bitmaps) | Iterative depth-64 `PaintComposite` stack, `0xFFFF` foreground binding, cyclic-graph rejection, `CBDT` / `sbix` strike selection and linear-light downscale through `npkimg`. | `WP-RGUI-32` | `AT-RGUI-25`, `AT-RGUI-26` |
| **`WP-RGUI-34`** | **Track G** *(Glyph Raster)* | `src/glyph/slug_gpu_compiler.npk` | Cubic to quadratic conversion with exact endpoints, `RGBA16I` curve packer and `RG16UI` sorted band compiler obeying the one-row rules, writing the layout of `npkrender-gpu`'s `PORT-GPU-03`. Adds a `NOTICE` entry with the MIT notice of the reference shaders and the USPTO record of the terminal disclaimer for patent `10,373,352`. | `WP-RGUI-29` | `AT-RGUI-27` |
| **`WP-RGUI-35`** | moved | — | Moved to `npkrender-gpu` as `WP-GPU-09` (`src/vulkan/shaders_slug.npk`): the Slug vertex and fragment shaders. Dilation happens in that vertex stage, so no vertex builder remains here. The id is not reused. | — | — |
| **`WP-RGUI-36`** | **Track G** *(Glyph Raster)* | `src/glyph/glyph_cache.npk` | Glyph cache of section 3.4: two-word key, font-instance interning with quantized coordinates and a bounded table, epoch-pinned eviction, shelf placement through `npkimg::AtlasPacker` (`atlas_insert`, and `atlas_release` when a slot is evicted), overflow pages, the `> 256 px` bypass. Backends store pixels at the slots it assigns. | `WP-RGUI-06`, `WP-RGUI-30` | `AT-RGUI-08`, `AT-RGUI-28` |
| **`WP-RGUI-37`** | **Integration** | `src/api/custom_shader_mux.npk` | Custom shaders (section 3.1 item 11): `CustomShaderId`s over `npkrender-gpu`'s `gpu_custom_pipeline_create`, `_replace` and `_destroy` (`PORT-GPU-06`); the bundle bytes kept in the ledger; creation outside any frame, and again after every epoch change, one pipeline per between-frames step like the bring-up; `renderer_custom_shader_ready`; the fallback rule. | `WP-RGUI-17` | `AT-RGUI-33` |

---

## 6. Machine-Checkable Acceptance Gates (`AT-RGUI-01..33`)

Timing gates are measured at `-O2` on the reference machine and scene recorded in `roadmap/PERF-BASELINE.md` (CPU model, governor, resolution; written by `WP-RGUI-26`), and each is also stored there as a ratio to a baseline run of the same binary, so CI on other hardware fails on a regression of more than `25%` against its own baseline rather than on an absolute number it cannot reproduce.

1. **`AT-RGUI-01` (Zero-Wildx & Pointer-Free `SceneIR`)**: 100% of `npkrender-scene` compiles under `npkc --extra-picky=no-wildx` with zero raw pointers inside `SceneIR` and zero `DEF-235` banned keywords.
2. **`AT-RGUI-02` (Zero-Seam Fractional HiDPI Snapping)**: Across every `scale_120` in `60..480` (`0.5x..4.0x`), adjacent logical tiles `[0, L]` and `[L, 2L]` satisfy `snap(0, L).end_px == snap(L, L).start_px` with `0` 1-pixel gaps or overlaps.
3. **`AT-RGUI-03` (NIKOS Formal Soundness `SAFE`)**: Core edge snapping, rounded-rect opaque splitting, and failover state-machine functions pass `SROA -> ikos-pp -> ikos-analyzer` with `0` errors and `0` warnings (`SAFE`).
4. **`AT-RGUI-04` (CPU Pre-Clipped Scissor Invariant)**: Nested `PushClip` rectangles are pre-intersected on CPU; empty (`w <= 0 || h <= 0`) clipped subtrees emit `0` commands into `SceneIR`.
5. **`AT-RGUI-05` (Structural Damage Diffing & `TimedTransform`)**: Static subtrees emit `0` dirty rects between frames; `TimedTransform` animations update transform uniforms/dirty tiles in `O(1)` without rebuilding `SceneIR`.
6. **`AT-RGUI-06` (`BoundsTree` Batch Compression & Order Soundness)**: Overlapping translucent primitives strictly preserve submission order, while a `2560 x 1440` IDE workspace collapses into `<= 6` GPU instanced draw calls.
7. **`AT-RGUI-07` (Backend-Independent `AssetLedger` Retention)**: Bumping `backend_epoch` loses `0` registered fonts or images and evicts stale GPU-only handles cleanly.
8. **`AT-RGUI-08` (Epoch-Pinned Atlas Overflow)**: Rendering `6,000` unique glyphs in a single frame never evicts a glyph queued earlier in the same frame on either backend.
9. **`AT-RGUI-09` (Slug 2026 GPU Curves & Runtime `0xFFFF` Foreground Swap)**: Animated zoom (`0.5x -> 8.0x`) on Slug GPU text exhibits crisp vector edges with `0` atlas re-rasterizations; toggling dark/light `fg_color` updates `0xFFFF` `COLRv1` icons with `0` glyph re-uploads.
10. **`AT-RGUI-10` (Deterministic `SceneIR -> GpuFrameDesc` Lowering)**: Lowering produces byte-identical record arrays, slot tables and batch lists at `-O0` and `-O2`; every description it produces for the parity scenes passes `npkrender-gpu`'s `validate_frame_desc`; and a frame in which only slot values changed reuses its record arrays without writing them. (That the record layouts equal the shaders' `Offset` decorations moved to `npkrender-gpu` as `AT-GPU-03`.)
11. **`AT-RGUI-11` (Opaque-Core Splitting Changes No Pixel)**: Opaque quads and split rounded-rect interiors are lowered into the opaque list, front to back (the fragment saving on the GPU is measured by `npkrender-gpu`'s `AT-GPU-07`). Splitting never changes a pixel: a scene set with translucent layers, rounded and path clips, rotating and opacity-animated slots and backdrop blur renders bit-identically with the split enabled and disabled on each backend.
12. **`AT-RGUI-12` (Every Renderer Error Is Mapped)**: Every error `npkrender-gpu` or `npkrender-fb` can return maps to one `RenderErr` (`EGpuLost` -> `BackendLost`, `EGpuUnsupported` -> `BackendUnsupported`, `EGpuOutOfMemory` -> `OutOfMemory`, `EGpuRefused` -> a refused frame handled as section 3.2 says), and every non-error outcome of either renderer maps to one `RenderOutcome`; none reaches `failsafe`. A test drives each through the recording mock.
13. **`AT-RGUI-13` (Deterministic `SceneIR -> FbPrimCmd` Lowering)**: Lowering produces identical `FbPrimCmd` streams at `-O0` and `-O2`.
14. **`AT-RGUI-14` (`FramebufferBackend` Partial-Damage Forwarding)**: Single-caret blink forwards exactly `1` `16 x 16` dirty tile to `npkrender-fb`.
15. **`AT-RGUI-15` (Zero-Vulkan Graceful Boot)**: When `libvulkan.so.1` or a Vulkan 1.3+ ICD is absent, `GuiRenderer::new(AutoPreferGpu)` boots directly on `FramebufferBackend` with `0` errors. When Vulkan is present, the first frame is still presented by `FramebufferBackend` without waiting for the driver (with the driver's start delayed by `500 ms` in the test, the first frame's latency does not change), and a later frame is rendered by `GpuBackend`, with no frame in between delayed by more than the longest single bring-up step the run reports. On a machine whose only Vulkan device is a CPU device, `AutoPreferGpu` stays on `FramebufferBackend` and `ForceGpu` uses the device.
16. **`AT-RGUI-16` (`N = 3` Crash-Loop Circuit Breaker)**: After 3 `GpuBackend` faults, `circuit_locked_fb` locks `GuiRenderer` onto `FramebufferBackend` for the remainder of the session (`0` infinite respawn loops).
17. **`AT-RGUI-17` (Clean Renderer Boundary)**: No module under `src/` imports `npkvulkan`. `npkrender-gpu` is imported only by `src/adapters/gpu_*.npk`, `src/supervisor/` and `src/api/`; `src/contracts/*`, `src/scene/*`, `src/glyph/*` and `src/traits/*` import neither renderer, with the one exception of the strip rasterizer (`npkrender-fb` `PORT-FB-07`) used for clip masks.
18. **`AT-RGUI-18` (Automated Golden Diff & Heatmap)**: `golden_diff.npk` computes deterministic `PSNR` and writes valid `.png` diff heatmaps via `npkimg` + `npkcompress`; a frame captured with `renderer_capture_png` (and as `.qoi`) decodes back through `npkimg` to the identical `Bgra8Premul` bytes.
19. **`AT-RGUI-19` (Zero-Allocation Steady-State Render Loop)**: After warmup frame 3, steady-state `renderer_render_frame` performs `0` heap allocations when scene capacity is unchanged.
20. **`AT-RGUI-20` (16-Scene `GpuBackend <-> FramebufferBackend` Parity)**: Non-text analytical primitives (opaque rects, SDF rounded rects, borders, gradients, Levien shadows, images) achieve `max_channel_diff <= 2` (`PSNR >= 48.0 dB`), and Slug-vs-`ftgrays` antialiased text scenes achieve `PSNR >= 38.0 dB` (`< 0.5%` subpixel AA fringe variance).
21. **`AT-RGUI-21` (Sub-Frame Mid-Animation `SIGSEGV` Hot Failover)**: Killing `npkvk-driver` mid-frame produces a valid, artifact-free `FramebufferBackend` frame on the **very same `render_frame` call** (`0` black/torn frames). A hung driver is detected only when the call's `within` expires, so that frame also costs the deadline.
22. **`AT-RGUI-22` (120 Hz Frame Budget Compliance)**: CPU scene build + R-tree batching for a `3,500`-glyph IDE workspace completes in `< 0.5 ms` at `-O2` (`< 6%` of an `8.33 ms` 120 Hz frame budget).
23. **`AT-RGUI-23` (Zero-Float Coverage, FreeType Parity)**: `bezier_flatten_q6` and `ftgrays_aa` contain `0` floating-point instructions in the emitted `.ll`, and their coverage is within `3/255` (2 from curve subdivision, 1 from rounding) of the committed FreeType `ftgrays` reference masks for the same unhinted outlines across 5,000 glyphs at `4..144 ppem`. CI reads the committed masks and does not need FreeType.
24. **`AT-RGUI-24` (LCD Filter Exactness)**: The active-span `[8, 77, 86, 77, 8] / 256` filter equals the full-buffer filter bit for bit, and a solid fill gives `R == G == B` in every pixel.
25. **`AT-RGUI-25` (`COLRv0` / `COLRv1` Compositor)**: A committed test font exercising linear, radial and sweep gradients with all three extend modes, `PaintComposite` and `0xFFFF` foreground renders within `2/255` of committed references, and cyclic paint graphs paint `0` pixels and terminate within the depth-64 stack.
26. **`AT-RGUI-26` (Bitmap Strikes)**: `CBDT` / `CBLC` and `sbix` strikes decode through `npkimg`, sit on the baseline given by `bearingY` / `originOffsetY` under the single Y-flip, and downscale in linear light.
27. **`AT-RGUI-27` (Slug Buffers)**: The packer's curve and band buffers satisfy the layout rules of section 3.4 (two texels per curve in one row, each band list in one row, lists sorted), and the packed buffers, drawn by `npkrender-gpu` on `lavapipe`, are within `PSNR >= 38 dB` of the `ftgrays` mask for the same glyphs.
28. **`AT-RGUI-28` (Light and Dark Stem Weight, Bounded Instances)**: `#111111` text on `#FAFAFA` and `#FAFAFA` text on `#111111` have the same mean stem luminance contrast within `2%` on both backends, and animating a variable font's weight axis across its range for 600 frames creates at most `65` font instances and never grows the atlas past `GuiLimits.max_atlas_pages`.
29. **`AT-RGUI-29` (Many Surfaces, One Driver)**: A window, two popups and a second window render through one `GuiRenderer` with one `npkrender-gpu` renderer, so one `npkvk_drv` process, and one glyph cache; destroying a popup releases its buffers and leaves `/proc/self/fd` unchanged; a driver kill fails all four surfaces over in the same call.
30. **`AT-RGUI-30` (Transport Boundary)**: No module of this repository opens a socket or names a Wayland, X11 or DRM request: every frame leaves through `transport_submit`, and the transport switches of section 3.2 pass against the recording mock transport.
31. **`AT-RGUI-31` (External Surfaces Across a Failover)**: A `CpuBgra8` external surface is drawn by both backends within the bound of `AT-RGUI-20` and is still shown in the frame that fails over. A `GpuYcbcr` frame carrying an older `backend_epoch` is refused, and after a failover its surface shows the last `CpuBgra8` frame or nothing. `None` draws nothing. Every relay call fails with `ERelayUnavailable` while the framebuffer is active, and `renderer_backend_state` reports each switch in the frame it happens. Runs against the recording mock and on `lavapipe`.
32. **`AT-RGUI-32` (Surface Alpha Negotiation)**: A popup created on a transport that reports `supports_transparent_surface` is presented premultiplied with its shadow margin transparent; on one that does not, the same scene is presented opaque with the fallback margin, and neither case changes a pixel inside the popup's content rectangle.
33. **`AT-RGUI-33` (Custom Shader on Both Backends)**: A `CustomShader` command is drawn by its pipeline on `GpuBackend` (`lavapipe`) and from its fallback page on `FramebufferBackend`. While the pipeline is being created, and in the frame in which the GPU renderer is lost, the fallback page is drawn and `renderer_custom_shader_ready` is false from the next call on. After a promotion the pipeline exists again before `ready` turns true, with no pipeline created inside a frame. A bundle that `npkrender-gpu` refuses leaves the command on its fallback and reports the reason.

---

## 7. Live-Verified Phase-0 Nitpick Seed (`npkc --extra-picky=no-wildx` + NIKOS `SAFE`)

This repository has three seeds. `src/seed/npkrender_scene_seed.npk` is below. `src/seed/npkrender_integration_seed.npk` is in the integration blueprint. `src/seed/npkrender_glyph_seed.npk` states the five glyph contracts of section 3.4 (`pack_glyph_cache_key`, `can_evict_atlas_slot`, `design_yup_to_screen_q6`, `winding_area_to_r8`, `slug_calc_root_code`) and the variation-coordinate rule; it moved here from `npkgui` with the rasterizer work, gained `quantize_var_coord_f2dot14`, and is not repeated in this document; its `slug_calc_root_code` is a copy of the contract in `npkrender-gpu`'s seed (`124` NIKOS checks: `82` ok, `42` unreachable).

The seed below also carries `solve_flex_row_2_q6` and `resolve_scrollbar_visible`. Those are toolkit layout contracts owned by `npkgui` (`PORT-TK-05`); they are in this seed only because it was written for both repositories, and no module of this library implements or exports them. `npkgui`'s own seed has a `snap_physical_span_120` that takes whole logical pixels; the one in this seed, on `Q26.6`, is the port (`PORT-RGUI-01`), and for whole-pixel input the two agree.

Compiled and formally verified live on **2026-12-27**:
- **`npkc --extra-picky=no-wildx`** (`3f8b455` and `2ab8d2c`) -> static zero-libc `-O0` and `-O2` ELFs both exited with **`0`**.
- **NIKOS (`opt SROA` -> `ikos-pp -opt=basic` -> `ikos-analyzer -d=var-pack-dbm-congruence -a=boa -a=dbz -a=nullity -a=prover`)** -> **`182` checks: `114` ok, `68` unreachable, `0` errors, `0` warnings**. This covers the calls the harness makes with fixed arguments, not every input, and NIKOS does not model Nitpick traps such as `IntOverflow`; discharge `npkc --obligations` for those.

```nitpick
// Phase-0 Executable Seed & NIKOS Formal Soundness Harness for npkrender-scene & npkgui (shaglama/npkrender-scene & shaglama/npkgui).
mod:npkrender_scene_seed;

pub fixed int64:BACKEND_GPU         = 1i64;
pub fixed int64:BACKEND_FRAMEBUFFER = 2i64;
pub fixed int64:MAX_GPU_FAULT_BUDGET = 3i64;

// 1. Seam-Free Fractional HiDPI Edge Snapper (`wp_fractional_scale_v1` `scale_120`, e.g. 120 = 1.0x, 150 = 1.25x, 180 = 1.5x).
// Snaps `start_px` and `end_px` independently from logical `Q26.6` coordinates (`1 px = 64 Q26.6`, `64 * 120 = 7680`),
// guaranteeing `tile_a.end_px == tile_b.start_px` with ZERO 1-pixel seams!
#[derive(Copy)]
pub struct:PhysSpanPx = {
    int64:start_px;
    int64:end_px;
    int64:size_px;
};

pub func:snap_physical_span_120 = PhysSpanPx(int64:pos_log_q6, int64:len_log_q6, int64:scale_120) pure never fails {
    int64:sc = is (scale_120 < 60i64) : 60i64 : (is (scale_120 > 480i64) : 480i64 : scale_120);
    // Negative positions are real (partly scrolled-off tiles): keep them, and floor instead of truncating towards zero.
    int64:p0 = is (pos_log_q6 < (0i64 - 104857600i64)) : (0i64 - 104857600i64) : (is (pos_log_q6 > 104857600i64) : 104857600i64 : pos_log_q6);
    int64:ln = is (len_log_q6 < 0i64) : 0i64 : (is (len_log_q6 > 104857600i64) : 104857600i64 : len_log_q6);
    int64:p1 = p0 + ln;
    int64:s_num = (p0 * sc) + 3840i64;
    int64:e_num = (p1 * sc) + 3840i64;
    int64:s_px = is (s_num < 0i64) : (0i64 - ((7679i64 - s_num) / 7680i64)) : (s_num / 7680i64);
    int64:e_px = is (e_num < 0i64) : (0i64 - ((7679i64 - e_num) / 7680i64)) : (e_num / 7680i64);
    int64:sz = is (e_px > s_px) : (e_px - s_px) : 0i64;
    pass PhysSpanPx{ start_px: s_px, end_px: e_px, size_px: sz };
};

// 2. `npkrender-scene` Atomic `GPU -> Framebuffer` Hot-Failover & Circuit-Breaker Supervisor (`D-149` fault isolation).
#[derive(Copy)]
pub struct:BackendSupervisor = {
    int64:active_backend;
    int64:backend_epoch;
    int64:gpu_fault_count;
    bool:circuit_locked_fb;
    bool:force_full_damage;
};

pub func:on_gpu_backend_fault = BackendSupervisor(BackendSupervisor:st) pure never fails {
    int64:prev_ep = is (st.backend_epoch < 0i64) : 0i64 : (is (st.backend_epoch > 1000000000i64) : 1000000000i64 : st.backend_epoch);
    int64:prev_fc = is (st.gpu_fault_count < 0i64) : 0i64 : (is (st.gpu_fault_count > 1000i64) : 1000i64 : st.gpu_fault_count);
    int64:next_fc = prev_fc + 1i64;
    bool:tripped = (next_fc >= 3i64) || st.circuit_locked_fb;
    pass BackendSupervisor{
        active_backend: 2i64,
        backend_epoch: prev_ep + 1i64,
        gpu_fault_count: next_fc,
        circuit_locked_fb: tripped,
        force_full_damage: true
    };
};

// 3. Rounded-Rect Interior/AA Split Classifier (Zed GPUI Nov 2026 PR #66811 optimization: front-to-back opaque interior + AA border ring).
#[derive(Copy)]
pub struct:RRectSplitQ6 = {
    bool:has_opaque_core;
    int64:core_x0_q6;
    int64:core_y0_q6;
    int64:core_x1_q6;
    int64:core_y1_q6;
};

pub func:compute_opaque_rrect_core_q6 = RRectSplitQ6(int64:x0_q6, int64:y0_q6, int64:x1_q6, int64:y1_q6, int64:max_radius_q6, uint8:alpha) pure never fails {
    if (alpha < 255u8) {
        pass RRectSplitQ6{ has_opaque_core: false, core_x0_q6: 0i64, core_y0_q6: 0i64, core_x1_q6: 0i64, core_y1_q6: 0i64 };
    }
    int64:lx0 = is (x0_q6 < (0i64 - 16777216i64)) : (0i64 - 16777216i64) : (is (x0_q6 > 16777216i64) : 16777216i64 : x0_q6);
    int64:ly0 = is (y0_q6 < (0i64 - 16777216i64)) : (0i64 - 16777216i64) : (is (y0_q6 > 16777216i64) : 16777216i64 : y0_q6);
    int64:lx1 = is (x1_q6 < lx0) : lx0 : (is (x1_q6 > 16777216i64) : 16777216i64 : x1_q6);
    int64:ly1 = is (y1_q6 < ly0) : ly0 : (is (y1_q6 > 16777216i64) : 16777216i64 : y1_q6);
    int64:rad = is (max_radius_q6 < 0i64) : 0i64 : (is (max_radius_q6 > 1048576i64) : 1048576i64 : max_radius_q6);
    // Inset by `rad + 1px` (64 Q26.6) so the core is strictly 100% opaque outside the AA fringe!
    int64:inset = rad + 64i64;
    int64:cx0 = lx0 + inset;
    int64:cy0 = ly0 + inset;
    int64:cx1 = lx1 - inset;
    int64:cy1 = ly1 - inset;
    if ((cx1 <= cx0) || (cy1 <= cy0)) {
        pass RRectSplitQ6{ has_opaque_core: false, core_x0_q6: 0i64, core_y0_q6: 0i64, core_x1_q6: 0i64, core_y1_q6: 0i64 };
    }
    pass RRectSplitQ6{ has_opaque_core: true, core_x0_q6: cx0, core_y0_q6: cy0, core_x1_q6: cx1, core_y1_q6: cy1 };
};

// 4. Deterministic Zero-Float `Q26.6` Flexbox 2-Child Free-Space Distributor + 2-Pass Scrollbar Hysteresis Solver.
#[derive(Copy)]
pub struct:FlexPairQ6 = {
    int64:w0_q6;
    int64:w1_q6;
};

pub func:solve_flex_row_2_q6 = FlexPairQ6(int64:avail_w_q6, int64:base0_q6, int64:grow0, int64:base1_q6, int64:grow1) pure never fails {
    int64:av = is (avail_w_q6 < 0i64) : 0i64 : (is (avail_w_q6 > 16777216i64) : 16777216i64 : avail_w_q6);
    int64:b0 = is (base0_q6 < 0i64) : 0i64 : (is (base0_q6 > 8388608i64) : 8388608i64 : base0_q6);
    int64:b1 = is (base1_q6 < 0i64) : 0i64 : (is (base1_q6 > 8388608i64) : 8388608i64 : base1_q6);
    int64:g0 = is (grow0 < 0i64) : 0i64 : (is (grow0 > 1024i64) : 1024i64 : grow0);
    int64:g1 = is (grow1 < 0i64) : 0i64 : (is (grow1 > 1024i64) : 1024i64 : grow1);
    int64:sum_base = b0 + b1;
    int64:sum_grow = g0 + g1;
    if (av <= sum_base) {
        pass FlexPairQ6{ w0_q6: b0, w1_q6: b1 };
    }
    if (sum_grow <= 0i64) {
        pass FlexPairQ6{ w0_q6: b0, w1_q6: b1 };
    }
    int64:free_q6 = av - sum_base;
    int64:add0 = (free_q6 * g0) / sum_grow;
    // Remainder goes deterministically to child 1 so `w0 + w1 == avail_w_q6` identically!
    int64:add1 = free_q6 - add0;
    pass FlexPairQ6{ w0_q6: b0 + add0, w1_q6: b1 + add1 };
};

// The full-width measurement decides alone, once: if content fits without a scrollbar none is opened, even though the narrower
// wrap would overflow (re-testing after narrowing is what oscillates). The second pass only lays out again at the narrow width.
pub func:resolve_scrollbar_visible = bool(int64:content_h_wide_q6, int64:viewport_h_q6) pure never fails {
    pass (content_h_wide_q6 > viewport_h_q6);
};

pub func:nikos_proof_harness = int32() never fails {
    // 1. At 1.25x (`scale_120 = 150`), two adjacent 33px (`2112 Q26.6`) buttons at `0` and `2112` share exact edge `41px` with 0 seam!
    PhysSpanPx:btn0 = raw snap_physical_span_120(0i64, 2112i64, 150i64);
    PhysSpanPx:btn1 = raw snap_physical_span_120(2112i64, 2112i64, 150i64);
    if (btn0.end_px != btn1.start_px) { pass 1i32; }
    if ((btn0.size_px + btn1.size_px) != btn1.end_px) { pass 2i32; }
    // A 200px tile starting at -100px ends at 100px, exactly where its neighbour starts
    PhysSpanPx:off0 = raw snap_physical_span_120(0i64 - 6400i64, 12800i64, 120i64);
    PhysSpanPx:off1 = raw snap_physical_span_120(6400i64, 12800i64, 120i64);
    if ((off0.start_px != (0i64 - 100i64)) || (off0.end_px != off1.start_px)) { pass 9i32; }

    // 2. A lost GPU renderer (`EGpuLost`) swaps to Framebuffer (`2`), forces full-viewport damage, and trips the breaker on the 3rd fault
    BackendSupervisor:s0 = BackendSupervisor{ active_backend: 1i64, backend_epoch: 1i64, gpu_fault_count: 0i64, circuit_locked_fb: false, force_full_damage: false };
    BackendSupervisor:s1 = raw on_gpu_backend_fault(s0);
    if ((s1.active_backend != 2i64) || (!s1.force_full_damage) || s1.circuit_locked_fb) { pass 3i32; }
    BackendSupervisor:s2 = raw on_gpu_backend_fault(s1);
    BackendSupervisor:s3 = raw on_gpu_backend_fault(s2);
    if (!s3.circuit_locked_fb) { pass 4i32; }

    // 3. Opaque 200x100px (`12800x6400 Q26.6`) rounded rect with 8px (`512 Q26.6`) radius splits off inner core (`inset = 576`)
    RRectSplitQ6:rr = raw compute_opaque_rrect_core_q6(0i64, 0i64, 12800i64, 6400i64, 512i64, 255u8);
    if ((!rr.has_opaque_core) || (rr.core_x0_q6 != 576i64) || (rr.core_x1_q6 != 12224i64)) { pass 5i32; }

    // 4. Flexbox exact conservation: `avail = 1000`, `base = 100 + 100`, `grow = 1 : 2` -> `100 + 266 = 366` and `100 + 534 = 634`, sum == `1000`
    FlexPairQ6:fp = raw solve_flex_row_2_q6(1000i64, 100i64, 1i64, 100i64, 2i64);
    if (((fp.w0_q6 + fp.w1_q6) != 1000i64) || (fp.w0_q6 != 366i64) || (fp.w1_q6 != 634i64)) { pass 6i32; }

    // 5. Scrollbar hysteresis termination when wide content fits (`500 <= 500`), whatever the narrow wrap would measure
    if (raw resolve_scrollbar_visible(500i64, 500i64)) { pass 7i32; }
    if (!(raw resolve_scrollbar_visible(501i64, 500i64))) { pass 8i32; }

    pass 0i32;
};

func:main = int32(cstring[]:argv) {
    if (argv.len < 0i64) { exit 2i32; }
    exit (raw nikos_proof_harness());
};

// Exit codes: nitpick-libs/PLAYBOOK.md section 3 (DriverLeak = 103 is this stack's own; the PLAYBOOK assigns none).
func:failsafe = int32(Error:e) {
    pick (e) {
        (OutOfBounds)       { exit 94i32; },
        (IntOverflow)       { exit 93i32; },
        (DivByZero)         { exit 97i32; },
        (DivOverflow)       { exit 98i32; },
        (ShiftRange)        { exit 115i32; },
        (LimitViolated)     { exit 109i32; },
        (DecreasesViolated) { exit 108i32; },
        (HeapOom)           { exit 92i32; },
        (HeapBadRequest)    { exit 91i32; },
        (StackExhausted)    { exit 106i32; },
        (MachineFault)      { exit 107i32; },
        (Unreachable)       { exit 95i32; },
        (WildLeak)          { exit 96i32; },
        (DriverLeak)        { exit 103i32; },
        (*)                 { exit 99i32; }
    }
    exit 9i32;
};
```
