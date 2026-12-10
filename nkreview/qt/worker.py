"""Segmentation in the background: one thread works through the images chosen in
File › Segmentation …. Per image: contours, the enhanced view and round 2's pale candidates,
all into the .nk_cache, so opening an image computes nothing. The window is told per image."""

from __future__ import annotations

import threading
import traceback
from pathlib import Path

from PySide6.QtCore import QObject, QThread, Signal

from ..segment import (CellposeParams, cached_contrast, cached_pale, cellpose_for_image, has_cellpose_cache,
                       image_pixel_size, is_prepared, save_contrast, save_pale, segment_image, is_stale, cached_cellpose,
                       cached_labels_any)
from ..state import Review, backup_review, carry_over_review, load_image


class CellposeWorker(QObject):
    started = Signal(str)              # image path
    finished = Signal(str)
    failed = Signal(str, str)
    idle = Signal()

    def __init__(self):
        super().__init__()
        self._lock = threading.Lock()
        self._wake = threading.Event()
        self._queue: list[tuple[Path, Path, CellposeParams, bool]] = []
        self.stain_vectors: list | None = None
        self.settings = None               # the study's Settings: needed for round 2's candidates
        self.pale = False                  # the study has round 2 (pale nuclei)
        self.models, self.rounds = [], {}   # the study's ranked models (used when params.models_key)
        self._stop = False
        self._thread = QThread()
        self.moveToThread(self._thread)
        self._thread.started.connect(self._run)
        self._thread.start()

    # Called from the GUI thread ─────────────────────────────
    def set_queue(self, items: list[tuple[Path, Path]], params: CellposeParams, force: bool = False) -> None:
        """items: (folder, image) — a study's images span several folders. force: run again
        even if cached (the Segmentation window's "re-segment")."""
        with self._lock:
            self._queue = [(folder, p, params, force) for folder, p in items]
        self._wake.set()

    def prioritize(self, image: Path) -> None:
        with self._lock:
            for i, item in enumerate(self._queue):
                if item[1] == image:
                    self._queue.insert(0, self._queue.pop(i))
                    break

    def force(self, folder: Path, image: Path, params: CellposeParams) -> None:
        with self._lock:
            self._queue = [q for q in self._queue if q[1] != image]
            self._queue.insert(0, (folder, image, params, True))
        self._wake.set()

    def pending(self) -> int:
        with self._lock:
            return len(self._queue)

    def shutdown(self) -> None:
        self._stop = True
        self._wake.set()
        self._thread.quit()
        self._thread.wait(3000)

    # Worker thread ──────────────────────────────────────────
    def _prepare(self, folder: Path, image: Path, params: CellposeParams, force: bool, pale: bool) -> None:
        img = load_image(image)
        if params.models_key:                         # ranked models: round 2 comes with the split
            redo = force or is_stale(folder, image, params) or cached_cellpose(folder, image, params) is None
            old = cached_labels_any(folder, image) if redo else None
            if old is not None:
                backup_review(folder, image)          # before anything is overwritten
            new = segment_image(folder, image, img, params, self.models, self.rounds, pale,
                                self.stain_vectors, force=redo)
            if old is not None:                       # judgements move to the new objects
                carry_over_review(folder, image, old, new, cached_pale(folder, image), backed_up=True)
            if cached_contrast(folder, image) is None:
                save_contrast(folder, image, img)
            return
        new = force or not has_cellpose_cache(folder, image, params)
        cp = cellpose_for_image(folder, image, img, params, force=force, stain_vectors=self.stain_vectors)
        if cached_contrast(folder, image) is None:
            save_contrast(folder, image, img)
        if new:
            save_pale(folder, image, None)            # new contours: search round 2 again
        if pale and cached_pale(folder, image) is None and Review.load(folder, image).proposals is None:
            from ..analysis import analyze
            from ..review import pale as pale_mod
            labels = analyze(folder, image, img, self.settings, Review.load(folder, image), cp).labels
            save_pale(folder, image, pale_mod.find(img, image_pixel_size(image), labels.copy(), self.stain_vectors))


    def _run(self) -> None:
        while not self._stop:
            with self._lock:
                item = self._queue.pop(0) if self._queue else None
            if item is None:
                self.idle.emit()
                self._wake.wait()
                self._wake.clear()
                continue
            folder, image, params, force = item
            pale = self.pale and self.settings is not None
            if not force and is_prepared(folder, image, params, pale):
                self.finished.emit(str(image))
                continue
            self.started.emit(str(image))
            try:
                self._prepare(folder, image, params, force, pale)
                self.finished.emit(str(image))
            except Exception as e:  # noqa: BLE001 — one bad image must not stop the batch
                traceback.print_exc()
                self.failed.emit(str(image), f"{type(e).__name__}: {e}")
