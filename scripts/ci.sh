#!/usr/bin/env bash
# scripts/ci.sh [--part K/N]
#
# Every gate of npkrender-scene: the Phase-0 seeds, the proof gate, and one suite for each work package. What a suite checks is
# written at its top. --part 2/4 runs every fourth step, beginning with the second: several machines share the work.
#
# The other libraries have to be checked out next to this repository. NIKOS is needed too: where it is not installed, as on hosted
# runners, NPKRENDER_SCENE_ALLOW_NO_NIKOS=1 leaves the proofs out and says so; everything else runs.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."

part=1 parts=1
if (( $# > 0 )); then
    [[ $# == 2 && "$1" == --part && "$2" =~ ^([1-9])/([1-9])$ ]] && (( BASH_REMATCH[1] <= BASH_REMATCH[2] )) || {
        echo "usage: scripts/ci.sh [--part K/N]" >&2
        exit 2
    }
    part="${BASH_REMATCH[1]}" parts="${BASH_REMATCH[2]}"
fi

for sibling in alternative-intelligence-cp/nitpick shaglama/npk{compress,img,text-bidi,text-shape,svg,vulkan,render-fb,render-gpu,shader}; do
    [[ -d "../${sibling#*/}" ]] || {
        echo "[ci] FAIL: ../${sibling#*/} is missing: git clone https://github.com/$sibling next to this repository" >&2
        exit 1
    }
done

has_nikos=0
if command -v "${IKOS_PP:-ikos-pp}" >/dev/null 2>&1 && command -v "${IKOS_ANALYZER:-ikos-analyzer}" >/dev/null 2>&1; then
    has_nikos=1
elif [[ "${NPKRENDER_SCENE_ALLOW_NO_NIKOS:-0}" != "1" ]]; then
    echo "[ci] FAIL: ikos-pp / ikos-analyzer not found (set NPKRENDER_SCENE_ALLOW_NO_NIKOS=1 to do without the proofs)" >&2
    exit 1
fi

count=0 ran=0
step() { # label, command...
    count=$((count + 1))
    (( (count - 1) % parts == part - 1 )) || return 0
    echo "=== [$count] $1 ==="
    shift
    "$@"
    ran=$((ran + 1))
}

if (( has_nikos )); then
    step "Phase-0 seeds (AT-RGUI-03)" bash scripts/verify_seed.sh --require-nikos
    step "the proof gate finds planted faults" python3 -B tests/nikos_gate.py
else
    step "Phase-0 seeds, without NIKOS" bash scripts/verify_seed.sh
fi
step "the blueprints and the code agree (AT-RGUI-01, 17, 30, AT-RINT-01)" python3 -B tests/check_npkrender_scene_plan.py
step "WP-01 numbers, matrices and tables (AT-RGUI-02, 03, AT-RINT-16)" python3 -B tests/wp01_contracts.py
step "WP-11 the processor next to a model (AT-RGUI-02, 04, 13)" python3 -B tests/wp11_processor.py
step "WP-24 more than there is room for (AT-RGUI-07, 08)" python3 -B tests/wp24_pages.py
step "WP-20 the GPU next to the same model (AT-RGUI-10, 11, 20)" python3 -B tests/wp20_gpu.py
step "WP-23 one frame after another (AT-RGUI-05, 14)" python3 -B tests/wp23_frames.py
step "WP-08 drawings next to resvg (AT-RGUI-09)" python3 -B tests/wp08_drawings.py
step "WP-03 absurd numbers (AT-RGUI-05)" python3 -B tests/wp03_wild.py
step "WP-30 glyphs next to their exact coverage (AT-RGUI-23, 24, 27, 28, AT-RINT-08, 09)" python3 -B tests/wp30_glyphs.py
step "WP-32 glyphs with colours next to cairo (AT-RGUI-25, 26, AT-RINT-07, 10)" python3 -B tests/wp32_colours.py
step "WP-21 drivers that die (AT-RGUI-15, 16, 21, AT-RINT-06, 18)" python3 -B tests/wp21_failover.py
step "WP-25 the reference scenes (AT-RGUI-20, AT-RINT-03, 11, 14, 15, 17)" python3 -B tests/wp25_gallery.py
step "WP-12 surfaces, files and memory (AT-RGUI-12, 29, 32, AT-RINT-12, 19)" python3 -B tests/wp12_surfaces.py
step "WP-13 windows, and images for others (AT-RGUI-12, AT-RINT-12, 13)" python3 -B tests/wp13_windows.py
step "WP-18 streams and shaders (AT-RGUI-31, 33)" python3 -B tests/wp18_streams.py
step "WP-15 pictures as files (AT-RGUI-18, AT-RINT-05)" python3 -B tests/wp15_pictures.py
step "WP-17 frames that take no memory (AT-RGUI-19)" python3 -B tests/wp17_steady.py
step "WP-26 what a frame costs (AT-RGUI-06, 22, AT-RINT-20)" python3 -B tests/wp26_bench.py
step "WP-28 the program of the README" python3 -B tests/wp28_readme.py

echo "[ci] $ran of $count steps passed (part $part/$parts)$( (( has_nikos )) || echo ', without the proofs')"
