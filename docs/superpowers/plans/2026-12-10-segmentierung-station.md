# Station Segmentierung with several models: implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Segmentation follows the study's model list in rank order.
- The results of all models are merged.
- Each object is assigned to a round, either by how many models agree on it or by how pale it is.
- The station "Segmentierung" shows exactly that, and protects images that already have judgements.

**Architecture:**
- A model registry (`detection/models.py`) runs each model.
- `detection/rank.py` merges and assigns rounds. It is pure numpy, with no Qt and no files.
- `segment.py` writes into the same cache files as today:
  - round 1 as the label image;
  - round 2 as the proposals in `_pale.json`;
  - new: `_found_by.json`.

  Because of that, the review, undo and review file stay unchanged.
- The station is rebuilt on its existing `StationView` frame.

**Tech Stack:** Python 3.12, numpy, scikit-image, PySide6 (Fusion + `style.py` QSS), cellpose 4.1.1 in the main environment, Cellpose 3 as a subprocess (`proposers.cellpose3_dir`), pytest with offscreen Qt.

**Spec:** `docs/superpowers/specs/2026-12-10-segmentierung-station-design.md` (plus `specs/003-universelles-zelltool/research.md` R4–R7, mockup `docs/mockups/erkennung-station.html` v2)

## Global Constraints

- The UI is in English. Every new string goes through `tr()` and gets a German entry in `nkreview/i18n.py`, with no duplicate keys.
- Colours come only from `T()` tokens in `style.py`. Screenshots of every UI change in light and dark.
- Never join UI text with " · ".
- Merging: `SAME_IOU = 0.3`, `INSIDE = 0.5` (existing in `detection/merge.py`). The higher-ranked model provides the contour.
- Round limits: `rounds["agree_min"]` defaults to 2 with ≥2 enabled models. The pale limit is `rounds["pale_grey"] = 15.0` (`evaluate.PALE_GREY`).
- Carrying judgements over: a match needs IoU ≥ 0.5. Before that, the review file is backed up as `<name>.bak-<date>.json`, as in the migration to schema 2.
- Never touch real review files in tests. Only use `tmp_path` copies.
- Commits only when Finn asks. No Claude co-author line.

## Review Focus

1. **All models unticked.** Save stays disabled, with the hint "Tick at least one model." Test in Task 6.
2. **The Cellpose 3 copy is missing** (`cellpose3_dir() is None`). ft, cyto3 and nuclei show "needs Cellpose 3" in the catalogue and cannot be added. Running such a list raises `ModelUnavailable` instead of crashing. Tests in Tasks 1 and 6.
3. **The file of your own model is gone or broken.** The row shows "File not found", segmentation skips the model, and the others still run. Test in Task 1.
4. **An image with drawn nuclei** (IDs ≥ `MANUAL_ID_BASE`) is re-segmented on purpose. The drawn nuclei stay untouched. Test in Task 4.
5. **The model list changes while segmentation is running.** Images already done keep the list they were made with. The cache key decides, never the list in memory. Test in Task 3.

---

### Task 1: Model registry and catalogue

**Files:**
- Create: `nkreview/detection/models.py`
- Test: `tests/test_models.py`

**Interfaces:**
- Consumes: `segment.run_cellpose(img, p, stain_vectors)` and `segment.run_instanseg`, `proposers.nuclei_ft`, `proposers.nuclei_cp3`, `proposers.cellpose3_dir()`.
- Produces:
  - `CATALOGUE: dict[str, ModelSpec]` with the keys `"nuclei_ft"`, `"instanseg"`, `"cyto3"`, `"nuclei"`, `"cpsam"`.
  - `@dataclass ModelSpec(name, label, engine, settings: tuple[str, ...], hint)`. `engine` is one of `"cp3" | "cp4" | "instanseg"`.
  - `available(name) -> str` returns `""` when the model can run, otherwise the reason in plain words (a `tr()` key).
  - `run(entry: dict, img, pixel_size, stain_vectors) -> np.ndarray`, where `entry` = `{"name", "path"?, "params": {...}}`.
  - `class ModelUnavailable(RuntimeError)`.
  - `own_model(path) -> dict`, the entry for a file of your own, with `name = "file:<stem>"`.

