# Inspector: one column for one nucleus — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the tabbed inspector (Cell/List/Notes) with one column for the selected nucleus: value, I₀ bar, OD map and radial profile, pale-seam row, label groups; centre the workflow chain.

**Architecture:** `CellPanel` (nkreview/qt/cellpanel.py) is rebuilt around the study's measures and object label groups. Label judgements go straight into `Review.labels` (schema 2, `labels[group][id].by[me]`) through two small functions in `objects.py`. `app.py` drops the tabs, the List and Notes pages and the panel's buttons.

**Tech Stack:** Python 3, PySide6, numpy; tests are plain scripts run offscreen.

**Spec:** docs/superpowers/specs/2026-12-11-inspektor-design.md

## Global Constraints

- UI text English, German via `tr()` in `nkreview/i18n.py`, no duplicate keys; never join UI text with " · ".
- Colours only from `T()` tokens in `nkreview/qt/style.py`; screenshot every UI change light and dark.
- No help sentences in the inspector; no folds, no tabs.
- Tests: `QT_QPA_PLATFORM=offscreen .venv/bin/python tests/test_x.py`; temp HOME, never real review files.
- Commit only when Finn asks; no Claude attribution in commits.
- OD study ⇔ `"od_mean" in study.measures or "od_sum" in study.measures`.

## Review Focus

