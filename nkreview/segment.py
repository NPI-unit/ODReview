"""Cell contours: Cellpose, the hybrid refinement, and the threshold backup.

Hybrid (default): Cellpose finds and separates the cells; each cell's edge is
then redrawn from the total OD — every pixel above the threshold that is
connected to the cell, within `grow` px of the Cellpose contour. On bright-
field DAB this recovers the strongly stained rim Cellpose-SAM tends to cut
off, while debris and the halo stay outside.

Cellpose note (tested on the NK test image): with Cellpose-SAM a *smaller*
diameter upscales the image and the cell is lost; cellprob < 0 only inflates
the mask evenly, halo included. So the default diameter stays.
"""

from __future__ import annotations

import datetime as _dt
import functools
import json
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np
from scipy import ndimage as ndi

METHOD_HYBRID = "hybrid"
METHOD_CELLPOSE = "cellpose"
METHOD_THRESHOLD = "threshold"
METHODS = (METHOD_HYBRID, METHOD_CELLPOSE, METHOD_THRESHOLD)

# Nuclei: InstanSeg's brightfield_nuclei model instead of Cellpose. Tested on the
# pilot images (Oct 2026): cpsam outlines the whole cell whatever it is fed;
# InstanSeg finds pale and dark nuclei in one run, ~1 s per image, Apache-2.0.
MODEL_INSTANSEG = "instanseg"
# Nuclei: Cellpose 3 nuclei retrained on 14 confirmed C2C12 Ki67 images (research R1c, R1h–R1j):
# 205 of 248 test nuclei, 30 of 40 pale (InstanSeg 154, 2 pale). Needs the model file and Cellpose 3.
MODEL_FT = "nuclei_ft"


def ft_available() -> bool:
    from .detection.proposers import FT_MODEL, cellpose3_dir
    from .paths import app_support_dir
    m = app_support_dir() / FT_MODEL
    return m.is_file() and m.with_name(m.name + ".json").is_file() and cellpose3_dir() is not None


@dataclass
class CellposeParams:
    diameter: float = 30.0
    flow_threshold: float = 0.4
    cellprob_threshold: float = 0.0
    model: str = "cpsam"
    # Preprocessing: Cellpose only runs on crops around DAB-positive regions
    # (smoothed DAB OD > roi_dab_threshold, ≥ roi_min_area px, + roi_pad px).
    # Unstained debris never reaches Cellpose, and a sparse image takes
    # seconds instead of a minute. roi_mode "full" = whole image as before.
    roi_mode: str = "dab"
    roi_dab_threshold: float = 0.04
    roi_min_area: int = 150
    roi_pad: int = 48
    # What Cellpose looks at: "rgb" (whole cells, NK) or "dab" — the DAB OD
    # as a grey image (nuclei: pale Ki67 nuclei that Cellpose misses on RGB
    # stand out clearly; C2C12 test image 27 instead of 8 objects).
    input: str = "rgb"
    # InstanSeg only: µm per pixel (set by the magnification preset). 0 = unknown.
    pixel_size: float = 0.0
    # The study's ranked model list and round limits (models_key()); "" = one model, as before.
    models_key: str = ""


# ─────────────────────────────────────────────
# Cellpose (+ cache)
# ─────────────────────────────────────────────
_MODEL_CACHE: dict = {}


def detect_gpu_backend() -> str:
    try:
        import torch
        if torch.cuda.is_available():
            return "cuda"
        if getattr(torch.backends, "mps", None) and torch.backends.mps.is_available():
            return "mps"
    except Exception:
        pass
    return "cpu"


def _get_model(name: str):
    if name not in _MODEL_CACHE:
        from cellpose import models
        _MODEL_CACHE[name] = models.CellposeModel(
            gpu=detect_gpu_backend() != "cpu", pretrained_model=name)
    return _MODEL_CACHE[name]


def _eval(img: np.ndarray, p: CellposeParams) -> np.ndarray:
    out = _get_model(p.model).eval(
        img[..., :3], diameter=float(p.diameter),
        flow_threshold=float(p.flow_threshold),
        cellprob_threshold=float(p.cellprob_threshold))
    masks = out[0] if isinstance(out, (tuple, list)) else out
    return np.asarray(masks, dtype=np.int32)