- [ ] **Step 1: Write the failing tests**

```python
def test_catalogue_lists_settings_per_model():
    assert models.CATALOGUE["nuclei_ft"].settings == ()
    assert models.CATALOGUE["cyto3"].settings == ("input", "diameter", "flow", "cellprob")
    assert models.CATALOGUE["cpsam"].settings == ("input", "flow", "cellprob")   # no diameter

def test_cp3_models_need_the_cellpose3_copy(monkeypatch):
    monkeypatch.setattr(proposers, "cellpose3_dir", lambda: None)
    assert models.available("cyto3") == "needs Cellpose 3"
    with pytest.raises(models.ModelUnavailable):
        models.run({"name": "cyto3", "params": {}}, np.zeros((8, 8, 3), np.uint8), 0.3, None)

def test_own_model_with_a_missing_file_is_unavailable(tmp_path):
    e = models.own_model(tmp_path / "gone.pt")
    assert e["name"] == "file:gone" and models.available(e) == "File not found"
```

- [ ] **Step 2:** `pytest tests/test_models.py -v` → FAIL (`No module named nkreview.detection.models`)
- [ ] **Step 3: Implement.**
  - `run` dispatches on `engine`:
    - cp3 goes through the existing subprocess path in `proposers`;
    - cp4 calls `segment.run_cellpose` with a `CellposeParams` built from `params`;
    - instanseg calls `segment.run_instanseg`.
  - `available` takes either a name or an entry dict.
- [ ] **Step 4:** `pytest tests/test_models.py -v` → PASS
- [ ] **Step 5:** Commit when Finn asks.

### Task 2: Merging in rank order and splitting into rounds

**Files:**
- Create: `nkreview/detection/rank.py`
- Test: `tests/test_rank.py`

**Interfaces:**
- Consumes: `merge.merge(proposals)`, where dict order = rank; `evaluate.flatten(img)`.
- Produces:
  - `@dataclass Ranked(labels: np.ndarray, found_by: list[list[str]], round_of: list[int])`. `labels` are 1..n; `found_by[k]` and `round_of[k]` belong to object k+1, and `round_of` holds 1 or 2.
  - `rank(proposals: dict[str, np.ndarray], img: np.ndarray, rounds: dict) -> Ranked`.
  - `split(r: Ranked) -> tuple[np.ndarray, list[int]]` returns the round-1 label image (renumbered 1..m) and the indices of the round-2 objects.

Rules:
- With ≥ 2 models in `proposals`, an object is round 1 when `len(found_by) >= rounds.get("agree_min", 2)`.
- With 1 model, it is round 1 when its mean `flatten` value ≤ `-rounds.get("pale_grey", 15.0)`, that is, at least 15 grey values darker than the background. This is the same test as `evaluate.pale_ids`, with the sign turned around.

- [ ] **Step 1: Write the failing tests**

```python
def test_one_model_keeps_its_labels_and_splits_by_paleness():
    lab = two_discs()                                   # helper: disc 1 dark (-40), disc 2 pale (-5)
    r = rank.rank({"nuclei_ft": lab}, img_with(lab, dark=-40, pale=-5), {"pale_grey": 15})
    assert np.array_equal(r.labels > 0, lab > 0)
    assert r.round_of == [1, 2] and r.found_by == [["nuclei_ft"], ["nuclei_ft"]]

def test_two_models_split_by_agreement_and_contour_from_the_higher_rank():
    a, b = disc(10, 10, r=5), disc(11, 10, r=6)         # IoU ≥ 0.3
    r = rank.rank({"nuclei_ft": a, "instanseg": b | disc(40, 40, r=5)}, blank(), {"agree_min": 2})
    assert r.found_by == [["instanseg", "nuclei_ft"], ["instanseg"]]
    assert r.round_of == [1, 2]
    assert np.array_equal(r.labels == 1, a > 0)        # ft's contour

def test_a_fragment_inside_a_higher_ranked_object_is_dropped():
    big, frag = disc(20, 20, r=10), disc(20, 20, r=3)
    assert rank.rank({"nuclei_ft": big, "instanseg": frag}, blank(), {}).labels.max() == 1
```

