"""Text in scenes at random."""

import random

import some
from fonts import some_fonts
from sketch import Sketch


def text(rng: random.Random, k: Sketch, box: tuple) -> None:
    fonts = some_fonts()
    n, size = rng.randrange(3), rng.choice((9, 12, 13.5, 16, 22, 40, rng.uniform(6, 60)))
    line = fonts[n].line(rng.choice(some.WORDS), size)
    k.text(n, size, (box[0], box[3]), line, some.color(rng), stripes=rng.random() < 0.4, slanted=rng.random() < 0.2)
