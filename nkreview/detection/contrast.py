"""Contrast enhancement for pale nuclei: for the detection models and the
display only, never for a measurement (OD is always taken on the original).

Steps (tested 03.–04.12.2026 on the C2C12 Ki67 images, research.md R1):
flatten the background, keep very dark objects from dominating the
neighbourhood, denoise, normalise by the local mean and spread.
"""

from __future__ import annotations

import numpy as np
from scipy import ndimage as ndi

BG_SIGMA = 60.0       # background: much larger than a nucleus (~34 px at 20×)
LOCAL_SIGMA = 40.0    # neighbourhood for the local mean and spread
CLIP = (-20.0, 6.0)   # grey values relative to the background; darker = stained nucleus/debris
MIN_SD = 0.6          # floor for the spread: keeps empty background from being blown up


def flatten(rgb: np.ndarray) -> np.ndarray:
    """Grey value minus the local background (0 = background, negative = darker)."""
    g = rgb[..., :3].astype(np.float32).mean(-1)
    bg = ndi.gaussian_filter(g, BG_SIGMA)
    for _ in range(2):                      # leave dark objects out of the background
        w = (g > bg - 6).astype(np.float32)
        bg = ndi.gaussian_filter(g * w, BG_SIGMA) / np.maximum(ndi.gaussian_filter(w, BG_SIGMA), 1e-3)
    return ndi.gaussian_filter(g - bg, 1)


def local_contrast(rgb: np.ndarray, denoise: bool = True, clip: tuple = CLIP) -> np.ndarray:
    """Float32 HxW: how many local spreads a pixel lies below its neighbourhood
    (negative = darker than around it, i.e. a nucleus)."""
    f = flatten(rgb)
    c = np.clip(f, *clip)
    w = (f > clip[0]).astype(np.float32)
    W = np.maximum(ndi.gaussian_filter(w, LOCAL_SIGMA), 0.05)
    mu = ndi.gaussian_filter(c * w, LOCAL_SIGMA) / W
    sd = np.sqrt(np.maximum(ndi.gaussian_filter((c - mu) ** 2 * w, LOCAL_SIGMA) / W, MIN_SD ** 2))
    if denoise:
        from skimage.restoration import denoise_nl_means
        c = denoise_nl_means(c, patch_size=5, patch_distance=7, h=1.0, fast_mode=True)
    return ((c - mu) / sd).astype(np.float32)


def contrast_rgb(rgb: np.ndarray, denoise: bool = True) -> np.ndarray:
    """HxWx3 uint8 grey image for display and the models: nuclei dark, background light."""
    z = local_contrast(rgb, denoise)
    g = (255 * np.clip((z + 3.0) / 5.0, 0, 1)).astype(np.uint8)
    return np.repeat(g[..., None], 3, axis=-1)


WIDE_CLIP = (-80.0, 6.0)   # dark nuclei keep their inner structure (input of the fine-tuned model)


def contrast_wide(rgb: np.ndarray) -> np.ndarray:
    """HxW uint8, nuclei dark: local contrast without the dark clip, no denoising ('c_wide')."""
    z = local_contrast(rgb, False, WIDE_CLIP)
    return (255 * np.clip((z + 8.0) / 10.0, 0, 1)).astype(np.uint8)
