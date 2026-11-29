"""Spatial restoration in linear float32 (denoise, CA fix, spot heal)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from peas.models import RestorationSpec

if TYPE_CHECKING:
    import numpy as np

MAX_KERNEL_RADIUS = 8


def apply_restoration(image: np.ndarray, spec: RestorationSpec) -> np.ndarray:
    """Apply luma/chroma denoising and CA correction in float32 without NaN/Inf."""
    import cv2
    import numpy as np

    out = np.nan_to_num(image, nan=0.0, posinf=1.0, neginf=0.0).astype(np.float32, copy=True)

    if spec.denoise_luma > 0.0 or spec.denoise_chroma > 0.0:
        # Separate luma and chroma in YCrCb-like linear transform
        y = 0.2126 * out[:, :, 0] + 0.7152 * out[:, :, 1] + 0.0722 * out[:, :, 2]
        cb = out[:, :, 2] - y
        cr = out[:, :, 0] - y

        if spec.denoise_luma > 0.0:
            sigma_l = 0.5 + spec.denoise_luma * 2.0
            y = cv2.GaussianBlur(y, (5, 5), sigmaX=sigma_l)
        if spec.denoise_chroma > 0.0:
            sigma_c = 1.0 + spec.denoise_chroma * 3.0
            cb = cv2.GaussianBlur(cb, (7, 7), sigmaX=sigma_c)
            cr = cv2.GaussianBlur(cr, (7, 7), sigmaX=sigma_c)

        r = y + cr
        b = y + cb
        g = (y - 0.2126 * r - 0.0722 * b) / 0.7152
        out = np.stack([r, g, b], axis=-1)

    if spec.ca_fix:
        # Suppress purple/green axial fringing by smoothing R-G and B-G chroma diffs
        g = out[:, :, 1]
        rg = cv2.GaussianBlur(out[:, :, 0] - g, (3, 3), sigmaX=0.8)
        bg = cv2.GaussianBlur(out[:, :, 2] - g, (3, 3), sigmaX=0.8)
        out[:, :, 0] = g + rg
        out[:, :, 2] = g + bg

    return np.nan_to_num(out, nan=0.0, posinf=10.0, neginf=0.0).astype(np.float32, copy=False)


def spot_heal(image: np.ndarray, mask_u8: np.ndarray, radius: int = 3) -> np.ndarray:
    """Inpaint dust/sensor spots using normalized float32 blending."""
    import cv2
    import numpy as np

    clipped = np.clip(image, 0.0, 1.0)
    u8 = np.round(clipped * 255.0).astype(np.uint8)
    healed = cv2.inpaint(u8, mask_u8, inpaintRadius=radius, flags=cv2.INPAINT_TELEA)
    healed_f = healed.astype(np.float32) / 255.0
    alpha = (mask_u8.astype(np.float32) / 255.0)[..., None]
    return (image * (1.0 - alpha) + healed_f * alpha).astype(np.float32)
