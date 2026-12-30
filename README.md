# npkrender-scene

The scene layer of the renderers for the [npkgui](https://github.com/shaglama/npkgui) stack, in [Nitpick](https://github.com/alternative-intelligence-cp/nitpick), without C libraries. It will take what a toolkit wants to show, and hand it to the renderer that works: the GPU, or the CPU when the GPU is gone.

**Planned.** Nothing here can be used yet. The [execution order](https://github.com/shaglama/npkgui/blob/main/roadmap/EXECUTION-ORDER.md) shows what comes before it.

## What it will do

- One scene format with transforms, clips, layers and damage, lowered to both renderers.
- Fonts and pictures in a ledger of its own, so that a lost GPU loses nothing.
- Glyph rasterization, colour glyphs, and a cache that never drops what the current frame shows.
- Golden pictures that both renderers have to match.

It draws no pixel itself: [npkrender-gpu](https://github.com/shaglama/npkrender-gpu) and [npkrender-fb](https://github.com/shaglama/npkrender-fb) do. Glyphs come from [npktext-shape](https://github.com/shaglama/npktext-shape), pictures from [npkimg](https://github.com/shaglama/npkimg) and [npksvg](https://github.com/shaglama/npksvg).

## What's here

| | |
|---|---|
| [Blueprint](research/NPKRENDER-SCENE-MASTER-BLUEPRINT.md) | The design, the interfaces that others rely on, the work packages and their acceptance tests |
| [Integration](research/NPKRENDER-INTEGRATION-BLUEPRINT.md) | How the libraries around it meet |
| [Phase 0](roadmap/PHASE0-CHECKLIST.md) | Where to begin |
| `src/seed` | Small programs that pin down the riskiest arithmetic of the plan |

`scripts/verify_seed.sh` builds the seed with `npkc`, runs it at `-O0` and `-O2`, and has NIKOS check it where that is installed. It
needs Linux on x86-64 and LLVM 20.1.8.

## License

Apache-2.0. See [LICENSE](LICENSE).
