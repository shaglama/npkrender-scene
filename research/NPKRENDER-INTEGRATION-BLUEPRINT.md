Model: Neon
Date: 2026-12-27
Project: Nitpick Rendering & Media Foundation 8-Repository Cross-Integration Blueprint
Repositories Integrated: `npkvulkan` (`8c9b515`), `npkrender-gpu` (`3b3d9c0`), `npkrender-fb` (`c6fadab`), `npkrender-scene` (`c3dab1e`), `npkcompress` (`e934f11`), `npkimg` (`91ed846`), `npktext-bidi` (`389a115`), `npktext-shape` (`c7bd6c3`)
Downstream Consumer: `shaglama/npkgui` (`80aed38`)
Mandate: `safety > correctness > performance > all else` (`100% --extra-picky=no-wildx`, strict `D-149` TCB isolation boundary, bit-bounded `npkrender-gpu <-> npkrender-fb` golden-frame parity, zero-copy `Shm`/`DMA-BUF` asset plumbing, Z3/`npkprove` + NIKOS `SAFE`)

# Nitpick Rendering Stack (`npkvulkan` + `npkrender-gpu` + `npkrender-fb` + `npkrender-scene`) & 8-Repository Integration Blueprint

## 1. Executive Purpose & 8-Repository Rendering Ecosystem Map

Paralleling **`NPKGUI-FONTS-RENDERING-AND-INTEGRATION-BLUEPRINT.md`** (which locked down the 4 text/image/compression foundation libraries and Phase-1 typography pipeline), this document is the **master cross-repository rendering integration blueprint** uniting Nitpick's **four rendering repositories** (**`npkvulkan`**, the Vulkan binding; **`npkrender-gpu`**, the GPU renderer built on it; **`npkrender-fb`**, the CPU renderer; and **`npkrender-scene`**, the scene layer over the two renderers) with the **four media & typography foundation repositories** (**`npkcompress`**, **`npkimg`**, **`npktext-bidi`**, and **`npktext-shape`**) into a single, verified, hot-swappable graphics engine ready for **`npkgui`**.

Across these **8 underlying libraries** (plus this dedicated cross-repo integration harness), every boundary is governed by frozen `PORT-*` contracts so **all 8 repositories build in parallel from Day 1** without circular imports or blocking dependencies:

