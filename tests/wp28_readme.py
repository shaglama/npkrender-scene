#!/usr/bin/env python3
"""WP-RGUI-28, WP-RINT-17, 20: the example of the README compiles and draws what it says, and every function that it names is in the file that others import."""

import io
import os
from pathlib import Path
import re
import subprocess
import tempfile

import suite
import numpy as np
from PIL import Image

from assets import asset
from suite import ROOT, SCRIPTS

TEXT = (ROOT / "README.md").read_text()
FAILSAFE = (ROOT / "tests/player.npk").read_text()
FAILSAFE = FAILSAFE[FAILSAFE.index("func:failsafe"):]
ERRORS = [line for line in (ROOT / "tests/player.npk").read_text().splitlines() if re.match(r"use .*\{[^}]*\bE(Gpu|Vk|Driver)", line)]

[example] = re.findall(r"```nitpick\n(.*?)```", TEXT, re.S)
FONT = next(asset("notosans").rglob("*.ttf"))
with tempfile.TemporaryDirectory(prefix="npkrender-scene-readme-") as folder:
    here = os.path.relpath(ROOT.parent, folder)
    fixed = lambda t: t.replace('"../../', f'"{here}/').replace('"../src/', f'"{here}/npkrender-scene/src/')
    (Path(folder) / "example.npk").write_text(f"""mod:example;
{fixed(example)}
{fixed(chr(10).join(ERRORS))}
use "{here}/npktext-shape/src/api/npktext_shape_api.npk".{{ShapeNoSlot, ShapeStaleHandle, ShapeBadFont, ShapeTooLarge, ShapeBadRange}};
use "{here}/npkrender-scene/tests/batch.npk".{{FileBytes, load_file, write_full, STDOUT}};
async func:show = NIL(string:name) {{
    FileBytes:file = raw load_file(name);
    PictureFile:png = relay (await hello(move(file.bytes)));
    discard(raw write_full(STDOUT, png.bytes[0i64...png.length]));
    pass NIL;
}};
async func:main = int32(cstring[]:argv) {{
    if (argv.len < 2i64) {{ exit 2i32; }}
    Result<NIL>:r = await show(string_from_bytes(argv[1i64].ptr, argv[1i64].len));
    exit (is (r.is_error) : 1i32 : 0i32);
}};
{FAILSAFE}""")
    subprocess.run([SCRIPTS / "build.sh", "-o", folder, f"{folder}/example.npk"], check=True, stdout=subprocess.DEVNULL)
    files = [subprocess.run([f"{folder}/example.{level}", FONT], check=True, stdout=subprocess.PIPE).stdout for level in ("O0", "O2")]
assert files[0] == files[1]
p = np.asarray(Image.open(io.BytesIO(files[0])).convert("RGB")).astype(int)
card, white = (p == (0x21, 0x96, 0xF3)).all(-1), (p > 240).all(-1)
ys, xs = np.nonzero(white[80:240, 80:400])
assert p.shape == (300, 480, 3) and (p[2, 2] == 0xEF).all() and card[62, 240] and not card[245, 240] and p[250, 240, 0] < 0xE0, p[[2, 62, 245, 250], [2, 240, 240, 240]]
assert card[60:240, 60:420].mean() > 0.85 and len(xs) > 300 and abs((xs.min() + xs.max()) / 2 + 80 - 240) < 4, (card[60:240, 60:420].mean(), len(xs))

api = (ROOT / "src/api/npkrender_scene_api.npk").read_text()
start = TEXT.index("| A scene |")
named = set(re.findall(r"`([a-z]\w+)`", TEXT[start:TEXT.index("\n\n", start)])) - {"wl_shm"}
assert len(named) > 60, len(named)
for name in named:
    modules = [q for q in (ROOT / "src").rglob("*.npk") if re.search(rf"^pub (?:async )?(?:func|struct|fixed \w+):{name}\b", q.read_text(), re.M)]
    assert any(re.search(rf'{q.stem}\.npk"\.(\*|{{[^}}]*\b{name}\b)', api) for q in modules), f"{name} is not in the API"
print(f"WP-28 PASS: the example of the README draws its card, the same at -O0 and -O2, and the {len(named)} names of its tables are there")