`found_by` is sorted alphabetically.

- [ ] **Step 2:** `pytest tests/test_rank.py -v` → FAIL
- [ ] **Step 3: Implement** on top of `merge.merge`. Do not reimplement IoU.
- [ ] **Step 4:** `pytest tests/test_rank.py tests/test_detection.py -v` → PASS
- [ ] **Step 5:** Commit when Finn asks.

### Task 3: Cache and worker on the model list

**Files:**
- Modify:
  - `nkreview/segment.py`: `_cp_paths`, `cellpose_for_image`, `has_cellpose_cache`, `is_prepared`; new `models_key`, `segment_image`, `cached_found_by`.
  - `nkreview/qt/worker.py:70-83` (`_prepare`).
  - `nkreview/study.py:414-415`: `rounds` defaults to `{"n": 3, "agree_min": 2, "pale_grey": 15.0}`. Older studies keep their stored values. New studies start with `models = [{"name": "nuclei_ft", "version": "", "enabled": True}]`, which is the "only ft" default.
- Test: `tests/test_segment_cache.py` (new)

**Interfaces:**
- Consumes: `models.run`, `rank.rank`, `rank.split`, `pale.find`'s output form `{"poly","src","p","state","x","y"}`.
- Produces:
  - `models_key(models: list[dict], rounds: dict) -> str`. It is a stable sha1 over the enabled entries in rank order: name, path, params, plus `agree_min` and `pale_grey`.
  - `segment_image(folder, image, img, models, rounds, stain_vectors, force=False) -> np.ndarray`. It writes:
    - `_cellpose.npz`, holding round 1;
    - `_cellpose.json`, now carrying `models_key`;
    - `_found_by.json`, holding the round-1 lists;
    - `_pale.json`, holding round 2 as proposals with `src` = `found_by` and `p` = 1.0.

    It returns round 1.
  - `cached_found_by(folder, image) -> list[list[str]] | None`.
  - `is_prepared(folder, image, models, rounds) -> bool` compares `models_key`.
  - `_prepare` calls `segment_image`. The `pale.find` path for new studies is removed. The pale round is now covered by the round split, not by extra proposers.

- [ ] **Step 1: Write the failing tests**

```python
def test_with_ft_alone_round_one_equals_todays_labels(tmp_path, monkeypatch):
    lab = fixture_labels()                                  # tests/fixtures
    monkeypatch.setattr(models, "run", lambda e, *a, **k: lab)
    out = segment.segment_image(tmp_path, img_path, img, [{"name": "nuclei_ft", "enabled": True}],
                                {"pale_grey": 0.0}, None)    # 0 = nothing counts as pale
    assert np.array_equal(out > 0, lab > 0)

def test_changing_the_model_list_makes_the_cache_stale(tmp_path, monkeypatch): ...
    # segment with [ft] → is_prepared(..., [ft]) True, is_prepared(..., [ft, instanseg]) False

def test_an_image_keeps_the_list_it_was_made_with(tmp_path, monkeypatch):     # Review Focus 5
    # segment with [ft]; the study list becomes [ft, instanseg]
    # json key still equals models_key([ft]); cached labels unchanged
```

