"""Objects and judgements of review files schema 2 (spec 003, data-model.md, contract
review-file-v2.md). No Qt.

The file keeps one judgement per reviewer (labels[group][id].by[key_id]) and the final result.
The app still works on the 0.11 fields of `Review` (confirmed, discarded, decisions, manual,
classification); they are this reviewer's view, made from the file on loading (`view`) and
written back into it on saving (`write`), keeping every other reviewer's judgements.
"""

from __future__ import annotations

import copy

MANUAL_ID_BASE = 10000
OWNER = "R-OWNR"                     # 0.11 decisions belong to the study's owner
EXISTS, CLASS, QUALITY = "exists", "class", "quality"
INSPECTOR = "inspector"               # a label set in the inspector; the 0.11 decisions never touch it
NUCLEUS, NOT, UNSURE = "nucleus", "not", "unsure"
V1_NOT, V1_UNSURE = "not_nucleus", "unsure"
QUALITY_OF = {"include": "good", "maybe": "limited", "exclude": "unusable"}
CLASSIFICATION_OF = {v: k for k, v in QUALITY_OF.items()}


def final_of(entry: dict):
    """The final judgement: the only one, or the one all reviewers agree on; when they disagree,
    whatever the conflict round set (None until then)."""
    by = entry.get("by") or {}
    if not by:
        return entry.get("final")
    vals = {j["value"] for j in by.values()}
    if len(vals) == 1:
        return copy.deepcopy(max(by.values(), key=lambda j: j.get("at") or ""))
    return entry.get("final")


def _mine(entry: dict | None, me: str):
    if not entry:
        return None
    return (entry.get("by") or {}).get(me)


def _counted(entry: dict | None, me: str):
    """Agreed result, else this reviewer's own judgement."""
    if not entry:
        return None
    return entry.get("final") or _mine(entry, me)


def view(d: dict, me: str = OWNER) -> dict:
    """The 0.11 fields from a schema 2 file."""
    labels, objects = d.get("labels") or {}, d.get("objects") or {}
    exists, classes = labels.get(EXISTS, {}), labels.get(CLASS, {})
    confirmed, discarded, decisions = [], [], {}
    for sid, entry in exists.items():
        cid = int(sid)
        j = _counted(entry, me)
        if j and j["value"] == NUCLEUS:
            confirmed.append(cid)
        elif j and j["value"] == NOT:
            discarded.append(cid)
        m = _mine(entry, me)
        if m and "at" in m:                                 # came from a 0.11 decision
            c = _mine(classes.get(sid), me)
            c = None if c and c.get("via") == INSPECTOR else c
            val = c["value"] if c else {NUCLEUS: NUCLEUS, NOT: V1_NOT, UNSURE: V1_UNSURE}[m["value"]]
            decisions[sid] = {"value": val, "by": m.get("via", ""), "at": m["at"],
                              "changed_from": copy.deepcopy(m.get("changed_from"))}
    drawn = sorted((int(k), o) for k, o in objects.items() if o.get("origin") == "drawn")
    manual = [copy.deepcopy(o["contour"]) for k, o in drawn if k >= MANUAL_ID_BASE]
    q = _counted((d.get("image_labels") or {}).get(QUALITY), me)
    return {"confirmed": confirmed, "discarded": discarded, "decisions": decisions, "manual": manual,
            "classification": CLASSIFICATION_OF.get(q["value"], "") if q else ""}


def _from_inspector(entry: dict | None, me: str) -> bool:
    j = _mine(entry, me)
    return bool(j and j.get("via") == INSPECTOR)


def _set(entry_map: dict, sid: str, me: str, judgement: dict | None) -> None:
    """Put (or with None take back) this reviewer's judgement and recompute the final one."""
    entry = entry_map.get(sid) or {"by": {}, "final": None}
    by = entry.setdefault("by", {})
    if judgement is None:
        by.pop(me, None)
    else:
        by[me] = judgement
    entry["final"] = final_of(entry) if by else None
    if by or entry.get("final"):
        entry_map[sid] = entry
    else:
        entry_map.pop(sid, None)


