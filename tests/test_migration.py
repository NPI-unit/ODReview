"""Study files from ODReview ≤ 0.11 (schema 1) open, gain a workflow, keep a backup.

    ./.venv/bin/python tests/test_migration.py        (pytest works too)
"""

from __future__ import annotations

import helpers  # noqa: F401,E402  (first: temp HOME/APPDATA, Qt offscreen; never the real app data)
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from nkreview import study as st  # noqa: E402
from nkreview.pipeline import Pipeline  # noqa: E402


def test_schema1_study_migrates_with_backup():
    old = {"name": "Old", "folders": ["/x"], "roles": ["subject"], "settings": {"threshold": 0.07}}
    with tempfile.TemporaryDirectory() as d:
        orig = st.studies_dir
        st.studies_dir = lambda: Path(d)
        try:
            f = Path(d) / "Old.json"; f.write_text(json.dumps(old), "utf-8")
            s = st.Study.load(f)
            assert s.settings.threshold == 0.07 and s.folders == ["/x"]
            Pipeline.from_dict(s.pipeline).validate()
            saved = json.loads(f.read_text("utf-8"))
            assert saved["schema_version"] == st.SCHEMA_VERSION and saved["pipeline"]["nodes"]
            assert json.loads((Path(d) / "Old.v1.json.bak").read_text("utf-8")) == old
            assert [p.name for p in Path(d).glob("*.json")] == ["Old.json"]   # backup is not listed as a study
            st.Study.load(f)                                       # second open: nothing to do
            assert len(list(Path(d).iterdir())) == 2
        finally:
            st.studies_dir = orig


def test_schema2_chain_gains_wires():
    chain = {"name": "Two", "schema_version": 2, "pipeline": {"template": "od_today", "nodes": [
        {"id": "import", "type": "import"}, {"id": "measure", "type": "measure"}, {"id": "export", "type": "export"}]}}
    with tempfile.TemporaryDirectory() as d:
        orig = st.studies_dir
        st.studies_dir = lambda: Path(d)
        try:
            f = Path(d) / "Two.json"; f.write_text(json.dumps(chain), "utf-8")
            s = st.Study.load(f)
            assert s.pipeline["edges"] == [["import", "measure"], ["measure", "export"]]
            Pipeline.from_dict(s.pipeline).validate()
            assert (Path(d) / "Two.v2.json.bak").exists()
        finally:
            st.studies_dir = orig


if __name__ == "__main__":
    failed = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn(); print("ok   ", name)
            except Exception as e:          # noqa: BLE001
                failed += 1; print("FAIL ", name, f"{type(e).__name__}: {e}")
    sys.exit(1 if failed else 0)