- [ ] **Step 2:** `pytest tests/test_segment_cache.py -v` → FAIL
- [ ] **Step 3: Implement.** Studies without `models` fall back to `[{"name": settings.cellpose.model, "enabled": True}]`. That is the same fallback `study.py:469` already uses.
- [ ] **Step 4:** Run `pytest tests/test_segment_cache.py tests/test_core.py tests/test_review.py -v` → PASS. The existing round-2 tests go through `_pale.json` unchanged.
- [ ] **Step 5:** Commit when Finn asks.

### Task 4: Carrying judgements over to a new segmentation

**Files:**
- Modify: `nkreview/objects.py`, new `carry_over`.
- Modify: `nkreview/state.py`, the backup helper, reusing the one from the schema-2 migration.
- Test: `tests/test_carry_over.py`

**Interfaces:**
- Produces: `carry_over(rv: Review, old: np.ndarray, new: np.ndarray) -> dict` with the counts `{"kept", "drawn", "dropped", "open"}`. It rewrites `rv` in place.
  - A new ID with IoU ≥ 0.5 to an old one gets that ID's judgement.
  - An old confirmed object without a match goes to `rv.manual` with its contour from `old`.
  - An old rejected object without a match is dropped.
  - Drawn objects (≥ `MANUAL_ID_BASE`) are untouched.
  - Notes and comments are untouched.

- [ ] **Step 1: Write the failing tests**

```python
def test_matched_objects_keep_their_judgement(): ...                 # kept == 1, new id confirmed
def test_a_confirmed_nucleus_without_match_becomes_drawn(): ...      # drawn == 1, len(rv.manual) == 1
def test_a_rejected_nucleus_without_match_is_dropped(): ...          # dropped == 1
def test_drawn_nuclei_are_untouched():                               # Review Focus 4
    # rv.manual has one polygon before → identical polygon after
```

- [ ] **Step 2:** FAIL → **Step 3:** implement → **Step 4:** `pytest tests/test_carry_over.py tests/test_migration_v2.py -v` PASS
- [ ] **Step 5:** Commit when Finn asks.

### Task 5: Older segmentation, the hint and starting it yourself

**Files:**
- Modify: `nkreview/qt/app.py`.
  - `_is_outdated`: true when the cache `models_key` ≠ the study's.
  - The new hint bar is a `QLabel#staleBar` above the view, with the link "Start ›".
  - The `outdated` filter is labelled "Older segmentation".
  - Above the image of an image that is waiting: "Shows the older segmentation."
- Modify: the File › Segmentation … window, which gets a `preselect(paths)` method, and the worker.
  - Images with judgements are re-segmented only when they are in the explicit list.
  - Each such image goes through `carry_over` (Task 4) after `segment_image(force=True)`.
  - The review file is backed up first.
- Test: `tests/test_station_window.py`, `tests/test_core.py`

- [ ] **Step 1: Write the failing tests**

```python
def test_saving_a_new_model_list_starts_nothing_and_shows_the_hint(app_with_study):
    # change models, save → worker.pending() == 0; staleBar visible with "{n} images wait"
def test_start_opens_segmentation_with_the_waiting_images(app_with_study): ...
def test_judged_images_are_not_resegmented_without_asking(app_with_study): ...
    # worker queue after a plain run excludes images with decisions
```

- [ ] **Step 2:** FAIL → **Step 3:** implement → **Step 4:** run the three test files → PASS
- [ ] **Step 5:** Commit when Finn asks.

### Task 6: The station UI

**Files:**
- Modify: `nkreview/qt/station_window.py`.
  - The detect page (`_page_detect` area, lines ≈ 690–880) and `save()` ≈ 1224.
  - The title "Segmentation".
  - `RESULT_STATIONS` keeps the key `"detect"`, so stored workflows still match.
- Modify: `nkreview/qt/style.py` (QSS for `modelRow`, `modelCatalogue`, `staleBar`), `nkreview/qt/icons.py` (reuse `grip`, `more`), `nkreview/i18n.py`.
- Modify: `nkreview/qt/view.py`. The overlay draws round-2 contours with `Qt.DashLine` and colours each contour by the model that supplied it (`_found_by.json`). The tooltip reads "found by …".
- Test: `tests/test_station_window.py`

