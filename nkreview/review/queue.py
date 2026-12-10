"""The order the review shows nuclei in (research R7)."""

from __future__ import annotations

import random

from .decisions import UNSURE, value

ORDERS = ("uncertain", "spatial", "random")
BAND = 120          # px: rows of this height, read left to right, then right to left


def order(rows: list[dict], mode: str = "spatial", seed: str = "") -> list[int]:
    """Cell ids of the kept nuclei in review order."""
    rows = [r for r in rows if r.get("status") == "kept"]
    if mode == "uncertain":                   # confidence near 0.5 first; none yet = 0.5
        rows = sorted(rows, key=lambda r: (abs(float(r.get("confidence", 0.5)) - 0.5), r["y"], r["x"]))
    elif mode == "random":
        rows = sorted(rows, key=lambda r: r["cell"])
        random.Random(seed).shuffle(rows)
    else:
        rows = sorted(rows, key=lambda r: (int(r["y"] // BAND),
                                           r["x"] if int(r["y"] // BAND) % 2 == 0 else -r["x"]))
    return [r["cell"] for r in rows]


def next_open(ids: list[int], rv, after: int | None = None) -> int | None:
    """First undecided (or unsure) nucleus after `after`, wrapping round; None = all decided."""
    start = ids.index(after) + 1 if after in ids else 0
    for cid in ids[start:] + ids[:start]:
        if value(rv, cid) in (None, UNSURE):
            return cid
    return None


def progress(ids: list[int], rv) -> tuple[int, int]:
    done = sum(value(rv, c) not in (None, UNSURE) for c in ids)
    return done, len(ids)
