"""A study file that vanishes between two looks at the folder is written to the log with the time
(2026-12-11: five studies vanished twice, cause unknown).

Run: .venv/bin/python tests/test_study_trail.py
"""

import helpers  # noqa: F401,E402  (first: temp HOME/APPDATA, Qt offscreen; never the real app data)
import io
import os
import sys
import tempfile
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ["HOME"] = tempfile.mkdtemp()

from nkreview.study import Study, list_studies, studies_dir  # noqa: E402


def test_vanished_study_is_logged():
    Study.from_dict({"name": "Keep", "target": "kern", "folders": []}).save()
    Study.from_dict({"name": "Gone", "target": "kern", "folders": []}).save()
    list_studies()                                   # first look: both there
    (studies_dir() / "Gone.json").unlink()           # removed behind the app's back
    buf = io.StringIO()
    with redirect_stdout(buf):
        names = [s.name for s in list_studies()]
    assert "Gone" not in names
    assert "Gone.json" in buf.getvalue() and "vanished" in buf.getvalue(), buf.getvalue()
    buf = io.StringIO()
    with redirect_stdout(buf):
        list_studies()                               # reported once, not at every look
    assert "Gone.json" not in buf.getvalue()


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_"):
            f(); print("ok   ", n)