MIN_CROP = 256          # Cellpose-SAM works on 256 px tiles; smaller crops lose context
CROP_MULTIPLE = 32      # tested: crops whose sides are not multiples of 16 return
                        # no masks at all (cpsam, cellpose 4.1.1) — pad to 32


def _eval_padded(crop: np.ndarray, p: CellposeParams, fill) -> np.ndarray:
    """Cellpose on a crop padded with the background colour to sides that are
    multiples of CROP_MULTIPLE; the result is cut back to the crop."""
    h, w = crop.shape[:2]
    H = -(-h // CROP_MULTIPLE) * CROP_MULTIPLE
    W = -(-w // CROP_MULTIPLE) * CROP_MULTIPLE
    top, left = (H - h) // 2, (W - w) // 2
    canvas = np.empty((H, W, 3), dtype=crop.dtype)
    canvas[:] = np.asarray(fill, dtype=np.float64).astype(crop.dtype)
    canvas[top:top + h, left:left + w] = crop[..., :3]
    return _eval(canvas, p)[top:top + h, left:left + w]


def dab_regions(img: np.ndarray, p: CellposeParams,
                stain_vectors: list | None = None):
    """(boxes, background): y/x slice pairs around DAB-positive regions,
    padded to at least MIN_CROP and merged where they overlap."""
    from . import od as odm
    vectors = stain_vectors or odm.STAIN_PRESETS[odm.DEFAULT_PRESET]
    bg = odm.estimate_background(img, None)
    dab = odm.deconvolve(odm.od_rgb(img, bg.i0), vectors)[..., odm.DAB]
    pos = ndi.gaussian_filter(dab, 3) > p.roi_dab_threshold
    lab, n = ndi.label(pos)
    if not n:
        return [], bg
    sizes = ndi.sum(pos, lab, range(1, n + 1))
    H, W = pos.shape
    boxes = []
    for i, sl in enumerate(ndi.find_objects(lab)):
        if sl is None or sizes[i] < p.roi_min_area:
            continue
        y0, y1 = sl[0].start - p.roi_pad, sl[0].stop + p.roi_pad
        x0, x1 = sl[1].start - p.roi_pad, sl[1].stop + p.roi_pad
        cy, cx = (y0 + y1) / 2, (x0 + x1) / 2
        hh, hw = max(y1 - y0, MIN_CROP) / 2, max(x1 - x0, MIN_CROP) / 2
        y0, y1 = int(max(cy - hh, 0)), int(min(cy + hh, H))
        x0, x1 = int(max(cx - hw, 0)), int(min(cx + hw, W))
        boxes.append([y0, y1, x0, x1])
    merged = True
    while merged:                     # merge overlapping boxes until stable
        merged = False
        for i in range(len(boxes)):
            for j in range(i + 1, len(boxes)):
                a, b = boxes[i], boxes[j]
                if a[0] < b[1] and b[0] < a[1] and a[2] < b[3] and b[2] < a[3]:
                    boxes[i] = [min(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), max(a[3], b[3])]
                    boxes.pop(j)
                    merged = True
                    break
            if merged:
                break
    return [(slice(y0, y1), slice(x0, x1)) for y0, y1, x0, x1 in boxes], bg


DAB_INPUT_MAX = 0.2        # DAB OD shown as black in the "dab" input image
FULL_IMAGE_SHARE = 0.4      # boxes covering more than this → one full-image run


def dab_input_image(img: np.ndarray, stain_vectors: list | None = None) -> np.ndarray:
    """DAB OD as an RGB grey image, white = no DAB (what Cellpose sees for "dab")."""
    from . import od as odm
    vectors = stain_vectors or odm.STAIN_PRESETS[odm.DEFAULT_PRESET]
    bg = odm.estimate_background(img, None)
    dab = odm.deconvolve(odm.od_rgb(img, bg.i0), vectors)[..., odm.DAB]
    v = np.clip(ndi.gaussian_filter(dab, 1) / DAB_INPUT_MAX, 0, 1)
    g = (255 * (1 - v)).astype(np.uint8)
    return np.stack([g, g, g], axis=-1)


def _get_instanseg():
    if MODEL_INSTANSEG not in _MODEL_CACHE:
        import os
        from .paths import app_support_dir
        # The model (16 MB) is downloaded on first use; keep it out of the venv,
        # which a reinstall replaces.
        os.environ.setdefault("INSTANSEG_BIOIMAGEIO_PATH", str(app_support_dir() / "models" / "instanseg"))
        from instanseg import InstanSeg
        _MODEL_CACHE[MODEL_INSTANSEG] = InstanSeg("brightfield_nuclei", verbosity=0)
    return _MODEL_CACHE[MODEL_INSTANSEG]


def run_instanseg(img: np.ndarray, p: CellposeParams) -> np.ndarray:
    """Nuclei on the RGB image. Fast enough for the whole image, so no ROI crops."""
    m = _get_instanseg()
    rgb = np.ascontiguousarray(img[..., :3])
    run = m.eval_small_image if rgb.size < m.small_image_threshold else m.eval_medium_image
    lab = run(rgb, pixel_size=p.pixel_size or None, target="nuclei", return_image_tensor=False)
    return np.asarray(lab.squeeze().cpu().numpy(), dtype=np.int32)


def run_cellpose(img: np.ndarray, p: CellposeParams,
                 stain_vectors: list | None = None) -> np.ndarray:
    if p.model == MODEL_INSTANSEG:
        return run_instanseg(img, p)
    if p.model == MODEL_FT:
        from .detection.proposers import nuclei_ft
        return nuclei_ft(img)          # own input (c_wide of the original), whole image
    src = dab_input_image(img, stain_vectors) if p.input == "dab" else img
    if p.roi_mode != "dab":
        return _eval(src, p)
    out = np.zeros(img.shape[:2], dtype=np.int32)
    next_id = 1
    boxes, bg = dab_regions(img, p, stain_vectors)
    covered = sum((sl[0].stop - sl[0].start) * (sl[1].stop - sl[1].start) for sl in boxes)
    if covered > FULL_IMAGE_SHARE * img.shape[0] * img.shape[1]:
        # Dense image: the merged boxes are nearly the whole image anyway.
        return _eval(src, p)
    fill = (255, 255, 255) if p.input == "dab" else bg.i0
    for sl in boxes:
        crop = _eval_padded(src[sl], p, fill)
        tgt = out[sl]
        for cid in np.unique(crop[crop > 0]):
            m = (crop == cid) & (tgt == 0)     # merged boxes never overlap; belt and braces
            if m.any():
                tgt[m] = next_id
                next_id += 1
    return out


def cache_dir(folder: Path) -> Path:
    d = Path(folder) / ".nk_cache"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _cp_paths(folder: Path, image: Path) -> tuple[Path, Path]:
    rel = Path(image).relative_to(folder).with_suffix("")
    stem = "__".join(rel.parts)
    d = cache_dir(folder)
    return d / f"{stem}_cellpose.npz", d / f"{stem}_cellpose.json"


def _same_params(info: dict, p: CellposeParams) -> bool:
    """A field missing from an older cache counts as its default, so adding a
    field does not throw away every cached segmentation."""
    default = CellposeParams()
    return all(info.get(k, getattr(default, k)) == v for k, v in asdict(p).items() if k != "models_key")


def _read_camera_xmp(image: Path) -> tuple[float, str]:
    """(µm/px, objective) the camera wrote into the TIFF (Jenoptik GRYPHAX XMP:
    UmPerPixX, aux:Lens); (0.0, "") when the file has none."""
    import re
    try:
        import tifffile
        with tifffile.TiffFile(image) as t:
            tag = t.pages[0].tags.get(700)
            xmp = tag.value.decode("utf-8", "ignore") if tag else ""
    except Exception:
        return 0.0, ""
    px, lens = re.search(r"UmPerPixX>([\d.]+)<", xmp), re.search(r"<aux:Lens>([^<]+)<", xmp)
    return (float(px[1]) if px else 0.0), (lens[1].strip().replace(",", ".").replace("x", "×") if lens else "")


# path -> [mtime_ns, size, µm/px, objective]: kept on disk, so a study on a slow drive does not
# open every TIFF again at each start (Forte: 331 s of 374 s). Shared across studies, never on the image drive.
_CAMERA: dict = {}
_CAMERA_STATE = {"loaded": False, "new": 0}


def _camera_file() -> Path:
    from .paths import app_support_dir
    return app_support_dir() / "camera_meta.json"


def save_camera_cache() -> None:
    if not _CAMERA_STATE["new"]:
        return
    try:
        f = _camera_file(); tmp = f.with_suffix(".tmp")
        tmp.write_text(json.dumps(_CAMERA), "utf-8"); tmp.replace(f)
        _CAMERA_STATE["new"] = 0
    except OSError:
        pass                                # only a speed-up: next start reads the files again


def _camera_xmp(image: Path) -> tuple[float, str]:
    try:
        st = image.stat()
    except OSError:
        return 0.0, ""
    if not _CAMERA_STATE["loaded"]:
        _CAMERA_STATE["loaded"] = True
        try:
            _CAMERA.update(json.loads(_camera_file().read_text("utf-8")))
        except (OSError, ValueError):
            pass
        import atexit
        atexit.register(save_camera_cache)
    k = str(image)
    hit = _CAMERA.get(k)
    if hit and hit[0] == st.st_mtime_ns and hit[1] == st.st_size:    # a rewritten file is read again
        return hit[2], hit[3]
    px, lens = _read_camera_xmp(image)
    _CAMERA[k] = [st.st_mtime_ns, st.st_size, px, lens]
    _CAMERA_STATE["new"] += 1
    if _CAMERA_STATE["new"] >= 500:
        save_camera_cache()
    return px, lens


def image_pixel_size(image: Path) -> float:
    return _camera_xmp(Path(image))[0]


def image_objective(image: Path) -> str:
    """'20×', '10×', '2.5×' … from the file; '' = unknown."""
    return _camera_xmp(Path(image))[1]


def params_for_image(image: Path, p: CellposeParams) -> CellposeParams:
    """InstanSeg runs at the image's own pixel size (it follows the objective), when the file has one."""
    from dataclasses import replace
    px = image_pixel_size(image) if p.model == MODEL_INSTANSEG else 0.0
    return replace(p, pixel_size=round(px, 4)) if px else p


def cached_cellpose(folder: Path, image: Path, p: CellposeParams) -> np.ndarray | None:
    p = params_for_image(image, p)
    npz, meta = _cp_paths(folder, image)
    try:
        info = json.loads(meta.read_text("utf-8"))
        if not _same_params(info, p):
            return None
        with np.load(npz) as z:
            return z["masks"].astype(np.int32)
    except (OSError, ValueError, KeyError):
        return None


def cellpose_for_image(folder: Path, image: Path, img: np.ndarray,
                       p: CellposeParams, force: bool = False,
                       stain_vectors: list | None = None) -> np.ndarray:
    p = params_for_image(image, p)
    if not force:
        hit = cached_cellpose(folder, image, p)
        if hit is not None:
            return hit
    masks = run_cellpose(img, p, stain_vectors)
    npz, meta = _cp_paths(folder, image)
    np.savez_compressed(npz, masks=masks.astype(np.uint16))
    try:
        if p.model == MODEL_INSTANSEG:
            from importlib.metadata import version
            ver = version("instanseg-torch")
        elif p.model == MODEL_FT:
            from .detection.proposers import FT_MODEL
            ver = Path(FT_MODEL).name
        else:
            import cellpose
            ver = getattr(cellpose, "version", "unknown")
    except Exception:
        ver = "unknown"
    meta.write_text(json.dumps({**asdict(p), "model_version": ver,
                                "created_at": _dt.datetime.now().isoformat(timespec="seconds")},
                               indent=2), "utf-8")
    return masks


def models_key(models: list, rounds: dict) -> str:
    """Identity of a ranked model list: the ticked models in rank order with their settings,
    and the round limits. "" for a study's single legacy entry (no "params"): that study
    keeps the one-model path and its caches stay valid."""
    on = [m for m in models or [] if m.get("enabled", True)]
    if len(models or []) == 1 and "params" not in models[0]:
        return ""
    import hashlib
    blob = json.dumps({"models": [{k: m.get(k) for k in ("name", "path", "params")} for m in on],
                       "agree_min": rounds.get("agree_min"), "pale_grey": rounds.get("pale_grey")}, sort_keys=True)
    return hashlib.sha1(blob.encode()).hexdigest()[:16]


def segment_image(folder: Path, image: Path, img: np.ndarray, p: CellposeParams, models: list, rounds: dict,
                  pale: bool, stain_vectors: list | None = None, force: bool = False) -> np.ndarray:
    """The ranked models on one image (research R4/R6). Round 1 goes into the label cache,
    round 2 into _pale.json as proposals (the review's round 2), found_by into _found_by.json.
    Without the pale round (pale=False) everything is round 1. Returns round 1."""
    from .detection import models as reg
    from .detection.rank import rank, split
    from .review.pale import proposal, reading_order
    p = params_for_image(image, p)
    if not force and not is_stale(folder, image, p):
        hit = cached_cellpose(folder, image, p)
        if hit is not None:
            return hit
    on = [m for m in models if m.get("enabled", True)]
    px = image_pixel_size(image)
    r = rank({m["name"]: reg.run(m, img, px, stain_vectors) for m in on}, img, rounds)
    if not pale:
        r.round_of = [1] * len(r.round_of)
    one, two = split(r)
    props = reading_order([proposal(r.labels == k + 1, r.found_by[k], 1.0) for k in two])
    npz, meta = _cp_paths(folder, image)
    np.savez_compressed(npz, masks=one.astype(np.uint16))
    _extra(folder, image, "_found_by.json").write_text(
        json.dumps([f for f, rd in zip(r.found_by, r.round_of) if rd == 1]), "utf-8")
    save_pale(folder, image, props)
    meta.write_text(json.dumps({**asdict(p), "models": [m["name"] for m in on],
                                "created_at": _dt.datetime.now().isoformat(timespec="seconds")}, indent=2), "utf-8")
    return one


def cached_found_by(folder: Path, image: Path) -> list | None:
    """found_by of the round-1 objects 1..n of a ranked segmentation; None = none stored."""
    try:
        return json.loads(_extra(folder, image, "_found_by.json").read_text("utf-8"))
    except (OSError, ValueError):
        return None


def has_cellpose_cache(folder: Path, image: Path, p: CellposeParams) -> bool:
    p = params_for_image(image, p)
    npz, meta = _cp_paths(folder, image)
    if not (npz.exists() and meta.exists()):
        return False
    try:
        info = json.loads(meta.read_text("utf-8"))
    except (OSError, ValueError):
        return False
    return _same_params(info, p)


# ─────────────────────────────────────────────
# OD-based contours
# ─────────────────────────────────────────────
def _clean(b: np.ndarray, open_iter: int = 2) -> np.ndarray:
    if open_iter:
        b = ndi.binary_opening(b, iterations=open_iter)
    return ndi.binary_fill_holes(b)


def refine_hybrid(cp: np.ndarray, tod_s: np.ndarray, threshold: float,
                  grow: int = 10, min_keep: float = 0.5) -> np.ndarray:
    """Redraw each Cellpose cell's edge from the smoothed total OD.

    Per cell, inside its bounding box: candidates = OD > threshold within
    `grow` px of the cell and not inside another Cellpose cell; keep the
    components that overlap the cell, fill holes. If that leaves less than
    `min_keep` of the Cellpose area (a pale cell below the threshold), the
    Cellpose contour is kept. Ids are preserved."""
    out = np.zeros_like(cp)
    others_all = cp > 0
    H, W = cp.shape
    for sl_idx, sl in enumerate(ndi.find_objects(cp), start=1):
        if sl is None:
            continue
        y0, y1 = max(sl[0].start - grow - 2, 0), min(sl[0].stop + grow + 2, H)
        x0, x1 = max(sl[1].start - grow - 2, 0), min(sl[1].stop + grow + 2, W)
        sub = cp[y0:y1, x0:x1]
        cell = sub == sl_idx
        reach = ndi.binary_dilation(cell, iterations=grow)
        others = others_all[y0:y1, x0:x1] & ~cell
        cand = _clean((tod_s[y0:y1, x0:x1] > threshold) & reach & ~others)
        lab, n = ndi.label(cand)
        if n:
            hit = np.unique(lab[cell & (lab > 0)])
            new = ndi.binary_fill_holes(np.isin(lab, hit[hit > 0]))
        else:
            new = np.zeros_like(cell)
        if new.sum() < min_keep * cell.sum():
            new = cell
        tgt = out[y0:y1, x0:x1]
        tgt[new & (tgt == 0)] = sl_idx
    return out


def threshold_segment(tod_s: np.ndarray, threshold: float, min_area: int = 500) -> np.ndarray:
    """Backup without Cellpose: connected regions of OD > threshold."""
    b = _clean(tod_s > threshold)
    lab, n = ndi.label(b)
    if not n:
        return lab.astype(np.int32)
    sizes = ndi.sum(b, lab, range(1, n + 1))
    keep = np.flatnonzero(sizes >= min_area) + 1
    out = np.zeros_like(lab, dtype=np.int32)
    for new_id, old in enumerate(keep, start=1):
        out[lab == old] = new_id
    return out


def polygon_mask(shape: tuple[int, int], pts: list[tuple[float, float]]) -> np.ndarray:
    from skimage.draw import polygon
    m = np.zeros(shape, dtype=bool)
    if len(pts) >= 3:
        xs, ys = zip(*pts)
        rr, cc = polygon(np.asarray(ys), np.asarray(xs), shape)
        m[rr, cc] = True
    return m


# ── what File › Segmentation prepares besides the contours (opening an image computes nothing) ──
def _extra(folder: Path, image: Path, name: str) -> Path:
    return _cp_paths(folder, image)[0].with_name(_cp_paths(folder, image)[0].name.replace("_cellpose.npz", name))


CONTRAST_JPEG = 95   # display only: ~0.4 grey values off on average, max ~10; ~500 KB instead of ~1.3 MB


def cached_contrast(folder: Path, image: Path) -> np.ndarray | None:
    """The enhanced view (HxWx3 uint8, display only, never measured) as saved; None = not prepared."""
    from PIL import Image
    try:
        with Image.open(_extra(folder, image, "_contrast.jpg")) as im:
            g = np.asarray(im.convert("L"))
    except (OSError, ValueError):
        return None
    return np.repeat(g[..., None], 3, axis=-1)


def save_contrast(folder: Path, image: Path, img: np.ndarray) -> None:
    from PIL import Image
    from .detection.contrast import contrast_rgb
    Image.fromarray(contrast_rgb(img)[..., 0]).save(_extra(folder, image, "_contrast.jpg"), "JPEG",
                                                    quality=CONTRAST_JPEG)


def cached_pale(folder: Path, image: Path) -> list | None:
    """Round 2's candidates as Segmentation found them; None = not searched yet."""
    try:
        return json.loads(_extra(folder, image, "_pale.json").read_text("utf-8"))
    except (OSError, ValueError):
        return None


def save_pale(folder: Path, image: Path, props: list | None) -> None:
    f = _extra(folder, image, "_pale.json")
    if props is None:
        f.unlink(missing_ok=True)
    else:
        f.write_text(json.dumps(props), "utf-8")


def cached_labels_any(folder: Path, image: Path) -> np.ndarray | None:
    """The stored labels whatever they were made with (the old side of a carry-over)."""
    try:
        with np.load(_cp_paths(folder, image)[0]) as z:
            return z["masks"].astype(np.int32)
    except (OSError, ValueError, KeyError):
        return None


def cache_key(folder: Path, image: Path) -> str | None:
    """models_key the cached segmentation was made with; None = no segmentation stored."""
    try:
        return json.loads(_cp_paths(folder, image)[1].read_text("utf-8")).get("models_key", "")
    except (OSError, ValueError):
        return None


def is_stale(folder: Path, image: Path, p: CellposeParams) -> bool:
    """Segmented, but with another model list than the study has now: an older segmentation.
    It stays readable (judgements refer to it) until the image is segmented again."""
    k = cache_key(folder, image)
    return k is not None and k != p.models_key


def is_prepared(folder: Path, image: Path, p: CellposeParams, pale: bool) -> bool:
    """Contours (with the study's model list), enhanced view and (if the study has the pale round)
    its candidates are all there."""
    if not has_cellpose_cache(folder, image, p) or is_stale(folder, image, p) \
            or not _extra(folder, image, "_contrast.jpg").exists():
        return False
    if not pale or _extra(folder, image, "_pale.json").exists():
        return True
    from .state import Review
    return Review.load(folder, image).proposals is not None     # searched before this cache existed
