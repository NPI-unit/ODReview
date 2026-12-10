"""Images or folders dropped on the main window: ask whether to link their folders or copy the
images into a study folder, then copy with a progress window (logic in nkreview.dropin)."""

from __future__ import annotations

import shutil
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QApplication, QButtonGroup, QComboBox, QDialog, QHBoxLayout, QLabel, QMessageBox, QProgressDialog, QPushButton,
    QRadioButton, QVBoxLayout,
)

from .. import dropin
from ..i18n import tr
from ..study import Study


class DropDialog(QDialog):
    """Link (default) or copy. `self.mode` is "link" or "copy", `self.target` the copy folder."""

    def __init__(self, parent, study: Study, paths: list[Path], n_images: int, links: list[Path],
                 wide: list[tuple[Path, int]] = ()):
        super().__init__(parent)
        self.setWindowTitle(tr("Add images"))
        self.setMinimumWidth(520)
        v = QVBoxLayout(self); v.setContentsMargins(22, 18, 22, 16); v.setSpacing(10)
        n_dirs = sum(p.is_dir() for p in paths)
        head = QLabel(f"<b>{tr('Add {n} images to “{study}”', n=n_images, study=study.name)}</b>")
        head.setWordWrap(True); v.addWidget(head)
        if n_dirs:
            v.addWidget(QLabel(tr("{n} folder(s) dropped", n=n_dirs), objectName="caption"))
        self.r_link = QRadioButton(tr("Link the folders – the images stay where they are"))
        self.r_copy = QRadioButton(tr("Copy the images into a study folder"))
        g = QButtonGroup(self); g.addButton(self.r_link); g.addButton(self.r_copy)
        v.addWidget(self.r_link)
        if links:
            shown = "\n".join(str(f) for f in links[:4]) + ("\n…" if len(links) > 4 else "")
            lab = QLabel(shown, objectName="caption"); lab.setContentsMargins(26, 0, 0, 0); v.addWidget(lab)
        else:
            lab = QLabel(tr("The study reads these folders already."), objectName="caption")
            lab.setContentsMargins(26, 0, 0, 0); v.addWidget(lab)
        for f, n in wide:                  # single images whose folder is, say, the Desktop
            more = f"{n}+"                 # counting stops early: the Desktop is big
            w = QLabel(tr("⚠ Linking “{folder}” makes the study read all {n} images in it and its sub-folders, "
                          "not only the dropped ones.", folder=f.name or str(f), n=more),
                       objectName="banner", wordWrap=True)
            v.addWidget(w)
        v.addWidget(self.r_copy)
        self.target = QComboBox()
        for f in study.folders:
            if Path(f).is_dir():
                self.target.addItem(f, f)
        row = QHBoxLayout(); row.setContentsMargins(26, 0, 0, 0); row.addWidget(self.target, 1); v.addLayout(row)
        note = QLabel(tr("A folder keeps its name and sub-folders. Images whose name is already there are skipped, "
                         "nothing is overwritten. The originals stay."), objectName="caption", wordWrap=True)
        note.setContentsMargins(26, 0, 0, 0); v.addWidget(note)
        self.r_link.setEnabled(bool(links)); self.r_copy.setEnabled(self.target.count() > 0)
        prefer_copy = not links or (wide and self.r_copy.isEnabled())     # a wide link is never the default
        (self.r_copy if prefer_copy else self.r_link).setChecked(True)
        self.r_copy.toggled.connect(self._sync); self._sync()
        foot = QHBoxLayout(); foot.addStretch(1)
        cancel = QPushButton(tr("Cancel")); cancel.clicked.connect(self.reject); foot.addWidget(cancel)
        self.ok = QPushButton(tr("Add")); self.ok.setProperty("class", "primary"); self.ok.setDefault(True)
        self.ok.clicked.connect(self.accept); foot.addWidget(self.ok)
        self.ok.setEnabled(self.r_link.isEnabled() or self.r_copy.isEnabled())
        v.addLayout(foot)

    def _sync(self) -> None:
        self.target.setEnabled(self.r_copy.isChecked())

    @property
    def mode(self) -> str:
        return "copy" if self.r_copy.isChecked() else "link"


def copy_with_progress(parent, plan: list[tuple[Path, Path]]) -> tuple[int, bool]:
    """Copies one file after the other; (copied, cancelled). A cancelled copy keeps what is done."""
    dlg = QProgressDialog(tr("Copying images …"), tr("Stop"), 0, len(plan), parent)
    dlg.setWindowTitle(tr("Add images")); dlg.setWindowModality(Qt.WindowModal); dlg.setMinimumDuration(300)
    done = 0
    for src, dst in plan:
        if dlg.wasCanceled():
            break
        dlg.setLabelText(tr("Copying {a} of {b}: {name}", a=done + 1, b=len(plan), name=src.name))
        QApplication.processEvents()
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        done += 1
        dlg.setValue(done)
    cancelled = dlg.wasCanceled()
    dlg.close()
    return done, cancelled


def add_dropped(win, paths: list[Path]) -> bool:
    """The whole flow for the main window; True when the study changed."""
    study = win.study
    images = dropin.images_in(paths)
    if not images:
        QMessageBox.information(win, tr("Add images"), tr("No images in what was dropped (tif, png, jpg, bmp)."))
        return False
    links = dropin.folders_to_link(paths, study.folders)
    dlg = DropDialog(win, study, paths, len(images), links, dropin.wide_links(paths, links))
    if dlg.exec() != QDialog.Accepted:
        return False
    if dlg.mode == "link":
        study.folders = dropin.merged_folders(study.folders, links)
        study.save()
        return True
    plan, skipped = dropin.copy_plan(paths, Path(dlg.target.currentData()))
    try:
        done, cancelled = copy_with_progress(win, plan)
    except OSError as e:
        QMessageBox.warning(win, tr("Add images"), tr("Copying stopped: {e}", e=e))
        return True
    if skipped or cancelled:
        QMessageBox.information(win, tr("Add images"), tr("{a} copied, {b} skipped (name already there){c}.",
                                                          a=done, b=len(skipped),
                                                          c=tr(", stopped early") if cancelled else ""))
    return done > 0
