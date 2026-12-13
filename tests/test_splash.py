"""Start picture: shown before the slow imports, closed when the window is there.

Run: QT_QPA_PLATFORM=offscreen .venv/bin/python tests/test_splash.py
"""

import helpers  # noqa: F401,E402  (first: temp HOME/APPDATA, Qt offscreen; never the real app data)
import os
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["HOME"] = tempfile.mkdtemp()          # no remembered study: the chooser opens

from nkreview.qt import splash as sp

splash = sp.show()
from PySide6.QtWidgets import QApplication       # noqa: E402

app = QApplication.instance()


def _wait(t: float) -> None:
    end = time.time() + t
    while time.time() < end:
        app.processEvents(); time.sleep(0.02)


def test_splash_shows_each_step():
    assert splash.isVisible()
    for key in ("loading", "study", "window"):
        splash.step(key)
        assert not splash.pixmap().isNull(), key


def test_splash_closes_before_study_chooser():
    from nkreview.qt import app as A
    seen = []
    A.MainWindow.choose_study = lambda self: seen.append(splash.isVisible())
    w = A.MainWindow(splash=splash); w.show()
    _wait(0.5)
    assert seen == [False]                       # the chooser is not covered by the picture
    assert not splash.isVisible()
    w.close()                                    # stops the image loader thread


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn(); print("ok   ", name)
