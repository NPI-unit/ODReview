# Import station (design, short)

**Why:** Finn found the "Images" station confusing. It had a pointless switch, an "Erkennung ›" link and a file-name editor that was hard to read. Short names, where a part is missing, were read wrongly (shifted).

**Goals:**
- Rename the station to "Import".
- Header shows only the icon, the title and ✕. No switch, no ‹/› links.
- Left sidebar holds the folder tree (folder → its images), + / − buttons and a total.
- Right side: "How the file name is read". The example name is the control:
  - its separator boxes switch splitting on/off;
  - its parts open a role menu.
- Below that, a table of all files. Files that do not fit come first, with a reason.
- Ignored parts may be missing from a name.

**Anti-goals:** guessing. A name that can be read in two ways is marked "not unique" and is not guessed.

**Approaches for the missing parts:**
- (a) Positional, as today. Rejected: it shifts every part after the missing one.
- (b) **Chosen:** an ignored slot may be skipped. Which one is decided by:
  1. the values that slot has in names of full length (e.g. always "Ki67");
  2. failing that, the shape of the kept parts (digits/letters pattern, date).
  Only one consistent alignment is accepted.
- (c) Regex templates written by the user. Rejected: too technical for the lab.

**How:**
- `study.slot_values(names, delims, roles)` learns the values per slot.
- `study.align_roles(tokens, roles, known)` returns the roles for these tokens, or a reason ("parts" / "ambiguous").
- `parse_name(..., known=None)` uses it when `known` is given.
- `Study.images()` and the station table pass `known`.
- Clicking a separator toggles that character for the whole study, as before (`delimiters`).
- Mockup: `docs/mockups/import-station.html` v4 (approved 2026-12-10).

**Left to the builder:**
- The folder tree scrolls as a whole, not per folder.
- Right-click on a folder offers "Show in Finder".
