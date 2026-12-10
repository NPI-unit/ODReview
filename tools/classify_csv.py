"""Write classification.csv into each given study folder: one row per image,
class read from the Yes/Maybe/No folder it lies in (start value for the app).

    .venv/bin/python tools/classify_csv.py "/Volumes/…/AG Javelle/NK" "/Volumes/…/AG Javelle/Treg"
"""

from __future__ import annotations

import csv
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from nkreview.state import list_images  # noqa: E402
from nkreview.study import folder_class, tokenize  # noqa: E402


def is_subject(tok: str) -> bool:
    """Subjects are one or two capital letters (A, CA …)."""
    return 1 <= len(tok) <= 2 and tok.isalpha() and tok.isupper()


def main(roots: list[str]) -> None:
    for r in roots:
        root = Path(r).resolve()
        rows = []
        for p in list_images(root):
            # shortcut: names are "<subject> <cell type> <marker> …" in NK and Treg; other layouts need the study roles
            t = tokenize(p.name, [" ", "_"]) + ["", "", ""]
            subj = t[0] if is_subject(t[0]) else ""
            if not subj:      # name starts with the cell type: subject from the nearest "A …" folder, else none
                t = [""] + t
                subj = next((d.split()[0] for d in reversed(p.relative_to(root).parts[:-1])
                             if d.split() and is_subject(d.split()[0])), "")
            rows.append({"file": str(p.relative_to(root)), "subject": subj, "cell_type": t[1],
                         "marker": t[2], "class": folder_class(p, root)})
        with open(root / "classification.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=["file", "subject", "cell_type", "marker", "class"])
            w.writeheader(); w.writerows(rows)
        print(root.name, len(rows), dict(Counter(row["class"] or "none" for row in rows)))


if __name__ == "__main__":
    main(sys.argv[1:])
