# Station Segmentierung with several models (design, from the grill on 2026-12-10)

**Why:** Finn finds the old Erkennung station confusing. Its model list promises a ranking that does nothing: on saving, only the first ticked model counts (`station_window.py`, "ranking comes with US4"). Cellpose settings sit in plain view, even though ft is the default. The station is rebuilt for the target state of spec 003 §4, and the backend (tasks T043–T048) is built in the same round. That way every control in the station does what it shows. More models are to come later (cyto3, Cellpose-SAM, files of your own).

Mockup approved: `docs/mockups/erkennung-station.html` (v2).

## Decided (Finn, 2026-12-10)

1. **Name.** The station is now called "Segmentierung" (English UI: "Segmentation"). The header links "‹ Import" and "Wahrscheinlichkeit ›" are removed.
2. **Model list, in rank order.** It lists only the models that belong to the study.
   - Drag changes the rank.
   - The tick switches a model off, but it stays in the list with its settings. "Remove" is in the row's menu.
   - Each row opens to show only that model's own settings; for Cellpose that is the input DAB/RGB, diameter, flow and cell probability.
   - After "Run", each row shows how many objects that model found.
3. **Catalogue.** "+ Add model" opens a popover with two parts:
   - the models of this installation: ft, InstanSeg, Cellpose cyto3, Cellpose nuclei (Cellpose 3) and Cellpose-SAM (Cellpose 4);
   - "Own model …", a Cellpose or InstanSeg file.
4. **Default: only ft ticked.** The hidden proposers of the old round 2 are dropped. Since ft they hardly find anything extra: R1j showed at most 2 more pale nuclei on the test split, and in R1k InstanSeg found no pale nucleus at all.
5. **Merging** follows research.md R4:
   - Objects that overlap with IoU ≥ 0.3 are one object, and the contour comes from the higher-ranked model.
   - `found_by` lists every model that found the object.
   - Fragments that lie more than 50 % inside a higher-ranked object are dropped.
6. **Rounds.**
   - With several models: round 1 holds objects found by at least N models (default 2); round 2 holds the rest.
   - With one model: round 2 holds the pale objects, those less than 15 grey values darker than the local background (`evaluate.pale_ids`, `PALE_GREY`). Round 1 holds the others.
   - Round 3 stays the whole image with the pen.
7. **Preview.**
   - By default it shows the merged result, with a switch "Merged / <each model>".
   - Round 1 is drawn solid, round 2 dashed. The colour shows which model the contour comes from.
   - Hovering a nucleus shows "found by …".
8. **Round limits** sit under the preview, next to their counts: N for several models, the pale limit for one model. The Review station keeps the number of rounds and blind labelling, and links to this station.
9. **Images you have already judged keep their segmentation.**
   - After saving they are marked "older segmentation", using the existing "outdated" filter.
   - Re-segmenting them happens only when you ask for it explicitly. Before that, the review file is backed up.
   - Judgements carry over by overlap: a new object with IoU ≥ 0.5 to an old one takes over its judgement.
   - A confirmed nucleus without a match stays as a drawn nucleus with its old contour.
   - A rejected nucleus without a match is dropped. New objects start open.
10. **You start segmentation yourself.**
    - Saving starts nothing.
    - The main window shows "{n} images wait for the new segmentation. Start ›" until all are done. The link opens File › Segmentation … with exactly those images selected.
    - An image that is still waiting says above the picture that it shows the older segmentation.
11. **The checking model (research.md R5)** sorts inside a round only if it was trained for the same list of models. Otherwise it is off and sorting falls back to reading order. It never drops anything.

## Approaches

- **Chosen: target state with backend (T043–T048).** Every control does what it shows. The station is not rebuilt a second time.
- Rejected: single-model UI now, ranking later. It is quicker, but the station would have to be rebuilt.
- Rejected: per-model settings collected under "Advanced". It needs less rework, but you would be searching again.
- Rejected: starting segmentation automatically in the background after saving (Finn: "start it myself").

## How it is built (builder's calls, within the decisions above)

- **Round 2 keeps today's storage.**
  - Round-2 objects are written as proposals into `_pale.json` as `{"poly", "src", "p", "state", "x", "y"}`.
  - Confirmed ones become drawn nuclei, exactly as today. The review flow, the undo and the review file stay unchanged.
  - Round-1 objects are the label image (`_cellpose.npz`), as today. Their `found_by` goes into a new `_found_by.json`.
- **Cache key.**
  - The cache's meta file stores the study's list of enabled models with their parameters (`models_key`).
  - If the list changes, the cache counts as stale. An image without judgements is then segmented again. An image with judgements is "older segmentation" and waits until you ask.
- **Models live in a registry** (`detection/models.py`). Each entry has a name, its engine (ft / cp3 / cp4 / instanseg / file), its own settings and a run function.
  - Cellpose 3 models run as a subprocess in the separate Cellpose 3 copy (`cellpose3_dir`), as ft does today.
  - Cellpose 4 (cpsam) runs in the main environment (cellpose 4.1.1).

## Not in this round

- Downloading models (the "Laden" section of the catalogue) and DINO models. Finn has not yet named which ones, and no download address is checked. The catalogue shows only what is installed, plus your own file.
- Visible hiding by probability (R7) and learning in the app (US6). They belong to the Wahrscheinlichkeit station.

## Done when

- With ft as the only model, round 1 is identical to today's label image. The test pins this.
- The reference and blind runs (`tools/benchmark.py`, `tools/blind_eval.py`) lose no nucleus that was found before. The numbers go into `research_notes/R1m_rangfolge.md`.
- Screenshots of the station in light and dark. Finn checks the real window.
