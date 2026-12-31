#!/usr/bin/env python3
"""The blueprints against themselves and against the code: every file is in the file tree and belongs to one work package, each gate belongs to one and has a result, every port has what it offers. Nothing works with
floating point; contracts have no pointers, name no window system and import no renderer; nothing imports npkvulkan. Types that lists hold have names that no other library of the stack uses: the compiler takes two of
the same name for one."""

from collections import defaultdict
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
MASTER = (ROOT / "research/NPKRENDER-SCENE-MASTER-BLUEPRINT.md").read_text()
JOINED = (ROOT / "research/NPKRENDER-INTEGRATION-BLUEPRINT.md").read_text()
MOVED = {14, 35}                # to npkrender-gpu


def rows(text: str, prefix: str, numbers: set[int]) -> dict[str, list[str]]:
    """The cells of a table whose first one is `PREFIXnn`"""
    found = {}
    for line in text.splitlines():
        if m := re.match(rf"\| \*\*`({prefix}\d\d)`\*\* \|", line):
            assert m[1] not in found, f"{m[1]} is there twice"
            found[m[1]] = [cell.strip() for cell in line.split(" | ")]
    want = {f"{prefix}{n:02}" for n in numbers}
    assert set(found) == want, f"rows of {prefix}: {sorted(want ^ set(found))}"
    return found


def spelled(name: str) -> list[str]:
    """a.{b,c} is a.b and a.c, as often as there are braces"""
    m = re.fullmatch(r"(.*?)\{([^}]*)\}(.*)", name)
    return [q for part in m[2].split(",") for q in spelled(m[1] + part + m[3])] if m else [name]


def gates_of(cell: str, prefix: str) -> set[str]:
    return {f"{prefix}{n:02}" for a, b in re.findall(rf"`{prefix}(\d\d)(?:\.\.(\d\d))?`", cell) for n in range(int(a), int(b or a) + 1)}


# --- Work packages, their files and gates
owner, gated = {}, defaultdict(set)
for text, prefix, numbers in (MASTER, "WP-RGUI-", set(range(1, 38)) - MOVED), (JOINED, "WP-RINT-", set(range(1, 21))):
    at = prefix.replace("WP", "AT")
    for wp, cells in rows(text, prefix, numbers).items():
        for name in re.findall(r"`([^`]+)`", re.sub(r"\([^)]*\)", "", cells[2])):
            for path in spelled(name):
                assert path not in owner, f"{path} belongs to {owner[path]} and {wp}"
                owner[path] = wp
        gates = gates_of(cells[-1], at)
        assert gates, f"{wp} names no gate"
        gated[at] |= gates
gates = set()
for text, at, count in (MASTER, "AT-RGUI-", 33), (JOINED, "AT-RINT-", 20):
    named = set(re.findall(rf"^\d+\. \*\*`({at}\d\d)`", text, re.M))
    assert named == gated[at] and len(named) == count, (at, sorted(named ^ gated[at]))
    gates |= named
for port, cells in rows(MASTER, "PORT-RGUI-", set(range(1, 13))).items():
    code = "".join((ROOT / name).read_text() for name in re.findall(r"`(src/[^`]+)`", cells[1]))
    names = re.findall(r"`([A-Za-z_]\w*)`", cells[2])
    gone = [name for name in names if not re.search(rf"^pub (?:async )?(?:func|struct|enum|trait|error|fixed \w+):{name}\b", code, re.M)]
    assert names and not gone, f"{port} doesn't have {gone}"
rows(JOINED, "PORT-RINT-", set(range(1, 11)))

