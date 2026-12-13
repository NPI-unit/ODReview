"""Measurement settings (part of a study) and per-image review state, the
latter as JSON in <folder>/.nk_cache/."""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, field
from pathlib import Path

from .od import DEFAULT_PRESET, STAIN_PRESETS
from .paths import app_support_dir  # noqa: F401 — re-exported
from .segment import METHOD_HYBRID, CellposeParams, cache_dir

IMG_EXTS = {".tif", ".tiff", ".png", ".jpg", ".jpeg", ".bmp"}
from .objects import MANUAL_ID_BASE, OWNER  # noqa: E402,F401 — re-exported

LEGACY = ("confirmed", "discarded", "decisions", "manual", "classification")   # 0.11: a view now
BACKUP_DIR = "backup-0.11"
RESEG_BACKUP_DIR = "backup-resegmented"     # review files as they were before a new segmentation


def _write_json(path: Path, data: dict) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False), "utf-8")
    os.replace(tmp, path)


GRAY_MEAN = "mean"              # ImageJ default: (R+G+B)/3
GRAY_WEIGHTED = "weighted"      # ImageJ "Weighted RGB conversions": 0.299/0.587/0.114
GRAY_GREEN = "green"            # green channel only: no red/blue refraction seam (Forte NK)
I0_ABSOLUTE = "absolut"
I0_RELATIVE = "relativ"
I0_LOCAL = "lokal"              # the fields of a cell must agree within ± i0_rel_pct
I0_PER_CELL = "zelle"           # stored values (German, like the rest)
I0_PER_IMAGE = "bild"
OD_GREY = "grau"                # main OD: grey value, as the Fiji macro
OD_DAB = "dab"                  # main OD: DAB share after colour unmixing, I₀ from the ring


@dataclass
class Settings:
    """Everything a measurement depends on. Stored inside the study, so an
    export is always reproducible from its einstellungen.json."""
    # Fiji-conform measurement (the method section): grey value, I₀ per cell
    # from random background fields next to it, OD of the mean.
    gray_mode: str = GRAY_MEAN
    main_od: str = OD_GREY          # what the "od" column and the review show
    i0_scope: str = I0_PER_CELL     # "zelle": fields next to each cell; "bild": one set of
                                    # fields per image, far from every cell, used for all its cells
    i0_fields: int = 3              # background fields per cell (or per image) …
    i0_field_size: int = 9          # … of size × size px (9×9 = 81 ≈ "80 pixels")
    i0_ring_inner: int = 14         # fields lie this far from the contour …
    i0_ring_outer: int = 40         # … and no further
    i0_check: str = "absolut"       # "absolut": I₀ within [i0_min, i0_max];
                                    # "relativ": within ± i0_rel_pct of the image's free background;
                                    # "lokal": each field within ± i0_rel_pct of the fields' mean
                                    # (robust to uneven illumination: catches a field on debris)
    i0_min: float = 210.0           # I₀ outside [min, max] → cell excluded
    i0_max: float = 220.0
    i0_rel_pct: float = 3.0
    edge_margin: int = 5            # nuclei this close to the image edge (px) are cut off: excluded, not reviewed
    min_cell_area: int = 0          # smaller Cellpose objects are dropped (0 = keep all)
    max_cell_area: int = 0          # larger ones too (0 = no limit); nuclei: whole cells, clumps
    pos_threshold: float = 0.0      # OD above this = "positive" (0 = no positive/negative call)
    class_schema: dict | None = None  # classes by OD bound (nkreview/classes.py); None = pos_neg from pos_threshold
    od_high: float = 0.3            # report the share of pixels above this OD
    debris_h: float = 0.0           # flag "Debris?" if H-channel OD ≥ this (0 = off)
    method: str = METHOD_HYBRID
    threshold: float = 0.05         # total OD above I₀ for the contour
    grow: int = 10                  # hybrid: px the edge may move out of Cellpose
    min_area: int = 500             # threshold backup: smallest cell in px
    ring_inner: int = 15            # local I₀ control ring, px from the contour
    ring_outer: int = 60
    ring_warn_pct: float = 5.0      # flag a cell if ring-I₀ differs more than this
    stain_preset: str = DEFAULT_PRESET
    stain_vectors: list = field(default_factory=lambda: [list(r) for r in STAIN_PRESETS[DEFAULT_PRESET]])
    cellpose: CellposeParams = field(default_factory=CellposeParams)
    # Per objective (from the file's XMP, '20×'): {"count": bool, "segment": bool}.
    # Missing = counted and segmented. Pilot: 20× counts, 10× off, 2.5× is an overview.
    objectives: dict = field(default_factory=dict)
    classify_folders: bool = False  # Yes/Maybe/No folders give each image a start class (NK/Treg)

    @classmethod
    def from_dict(cls, d: dict) -> "Settings":
        d = dict(d or {})
        cp = CellposeParams(**{k: v for k, v in (d.pop("cellpose", None) or {}).items()
                               if k in CellposeParams.__dataclass_fields__})
        known = {k: v for k, v in d.items() if k in cls.__dataclass_fields__}
        return cls(**known, cellpose=cp)

    @classmethod
    def load(cls, folder: Path) -> "Settings":
        try:
            return cls.from_dict(json.loads((cache_dir(folder) / "settings.json").read_text("utf-8")))
        except (OSError, ValueError):
            return cls()

    def save(self, folder: Path) -> None:
        _write_json(cache_dir(folder) / "settings.json", asdict(self))


