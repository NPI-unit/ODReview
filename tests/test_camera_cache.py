"""Objective and pixel size from the TIFF are remembered on disk (Finn, 2026-12-11: Forte took
6 minutes to open, 331 s of it reading every TIFF header on the external drive).

Run: .venv/bin/python tests/test_camera_cache.py
"""

import helpers  # noqa: F401,E402  (first: temp HOME/APPDATA, Qt offscreen; never the real app data)
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ["HOME"] = tempfile.mkdtemp()

import numpy as np
import tifffile

from nkreview import segment

XMP = b'<x><UmPerPixX>0.32</UmPerPixX><aux:Lens>20x</aux:Lens></x>'


def _tif():
    p = Path(tempfile.mkdtemp()) / "a.tif"
    tifffile.imwrite(p, np.zeros((8, 8), np.uint8), extratags=[(700, "B", len(XMP), XMP, True)])
    return p


def _forget_in_memory():
    segment._CAMERA.clear(); segment._CAMERA_STATE["loaded"] = False


def test_second_start_reads_no_tiff():
    p = _tif()
    assert segment.image_objective(p) == "20×" and segment.image_pixel_size(p) == 0.32
    segment.save_camera_cache()
    _forget_in_memory()
    keep = tifffile.TiffFile
    tifffile.TiffFile = lambda *a, **k: (_ for _ in ()).throw(AssertionError("TIFF read again"))
    try:
        assert segment.image_objective(p) == "20×"
    finally:
        tifffile.TiffFile = keep


def test_a_rewritten_file_is_read_again():
    p = _tif()
    assert segment.image_objective(p) == "20×"
    segment.save_camera_cache(); _forget_in_memory()
    x = XMP.replace(b"20x", b"10x")
    tifffile.imwrite(p, np.zeros((9, 9), np.uint8), extratags=[(700, "B", len(x), x, True)])
    assert segment.image_objective(p) == "10×"


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_"):
            f(); print("ok   ", n)
