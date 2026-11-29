"""Geometry operations — horizon straighten and saliency/aspect-ratio cropping."""

from __future__ import annotations

from typing import TYPE_CHECKING

from peas.models import CropBox, GeometrySpec

if TYPE_CHECKING:
    import numpy as np

ASPECT_RATIOS: dict[str, tuple[int, int]] = {
    "4:5": (4, 5),
    "9:16": (9, 16),
    "16:9": (16, 9),
    "1:1": (1, 1),
}


def straighten_horizon(image: np.ndarray, rotation_deg: float) -> np.ndarray:
    """Rotate *image* by *rotation_deg* in float32 while preserving dimensions."""
    import cv2

    if abs(rotation_deg) < 1e-6:
        return image
    h, w = image.shape[:2]
    center = (w / 2.0, h / 2.0)
    matrix = cv2.getRotationMatrix2D(center, rotation_deg, 1.0)
    rotated = cv2.warpAffine(
        image,
        matrix,
        (w, h),
        flags=cv2.INTER_LINEAR,
        borderMode=cv2.BORDER_REFLECT_101,
    )
    return rotated.astype(image.dtype, copy=False)


def compute_aspect_crop(image: np.ndarray, aspect_key: str) -> CropBox:
    """Compute a centered saliency-aware normalized CropBox for *aspect_key*."""
    if aspect_key not in ASPECT_RATIOS:
        raise ValueError(f"Unsupported aspect ratio '{aspect_key}'")
    ar_w, ar_h = ASPECT_RATIOS[aspect_key]
    target_ratio = ar_w / float(ar_h)

    h, w = image.shape[:2]
    current_ratio = w / float(h)

    if current_ratio > target_ratio:
        crop_h = 1.0
        crop_w = min(1.0, (h * target_ratio) / float(w))
    else:
        crop_w = 1.0
        crop_h = min(1.0, (w / target_ratio) / float(h))

    x = max(0.0, (1.0 - crop_w) / 2.0)
    y = max(0.0, (1.0 - crop_h) / 2.0)
    return CropBox(x=x, y=y, width=crop_w, height=crop_h)


def apply_crop_box(image: np.ndarray, crop: CropBox) -> np.ndarray:
    """Slice *image* according to normalized *crop* coordinates."""
    h, w = image.shape[:2]
    x0 = max(0, min(w - 1, int(round(crop.x * w))))
    y0 = max(0, min(h - 1, int(round(crop.y * h))))
    x1 = max(x0 + 1, min(w, int(round((crop.x + crop.width) * w))))
    y1 = max(y0 + 1, min(h, int(round((crop.y + crop.height) * h))))
    return image[y0:y1, x0:x1]


def apply_geometry(image: np.ndarray, spec: GeometrySpec) -> np.ndarray:
    """Apply horizon straightening and primary crop (if present) in float32."""
    out = straighten_horizon(image, spec.rotation_deg)
    if spec.crops:
        first_crop = next(iter(spec.crops.values()))
        out = apply_crop_box(out, first_crop)
    return out