- Study with no object label groups: no label section at all, no empty heading.
- Blind study, image not finished: value, I₀, map and profile hidden; labels still settable.
- Clicking the selected segment again clears the judgement (back to the rule's proposal).
- Label hotkey "1"–"4" clashes with the tool keys: must arrive as ⌥+key, plain 1–4 still switch tools.
- Selecting a drawn nucleus (id ≥ 10000) with OD study: no crash when the map/profile have no data.

---

### Task 1: Object label judgements in the review file

**Files:**
- Modify: `nkreview/objects.py`
- Test: `tests/test_object_labels.py` (new)

**Interfaces:**
- Produces: `object_label(labels: dict, group: str, oid: int, me: str = OWNER) -> str | None` (this reviewer's value) and `set_object_label(labels: dict, group: str, oid: int, value: str | None, me: str = OWNER) -> None` (None removes it; an empty group entry is removed). Both use the existing `_set` / `_mine`.

- [ ] **Step 1: Write the failing tests**

```python
def test_set_and_read_a_label():
    labels = {}
    set_object_label(labels, "ki67", 7, "pos")
    assert object_label(labels, "ki67", 7) == "pos"
    assert object_label(labels, "ki67", 8) is None

def test_other_reviewers_stay():
    labels = {"ki67": {"7": {"by": {"R-OTHR": {"value": "neg"}}}}}
    set_object_label(labels, "ki67", 7, "pos")
    assert labels["ki67"]["7"]["by"]["R-OTHR"]["value"] == "neg"

def test_none_clears_and_survives_save_roundtrip():
    # Review with a label, save to a temp folder, load: label still there; then None removes the group
    ...
```

- [ ] **Step 2: Run, expect ImportError** — `QT_QPA_PLATFORM=offscreen .venv/bin/python tests/test_object_labels.py`
- [ ] **Step 3: Implement both functions in `objects.py`.**
- [ ] **Step 4: Run, expect 3 ok.**

### Task 2: The new CellPanel

**Files:**
- Modify: `nkreview/qt/cellpanel.py` (CellPanel, keep `ODMap`, `Profile`, `I0Axis`; delete `Histogram`, the folds, `Card` use, `od_cap`, `sub`, `note`, `title`)
- Test: `tests/test_inspector.py` (new)

**Interfaces:**
- Consumes: Task 1.
- Produces:
  - `CellPanel(parent=None)`; signals `picked = Signal(str, str)` (group key, class key; "" = cleared) and `trim = Signal()`.
  - `configure(measures: list[str], groups: list[dict]) -> None` — groups already filtered to `applies_to == "object"`; builds one segmented row per group (`QButtonGroup`, exclusive, checkable `QPushButton`s, objectName `labelSegment`), hotkey text right of the group name.
  - `show_cell(row: dict | None, values: dict, cm=None, gray=None, labels=None, s=None, knee: dict | None = None, blind: bool = False, chosen: dict[str, str | None] | None = None, proposed: dict[str, str | None] | None = None) -> None` — `values` = column → value from `measures.run`; `chosen` = this reviewer's label per group; `proposed` = rule value per group, checked when `chosen` has none.
  - `od_study` property (bool).
- Layout top to bottom: value row (big number + unit + status badge), `I0Axis` (OD study), map | profile grid (map: OD study; profile: `radial_rim`), pale-seam row (only when `knee`), separator, label rows. `row is None` → only a centred label "No nucleus selected".
- Value row: OD study → `row["od"]`, unit "OD". Otherwise the first entry of `values` big, the rest as a two-column grid (label muted, value right-aligned, tabular figures). Labels from `REGISTRY[...]`.label.

- [ ] **Step 1: Write the failing tests** (offscreen, fake row/values):
  - `test_od_study_shows_od_i0_map_profile` — measures `["area","od_mean","radial_rim"]`: `panel.big.text() == "0.412"`, `panel.i0_axis.isVisibleTo(panel)`, `panel.map.isVisibleTo(panel)`, `panel.prof.isVisibleTo(panel)`.
  - `test_shape_study_shows_first_measure_big_rest_listed` — measures `["area","diameter_eq"]`, values `{"area_um2": 48.2, "diameter_eq_um": 7.8}`: big text "48.2", no I₀, no map, no profile, list has 1 row.
  - `test_nothing_selected_shows_one_line` — `show_cell(None, {})`: only the empty label visible.
  - `test_label_click_emits_and_second_click_clears` — group ki67 [pos, neg]: click pos → `picked("ki67","pos")`; click pos again → `picked("ki67","")`.
  - `test_rule_proposal_is_preselected` — `proposed={"ki67":"neg"}`, `chosen={}` → neg checked.
  - `test_blind_hides_values_keeps_labels`.
  - `test_no_object_groups_no_label_section`.
  - `test_no_help_text` — no QLabel in the panel has text longer than 40 characters.
- [ ] **Step 2: Run, expect failures.**
- [ ] **Step 3: Rebuild CellPanel to the interface above.** Status badge colours from `status_colors()` in this file.
- [ ] **Step 4: Run, expect all ok; run `tests/test_review_ui.py`, fix callers there.**

### Task 3: Wire the panel into the main window

**Files:**
- Modify: `nkreview/qt/app.py` (right pane ~342–440, `_fill_table`, `_show_cell` ~1298, `_object_lines`, notes refresh ~1604, key map ~626)
- Modify: `nkreview/export.py` (factor `object_values(study, info, img, res, cid) -> dict` out of `measure_rows`, reused by both)
- Test: `tests/test_inspector.py` (app-level tests added)

**Interfaces:**
- Consumes: Task 1, Task 2.
- Produces: `MainWindow.set_object_label(group: str, value: str) -> None` (edits `review.labels` through `_edit`, refreshes the panel).

Changes:
- Right pane: keep head (image name, progress, summary) and `NucleusCard`; under it only `self.panel`. Delete tabs, `self.pages`, List page (`self.table`, `list_chips`, `LIST_FILTERS`, `COLUMNS` if unused), Notes page (`notes_box`, its refresh), and the buttons `b_note`, `b_redraw`, `b_delete` from the pane.
- Image view context menu (right click on a nucleus) gains "Note… (N)", "New I₀ Fields (R)", "Delete Drawn Contour" (last only for a drawn one). Keys N, R unchanged.
- `open_study` / study change: `panel.configure(study.measures, [g for g in study.label_groups if g["applies_to"] == "object"])` — only groups set in the settings, never the one `labels.groups()` derives from `class_schema` / `pos_threshold`.
- `_show_cell`: `values = object_values(...)` (skip when blind), `chosen`/`proposed` from `object_label` and `rule_value`; `panel.picked` → `set_object_label`; `panel.trim` → existing trim action.
- Hotkeys: for each class with `hotkey`; plain key unless it is "1"–"4", then ⌥+key. Same key on the checked class clears.

- [ ] **Step 1: Failing tests** in `tests/test_inspector.py` with a temp study + one fixture image:
  - `test_main_window_has_no_inspector_tabs` — `not hasattr(w, "tabs") and not hasattr(w, "table")`.
  - `test_label_set_from_panel_is_saved` — select nucleus, `w.panel.picked.emit("ki67","pos")`, reload the Review: `object_label(rv.labels,"ki67",cid) == "pos"`.
  - `test_derived_class_scheme_shows_no_labels` — study with `pos_threshold = 0.2` and `label_groups = []`: the panel has no label rows.
  - `test_alt_1_sets_label_plain_1_selects_tool` — group hotkeys "1","2": ⌥1 sets pos; plain 1 leaves label unchanged and tool is select.
- [ ] **Step 2: Run, expect failures.**
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run the new tests, then the full suite** — `for f in tests/test_*.py; do QT_QPA_PLATFORM=offscreen timeout 300 .venv/bin/python $f || echo FAIL $f; done`; expect no FAIL.

### Task 4: Centred chain, texts, screenshots

**Files:**
- Modify: `nkreview/qt/chain.py:101` (`setAlignment(Qt.AlignCenter)`)
- Modify: `nkreview/i18n.py` (German for every new string: "No nucleus selected", "Trim (T)", "Keep Contour (T)", "Pale seam {w} µm", "Note… (N)", group-independent strings only)
- Modify: `nkreview/qt/style.py` (`QPushButton#labelSegment` normal/checked/hover from tokens)
- Test: `tests/test_chain.py` (`test_chain_is_centred`: `canvas.alignment() == Qt.AlignCenter`)

- [ ] **Step 1: Failing test for the alignment; run; implement; run.**
- [ ] **Step 2: i18n duplicate check** — `.venv/bin/python -c "import nkreview.i18n"` plus the existing duplicate-key test.
- [ ] **Step 3: Screenshots** light and dark of the inspector (OD study, shape study, nothing selected) and the workflow window, with the sandbox HOME; look at each.
- [ ] **Step 4: Full suite green; tick the beads issue; report to Finn.**
