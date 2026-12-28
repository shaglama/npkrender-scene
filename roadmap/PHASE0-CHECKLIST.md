Model: Neon
Date: 2026-12-27

# `shaglama/npkrender-scene` Phase-0 Bootstrap Checklist

- **Upstream Repository**: `https://github.com/shaglama/npkrender-scene` (skeleton commit `c3dab1eb6b59f70cea3b9003b92f18dfb9e5fe73`)
- **Ecosystem Build Tier**: `Tier 2` (Linux-only)
- **Role**: the scene layer over the two renderers, `npkrender-gpu` and `npkrender-fb`. It holds no shader and no Vulkan call.
- **Scope**: `55` Work Packages | `22` Frozen Interface Ports | `53` Acceptance Gates (master blueprint `35` / `12` / `33`, with `WP-RGUI-14` and `WP-RGUI-35` moved to `npkrender-gpu`; integration blueprint `20` / `10` / `20`)

## Included Blueprints
- `research/NPKRENDER-SCENE-MASTER-BLUEPRINT.md`
- `research/NPKRENDER-INTEGRATION-BLUEPRINT.md`

## Phase-0 Seeds

Each seed compiles with `npkc --extra-picky=no-wildx`, links and exits `0` at `-O0` and `-O2`. A NIKOS pass covers the calls the seed's harness makes with its fixed arguments; it does not cover every input or Nitpick's own traps (`IntOverflow`, `ShiftRange`, ...). See the header of `scripts/verify_seed.sh`.

- `src/seed/npkrender_scene_seed.npk`: NIKOS `0` errors, `0` warnings (`182` checks: `114` `Ok`, `68` `Unreachable`)
- `src/seed/npkrender_integration_seed.npk`: NIKOS `0` errors, `0` warnings (`58` checks: `26` `Ok`, `32` `Unreachable`)
- `src/seed/npkrender_glyph_seed.npk`: NIKOS `0` errors, `0` warnings (`124` checks: `82` `Ok`, `42` `Unreachable`). The glyph pipeline contracts (`src/glyph/`, `WP-RGUI-29..36`); moved here from `npkgui` in the third review pass.

## Quick Verification Command
```bash
./scripts/verify_seed.sh                  # skips NIKOS, out loud, when it is not installed
./scripts/verify_seed.sh --require-nikos  # CI and before landing
```
