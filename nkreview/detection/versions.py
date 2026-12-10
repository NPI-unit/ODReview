"""Detector versions (data-model: DetectorVersion): the checker file plus what it was
trained on and how it scored, under <app support>/detectors/<id>/. 'current' names
the one in use."""

from __future__ import annotations

import datetime as dt
import json
import shutil
from pathlib import Path

from ..paths import app_support_dir


def root() -> Path:
    return app_support_dir() / "detectors"


def save(model_file: Path, meta: dict, make_current: bool = False) -> str:
    vid = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    d = root() / vid
    d.mkdir(parents=True)
    shutil.copy(model_file, d / "checker.json")
    (d / "meta.json").write_text(json.dumps({"id": vid, **meta}, indent=2, ensure_ascii=False), "utf-8")
    if make_current:
        set_current(vid)
    return vid


def set_current(vid: str) -> None:
    (root() / "current").write_text(vid, "utf-8")


def current() -> Path | None:
    """The checker file in use, or None (then every candidate is kept)."""
    try:
        vid = (root() / "current").read_text("utf-8").strip()
    except OSError:
        return None
    f = root() / vid / "checker.json"
    return f if f.exists() else None


def add_benchmark(vid: str, result: dict) -> None:
    f = root() / vid / "meta.json"
    meta = json.loads(f.read_text("utf-8"))
    meta.setdefault("benchmark", []).append(result)
    f.write_text(json.dumps(meta, indent=2, ensure_ascii=False), "utf-8")
