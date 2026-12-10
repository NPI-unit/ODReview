"""Image sidebar without Qt (spec 003, US1): group headers, short names, next open image."""

from __future__ import annotations

OPEN, STARTED, FINISHED, HIDDEN = "open", "started", "finished", "hidden"


def header(values) -> str:
    """One header row for all grouping levels: 'P2ME02R2, day 1'. Two levels at most (group, image)."""
    return ", ".join(v for v in values if v)


def short_name(stem: str, values) -> str:
    """The image name without its group's own values: 'Ki67_P2ME02R2-20x_001' under P2ME02R2 → '20x_001'."""
    s = stem
    for v in values:
        if v and v in s:
            s = s.split(v, 1)[1]
    return s.strip(" _-.") or stem


def next_open(order: list[int], current: int, status: dict, group: dict) -> tuple[int | None, bool]:
    """Next image that is neither finished nor hidden: first in the current group, then in the
    following ones (wrapping round). Returns (image, it lies in another group); (None, False) = none left."""
    k = order.index(current) + 1 if current in order else 0
    ring = order[k:] + order[:k]
    g = group.get(current)
    for i in [i for i in ring if group.get(i) == g] + [i for i in ring if group.get(i) != g]:
        if i != current and status.get(i) not in (FINISHED, HIDDEN):
            return i, group.get(i) != g
    return None, False


def progress(ids, status: dict) -> tuple[int, int]:
    """(finished, usable) of a group: hidden images do not count."""
    usable = [i for i in ids if status.get(i) != HIDDEN]
    return sum(status.get(i) == FINISHED for i in usable), len(usable)


def local_view(stored: dict | None, level_order: list, hidden: list, filter_default: str) -> dict:
    """This Mac's sidebar for one study (data-model LocalSettings.sidebar). Seeded once from the
    study's old order and hidden levels; after that the Mac's own choice."""
    s = dict(stored or {})
    if "group_by" in s:
        group = [lv for lv in s["group_by"] if lv in level_order][:2]
    else:
        group = [lv for lv in level_order if lv not in hidden][:2]
    return {"group_by": group, "filter": s.get("filter", filter_default),
            "visible": bool(s.get("visible", True)), "collapsed": bool(s.get("collapsed", False))}
