"""One decision per nucleus, kept in the review file with who, when and what it was
before. Only a confirmed nucleus counts (FR-012): a class confirms, "not_nucleus"
discards, "unsure" leaves it open."""

from __future__ import annotations

import datetime as dt

NOT_NUCLEUS = "not_nucleus"
UNSURE = "unsure"


def value(rv, cid: int) -> str | None:
    d = rv.decisions.get(str(cid))
    return d["value"] if d else None


def decide(rv, cid: int, val: str, by: str = "") -> None:
    """Record `val` for nucleus `cid` and keep confirmed/discarded in step. The caller saves rv."""
    prev = rv.decisions.get(str(cid))
    rv.decisions[str(cid)] = {"value": val, "by": by, "at": dt.datetime.now().isoformat(timespec="seconds"),
                              "changed_from": prev}
    _apply(rv, cid, val)


def undo(rv, cid: int) -> None:
    """Back to what was decided before (or to undecided)."""
    d = rv.decisions.pop(str(cid), None)
    prev = d and d.get("changed_from")
    if prev:
        rv.decisions[str(cid)] = prev
    _apply(rv, cid, prev["value"] if prev else None)


def _apply(rv, cid: int, val: str | None) -> None:
    rv.confirmed = [c for c in rv.confirmed if c != cid]
    rv.discarded = [c for c in rv.discarded if c != cid]
    if val == NOT_NUCLEUS:
        rv.discarded.append(cid)
    elif val not in (None, UNSURE):
        rv.confirmed.append(cid)


def counts(rv, classes: list[str]) -> dict:
    """Confirmed nuclei per class, as the export counts them."""
    out = {k: 0 for k in classes}
    for d in rv.decisions.values():
        if d["value"] in out:
            out[d["value"]] += 1
    return out