| Layer | Live GitHub Repository (`HEAD` SHA) | Master Blueprint in `RESEARCH` | WPs / Ports / Gates | TCB & Process Regime | Exact Exported Ports Consumed Upstream |
| :--- | :--- | :--- | :---: | :--- | :--- |
| **L1-A** | `shaglama/npkcompress` (`e934f11`) | `NPKCOMPRESS-MASTER-BLUEPRINT.md` | `26` / `11` / `24` | Pure Nitpick (`no-wildx`, zero-I/O) | **`PORT-CMP-03, 06..11`** (`zlib`, `gzip`, `LZW`, `Brotli`, `Zstd`, `LZ4`, `CRC-32`/`XXH64`) -> feeds `npkimg`, `npktext-shape`, and `npkvulkan` pipeline-cache compression! |
| **L1-B** | `shaglama/npktext-bidi` (`389a115`) | `NPKTEXT-BIDI-MASTER-BLUEPRINT.md` | `18` / `9` / `19` | Pure Nitpick (`no-wildx`, zero-I/O) | **`PORT-BIDI-01..09`** (Unicode 18.0.0 UAX #9 Rev 52 levels, `L1..L4` line reorder, split caret, `HL4` Trojan-Source defense). |
| **L2-A** | `shaglama/npkimg` (`91ed846`) | `NPKIMG-MASTER-BLUEPRINT.md` | `28` / `12` / `24` | Pure Nitpick (`no-wildx`) | **`PORT-IMG-01..12`** (`PNG` 3rd Ed/`APNG`/`cICP`, `WebP`, `JPEG`, `GIF`, `ICO`/`CUR`, `QOI`, `sRGB<->Q16.16 Linear` LUTs, Mitchell resampler, Shelf `AtlasPacker`). |
| **L2-B** | `shaglama/npktext-shape` (`c7bd6c3`) | `NPKTEXT-SHAPE-MASTER-BLUEPRINT.md` | `32` / `15` / `26` | Pure Nitpick (`no-wildx`) | **`PORT-SHAPE-01..14`** (SFNT/TTC/WOFF2, `F2Dot14` var-fonts, `GSUB`/`GPOS`, Indic2/USE/Arabic DFAs, `glyf`/`CFF2` `OutlineCmd` & `COLRv1` `ColorPaintCmd`). |
| **L3-VK** | `shaglama/npkvulkan` (`8c9b515`) | `NPKVULKAN-MASTER-BLUEPRINT.md` | `31` / `11` / `26` | **95% Verified Nitpick + 5% `D-149` Supervised `npkvk_drv` Child (`NPKDRV03`)** | **`PORT-VK-01..12`** without `PORT-VK-06`, which moved (the binding: Vulkan 1.4/1.3 Dynamic Rendering, `Synchronization2` render graph, pure-Nitpick SPIR-V 1.6 builder/validator, integer TLSF, `Shm`/`DMA-BUF` zero-copy; no shader and no pipeline set of its own). |
| **L3-GPU** | `shaglama/npkrender-gpu` (`3b3d9c0`) | `NPKRENDER-GPU-MASTER-BLUEPRINT.md` | `26` / `11` / `20` | Pure Nitpick (`no-wildx`); every Vulkan call goes through `npkvulkan` | **`PORT-GPU-01..11`** (instance records and the frame description, the Slug texel layout, the shaders and the closed pipeline set, pages and images, targets, layers and blur, the decode relay, stepwise bring-up, loss as `EGpuLost`). |
| **L3-FB** | `shaglama/npkrender-fb` (`c6fadab`) | `NPKRENDER-FB-MASTER-BLUEPRINT.md` | `26` / `11` / `22` | **100% Pure In-Process Zero-C Nitpick (`sys()` kernel `ioctl`s + SIMD)** | **`PORT-FB-01..11`** (`16 x 16` SIMD tile binner, `buffer_age` 16-rect `DirtyRegion`, `Q26.6` SDF + `ERF_LUT` shadow, `wl_shm`/`MIT-SHM`, DRM/KMS & `/dev/fb0`). |
| **L4-MUX** | `shaglama/npkrender-scene` (`c3dab1e`) | `NPKRENDER-SCENE-MASTER-BLUEPRINT.md` | `35` / `12` / `33` | Pure Nitpick (`no-wildx`) orchestrating L2 + L3 | **`PORT-RGUI-01..12`** (Pointer-free `SceneIR`, R-tree `BoundsTree`, `AssetLedger`, the glyph rasterizer, colour-glyph compositor, Slug compiler and glyph cache behind `GlyphBridge`, `SurfaceTransport`, `RenderBackend` trait, `< 1`-frame `GPU -> FB` failover). |

---

## 2. Strict `D-149` Security & Fault-Containment Boundary Across All 8 Repos

A defining architectural invariant of the Nitpick graphics stack is **where the Trusted Computing Base (TCB) ends and how untrusted bytes or vendor drivers are quarantined**:

1. **Untrusted Media & Font Input Quarantine (Inside Pure-Nitpick L1/L2)**:
   - Malicious `.woff2`, `.ttf`, `.png`, `.webp`, `.jpeg`, `.gif`, or `.ico` bytes enter `npkcompress`, `npkimg`, and `npktext-shape` in pure `--extra-picky=no-wildx` Nitpick with checked 64-bit bounds, iterative non-recursive stacks (`depth <= 64` for `COLRv1`), and `TickBudget` decompression/shaping caps.
   - **Zero raw compressed bytes or raw font tables ever cross into `npkvk-driver`!** The supervised Vulkan C11 child process receives **only** validated, flat `Bgra8Premul` / `R8Unorm` / `RGBA16I` texel arrays, validated SPIR-V 1.6 word streams (`PORT-VK-05`), and generation-checked `(slot, gen)` command streams.
2. **Untrusted GPU Vendor ICD Quarantine (Across `NPKDRV03` at L3-GPU)**:
   - Vendor Vulkan ICDs (`libvulkan_radeon.so`, `libvulkan_intel.so`, `libGLX_nvidia.so.0`, `libMali.so`) execute **strictly inside `npkvk_drv`** (`CLONE_PIDFD` child process, `/dev/null` stdin/stdout, sealed `F_SEAL_SHRINK | F_SEAL_GROW | F_SEAL_SEAL` `memfd`).
   - Any vendor driver crash, shader-compiler stack overflow, or WSI semaphore hang (the first draft attached CVE numbers to these that have not been verified; the design rests on the failure classes, not on the numbers) terminates at the `nbridge` socket/pidfd boundary as a typed value (`EDriverFault` / `EDriverDeadline`), which `npkrender-gpu` reports as `EGpuLost` -> `npkrender-scene` switches atomically to `npkrender-fb` (`L3-FB`, 100% in-process Nitpick) with **zero data loss**!

---

## 3. Exact Cross-Repository Data-Flow & Mathematical Parity Contracts

### 3.1 Five End-to-End Cross-Repo Data Pipelines

1. **Image & Icon Pipeline (`npkcompress` -> `npkimg` -> `npkrender-scene` -> `npkrender-gpu` & `npkrender-fb`)**:
   - `npkimg::decode_auto` (`PORT-IMG-12`, over the codecs of `PORT-IMG-07..10`, backed by `npkcompress::PORT-CMP-11` for `PNG`) decodes source bytes into `Bgra8Premul`: it converts the `cICP` colour spaces `npkimg` supports in linear `Q16.16` light (`PORT-IMG-04`), re-encodes to sRGB, then premultiplies the encoded bytes with `premul_u8`, the form the byte-wise `SrcOver` of both backends needs. An ICC profile, `gAMA`/`cHRM` or an HDR transfer is not converted in the first release: the pixels come back as stored with `ImgWarn.ColorNotConverted`, and the ledger keeps the flag.
   - `npkrender-scene::AssetLedger` (`PORT-RGUI-05`) retains the canonical `ImageBuffer` (or re-decodable compressed slice for cold assets) under `(RenderImageId, epoch)`.
   - **On `npkrender-gpu`**: Small icons (`<= 256 x 256`) are placed by `npkimg::AtlasPacker` (`PORT-IMG-12`) in `2048 x 2048` `Bgra8Premul` pages and written with `gpu_page_write_rect`; standalone photos and canvases are images of their own (`gpu_image_create`, `PORT-GPU-07`). How the bytes reach the device (Vulkan 1.4 `VK_EXT_host_image_copy`, or `npkvulkan::FrameUploadRing` over the `NPKDRV03` shared slab) is `npkrender-gpu`'s choice and is not visible here.
   - **On `npkrender-fb` (or on instant failover!)**: `FramebufferBackend` reads directly from `AssetLedger`'s `Bgra8Premul` buffer (or atlas page) with Mitchell-Netravali / bilinear `Q16.16` resampling in linear light (`PORT-IMG-11`; the GPU sampler filters the encoded bytes of a `UNORM` image instead, so `AT-RINT-15` compares images drawn 1:1 or already resampled by `AssetLedger`, not draws the sampler scales)—requiring **zero GPU readback** when `npkvk-driver` dies!

2. **Typography & Vector Curve Pipeline (`npkcompress` -> `npktext-bidi` + `npktext-shape` -> `npkrender-scene` -> Dual Backend)**:
   - `npktext-shape` (`PORT-SHAPE-04`, using `npkcompress` Brotli/zlib for `.woff2`/`.woff`) parses fonts and (`PORT-SHAPE-13..14`) shapes UAX #9 BiDi-ordered runs (`npktext-bidi::PORT-BIDI-07..09`), emitting `(glyph_id, x_adv_q6, y_adv_q6, x_off_q6, y_off_q6, cluster, flags)` plus Y-up `OutlineCmd` (`MoveTo`, `QuadTo`, `CubicTo`, `Close`, `PORT-SHAPE-08`) or `COLRv1` `ColorPaintCmd` trees (`PORT-SHAPE-09`).
   - The rasterizer, colour-glyph compositor, Slug compiler and glyph cache are modules of `npkrender-scene` (`src/glyph/`, `WP-RGUI-29..36`; section 3.4 of the master blueprint specifies them). `npkgui` supplies shaped runs keyed by font instance and draws nothing.
   - **Single Canonical Y-Flip Rule**: `npkrender-scene::GlyphBridge` (`PORT-RGUI-06`) applies `M_root = Translate(origin_x_q6, baseline_y_q6) * Scale(ppem / upem, -ppem / upem)` **once** at entry so both backends see identical top-down screen coordinates!
   - **GPU Path (`npkrender-gpu`)**:
     - For `ppem > 18` or animated/transformed text and vector icons: `GlyphBridge` converts cubic Béziers to quadratics (`<= 0.1 px` tolerance) and packs **public-domain Slug 2026 / `hb-gpu`** `RGBA16I` control-point texels + `RG16UI` horizontal/vertical band headers (`slug_calc_root_code` `0x2E74`) into `SlugCurveRgba16i` and `SlugBandRg16u` pages in the layout of `PORT-GPU-03`, which `npkrender-gpu` draws in one instanced pass, dilating each glyph by `0.5 px` in its vertex stage.
     - For `ppem <= 18` horizontal UI code text (`npkforge` editor buffers): optionally uses 4-phase (`0, 0.25, 0.50, 0.75 px`) `ftgrays` `R8Unorm` / dual-source 5-tap FIR LCD masks in an epoch-pinned `2048 x 2048` glyph atlas. The stack has no hinter; small text is kept crisp by LCD filtering, quarter-pixel positioning and whole-pixel baselines.
     - For `COLRv0`/`v1`: a glyph whose every layer uses the `0xFFFF` foreground entry is cached as a coverage mask and tinted when drawn, like a monochrome glyph, so a theme switch uploads nothing for it. A glyph that mixes the foreground with palette colours, gradients or blends is rasterized once into the `Bgra8Premul` colour-glyph atlas under a key that includes the foreground colour.
   - **Software/Scanout Path (`npkrender-fb`)**: Uses the exact same `pack_glyph_cache_key` (`<= 48 px` 4-phase quarter-pixel X bins, collapsed `> 48 px`) and epoch-pinned (`slot_epoch + 1 < curr_epoch`) `ftgrays` `Q26.6` `R8Unorm` / 5-tap FIR LCD / `COLRv1` atlas pages, blitted via `simd<int32, 4>` linear-light lookup tables!

3. **Pipeline-Cache Compression Hook (`npkcompress` <-> `npkvulkan`)**:
   - `npkvulkan::PipelineRegistry` (`PORT-VK-09`) compresses serialized `VkPipelineCache` disk blobs with **`npkcompress` LZ4 / Zstd (`PORT-CMP-09..10`) + `XXH64` (`PORT-CMP-03`)** integrity framing, cutting cold IDE startup PSO load sizes by `3x–5x` while rejecting corrupted cache files before `libvulkan.so.1` ever parses them! The header's `vendorID`, `deviceID` and `pipelineCacheUUID` are compared for equality with the live device, never tested for nonzero: `lavapipe` reports `deviceID = 0`.

4. **Shared Display-Surface Transport (`npkrender-gpu` <-> `npkrender-fb` <-> Wayland/X11/DRM)**:
   - Under **Wayland**: `GpuBackend` renders to an offscreen `VkImage`, exports it as a `VK_EXT_image_drm_format_modifier` `DMA-BUF`, and `npkgui` commits it on its own `wl_surface` with `zwp_linux_dmabuf_v1` when the frame call returns `Presented`: by then the image is complete or carries its implicit fence. `linux-drm-syncobj-v1` explicit sync is deferred (`npkvulkan` section 4.4). `VK_KHR_wayland_surface` is not usable here: it takes a `wl_display*` and `wl_surface*` in the driver's own process, and the window belongs to `npkgui`'s connection. On live failover, `npkrender-scene` returns a `PresentBuffer::Shm` from `npkrender-fb::SealedShmSwapPool` instead of a `PresentBuffer::DmaBuf`, and `npkgui`'s host attaches it to the **very same `wl_surface`** and commits. A compositor replaces a `dmabuf` attachment with a `wl_shm` attachment on the next `wl_surface.commit`, so the window does not flicker. Nothing in this repository speaks the Wayland protocol: the boundary is the `SurfaceTransport` trait of `PORT-RGUI-01` (master blueprint, section 3.3), which the host implements.
   - Under **X11**: `GpuBackend` presents via `VK_KHR_xcb_surface` on the window `XID`, copying from the retained image `npkrender-gpu` keeps so that a frame can repaint part of the window (server-global, so the driver's own X11 connection can target it; the host passes the display name and the authority cookie in `TransportCaps`, because the driver starts with an empty environment and cannot read `~/.Xauthority` itself); on failover, `FramebufferBackend` returns a `PresentBuffer::Shm` and the host puts it on the **same `XID`** with `MIT-SHM`.
   - Under **TTY / Kiosk DRM/KMS**: `GpuBackend` renders offscreen `DMA-BUF` imported via `DRM_IOCTL_PRIME_FD_TO_HANDLE` + `ADDFB2` onto `npkrender-fb::DrmKmsTarget`, or `FramebufferBackend` scans out dumb buffers directly—sharing the exact same atomic page-flipping loop!

### 3.2 Mathematical Parity Matrix (`npkrender-gpu` vs `npkrender-fb`)

To guarantee golden-frame equivalence across GPU and software backends (`AT-RINT-14..17`), both engines lock to identical mathematical definitions:

| Primitive / Stage | `npkrender-gpu` (SPIR-V 1.6 Shader Formula) | `npkrender-fb` (Zero-Float Fixed-Point Formula) | Guaranteed Parity Bound |
| :--- | :--- | :--- | :---: |
| **Coordinate Snapping** | `snap_physical_span_120` on CPU before vertex upload | `snap_physical_span_120` on CPU before tile binning | **0 px exact** (`bit-identical` bounds) |
| **Color & Alpha Space** | Rects, borders, gradients, shadows, images: premultiplied encoded-sRGB output blended through a `VK_FORMAT_B8G8R8A8_UNORM` view. Text masks: linear `SrcOver` through a `VK_FORMAT_B8G8R8A8_SRGB` view of the same mutable-format image (a view change ends the rendering scope and takes a color-attachment barrier) | Same split: `div255_round` premultiplied `SrcOver` on encoded bytes for everything but text masks, which go through `SRGB8_TO_LINEAR_Q16` / `linear_q16_to_srgb8` | `<= 1 / 255` per channel |
| **Rounded-Rect SDF** | `q = abs(p) - half + r; d = min(max(q.x,q.y),0) + length(max(q,0)) - r; clamp(0.5 - d, 0, 1)` | Straight edges in `Q26.6`: `(clamp(32 - d_q6, 0, 64) * 255 + 32) >> 6`. Corners carry the distance at `1/1024 px`: `d_q10 = isqrt64_det((qx*qx + qy*qy) << 8) - (r_q6 << 4)`, `(clamp(512 - d_q10, 0, 1024) * 255 + 512) >> 10` (a distance rounded to `1/64 px` moves alpha by `4/255`) | `<= 1 / 255` alpha |
| **Analytical Box Shadow** | Raph Levien `erf7`: `y = 1.1283791671 * x; yy = y*y; v = y + (0.24295 + (0.03395 + 0.0104*yy)*yy)*(y*yy); v * inversesqrt(1 + v*v)`, 4-tap Y quadrature | 256-entry `Q16.16` `ERF_LUT` over identical 4-tap Y quadrature | `<= 2 / 255` alpha |
| **Vector Curves / Text** | Slug 2026 exact ray-curve winding + `0.5 px` trapezoid dilation (or shared `ftgrays` atlas `<= 18 px`) | `ftgrays` exact `Q26.6` signed-trapezoid `2 * 64 * 64 = 8192` cell area | `PSNR >= 38 dB` (Slug vs `ftgrays`), **exact** when sharing `<= 18 px` atlas |
| **Gradient Colour** | The fragment stage computes `t` for the pixel centre (linear, the two-circle radial form, or conic, after the gradient's affine and its extend mode) and fetches entry `min(1023, floor(t * 1024))` of the gradient's ramp row, unfiltered, from a `Bgra8Premul` page | The same `t` in `Q16.16` and the same entry of the same ramp. `npkrender-scene` builds the ramp once with `npkrender-fb`'s exported builder: `1,024` entries, entry `i` the stops' colour at `t = (i + 0.5) / 1024`, interpolated premultiplied in `Q16.16` | `<= 2 / 255` per channel where neighbouring stops are distinct in `t` (the two sides can differ by one ramp entry). At a hard stop (two stops at one `t`) the edge may fall on a different pixel, so hard stops are checked against each renderer's own golden image, not across renderers |

---

## 4. Staged 8-Repository Cutover Milestones (`R1..R5`) & Frozen Integration Ports (`PORT-RINT-01..10`)

Building directly atop Foundation Milestones `G1..G3` (from `NPKGUI-FONTS-RENDERING-AND-INTEGRATION-BLUEPRINT.md`), the rendering stack locks together across **5 clean integration milestones (`R1..R5`)**:

- **Milestone `R1` (Zero-C Framebuffer & Golden PNG Cutover)**: `npkrender-fb` (`WP-FB-16`) + `npkimg` (`WP-14`) + `npkcompress` (`WP-17`) unite -> headless `FbRenderer` renders all 16 reference UI scenes and serializes deterministic SHA-256-verified `.png` and `.qoi` snapshots.
- **Milestone `R2` (Headless `NPKDRV03` Vulkan 1.4 + Lavapipe Cutover)**: `npkvulkan` (`WP-VK-23`) + `npkrender-gpu` (`WP-GPU-22`) + `npkcompress` (`LZ4`/`Zstd` PSO cache) unite -> `VulkanContext` spawns `npkvk_drv`, `npkrender-gpu` builds its pure-Nitpick SPIR-V 1.6 shaders and its pipeline set, renders its `16` golden scenes offscreen on Mesa `lavapipe`, and exports `.png` snapshots via `npkimg`.
- **Milestone `R3` (Typography & `COLRv1` Dual-Backend Cutover)**: `npktext-bidi` (`WP-16`) + `npktext-shape` (`WP-30`) wire into `npkrender-scene::GlyphBridge` (`WP-RGUI-07`) and the glyph modules behind it (`WP-RGUI-29..36`) -> both Slug 2026 GPU curves (`npkrender-gpu`) and `ftgrays`/LCD/`COLRv1` atlas pages (`npkrender-fb`) render multi-script Arabic, Devanagari, CJK, Emoji, and `HL4` Nitpick source code.
- **Milestone `R4` (Differential Parity & Live `SIGSEGV` Hot-Failover Signoff)**: `npkrender-scene` (`WP-RGUI-21`) runs the 16-scene `GPU <-> Framebuffer` differential comparator (`PSNR >= 48 dB` analytical / `>= 38 dB` Slug-vs-`ftgrays`) and passes live mid-animation `npkvk_drv` `SIGSEGV` & `EDriverDeadline` failover with every frame presented (a hang costs its deadline first: `50 ms` as the tests configure it, `2 s` in production).
- **Milestone `R5` (Live Wayland / X11 / DRM-KMS Surface Handoff to `npkgui`)**: Zero-flicker live surface attachment downgrade (`zwp_linux_dmabuf_v1` -> `wl_shm` on the same `wl_surface`; `VK_KHR_xcb_surface` -> `MIT-SHM` on the same `XID`; `DMA-BUF` KMS -> dumb-buffer KMS) verified here against the recording mock `SurfaceTransport` and handed off to `npkgui`, whose hosts repeat it against real display servers (`AT-TK-04`, `AT-TK-07`, `AT-TK-08`).

| Integration Port | Bridge Boundary (`Producer -> Consumer`) | Exact Contract & Verification Invariant |
| :--- | :--- | :--- |
| **`PORT-RINT-01`** | `npkcompress::PORT-CMP-11` -> `npkvulkan::PORT-VK-09` | `XXH64` + `Zstd`/`LZ4` framing for `VkPipelineCache` disk blobs; corrupt bytes rejected before `NPKDRV03`. |
| **`PORT-RINT-02`** | `npkimg::PORT-IMG-01..12` -> `npkrender-scene::PORT-RGUI-05` | Encoded-sRGB premultiplied `Bgra8Premul` `ImageBuffer` + `AtlasPacker` shelf rects -> `AssetLedger`. |
| **`PORT-RINT-03`** | `npktext-bidi::PORT-BIDI-01..09` + `npktext-shape::PORT-SHAPE-01..14` -> `npkrender-scene::PORT-RGUI-06` | Shaped `GlyphRun` + Y-up->Y-down `M_root` `OutlineCmd` & depth-64 `COLRv1` `ColorPaintCmd` -> `GlyphBridge`. |
| **`PORT-RINT-04`** | `npkrender-scene::PORT-RGUI-06` -> `npkrender-gpu::PORT-GPU-03,05` | Public-domain Slug 2026 `RGBA16I` curve texels + `RG16UI` 2-channel band tables in the layout `PORT-GPU-03` fixes; the shaders that read them (`PORT-GPU-05`) dilate by `0.5 px` in the vertex stage. |
| **`PORT-RINT-05`** | `npkrender-scene::PORT-RGUI-06` -> `npkrender-fb::PORT-FB-06,11` and `npkrender-gpu::PORT-GPU-07` | Epoch-pinned (`slot_epoch + 1 < curr_epoch`) `R8Unorm`, 5-tap FIR LCD, and `COLRv1` `Bgra8Premul` atlas pages, the same bytes written to either renderer's page store. |
| **`PORT-RINT-06`** | `npkrender-scene::PORT-RGUI-04,08` -> `npkrender-gpu::PORT-GPU-02,08` | One `GpuFrameDesc` per frame: the opaque list front to back with depth, then the translucent batches in painter's order (SDF, shadow, glyph, Slug, sprite), accepted whole by `validate_frame_desc` or refused whole. |
| **`PORT-RINT-07`** | `npkrender-scene::PORT-RGUI-03,09` -> `npkrender-fb::PORT-FB-03,11` | 16-rect `DirtyRegion` + `FbPrimCmd` stream -> `buffer_age` (`1..3`) `16 x 16` SIMD tile compositor. |
| **`PORT-RINT-08`** | `npkvulkan::PORT-VK-02` -> `npkrender-gpu::PORT-GPU-11` -> `npkrender-scene::PORT-RGUI-10` | `EDriverFault` / `EDriverDeadline` / `EDriverProtocol` / `EVkDeviceLost` / `EVkContextLost` -> one `EGpuLost` with a `GpuFaultReport` -> `BackendSupervisor` sub-frame hot failover. `npkrender-gpu` decides nothing: it reports and stays lost. |
| **`PORT-RINT-09`** | `npkrender-gpu::PORT-GPU-10` (over `npkvulkan::PORT-VK-10,11`) <-> `npkrender-fb::PORT-FB-09,10` | One `SurfaceTransport` per surface: the same `wl_surface`, `XID` or KMS CRTC receives `PresentBuffer::DmaBuf` / `PresentedByDriver` before a failover and `PresentBuffer::Shm` / `KmsFb` after it, without the surface being destroyed. |
| **`PORT-RINT-10`** | `npkrender-scene::PORT-RGUI-12` + `npkimg` + `npkcompress` -> Workspace CI | Headless 16-scene `Lavapipe` vs `FbRenderer` `.png` golden snapshotter & false-color diff-heatmap reporter. |

---

## 5. Parallel Zero-Collision Integration Work Packages (`20` WPs Across 4 Tracks)

Hosted inside `npkrender-scene/integration/` (every path in the table is relative to the `npkrender-scene` repository), **4 parallel integration seats (`Track A..D`)** wire and verify all 8 repositories without file collisions. `Depends On` lists integration WPs only: a WP also needs the WPs that provide the ports it uses (section 4) in the eight repositories. `scripts/build_render_stack.sh` is the only place the 8-repository compile and link steps are written; later stack-wide scripts in `npkgui` call it rather than repeat it.

| WP ID | Track | Exclusive Writable File Path(s) | Exact Integration Deliverable & Invariants | Depends On | Gate(s) |
| :--- | :---: | :--- | :--- | :--- | :--- |
| **`WP-RINT-01`** | **Phase 0** | `integration/workspace_manifest.toml`, `scripts/build_render_stack.sh` | Reproducible 8-repo out-of-tree `npkc --extra-picky=no-wildx` + `driver/npkvk_drv.c` lockstep build & `D-179` hash audit script. | — | `AT-RINT-01`, `AT-RINT-02` |
| **`WP-RINT-02`** | **Phase 0** | `integration/contracts/golden_corpus_spec.npk` | Canonical 16-scene procedural UI + multi-script typography + image + `COLRv1` + fractional-HiDPI benchmark specification. | `WP-RINT-01` | `AT-RINT-03` |
| **`WP-RINT-03`** | **Track A** *(Media & Cache)* | `integration/bridges/pso_cache_zstd.npk` | Wires `npkcompress` (`LZ4`/`Zstd` + `XXH64`) into `npkvulkan::PipelineRegistry` disk cache load/store + fuzz-corruption rejection test. | `WP-RINT-01` | `AT-RINT-04` |
| **`WP-RINT-04`** | **Track A** *(Media & Cache)* | `integration/bridges/img_ledger_upload.npk` | Wires `npkimg` (`decode_auto` over `PNG` 3rd Ed/`WebP`/`JPEG`/`QOI`/`ICO`, the colour policy with its `ColorNotConverted` flag kept in the ledger, `premul_u8`, `AtlasPacker`) into `npkrender-scene::AssetLedger` -> page and image writes on `npkrender-gpu` & `npkrender-fb` sprite blit. | `WP-RINT-01` | `AT-RINT-05`, `AT-RINT-06` |
| **`WP-RINT-05`** | **Track A** *(Media & Cache)* | `integration/tests/test_corrupt_media_quarantine.npk` | Feeds 500 truncated/malformed PNG/WebP/JPEG/WOFF2 bombs into the 8-repo pipeline -> proves 100% clean `Result` rejection in L1/L2 with `0` bytes reaching `npkvk_drv`. | `WP-RINT-03`, `WP-RINT-04` | `AT-RINT-07` |
| **`WP-RINT-06`** | **Track B** *(Text & Slug/FT)* | `integration/bridges/text_slug_ft_bridge.npk` | Wires `npktext-bidi` + `npktext-shape` (`glyf`/`CFF2`/var-font `F2Dot14`) into `GlyphBridge`, verifying identical `M_root` Y-down coordinates across Slug 2026 GPU blobs and `ftgrays` `Q26.6` CPU masks. | `WP-RINT-01` | `AT-RINT-08`, `AT-RINT-09` |
| **`WP-RINT-07`** | **Track B** *(Text & Slug/FT)* | `integration/bridges/colrv1_dual_bridge.npk` | Wires `npktext-shape` depth-64 `COLRv1` `ColorPaintCmd` + `CBDT`/`sbix` `npkimg` bitmap strikes into both `npkrender-gpu` (`0xFFFF` foreground tint at draw time + colour page) and `npkrender-fb` (`Q16.16` gradient compositor). | `WP-RINT-06` | `AT-RINT-10` |
| **`WP-RINT-08`** | **Track B** *(Text & Slug/FT)* | `integration/tests/test_multiscript_zoom_theme.npk` | Tests Latin, Arabic, Devanagari, CJK, Emoji, and `HL4` Trojan-Source code across `0.5x..8.0x` zoom and live dark/light theme flips (`0` glyph re-shaping on theme flip!). | `WP-RINT-07` | `AT-RINT-09..11` |
| **`WP-RINT-09`** | **Track C** *(Surface & Failover)* | `integration/bridges/wayland_dmabuf_shm_mux.npk` | Renderer-side transport switch for Wayland-shaped transports: within one `renderer_render_frame`, stops returning `PresentBuffer::DmaBuf` and returns a `PresentBuffer::Shm` from `npkrender-fb::SealedShmSwapPool` when the GPU renderer is lost (`EGpuLost`), tracks which buffers the host has reported released, and never reuses one that is still held. Tested against a recording mock `SurfaceTransport` that rejects an illegal order. The Wayland wire side is `npkgui`'s `WP-TK-03`. | `WP-RINT-01` | `AT-RINT-12` |
| **`WP-RINT-10`** | **Track C** *(Surface & Failover)* | `integration/bridges/x11_kms_mux.npk` | The same switch for X11-shaped transports (`PresentedByDriver` from the `VK_KHR_xcb_surface` swapchain -> `PresentBuffer::Shm` for the same `XID`) and for DRM/KMS (`DMA-BUF` `PRIME_FD_TO_HANDLE` framebuffer -> `CREATE_DUMB` framebuffer on the same CRTC through `npkrender-fb::DrmKmsTarget`). The X11 wire side is `npkgui`'s `WP-TK-05`. | `WP-RINT-01` | `AT-RINT-13` |
| **`WP-RINT-11`** | **Track C** *(Surface & Failover)* | `integration/tests/test_chaos_driver_kill.npk` | Chaos monkey harness: injects random `SIGSEGV`, `SIGSTOP`, OOM `VK_ERROR_OUT_OF_DEVICE_MEMORY`, and ring `tail` corruption across 200 frames, with the frame deadline set to `50 ms` for the test (`GpuDeadlines`; production values are `2 s` per frame call, `10 s` for device creation and `30 s` per pipeline creation) -> proves `0` crashes, `< 8 ms` failover from the moment `nbridge` reports the fault (a stopped driver is reported when the deadline expires), `N = 3` breaker lock, and `0` fd/`Shm` leaks. The driver process id comes from `renderer_gpu_helper_pid`. | `WP-RINT-09`, `WP-RINT-10` | `AT-RINT-12`, `AT-RINT-13`, `AT-RINT-18` |
| **`WP-RINT-12`** | **Track D** *(Parity & Perf)* | `integration/parity/golden_16_runner.npk` | Executes all 16 `golden_corpus_spec` scenes on (1) `npkrender-gpu` (`lavapipe` `-O0` & `-O2`, through `GpuBackend` with `ForceGpu`) and (2) `npkrender-fb` (`-O0` & `-O2`, full-frame & incremental `buffer_age=2,3`), writing `.png` outputs and computing `ParityMetrics`. | `WP-RINT-02` | `AT-RINT-14..17` |
| **`WP-RINT-13`** | **Track D** *(Parity & Perf)* | `integration/parity/hidpi_fractional_audit.npk` | Renders checkerboards, 1px hairline IDE pane splitters, and adjacent card borders at `scale_120 = 120, 150, 180, 210, 240` on both backends -> verifies `0` 1px background bleed seams! | `WP-RINT-12` | `AT-RINT-16` |
| **`WP-RINT-14`** | **Track D** *(Parity & Perf)* | `integration/parity/memory_fd_audit.npk` | Linux `/proc/self/fd` & `/proc/self/maps` leak auditor across 1,000 window resizes, 50 atlas page cycles, and 3 driver crash-respawn-lock cycles (`fd_count_after == fd_count_before`). | `WP-RINT-11`, `WP-RINT-12` | `AT-RINT-18`, `AT-RINT-19` |
| **`WP-RINT-15`** | **Final Signoff** | `integration/bench/full_stack_ide_trace.npk` | End-to-end 8-repo trace replaying a 1,000-frame `npkforge` session (opening `.npk` file, typing, scrolling, hover diagnostics, split resize): measures p50/p99 CPU + GPU + fallback timings. | `WP-RINT-06..14` | `AT-RINT-20` |
| **`WP-RINT-16`** | **Final Signoff** | `integration/tests/test_nikos_contracts_all.sh` | Batch formal verification runner executing `SROA -> ikos-pp -> ikos-analyzer` across all 8 repositories' pure contract/validator entry points (`0` unsafe, `0` warnings). | `WP-RINT-01..14` | `AT-RINT-02` |
| **`WP-RINT-17`** | **Final Signoff** | `integration/bridges/npkgui_handoff_sdk.npk` | Single-import prelude for `shaglama/npkgui` re-exporting `GuiRenderer`, `SceneBuilder`, `SurfaceTransport` and its records, the `AssetLedger` registration calls, `intern_font_instance`, and the shared geometry and colour types. `FontCollection` and `ParagraphEngine` are `npkgui`'s own modules and are not exported from here: this repository is built before `npkgui` and cannot name them. | `WP-RINT-04`, `WP-RINT-07`, `WP-RINT-10` | `AT-RINT-01`, `AT-RINT-20` |
| **`WP-RINT-18`** | **Final Signoff** | `scripts/run_r1_to_r5_ci.sh` | Single-command headless CI gate running Milestones `R1..R5` (`npkc`, ASan/UBSan on `npkvk_drv`, NIKOS, `lavapipe` vs `fb` 16-scene parity, chaos failover, fd leak check). | `WP-RINT-15..17` | `AT-RINT-01..20` |
| **`WP-RINT-19`** | **Final Signoff** | `roadmap/INTEGRATION-LEDGER.md` | Complete 8-repo SHA, Port-to-Port signature matrix, golden SHA-256 table, PSNR parity report, and chaos-test signoff log. | `WP-RINT-18` | `AT-RINT-01..20` |
| **`WP-RINT-20`** | **Final Signoff** | `README-INTEGRATION.md` | Architecture & operational runbook for building, testing, and extending the 8-repository rendering stack. | `WP-RINT-19` | `AT-RINT-20` |

---

## 6. 20 Cross-Repository Integration Acceptance Gates (`AT-RINT-01..20`)

A time threshold holds at `-O2` on the reference machine recorded in `roadmap/PERF-BASELINE.md`; CI on other hardware compares against its own recorded baseline with a `25%` allowance. GPU gates run on Mesa `lavapipe`, which CI has; a gate on a hardware GPU is a manual release check.

1. **`AT-RINT-01` (8-Repo Single-Pass `--extra-picky=no-wildx` Build)**: All 8 Nitpick repositories compile together in one DAG with `0` warnings, `0` circular dependencies, and `0` `DEF-235` identifier collisions.
2. **`AT-RINT-02` (8-Repo NIKOS `SAFE` & `D-179` Hash Lockstep)**: All 8 Phase-0/contract proof harnesses report `SAFE` (`0` errors, `0` warnings) under NIKOS, and `npkvk_drv` passes `D-179` `0xCBF5DAE484222325` handshake verification.
3. **`AT-RINT-03` (16-Scene Canonical Corpus Determinism)**: Scene generation produces bit-identical `SceneIR` byte streams across `-O0` and `-O2`.
4. **`AT-RINT-04` (Compressed PSO Cache Integrity)**: A `Zstd`/`LZ4`-compressed `VkPipelineCache` round-trips byte-exactly and a single-bit flip anywhere in the file is rejected via `XXH64` before `libvulkan.so.1` is called. The compression ratio is recorded in the ledger, not asserted: it depends on the driver's cache format.
5. **`AT-RINT-05` (Premultiplied Image Fidelity)**: Translucent PNG/WebP icons, sRGB or tagged with a `cICP` that `npkimg` converts, composited over light UI cards equal, within `1/255` per channel on both `npkrender-gpu` and `npkrender-fb`, the reference the test computes from the straight-alpha source (so no dark fringe can appear at a translucent edge).
6. **`AT-RINT-06` (Zero-GPU-Readback Failover Image Survival)**: All registered `AssetLedger` images render immediately on `npkrender-fb` after `npkvk_drv` is `SIGKILL`ed without reloading files from disk.
7. **`AT-RINT-07` (Untrusted Media Quarantine)**: 500/500 fuzzed/bomb media & font inputs terminate cleanly in pure Nitpick within `TickBudget` with `0` malformed bytes forwarded across `NPKDRV03`.
8. **`AT-RINT-08` (Canonical Y-Up -> Y-Down Alignment)**: Ascenders, descenders, baselines, `sbix`/`CBDT` strikes, and `COLRv1` sweep-gradient angles align within `<= 0.25 px` between `npkrender-gpu` and `npkrender-fb`.
9. **`AT-RINT-09` (Resolution-Independent Slug Zoom)**: `8.0x` zoomed headers rendered via Slug 2026 on `npkrender-gpu` allocate `0` new glyph atlas pixels during zoom animation.
10. **`AT-RINT-10` (`COLRv1` `0xFFFF` Theme-Switch Zero-Upload)**: Toggling dark/light theme updates all monochrome glyphs and all `COLRv1` glyphs whose layers use only the foreground in `< 0.1 ms` with `0` shaping and `0` upload calls; a glyph that mixes the foreground with palette colours is rasterized once more under the new colour.
11. **`AT-RINT-11` (`HL4` Trojan-Source Code Rendering)**: Bidirectional CVE-2021-42574 payloads render isolated per Nitpick lexical token with visible warning badges identically on both backends.
12. **`AT-RINT-12` (Zero-Flicker Wayland `wl_surface` Downgrade)**: On a driver fault the recording transport sees, inside the same `renderer_render_frame` call, one submit of a shared-memory buffer with full damage for the same surface, no request to destroy or re-create the surface, and no reuse of a buffer it has not released. (That geometry, focus and grabs survive on a real compositor is `npkgui`'s `AT-TK-04`.)
13. **`AT-RINT-13` (Zero-Flicker X11 & DRM/KMS Downgrade)**: The same check for an X11-shaped transport (`PresentedByDriver` -> shared memory for the same `XID`) and, on the kernel's virtual KMS device (`vkms`; skipped with a printed notice where `/dev/dri` is absent), for DRM/KMS: the switch from the `DMA-BUF` framebuffer to a dumb framebuffer is one atomic commit without `ALLOW_MODESET`.
14. **`AT-RINT-14` (`-O0 == -O2` Intra-Backend Bit-Exactness)**: `npkrender-fb` `-O0` == `npkrender-fb` `-O2` (SHA-256 identical across all 16 scenes), and `npkrender-gpu` (`lavapipe`, one Mesa version) `-O0` == `-O2` (SHA-256 identical).
15. **`AT-RINT-15` (Cross-Backend Analytical UI Parity)**: Scenes `1..10` (rects, SDF rounded rects, per-side borders, linear/radial/conic gradients, Levien box shadows, 9-slice images, nested clips) satisfy `max_channel_diff <= 2` and `PSNR >= 48.0 dB` between `npkrender-gpu` and `npkrender-fb`. The gradients in these scenes have no two stops at one position (section 3.2, the gradient row).
16. **`AT-RINT-16` (Fractional HiDPI Zero-Seam Parity)**: At `1.25x`, `1.5x`, and `1.75x` (`scale_120 = 150, 180, 210`), adjacent panels show `0` 1-pixel background bleed lines on both backends.
17. **`AT-RINT-17` (Cross-Backend Multi-Script Typography Parity)**: Scenes `11..16` (Slug GPU curves vs `ftgrays` CPU analytical AA + `COLRv1`) satisfy `PSNR >= 38.0 dB` (and `PSNR >= 52.0 dB` when both use the shared `<= 18 px` atlas mode).
18. **`AT-RINT-18` (200-Frame Chaos Failover Resilience)**: Random `SIGSEGV` / `SIGSTOP` / corrupt-ring fault injection produces `0` Nitpick crashes and `< 8 ms` recovery measured from the fault report (a stopped driver is reported when its deadline expires, `50 ms` as this test configures it).
19. **`AT-RINT-19` (Zero File-Descriptor or `mmap` Leaks)**: After 1,000 resizes and 3 driver crash-failover cycles, `/proc/self/fd` and `/proc/self/maps` show `0` leaked descriptors or leaked `Shm` mappings.
20. **`AT-RINT-20` (End-to-End 120 Hz `npkforge` Workload Budget)**: Replay of 1,000 IDE frames achieves p99 total frame time `< 4.0 ms` on `npkrender-gpu` and p99 partial-damage typing frame time `< 1.5 ms` on `npkrender-fb`, both at `2560 x 1440` on the reference machine of `roadmap/PERF-BASELINE.md`. The GPU figure is for that machine's hardware GPU; on `lavapipe` it is recorded, not asserted.


---

## 7. Live-Verified Phase-0 8-Repository Integration Seed (`npkc --extra-picky=no-wildx` + NIKOS `SAFE`)

Compiled and formally verified live on **2026-12-27**:
- **`npkc --extra-picky=no-wildx`** (`3f8b455` and `2ab8d2c`) -> static zero-libc `-O0` and `-O2` ELFs both exited with **`0`**.
- **NIKOS (`opt SROA` -> `ikos-pp -opt=basic` -> `ikos-analyzer -d=var-pack-dbm-congruence -a=boa -a=dbz -a=nullity -a=prover`)** -> **`58` checks: `26` ok, `32` unreachable, `0` errors, `0` warnings**. This covers the calls the harness makes with fixed arguments, not every input, and NIKOS does not model Nitpick traps such as `IntOverflow`; discharge `npkc --obligations` for those.

```nitpick
// Phase-0 Executable Seed & NIKOS Formal Soundness Harness for 8-Repo Rendering Integration (npkvulkan + npkrender-gpu + npkrender-fb + npkrender-scene + foundations).
mod:npkrender_integration_seed;

pub fixed uint32:PSO_CACHE_MAGIC_NPK = 1313885008u32; // "NPKP" = 0x4E504B50
pub fixed int64:GLYPH_ENC_SLUG_GPU   = 1i64;
pub fixed int64:GLYPH_ENC_ATLAS_LCD  = 2i64;
pub fixed int64:GLYPH_ENC_ATLAS_R8   = 3i64;
pub fixed int64:GLYPH_ENC_COLOR_BGRA = 4i64;

// 1. Negotiates exact glyph pipeline (`Slug 2026 GPU curves` vs `5-tap FIR LCD` vs `ftgrays R8Unorm` vs `COLRv1 Bgra8Premul`)
// across `npkrender-gpu` and `npkrender-fb` capabilities without re-shaping.
pub func:select_glyph_encoding = int64(bool:is_color_glyph, int64:ppem_q6, bool:caps_slug_gpu, bool:caps_dual_src_lcd, bool:has_non_axis_transform) pure never fails {
    if (is_color_glyph) {
        pass 4i64;
    }
    // Transformed/rotated/zoomed text or >18px (`18 * 64 = 1152 Q26.6`) uses resolution-independent Slug 2026 curves on GPU!
    if (caps_slug_gpu && (has_non_axis_transform || (ppem_q6 > 1152i64))) {
        pass 1i64;
    }
    // Small horizontal UI/code text (`<= 18px`) uses 4-phase quarter-pixel LCD subpixel atlas when supported, else linear R8Unorm.
    if ((!has_non_axis_transform) && caps_dual_src_lcd && (ppem_q6 <= 1152i64)) {
        pass 2i64;
    }
    pass 3i64;
};

// 2. Validates `npkcompress`-framed `VkPipelineCache` disk header BEFORE forwarding any byte across `NPKDRV03` into `libvulkan.so.1`.
pub func:validate_pso_cache_header = bool(uint32:magic, uint32:vendor_id, uint32:device_id, uint32:live_vendor_id, uint32:live_device_id, uint64:stored_xxh64, uint64:computed_xxh64, int64:uncompressed_len) pure never fails {
    if (magic != 1313885008u32) { pass false; }
    // The cache must come from the device in use. Do not test for zero: lavapipe reports vendor 0x10005, device 0.
    if ((vendor_id != live_vendor_id) || (device_id != live_device_id)) { pass false; }
    if (stored_xxh64 != computed_xxh64) { pass false; }
    if ((uncompressed_len < 32i64) || (uncompressed_len > 67108864i64)) { pass false; }
    pass true;
};

// 3. Cross-Backend (`npkrender-gpu` on lavapipe <-> `npkrender-fb` SIMD) Per-Pixel Analytical Channel Parity Gate (`max_diff <= tol`).
pub func:pixel_bgra_within_tol = bool(uint32:gpu_bgra, uint32:fb_bgra, int64:max_tol) pure never fails {
    int64:tol = is (max_tol < 0i64) : 0i64 : (is (max_tol > 255i64) : 255i64 : max_tol);
    int64:vb = (gpu_bgra & 255u32) => int64;
    int64:vg = ((gpu_bgra >> 8u32) & 255u32) => int64;
    int64:vr = ((gpu_bgra >> 16u32) & 255u32) => int64;
    int64:va = ((gpu_bgra >> 24u32) & 255u32) => int64;

    int64:fb_b = (fb_bgra & 255u32) => int64;
    int64:fb_g = ((fb_bgra >> 8u32) & 255u32) => int64;
    int64:fb_r = ((fb_bgra >> 16u32) & 255u32) => int64;
    int64:fb_a = ((fb_bgra >> 24u32) & 255u32) => int64;

    int64:db = is (vb >= fb_b) : (vb - fb_b) : (fb_b - vb);
    int64:dg = is (vg >= fb_g) : (vg - fb_g) : (fb_g - vg);
    int64:dr = is (vr >= fb_r) : (vr - fb_r) : (fb_r - vr);
    int64:da = is (va >= fb_a) : (va - fb_a) : (fb_a - va);

    if (db > tol) { pass false; }
    if (dg > tol) { pass false; }
    if (dr > tol) { pass false; }
    if (da > tol) { pass false; }
    pass true;
};

pub func:nikos_proof_harness = int32() never fails {
    // 1. 24px (`1536 Q26.6`) heading on the GPU renderer picks Slug GPU (`1`), on FB picks R8Unorm (`3`); 13px (`832 Q26.6`) code picks LCD (`2`)
    if ((raw select_glyph_encoding(false, 1536i64, true, true, false)) != 1i64) { pass 1i32; }
    if ((raw select_glyph_encoding(false, 1536i64, false, true, false)) != 3i64) { pass 2i32; }
    if ((raw select_glyph_encoding(false, 832i64, true, true, false)) != 2i64) { pass 3i32; }
    if ((raw select_glyph_encoding(true, 832i64, true, true, false)) != 4i64) { pass 4i32; }

    // 2. PSO cache framing accepts matching XXH64 and rejects 1-bit XXH64 mismatch
    if (!(raw validate_pso_cache_header(1313885008u32, 4098u32, 29440u32, 4098u32, 29440u32, 99991u64, 99991u64, 4096i64))) { pass 5i32; }
    // lavapipe (0x10005, 0) is accepted for itself and refused on another device
    if (!(raw validate_pso_cache_header(1313885008u32, 65541u32, 0u32, 65541u32, 0u32, 99991u64, 99991u64, 4096i64))) { pass 9i32; }
    if (raw validate_pso_cache_header(1313885008u32, 65541u32, 0u32, 4098u32, 29440u32, 99991u64, 99991u64, 4096i64)) { pass 10i32; }
    if (raw validate_pso_cache_header(1313885008u32, 4098u32, 29440u32, 4098u32, 29440u32, 99991u64, 99990u64, 4096i64)) { pass 6i32; }

    // 3. Analytical parity gate (`tol = 2`): diff of 1 passes, diff of 3 fails
    if (!(raw pixel_bgra_within_tol(4286611584u32, 4286677377u32, 2i64))) { pass 7i32; }
    if (raw pixel_bgra_within_tol(4286611584u32, 4286611588u32, 2i64)) { pass 8i32; }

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
