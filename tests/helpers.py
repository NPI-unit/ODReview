"""Shared test helpers (spec 003 T003). Import this first: it isolates HOME so no test touches the
real studies in ~/Library/Application Support/NKReview, and runs Qt offscreen.

    from helpers import app, settle, synthetic_image, circle, ellipse, temp_study
"""

from __future__ import annotations

import os
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
if not os.environ.get("NKREVIEW_TEST_HOME"):
    _home = tempfile.mkdtemp()
    # Windows keeps app data in APPDATA, not under HOME (nkreview/paths.py): all of them go.
    for _k in ("NKREVIEW_TEST_HOME", "HOME", "USERPROFILE", "APPDATA", "LOCALAPPDATA", "XDG_CONFIG_HOME"):
        os.environ[_k] = _home
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np  # noqa: E402


def circle(shape: tuple[int, int], cy: float, cx: float, r: float) -> np.ndarray:
    yy, xx = np.mgrid[:shape[0], :shape[1]]
    return (yy - cy) ** 2 + (xx - cx) ** 2 <= r ** 2


def ellipse(shape: tuple[int, int], cy: float, cx: float, ry: float, rx: float, angle_deg: float = 0.0) -> np.ndarray:
    yy, xx = np.mgrid[:shape[0], :shape[1]]
    a = np.deg2rad(angle_deg)
    y, x = yy - cy, xx - cx
    u, v = x * np.cos(a) + y * np.sin(a), -x * np.sin(a) + y * np.cos(a)
    return (u / rx) ** 2 + (v / ry) ** 2 <= 1


def synthetic_image(shape=(200, 200), background=220, cells=((100, 100, 15, 110),)) -> tuple[np.ndarray, np.ndarray]:
    """(RGB uint8, labels): grey background, each cell (cy, cx, r, grey) a disc. Labels 1..n."""
    img = np.full((*shape, 3), background, np.uint8)
    lab = np.zeros(shape, np.int32)
    for k, (cy, cx, r, grey) in enumerate(cells, start=1):
        m = circle(shape, cy, cx, r)
        img[m] = grey; lab[m] = k
    return img, lab


def temp_study(n_images: int = 1, name: str = "Test", **study):
    """A saved study over a temp folder holding `n_images` synthetic TIFFs: (study, folder)."""
    from PIL import Image
    from nkreview.study import Study
    folder = Path(tempfile.mkdtemp()).resolve()
    for i in range(n_images):
        Image.fromarray(synthetic_image()[0]).save(folder / f"img_{i:03d}.tif")
    s = Study.from_dict({"name": name, "target": "kern", "folders": [str(folder)], **study})
    s.save()
    return s, folder


def app():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


def settle(seconds: float) -> None:
    """Let Qt process events for `seconds` (timers, deferred layout)."""
    a = app()
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        a.processEvents(); time.sleep(0.01)
