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
            val = c["value"] if c else {NUCLEUS: NUCLEUS, NOT: V1_NOT, UNSURE: V1_UNSURE}[m["value"]]
            decisions[sid] = {"value": val, "by": m.get("via", ""), "at": m["at"],
                              "changed_from": copy.deepcopy(m.get("changed_from"))}
    drawn = sorted((int(k), o) for k, o in objects.items() if o.get("origin") == "drawn")
    manual = [copy.deepcopy(o["contour"]) for k, o in drawn if k >= MANUAL_ID_BASE]
    q = _counted((d.get("image_labels") or {}).get(QUALITY), me)
    return {"confirmed": confirmed, "discarded": discarded, "decisions": decisions, "manual": manual,
            "classification": CLASSIFICATION_OF.get(q["value"], "") if q else ""}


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
        _set(classes, sid, me, {"value": dec["value"]} if cls else None) if (cls or sid in classes) else None
    for group in (exists, classes):                       # taken back since: undecided again
        for sid in [s for s in group if s not in ids and me in (group[s].get("by") or {})]:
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
