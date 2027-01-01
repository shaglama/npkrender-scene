#!/usr/bin/env python3
"""WP-RGUI-01, 02, 04 (AT-RGUI-01, 02, 03): the numbers beneath everything, next to exact ones.

- For every scale from a quarter to 16 a place in a program becomes the nearest edge of a pixel, and what is made of two boxes that touch touches, without a gap and without a pixel that both have.
- Matrices one after the other, their way back, and where they take points and boxes: within one unit of what fractions say. Sines and cosines within 2^-30.
- The table that says what lies where on the pages is a dictionary, also while it grows and when pages are emptied.
- NIKOS proves for any numbers at all that nothing reads or writes where it may not: numbers and matrices, outlines of any words, and pictures after any matrix.
"""

from fractions import Fraction
import math
from pathlib import Path
import random
import struct

import suite

program = suite.Program(Path(__file__).with_suffix(".npk"))
rng = random.Random(1)
ONE, FAR, MOVE, FACTOR = 2**32, 2**24, 2**34, 2**47
LONG = -2**63, 2**63 - 1, 2**62, -2**62, 0, 1, -1, 2**24, -2**24, 2**24 + 1
pack = lambda v: struct.pack(f"<{len(v)}q", *v)
unpack = lambda b: struct.unpack(f"<{len(b) // 8}q", b)
clamp = lambda v, a: max(-a, min(a, v))
near = lambda v, n: Fraction(2 * v + n, 2 * n).__floor__()


def ask(cases: list[tuple]) -> list[tuple]:
    return [unpack(a[4]) for a in program.batch([], [(*c[:-1], pack(c[-1])) for c in cases], both=True)]


# --- Places
places = [rng.randrange(-10**6, 10**6) for _ in range(300)] + [rng.randrange(-2 * FAR, 2 * FAR) for _ in range(60)] + list(LONG)
scales = [*range(30, 481), *range(481, 1921, 13), 1920]
for scale, a in zip(scales, ask([(1, s, places) for s in scales])):
    for p, edge, q6 in zip(places, a[::2], a[1::2]):
        q = clamp(p, FAR)
        assert edge == near(q * scale, 7680) and q6 == (near(q * scale, 120) if q >= 0 else -near(-q * scale, 120)), (scale, p, edge, q6)

# --- Products: whether they are made in two parts or in 128 bits
edges = [s * (2**k + d) for k in (19, 20, 21, 31, 32, 39, 40, 41, 62) for d in (-1, 0, 1) for s in (1, -1)] + list(LONG)
factor = lambda: rng.choice(edges) if rng.random() < 0.3 else rng.randrange(-2**63, 2**63) >> rng.randrange(64)
products = [(factor(), factor(), behind, rng.choice((0, 1 << behind - 1, rng.randrange(1 << behind)))) for behind in (rng.randrange(1, 63) for _ in range(40000))]
[got] = ask([(7, [v for p in products for v in p])])
assert got == tuple(clamp(a * b + more >> behind, 2**63 - 1) for a, b, behind, more in products)

# --- Matrices
number = lambda most: rng.choice((0, most, -most, rng.randrange(-most, most + 1), rng.randrange(-4 * ONE, 4 * ONE) if most > 4 * ONE else 1, rng.randrange(-most, most + 1) >> rng.randrange(40)))
affine = lambda: (*(number(FACTOR) if rng.random() < 0.2 else rng.randrange(-3 * ONE, 3 * ONE) for _ in range(4)), *(number(MOVE) for _ in range(2)))
moving = lambda: (ONE, 0, 0, ONE, number(MOVE), number(MOVE))
then = lambda a, b: (b[0] * a[0] + b[1] * a[2], b[0] * a[1] + b[1] * a[3], b[2] * a[0] + b[3] * a[2], b[2] * a[1] + b[3] * a[3], b[0] * a[4] + b[1] * a[5] + ONE * b[4], b[2] * a[4] + b[3] * a[5] + ONE * b[5])
pairs = [(rng.choice((affine, affine, moving))(), rng.choice((affine, moving))()) for _ in range(6000)]
[got] = ask([(2, [v for a, b in pairs for v in (*a, *b)])])
exact = 0
for i, (a, b) in enumerate(pairs):
    for v, want, most in zip(got[6 * i:6 * i + 6], then(a, b), (FACTOR,) * 4 + (MOVE,) * 2):
        # A part that is too large for itself is cut before the other is added
        if abs(want) <= most << 32 and all(abs(x * y) <= most << 32 for x in b[:4] for y in a):
            assert abs(v - Fraction(want, ONE)) <= 1, (a, b, v, float(want / ONE))
            exact += 1
        assert abs(v) <= most