def object_label(labels: dict, group: str, oid: int, me: str = OWNER) -> str | None:
    """This reviewer's class for an object in a label group (None = not judged)."""
    j = _mine((labels.get(group) or {}).get(str(oid)), me)
    return j["value"] if j else None


def set_object_label(labels: dict, group: str, oid: int, value: str | None, me: str = OWNER) -> None:
    """Set (None: take back) this reviewer's class; an emptied group goes."""
    _set(labels.setdefault(group, {}), str(oid), me, {"value": value, "via": INSPECTOR} if value else None)
    if not labels[group]:
        del labels[group]


def write(legacy: dict, d: dict, me: str = OWNER) -> dict:
    """Schema 2 fields (objects, labels, image_labels) with this reviewer's 0.11 view written in."""
    objects = copy.deepcopy(d.get("objects") or {})
    labels = copy.deepcopy(d.get("labels") or {})
    image_labels = copy.deepcopy(d.get("image_labels") or {})
    exists = labels.setdefault(EXISTS, {})
    classes = labels.setdefault(CLASS, {})
    decisions = legacy.get("decisions") or {}
    conf, disc = set(legacy.get("confirmed") or []), set(legacy.get("discarded") or [])
    ids = [str(c) for c in legacy.get("confirmed") or []] + [str(c) for c in legacy.get("discarded") or []]
    ids += [s for s in decisions if s not in ids]
    for sid in ids:
        dec = decisions.get(sid)
        cid = int(sid)
        val = (NUCLEUS if cid in conf else NOT if cid in disc else
               {V1_NOT: NOT, V1_UNSURE: UNSURE}.get(dec["value"], NUCLEUS))
        j = {"value": val}
        if dec:
            j.update({"at": dec.get("at", ""), "changed_from": copy.deepcopy(dec.get("changed_from"))})
            if dec.get("by"):
                j["via"] = dec["by"]
        _set(exists, sid, me, j)
        cls = dec and dec["value"] not in (NUCLEUS, V1_NOT, V1_UNSURE)
        if (cls or sid in classes) and not _from_inspector(classes.get(sid), me):
            _set(classes, sid, me, {"value": dec["value"]} if cls else None)
    for group in (exists, classes):                       # taken back since: undecided again
        for sid in [s for s in group if s not in ids and me in (group[s].get("by") or {})
                    and not _from_inspector(group[s], me)]:
            _set(group, sid, me, None)
    kept = {}                           # what a drawn object carries besides its contour (contour_choice)
    for k in [k for k, o in objects.items() if o.get("origin") == "drawn" and int(k) >= MANUAL_ID_BASE]:
        kept[k] = {a: v for a, v in objects.pop(k).items() if a != "contour"}
    for i, poly in enumerate(legacy.get("manual") or []):
        k = str(MANUAL_ID_BASE + i)
        objects[k] = {"type": "nucleus", "origin": "drawn", "found_by": [], **kept.get(k, {}),
                      "contour": copy.deepcopy(poly)}
    q = QUALITY_OF.get(legacy.get("classification") or "")
    _set(image_labels, QUALITY, me, {"value": q} if q else None)
    for k in [k for k, v in labels.items() if not v]:
        del labels[k]
    return {"objects": objects, "labels": labels, "image_labels": image_labels}


def is_counted(d: dict, oid: int) -> bool:
    """Only a final 'nucleus' counts (data-model LabelEntry.final)."""
    f = ((d.get("labels") or {}).get(EXISTS, {}).get(str(oid)) or {}).get("final")
    return bool(f and f["value"] == NUCLEUS)


SAME = 0.5                           # IoU for "the same object" across two segmentations


