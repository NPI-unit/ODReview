"""The models a study can rank (Segmentation station). One entry per model: what it is, which
settings it has, whether it can run here, and how to run it. A study keeps its list as
[{"name", "path"?, "params", "enabled"}] in rank order (Study.models)."""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from . import proposers


class ModelUnavailable(RuntimeError):
    pass


@dataclass(frozen=True)
class ModelSpec:
    name: str
    label: str
    engine: str                 # "cp3" (own Cellpose 3 process) | "cp4" (this app's Cellpose) | "instanseg"
    settings: tuple = ()        # of "input", "diameter", "flow", "cellprob"
    hint: str = ""


CATALOGUE: dict[str, ModelSpec] = {s.name: s for s in (
    ModelSpec("nuclei_ft", "ft", "cp3", (), "Nuclei, Cellpose 3 retrained on C2C12, reads the image itself"),
    ModelSpec("instanseg", "InstanSeg", "instanseg", (), "Nuclei, brightfield, reads the image itself"),
    ModelSpec("cyto3", "Cellpose cyto3", "cp3", ("input", "diameter", "flow", "cellprob"), "Cells, Cellpose 3"),
    ModelSpec("nuclei", "Cellpose nuclei", "cp3", ("input", "diameter", "flow", "cellprob"), "Nuclei, Cellpose 3"),
    ModelSpec("cpsam", "Cellpose-SAM", "cp4", ("input", "flow", "cellprob"), "Cells and nuclei, Cellpose 4, no diameter"),
)}
DEFAULTS = {"input": "dab", "diameter": 30.0, "flow": 0.4, "cellprob": 0.0}


def own_model(path) -> dict:
    """The list entry for a model file of one's own (Cellpose 3 format)."""
    p = Path(path)
    return {"name": f"file:{p.stem}", "path": str(p), "params": dict(DEFAULTS), "enabled": True}


def spec(entry) -> ModelSpec:
    name = entry if isinstance(entry, str) else entry["name"]
    if name.startswith("file:"):
        return ModelSpec(name, name[5:], "cp3", ("input", "diameter", "flow", "cellprob"), "Own model file")
    return CATALOGUE.get(name) or ModelSpec(name, name, "cp4", ("input", "diameter", "flow", "cellprob"))


def label(entry) -> str:
    return spec(entry).label


def available(entry) -> str:
    """'' when the model can run here, otherwise why not (a tr() key)."""
    s = spec(entry)
    if isinstance(entry, dict) and entry.get("path") and not Path(entry["path"]).is_file():
        return "File not found"
    if s.engine == "cp3" and proposers.cellpose3_dir() is None:
        return "needs Cellpose 3"
    if s.name == "nuclei_ft":
        from ..segment import ft_available
        if not ft_available():
            return "Model file missing"
    return ""


_CP3 = r"""
import sys, json, numpy as np
from cellpose import models, core
x = np.load(sys.argv[1]); a = json.loads(sys.argv[3])
m = models.CellposeModel(gpu=core.use_gpu(), **a["load"])
np.save(sys.argv[2], np.asarray(m.eval(x, channels=[0, 0], **a["eval"])[0], np.int32))
"""


def _cp3(img2d: np.ndarray, load: dict, ev: dict) -> np.ndarray:
    import json
    d = proposers.cellpose3_dir()
    with tempfile.TemporaryDirectory() as t:
        src, dst = Path(t) / "in.npy", Path(t) / "out.npy"
        np.save(src, img2d)
        r = subprocess.run([sys.executable, "-c", _CP3, str(src), str(dst), json.dumps({"load": load, "eval": ev})],
                           env={**os.environ, "PYTHONPATH": str(d)}, cwd=t, capture_output=True, text=True)
        if r.returncode != 0:
            raise RuntimeError(f"Cellpose 3 failed: {r.stderr.strip().splitlines()[-1:]}")
        return np.load(dst)


def run(entry: dict, img: np.ndarray, pixel_size: float, stain_vectors) -> np.ndarray:
    """Labels 1..n of one model on the RGB image."""
    from .. import segment
    why = available(entry)
    if why:
        raise ModelUnavailable(f"{label(entry)}: {why}")
    s, q = spec(entry), {**DEFAULTS, **(entry.get("params") or {})}
    if s.name == "nuclei_ft":
        return proposers.nuclei_ft(img)
    p = segment.CellposeParams(model=s.name, input=q["input"], diameter=float(q["diameter"]),
                               flow_threshold=float(q["flow"]), cellprob_threshold=float(q["cellprob"]),
                               pixel_size=pixel_size)
    if s.engine == "instanseg":
        return segment.run_instanseg(img, p)
    if s.engine == "cp4":
        return segment.run_cellpose(img, p, stain_vectors)
    src = segment.dab_input_image(img, stain_vectors) if p.input == "dab" else img
    gray = src[..., 0] if src.ndim == 3 and p.input == "dab" else np.asarray(src).mean(axis=2).astype(np.uint8)
    load = {"pretrained_model": entry["path"]} if entry.get("path") else {"model_type": s.name}
    return _cp3(gray, load, {"diameter": p.diameter, "flow_threshold": p.flow_threshold,
                             "cellprob_threshold": p.cellprob_threshold})
