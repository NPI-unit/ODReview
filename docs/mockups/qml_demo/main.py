"""QML (Qt Quick) version of the ODReview review screen. Demo only, not part of the app.

Run:  .venv/bin/python docs/mockups/qml_demo/main.py [--style Basic|Material|FluentWinUI3|macOS] [--theme light|dark]
The control style can only be set before QML loads, so switching it restarts the process.
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from PySide6.QtCore import QObject, QUrl, Slot
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuickControls2 import QQuickStyle

HERE = Path(__file__).resolve().parent


class Bridge(QObject):
    @Slot(str, str)
    def restart(self, style: str, theme: str):
        os.execv(sys.executable, [sys.executable, str(HERE / "main.py"), "--style", style, "--theme", theme])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--style", default="Basic")
    ap.add_argument("--theme", default="light")
    a = ap.parse_args()
    QQuickStyle.setStyle(a.style)
    # Material and Universal read their base theme once at start
    for k in ("MATERIAL", "UNIVERSAL"):
        os.environ[f"QT_QUICK_CONTROLS_{k}_THEME"] = "Dark" if a.theme == "dark" else "Light"
    os.environ["QT_QUICK_CONTROLS_MATERIAL_ACCENT"] = "#5B9CFF" if a.theme == "dark" else "#2161D9"
    app = QGuiApplication(sys.argv)
    app.setApplicationName("ODReview QML demo")
    eng = QQmlApplicationEngine()
    bridge = Bridge()
    ctx = eng.rootContext()
    ctx.setContextProperty("bridge", bridge)
    ctx.setContextProperty("startStyle", a.style)
    ctx.setContextProperty("startTheme", a.theme)
    eng.load(QUrl.fromLocalFile(str(HERE / "Main.qml")))
    if not eng.rootObjects():
        sys.exit(1)
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
