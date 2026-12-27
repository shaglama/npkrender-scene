Model: Neon
Date: 2026-12-27

# `shaglama/npkrender-gui` Phase-0 Bootstrap Checklist

- **Upstream Repository**: `https://github.com/shaglama/npkrender-gui` (skeleton commit `c3dab1eb6b59f70cea3b9003b92f18dfb9e5fe73`)
- **Ecosystem Build Tier**: `Tier 2` (Linux-only)
- **Scope**: `48` Work Packages | `22` Frozen Interface Ports | `42` Acceptance Gates

## Included Blueprints
- `research/NPKRENDER-GUI-MASTER-BLUEPRINT.md`
- `research/NPKRENDER-INTEGRATION-BLUEPRINT.md`

## Phase-0 Seeds

Each seed compiles with `npkc --extra-picky=no-wildx`, links and exits `0` at `-O0` and `-O2`. A NIKOS pass covers the calls the seed's harness makes with its fixed arguments; it does not cover every input or Nitpick's own traps (`IntOverflow`, `ShiftRange`, ...). See the header of `scripts/verify_seed.sh`.

- `src/seed/npkrender_gui_seed.npk`: NIKOS `0` errors, `0` warnings (`182` checks: `114` `Ok`, `68` `Unreachable`)
- `src/seed/npkrender_integration_seed.npk`: NIKOS `0` errors, `0` warnings (`58` checks: `26` `Ok`, `32` `Unreachable`)

## Quick Verification Command
```bash
./scripts/verify_seed.sh                  # skips NIKOS, out loud, when it is not installed
./scripts/verify_seed.sh --require-nikos  # CI and before landing
```
