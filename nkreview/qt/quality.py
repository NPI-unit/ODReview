"""Image quality sheet (spec 003, mockup knick-qualitaet.html C): Good / Limited / Unusable with a
reason and a note. Replaces “Sort out…”: nothing moves on disk, an unusable image is hidden."""

from __future__ import annotations

from PySide6.QtWidgets import (
    QButtonGroup, QDialog, QHBoxLayout, QLabel, QLineEdit, QPushButton, QRadioButton, QVBoxLayout,
)

from ..i18n import tr
from ..labels import QUALITY

HELP = {"good": "Counts.", "limited": "Counts, marked in the export.",
        "unusable": "Hidden: stays in the study and folder, counts nowhere. Undo any time."}


class QualitySheet(QDialog):
    def __init__(self, parent, name: str, value: str = "", reason: str = "", note: str = ""):
        super().__init__(parent)
        self.setWindowTitle(tr("Image Quality of {name}", name=name))
        self.setMinimumWidth(420)
        lay = QVBoxLayout(self); lay.setSpacing(10)
        head = QLabel(f"<b>{tr('Image Quality of {name}', name=name)}</b>"); lay.addWidget(head)
        self.values = QButtonGroup(self)
        for c in QUALITY["classes"]:
            rb = QRadioButton(tr(c["label"])); rb.setProperty("value", c["key"])
            rb.setChecked(c["key"] == value)
            self.values.addButton(rb)
            hint = QLabel(tr(HELP[c["key"]]), objectName="caption"); hint.setContentsMargins(24, 0, 0, 0)
            lay.addWidget(rb); lay.addWidget(hint)
        row = QHBoxLayout(); row.setSpacing(6)
        self.reasons = QButtonGroup(self); self.reasons.setExclusive(False)
        for r in QUALITY["reasons"]:
            b = QPushButton(tr(r)); b.setCheckable(True); b.setProperty("class", "chip"); b.setProperty("reason", r)
            b.setChecked(r.lower() == reason.lower())
            b.toggled.connect(lambda on, me=b: on and [o.setChecked(False) for o in self.reasons.buttons() if o is not me])
            self.reasons.addButton(b); row.addWidget(b)
        row.addStretch(1)
        self.reason_row = QLabel(tr("Reason"), objectName="caption")
        lay.addWidget(self.reason_row); lay.addLayout(row)
        self.note = QLineEdit(note); self.note.setPlaceholderText(tr("Note (optional)"))
        lay.addWidget(self.note)
        btns = QHBoxLayout(); btns.addStretch(1)
        cancel = QPushButton(tr("Cancel")); cancel.clicked.connect(self.reject)
        self.ok = QPushButton(tr("Save")); self.ok.setProperty("class", "primary"); self.ok.setDefault(True)
        self.ok.clicked.connect(self.accept)
        btns.addWidget(cancel); btns.addWidget(self.ok)
        lay.addLayout(btns)
        self.values.buttonToggled.connect(lambda *_: self._sync())
        self._sync()

    def _sync(self) -> None:
        v = self.result_value()[0]
        self.ok.setEnabled(bool(v))
        for b in self.reasons.buttons():                # a reason only says why it is not good
            b.setEnabled(v in ("limited", "unusable"))

    def result_value(self) -> tuple[str, str, str]:
        b = self.values.checkedButton()
        v = b.property("value") if b else ""
        r = next((o.property("reason") for o in self.reasons.buttons() if o.isChecked()), "")
        return v, (r if v in ("limited", "unusable") else ""), self.note.text().strip()