assert exact > 20000
back = [affine() if i % 4 else moving() for i in range(6000)]
[got] = ask([(3, [v for m in back for v in m])])
found = 0
for i, m in enumerate(back):
    ok, *b = got[7 * i:7 * i + 7]
    det = Fraction(m[0] * m[3] - m[1] * m[2], ONE * ONE)
    if not ok:
        assert abs(det) <= Fraction(1, 2**16) or max(map(abs, m[:4])) / abs(det) > 1023 * ONE, (m, float(det))
        continue
    found += 1
    want = m[3] / det, -m[1] / det, -m[2] / det, m[0] / det
    assert all(abs(v - w) <= 2 + abs(w) / (abs(det) * 2**31) for v, w in zip(b, want)), (m, b, [float(w) for w in want])
assert found > 4000
boxes = [(rng.choice((affine, moving, moving))(), sorted((rng.randrange(-9000, 9000), rng.randrange(-9000, 9000))), sorted((rng.randrange(-9000, 9000), rng.randrange(-9000, 9000)))) for _ in range(6000)]
[got] = ask([(4, [v for m, x, y in boxes for v in (*m, x[0], y[0], x[1], y[1])])])
for i, (m, x, y) in enumerate(boxes):
    u, v, *b = got[6 * i:6 * i + 6]
    corners = [(Fraction(m[0] * p + m[1] * q, ONE) + Fraction(m[4], 65536), Fraction(m[2] * p + m[3] * q, ONE) + Fraction(m[5], 65536)) for p in x for q in y]
    if all(abs(c) < 2**17 for p in corners for c in p) and all(abs(m[k] * w) < 2**17 * ONE for k in range(4) for w in (*x, *y)):
        assert abs(u - 64 * corners[0][0]) <= 2 and abs(v - 64 * corners[0][1]) <= 2, (m, x, y)
        for k in 0, 1:
            low, high = min(c[k] for c in corners), max(c[k] for c in corners)
            assert b[k] <= low and b[k + 2] >= high and b[k] > low - 1.1 and b[k + 2] < high + 1.1, (m, x, y, b)

# --- Turns
turns = [rng.randrange(-2**40, 2**40) for _ in range(20000)] + [k << 27 for k in range(-40, 41)] + list(LONG)
[got] = ask([(5, turns)])
off = max(max(abs(got[2 * i] / ONE - math.sin(2 * math.pi * (t % ONE) / ONE)), abs(got[2 * i + 1] / ONE - math.cos(2 * math.pi * (t % ONE) / ONE))) for i, t in enumerate(turns))
assert off < 2**-30, off

# --- The table
asked = 0
for _ in range(60):
    calls, want, table, turn = [], [], {}, 0
    keys = [rng.randrange(2**62) for _ in range(rng.choice((5, 60, 700)))]
    for _ in range(3000):
        k, r = rng.choice(keys), rng.random()
        if r < 0.004:
            calls += [-1, 0]
            turn += 1
        elif r < 0.5:
            v = rng.randrange(10**6)
            calls += [k, v]
            table[k] = v, turn
        else:
            v, at = table.get(k, (-1, 0))
            calls += [k, -1]
            want.append(-1 if v < 0 else -2 if v % 7 == 0 else v if v & 1 or at == turn else None)
    [got] = ask([(6, calls)])
    assert len(got) == len(want) + 1
    for g, w in zip(got, want):
        # What is void may be forgotten, and may not be found. Blanks are never void, but may be forgotten to make room
        assert g == w or w is None and g == -1 or w == -2 and g == -1, (g, w)
    assert got[-1] <= 4 * 2 * max(16, len(keys)), (got[-1], len(keys))
    asked += len(want)

program.run()
program.no_floats()
program.prove("proof_numbers", "proof_outlines", "proof_scaling", domains="interval")
print(f"WP-01 PASS: {len(scales) * len(places):,} places at {len(scales)} scales, {len(products):,} products, {exact:,} numbers of matrices, {found:,} ways back and {len(turns):,} turns are what they should be, and a table answers {asked:,} questions like a dictionary")