# --- The file tree
start = MASTER.index("```\nnpkrender-scene/")
tree, folders = set(), []
for line in MASTER[start:MASTER.index("\n```", start + 5)].splitlines():
    if m := re.match(r"((?:│   |    )*)[├└]── ([\w./-]+)(?:\s+#.*)?$", line):
        folders[len(m[1]) // 4:] = [m[2].strip("/")]
        if not m[2].endswith("/"):
            tree.add("/".join(folders))
there = {str(p.relative_to(ROOT)) for folder in ("src", "tools", "scripts", "docs", "research", "roadmap") for p in (ROOT / folder).rglob("*") if p.is_file() and "__pycache__" not in p.parts}
there |= {"LICENSE", "README.md", "nitpick.toml"}
assert there == tree, f"the file tree is wrong: {sorted(there ^ tree)}"
tests = {str(p.relative_to(ROOT)) for p in (ROOT / "tests").iterdir() if p.is_file()} | {str(p.relative_to(ROOT)) for p in (ROOT / ".github").rglob("*") if p.is_file()}
free = {"LICENSE", "research/NPKRENDER-INTEGRATION-BLUEPRINT.md", "research/NPKRENDER-SCENE-MASTER-BLUEPRINT.md", "roadmap/PHASE0-CHECKLIST.md"}
assert set(owner) == (there | tests) - free, sorted(set(owner) ^ ((there | tests) - free))
milestones = (ROOT / "roadmap/MILESTONES.md").read_text() + (ROOT / "roadmap/INTEGRATION-LEDGER.md").read_text()
said = set().union(*(gates_of(row, at) for at in gated for row in re.findall(r"^\| (`AT-R.*?) \|", milestones, re.M)))
assert said == gates, sorted(said ^ gates)
unknown = set(re.findall(r"AT-(?:RGUI|RINT)-\d\d", "".join(p.read_text() for p in [ROOT / "scripts/ci.sh", *(ROOT / "tests").glob("*.py")]))) - gates
assert not unknown, f"nobody knows {sorted(unknown)}"

# --- What the library may not have
for path in (ROOT / "src").rglob("*.npk"):
    text = re.sub(r"//.*", "", path.read_text())
    where, name = path.relative_to(ROOT / "src").parts[0], path.name
    assert not re.search(r"\bflt(32|64)\b", text), f"{path} has floating point"
    assert not re.search(r'use "[^"]*(?:npkvulkan|/npkgui)/', text), f"{path} imports what isn't its own"
    if "npkrender-gpu/" in text:
        assert name in ("gpu_backend.npk", "gpu_lowering.npk", "scene_renderer.npk"), f"{path} imports npkrender-gpu"
    if where in ("contracts", "scene"):
        assert "npkrender-fb/" not in text and "npkrender-gpu/" not in text, f"{path} imports a renderer"
    if where == "contracts":
        assert not re.search(r"^pub struct.*?(?:->|\bwild\b)[^(]*?;", text, re.M), f"{path} has a pointer"
    assert not re.search(r"\b(?:SYS_SOCKET|SYS_CONNECT|SYS_SENDMSG|wl_\w+|xcb_\w+)\b", text), f"{path} names a window system"

# --- Names that would be taken for one
STACK = "npkcompress npkimg npktext-bidi npktext-shape npksvg npkrender-fb npkrender-gpu npkvulkan npkshader npkrender-scene npkbus".split()
defined, held = defaultdict(set), defaultdict(set)
for repo in STACK:
    for path in (ROOT.parent / repo / "src").rglob("*.npk"):
        if {"seed", "bin"} & set(path.parts):
            continue
        text = re.sub(r"//.*", "", path.read_text())
        for name in re.findall(r"\b(?:struct|enum):(\w+)", text):
            defined[name].add(repo)
        for name in re.findall(r"\b(?:List|Map|Option|list_init::)<(\w+)>", text):
            held[name].add(repo)
twice = {name: sorted(repos) for name, repos in defined.items() if len(repos & held[name]) > 1}
assert not twice, f"two libraries hold types of the same name in lists: {twice}"
print(f"plan PASS: {len(owner)} files belong to 55 work packages, 22 ports and {len(gates)} gates fit together, nothing works with floating point or names a window system, and {len(defined)} names of types in {len(STACK)} libraries "
      "are in nobody's way")