@dataclass
class Review:
    """What the user decided for one image."""
    discarded: list = field(default_factory=list)       # cell ids
    manual: list = field(default_factory=list)          # polygons [[x, y], ...]
    method: str | None = None                           # None = folder setting
    threshold: float | None = None
    roi: list | None = None                             # background [x0,y0,x1,y1]
    reviewed: bool = False
    i0_fields: dict = field(default_factory=dict)       # "cid" -> [[x, y], …] set by hand
    i0_seed: dict = field(default_factory=dict)         # "cid" -> n (re-drawn n times)
    # Fields placed automatically, kept from the first computation on, so drawing another
    # cell does not move them (an I₀ shift of 6 grey values moved every OD by ~0.013).
    # i0_auto_key: the settings they were placed under; other settings place them anew.
    i0_auto: dict = field(default_factory=dict)         # "cid" / "image" -> [[x, y], …]
    i0_auto_key: str = ""
    display: dict | None = None                         # brightness/contrast/gamma, view only
    confirmed: list = field(default_factory=list)       # cell ids the reviewer confirmed (C)
    # Review mode (nkreview/review): "cid" -> {value, by, at, changed_from}; value is a class
    # key, "not_nucleus" or "unsure". confirmed/discarded above stay what analysis reads.
    decisions: dict = field(default_factory=dict)
    # Round 2: pale nuclei the two-stage detector found next to the cells, as
    # {"poly", "src", "p", "state"}; state: "" open, "approved" (now a drawn cell),
    # "rejected", "unsure". None = not searched yet.
    proposals: list | None = None
    # Remarks for discussion, as in ErysReview: cell id (str) -> text, and one for the
    # image. Review file only, deliberately not exported (export files get shared).
    notes: dict = field(default_factory=dict)
    note: str = ""
    marks: list = field(default_factory=list)           # comment circles: {"x", "y", "r", "text"}, image px
    classification: str = ""                         # include / maybe / exclude set in the review; '' = start value
    workflow: str = ""                                  # Pipeline.fingerprint() it was made with; "" = unknown
    counted: bool | None = None                         # E: counts toward the results; None = objective default
    # Schema 2 (spec 003): the file keeps objects and one judgement per reviewer; the 0.11 fields
    # above (LEGACY) are this reviewer's view of them (objects.view / objects.write).
    schema: int = 2
    image_id: dict | None = None                        # {name, sha256}
    study_version: int | None = None
    objects: dict = field(default_factory=dict)
    labels: dict = field(default_factory=dict)
    image_labels: dict = field(default_factory=dict)

    @staticmethod
    def path(folder: Path, image: Path) -> Path:
        rel = Path(image).relative_to(folder).with_suffix("")
        return cache_dir(folder) / f"{'__'.join(rel.parts)}_review.json"

    @classmethod
    def load(cls, folder: Path, image: Path) -> "Review":
        try:
            d = json.loads(cls.path(folder, image).read_text("utf-8"))
            if d.get("schema") == 2:
                from .objects import view
                d = {**{k: v for k, v in d.items() if k not in LEGACY}, **view(d)}
            else:
                d["schema"] = 1                         # 0.11: turned into schema 2 on saving
            return cls(**{k: v for k, v in d.items() if k in cls.__dataclass_fields__})
        except (OSError, ValueError, TypeError):
            return cls()

    def save(self, folder: Path, image: Path) -> None:
        from .objects import write
        p = self.path(folder, image)
        if self.schema != 2 and p.exists():             # keep the 0.11 file once, never overwrite
            bak = cache_dir(folder) / BACKUP_DIR / p.name
            if not bak.exists():
                import shutil
                bak.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(p, bak)
        d = asdict(self)
        d.update(write({k: d[k] for k in LEGACY}, d), schema=2)
        if not self.image_id or self.image_id.get("name") != Path(image).name:
            d["image_id"] = {"name": Path(image).name, "sha256": _sha256(Path(image))}
        for k in LEGACY:
            del d[k]
        _write_json(p, d)
        self.schema, self.image_id = 2, d["image_id"]
        self.objects, self.labels, self.image_labels = d["objects"], d["labels"], d["image_labels"]