Content as in the v2 mockup:
- **Rows:** grip, tick, rank, model colour, name, "found n" and ›. Opening a row shows only `CATALOGUE[name].settings`. The ⋯ menu has "Remove".
- **"+ Add model"** opens a popover with "In this installation", showing `available()` reasons in grey, and "Own model …" with a file dialog.
- **"For all models":**
  - nucleus size with two empty fields, where empty means off. A stored 0.0 is shown as empty.
  - contour.
  - Advanced.
- **Preview bar:**
  - an image selector;
  - the switch "Merged / <models>", shown only with ≥ 2 enabled models;
  - ▶ Run, which uses `rank.rank` on the preview image.
- **Rounds box:**
  - with ≥ 2 models: "Round 1 found by at least [N] models" plus its count, and "Round 2 found by one model only" plus its count and "only <model> n".
  - with 1 model: the pale variant with a [15] field.
- **Link:** "Rounds and blind labelling: Review ›". The header links "‹ Import" and "Probability ›" are removed.
- **Footer:** "After saving, {n} images wait for segmentation."

- [ ] **Step 1: Write the failing tests**

```python
def test_station_is_called_segmentation_without_neighbour_links(station): ...
def test_opening_a_row_shows_only_that_models_settings(station): ...
def test_save_is_disabled_when_no_model_is_ticked(station):          # Review Focus 1
def test_catalogue_greys_out_models_that_cannot_run(station, monkeypatch):   # Review Focus 2
def test_round_box_switches_between_agreement_and_paleness(station): ...
def test_empty_size_fields_mean_off_and_save_as_zero(station): ...
def test_save_writes_models_in_rank_order_and_round_limits(station): ...
    # study.models order == list order; study.rounds["agree_min"] == spin value
```

- [ ] **Step 2:** FAIL → **Step 3:** implement. Remove the `first`-model line in `save()`.
- [ ] **Step 4:** `pytest tests/test_station_window.py tests/test_chain.py -v` → PASS
- [ ] **Step 5: Screenshots.** Take them in light and dark with `$S/us3/shot2.py` for the one-model and two-model variants. Restart the sandbox app with `pkill -f "python -u -m nkreview"` and relaunch it.
- [ ] **Step 6:** Commit when Finn asks.

### Task 7: The checking model only for its own model list (R5)

**Files:**
- Modify: `nkreview/detection/checker.py` and `versions.py`. The stored model carries `"models": [...]`.
- Modify: the round-2 ordering in `review/queue.py`. If the list differs, order by reading order (`queue.order(rows, "spatial")`).
- Test: `tests/test_detection.py`

- [ ] **Step 1:** `test_checker_is_off_for_another_model_list`: `checker.applies(model, ["nuclei_ft","instanseg"])` is False when the model was trained on `["nuclei_ft"]`. It is True for a model without a `"models"` key and `["nuclei_ft"]`, which is today's default.
- [ ] **Steps 2–4:** FAIL → implement `applies(model: dict, names: list[str]) -> bool` → PASS
- [ ] **Step 5:** Commit when Finn asks.

### Task 8: Verification

- [ ] **Step 1:** `pytest -q`. Expected: all test files pass, with 0 failed.
- [ ] **Step 2: Reference and blind run.** Run `python tools/benchmark.py` and `python tools/blind_eval.py` with `[ft]` and with `[ft, instanseg]`.
  - Write the counts per split (found, dark, pale, false) to `research_notes/R1m_rangfolge.md`.
  - Pass criterion: `[ft]` finds as many objects as before, i.e. R1j's 206 on 1j.
- [ ] **Step 3:** Update `specs/003-universelles-zelltool/tasks.md`. Tick T043–T048 and write a sentence each on what changed.
- [ ] **Step 4:** Ask Finn to check the real window, since offscreen captures do not show the black-window bug.
