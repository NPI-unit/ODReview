"""Every module of the package imports (a syntax error once hid in help_content.py until the
release build tripped over it). Run: .venv/bin/python tests/test_modules_import.py"""
import helpers  # noqa: F401  (first: temp HOME, offscreen)
import importlib
import pkgutil

import nkreview


def test_every_module_imports():
    bad = []
    for m in pkgutil.walk_packages(nkreview.__path__, "nkreview."):
        if m.name.endswith("__main__"):
            continue
        try:
            importlib.import_module(m.name)
        except Exception as e:                                   # noqa: BLE001 - list them all
            bad.append(f"{m.name}: {type(e).__name__}: {e}")
    assert not bad, "\n".join(bad)


if __name__ == "__main__":
    test_every_module_imports(); print("ok    test_every_module_imports")