def backup_review(folder: Path, image: Path) -> None:
    """Copy the review file (as schema 2) into backup-resegmented before a new segmentation."""
    import datetime as _dt
    import shutil
    p = Review.path(folder, image)
    if not p.exists():
        return
    if json.loads(p.read_text("utf-8")).get("schema") != 2:     # a 0.11 file: schema 2 first (keeps its own backup)
        Review.load(folder, image).save(folder, image)
    bak = cache_dir(folder) / RESEG_BACKUP_DIR / f"{p.stem}.{_dt.datetime.now():%Y%m%d-%H%M%S-%f}_review.json"
    bak.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(p, bak)


def carry_over_review(folder: Path, image: Path, old, new, new_props: list | None, backed_up: bool = False) -> dict:
    """Back up the review file, then move its judgements to the new segmentation (objects.carry_over).
    No review file: nothing to carry, counts are 0."""
    from .objects import carry_over
    p = Review.path(folder, image)
    if not p.exists():
        return {"kept": 0, "drawn": 0, "dropped": 0, "open": 0}
    if not backed_up:
        backup_review(folder, image)
    d = json.loads(p.read_text("utf-8"))
    n = carry_over(d, old, new, new_props)
    _write_json(p, d)
    return n


def _sha256(path: Path) -> str:
    """Image identity across computers (research R13); '' if the image is not there."""
    import hashlib
    h = hashlib.sha256()
    try:
        with open(path, "rb") as f:
            for chunk in iter(lambda: f.read(1 << 20), b""):
                h.update(chunk)
    except OSError:
        return ""
    return h.hexdigest()


def move_image(folder: Path, image: Path, new_folder: Path, new_image: Path) -> None:
    """Move an image with its review and segmentation (cached under its old path) to
    new_image inside new_folder. Refuses to overwrite."""
    import shutil
    folder, image, new_folder, new_image = map(Path, (folder, image, new_folder, new_image))
    if new_image.exists():
        raise FileExistsError(f"{new_image} already exists")
    stem = lambda f, im: "__".join(im.relative_to(f).with_suffix("").parts)
    old, new = stem(folder, image), stem(new_folder, new_image)
    pairs = [(cache_dir(folder) / f"{old}{suf}", cache_dir(new_folder) / f"{new}{suf}")
             for suf in ("_review.json", "_cellpose.npz", "_cellpose.json", "_contrast.jpg", "_pale.json",
                         "_found_by.json")]
    if any(dst.exists() for src, dst in pairs if src.exists()):
        raise FileExistsError(f"{new_image.name}: its review already exists in {new_folder}")
    new_image.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(image), str(new_image))
    for src, dst in pairs:
        if src.exists():
            shutil.move(str(src), str(dst))
    bak = cache_dir(folder) / BACKUP_DIR / f"{old}_review.json"     # the 0.11 backup goes along
    if bak.exists():
        (cache_dir(new_folder) / BACKUP_DIR).mkdir(parents=True, exist_ok=True)
        shutil.move(str(bak), str(cache_dir(new_folder) / BACKUP_DIR / f"{new}_review.json"))


def list_images(folder: Path, found=None) -> list[Path]:
    """`found(path)` is told of each image; when it returns True the search stops there."""
    folder = Path(folder).resolve()
    out = []
    for p in sorted(folder.rglob("*")):
        rel = p.relative_to(folder)
        if any(part.startswith(".") or part == "outputs" for part in rel.parts[:-1]):
            continue
        if p.is_file() and p.suffix.lower() in IMG_EXTS and not p.name.startswith("."):
            out.append(p)
            if found is not None and found(p):
                break
    return out


def load_image(path: Path):
    import numpy as np
    if Path(path).suffix.lower() in (".tif", ".tiff"):
        try:
            import tifffile
            arr = tifffile.imread(str(path))
        except Exception:
            from PIL import Image
            arr = np.array(Image.open(str(path)))
    else:
        from PIL import Image
        arr = np.array(Image.open(str(path)))
    if arr.ndim == 3 and arr.shape[0] in (3, 4) and arr.shape[-1] not in (3, 4):
        arr = np.moveaxis(arr, 0, -1)
    if arr.ndim == 2:
        arr = np.stack([arr] * 3, axis=-1)
    arr = arr[..., :3]
    if arr.dtype != np.uint8:
        # 16-bit brightfield: float on the 0..255 scale, not rounded — OD is a
        # ratio (I/I₀), so the scale is free but the precision is kept.
        top = np.iinfo(arr.dtype).max if arr.dtype.kind in "ui" else (float(arr.max()) or 1.0)
        arr = (arr.astype(np.float32) * (255.0 / top)).clip(0, 255)
    return np.ascontiguousarray(arr)