def _match(old, new) -> dict[int, int]:
    """old id -> new id with IoU ≥ SAME (each new id taken once, best overlap first)."""
    import numpy as np
    both = (old > 0) & (new > 0)
    n_old, n_new = int(old.max()) + 1, int(new.max()) + 1
    pair, inter = np.unique(old[both].astype(np.int64) * n_new + new[both], return_counts=True)
    a_old, a_new = np.bincount(old.ravel(), minlength=n_old), np.bincount(new.ravel(), minlength=n_new)
    cand = sorted(((int(n) / (a_old[c // n_new] + a_new[c % n_new] - int(n)), int(c // n_new), int(c % n_new))
                   for c, n in zip(pair, inter)), reverse=True)
    out, used = {}, set()
    for iou, o, n in cand:
        if iou >= SAME and o not in out and n not in used:
            out[o] = n; used.add(n)
    return out


def _says_nucleus(entry: dict | None) -> bool:
    if not entry:
        return False
    f = entry.get("final")
    if f:
        return f["value"] == NUCLEUS
    return any(j.get("value") == NUCLEUS for j in (entry.get("by") or {}).values())


def carry_over(d: dict, old, new, new_props: list | None = None) -> dict:
    """Move a review file's judgements (every reviewer's) from segmentation `old` to `new`, in place.
    Matched (IoU ≥ 0.5): same judgement, new id. A nucleus without match stays as a drawn nucleus
    with its old contour; anything else without match is dropped. Drawn nuclei stay as they are.
    With `new_props` (the new round-2 proposals) the old proposal states follow them; an approved
    one is a drawn nucleus already, so its new twin is left out."""
    import numpy as np
    from .review.pale import proposal
    m = _match(old, new)
    labels = d.setdefault("labels", {})
    objects = d.setdefault("objects", {})
    notes = d.get("notes") or {}
    ids = {int(s) for g in labels.values() for s in g} | {int(s) for s in notes}
    ids = {i for i in ids if i < MANUAL_ID_BASE}
    nxt = max([int(k) + 1 for k, o in objects.items() if o.get("origin") == "drawn" and int(k) >= MANUAL_ID_BASE],
              default=MANUAL_ID_BASE)       # after the last drawn one, even if the ids have a gap
    target, n = {}, {"kept": 0, "drawn": 0, "dropped": 0, "open": 0}
    drawn_now = []                       # masks of nuclei kept as drawn: no proposal for them again
    for i in sorted(ids):
        if i in m:
            target[i] = m[i]; n["kept"] += 1
        elif _says_nucleus(labels.get(EXISTS, {}).get(str(i))) and (old == i).any():
            k = nxt; nxt += 1
            objects[str(k)] = {"type": "nucleus", "origin": "drawn", "found_by": [],
                               "contour": proposal(old == i, [], 1.0)["poly"]}
            target[i] = k; n["drawn"] += 1; drawn_now.append(old == i)
        else:
            target[i] = None; n["dropped"] += 1

    def move(mp: dict) -> dict:
        out = {s: v for s, v in mp.items() if not s.isdigit() or int(s) >= MANUAL_ID_BASE}
        for s, v in mp.items():
            if s.isdigit() and int(s) < MANUAL_ID_BASE and target.get(int(s)) is not None:
                out[str(target[int(s)])] = v
        return out

    for g in list(labels):
        labels[g] = move(labels[g])
        if not labels[g]:
            del labels[g]
    if notes:
        d["notes"] = move(notes)
    for k in [k for k, o in objects.items() if o.get("origin") != "drawn" and int(k) < MANUAL_ID_BASE]:
        del objects[k]                   # detected objects belong to the old segmentation
    for f in ("i0_fields", "i0_seed"):
        if d.get(f):
            d[f] = move(d[f])
    if d.get("i0_auto"):
        d["i0_auto"] = {k: v for k, v in d["i0_auto"].items() if not k.isdigit()}
    n["open"] = sum(1 for i in range(1, int(new.max()) + 1)
                    if (new == i).any() and str(i) not in labels.get(EXISTS, {}))
    if new_props is not None:
        from .segment import polygon_mask
        shape = old.shape
        olds = [(polygon_mask(shape, p["poly"]), p.get("state") or "") for p in d.get("proposals") or []]
        olds += [(m_, "approved") for m_ in drawn_now]
        kept = []
        for p in new_props:
            pm = polygon_mask(shape, p["poly"])
            best = max(((np.logical_and(pm, om).sum() / max(np.logical_or(pm, om).sum(), 1), st) for om, st in olds),
                       default=(0, ""))
            if best[0] >= SAME and best[1] == "approved":
                continue
            kept.append({**p, "state": best[1] if best[0] >= SAME else ""})
        d["proposals"] = kept
    return n
