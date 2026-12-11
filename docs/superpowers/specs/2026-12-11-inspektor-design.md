# Inspector: one column for one nucleus

Mockup: https://claude.ai/artifact/EMq5EK8vLWiT6GVeuk3hHV (variant A, approved by Finn 2026-12-11)

## Why
Finn looks to the right only for the selected nucleus: does the OD hold, does the rim hold, and
his own judgement. Everything else in today's inspector (title, help texts, distribution, more
values, list, notes) is noise. "No AI slop": no decoration, no help sentences, fixed places.

## What
The inspector is one column, no tabs, no folds, built from the study's measures and label groups:

1. **Value**: OD study (`od_mean` or `od_sum` in `study.measures`): the OD, large, with the
   status badge. Otherwise the first chosen measure large, the other chosen measures below as
   a plain two-column list.
2. **I₀ bar** (OD studies only, always open): the existing `I0Axis` — the study's I₀ band from
   the settings (e.g. 210–220) green, outside red, fields as dots, mean as bar. ⚠ only when
   outside.
3. **OD map and radial profile** side by side: the map only for OD studies, the profile only when
   `radial_rim` is measured.
4. **Pale seam row** (only when a knee was found): width, OD whole → trimmed, button "Trim (T)".
5. **Label groups**, only those set in the study's settings (`study.label_groups`, `applies_to == "object"`;
   never the group `labels.groups()` derives from an old class scheme or `pos_threshold`). No group set: no
   label section at all. One segmented control per
   group, its classes as segments, the hotkeys shown. A rule's proposal is preselected; a click
   wins. Stored per reviewer in the review file (schema 2: `labels[group][id].by[me]`).
6. **Nothing selected**: "No nucleus selected", nothing else.

Blind study: values, map and profile stay hidden until the image is finished; labels can be set.

## Gone
Title row ("Nucleus 12"), every help text, "OD – the value in the export", Distribution
histogram, "More values" (pixel OD, DAB extra), the List page and its filter chips, the Notes
page (notes stay as marks in the image; N still writes one), the Cell/List/Notes tabs.

## Non-goals
No new measures, no change to the review flow, rounds, export or the label station.

## Approaches
A: one fixed column (chosen). B: map and profile floating next to the nucleus in the image —
rejected, covers the image and needs work in the view widget.

## My calls (Finn can overrule)
- Image head of the panel (name, progress) and NucleusCard (back/next) stay as they are; only the
  part below them is rebuilt.
- Buttons Note (N), New I₀ fields (R), Delete drawn contour leave the panel; their keys stay and
  they move to the image's context menu.
- Label hotkeys come from the group's classes. Where a hotkey clashes with a tool key (1–4) the
  label takes ⌥ + key, like image classes today.
- The list's sorting comes back later as its own window under View, only if missed.
