"""Tier 2 Proxy Masking — <=1024px air-gapped ONNX + deterministic color-range fallback."""

from __future__ import annotations

import os
from pathlib import Path
from typing import TYPE_CHECKING, Literal

from peas.core.handoff_io import save_model
from peas.engine.ingest import load_linear_float32
from peas.models import MaskDescriptor
from peas.utils.extras import has_extra

if TYPE_CHECKING:
    import numpy as np

PROXY_MAX_EDGE = 1024


def _find_local_onnx_model() -> Path | None:
    """Search strictly local directories for `.onnx` weights (never downloads)."""
    candidates: list[Path] = []
    env_dir = os.environ.get("PEAS_MODEL_DIR")
    if env_dir:
        candidates.append(Path(env_dir))
    candidates.append(Path.home() / ".peas" / "models")

    for directory in candidates:
        if directory.is_dir():
            for model_file in sorted(directory.glob("*.onnx")):
                if model_file.is_file() and model_file.stat().st_size > 0:
                    return model_file
    return None


def _downscale_proxy(linear: np.ndarray, max_edge: int = PROXY_MAX_EDGE) -> np.ndarray:
    import cv2
    import numpy as np

    h, w = linear.shape[:2]
    longest = max(h, w)
    if longest <= max_edge:
        return np.clip(linear, 0.0, 1.0).astype(np.float32)
    scale = max_edge / float(longest)
    new_w = max(1, int(round(w * scale)))
    new_h = max(1, int(round(h * scale)))
    resized = cv2.resize(
        np.clip(linear, 0.0, 1.0),
        (new_w, new_h),
        interpolation=cv2.INTER_AREA,
    )
    return resized.astype(np.float32)


def _feather_mask(mask_u8: np.ndarray, feather_px: float) -> np.ndarray:
    import cv2
    import numpy as np

    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
    opened = cv2.morphologyEx(mask_u8, cv2.MORPH_OPEN, kernel)
    closed = cv2.morphologyEx(opened, cv2.MORPH_CLOSE, kernel)

    if feather_px <= 0.0:
        return closed
    ksize = max(3, int(round(feather_px * 2.0)) | 1)
    blurred = cv2.GaussianBlur(closed.astype(np.float32), (ksize, ksize), sigmaX=feather_px)
    return np.clip(np.round(blurred), 0, 255).astype(np.uint8)


def _color_range_masks(proxy_srgb_u8: np.ndarray) -> dict[Literal["subject", "sky", "skin", "luma"], np.ndarray]:
    import cv2
    import numpy as np

    hsv = cv2.cvtColor(proxy_srgb_u8, cv2.COLOR_RGB2HSV)
    ycrcb = cv2.cvtColor(proxy_srgb_u8, cv2.COLOR_RGB2YCrCb)

    # Skin range in YCrCb
    skin = cv2.inRange(ycrcb, np.array([0, 133, 77]), np.array([255, 173, 127]))

    # Sky range in HSV (upper blue/cyan band)
    sky = cv2.inRange(hsv, np.array([90, 40, 80]), np.array([135, 255, 255]))

    # Luma highlight mask
    luma = ycrcb[:, :, 0]
    _, luma_mask = cv2.threshold(luma, 160, 255, cv2.THRESH_BINARY)

    # Subject fallback: foreground / center-weighted saliency via saturation + contrast
    sat = hsv[:, :, 1]
    _, sat_mask = cv2.threshold(sat, 35, 255, cv2.THRESH_BINARY)
    subject = cv2.bitwise_or(skin, sat_mask)
    if np.count_nonzero(subject) == 0:
        subject = np.full(proxy_srgb_u8.shape[:2], 255, dtype=np.uint8)

    return {
        "subject": subject,
        "sky": sky,
        "skin": skin,
        "luma": luma_mask,
    }


def _onnx_subject_mask(proxy_srgb_u8: np.ndarray, model_path: Path) -> np.ndarray | None:
    import cv2
    import numpy as np
    import onnxruntime as ort

    try:
        session = ort.InferenceSession(str(model_path), providers=["CPUExecutionProvider"])
        inp = session.get_inputs()[0]
        target_h = int(inp.shape[2]) if len(inp.shape) == 4 and isinstance(inp.shape[2], int) else 320
        target_w = int(inp.shape[3]) if len(inp.shape) == 4 and isinstance(inp.shape[3], int) else 320
        resized = cv2.resize(proxy_srgb_u8, (target_w, target_h)).astype(np.float32) / 255.0
        tensor = np.transpose(resized, (2, 0, 1))[None, ...]
        out = session.run(None, {inp.name: tensor})[0]
        pred = np.squeeze(out)
        if pred.ndim == 3:
            pred = pred[0]
        pred_norm = np.clip((pred - pred.min()) / (pred.max() - pred.min() + 1e-6), 0.0, 1.0)
        mask = cv2.resize(pred_norm, (proxy_srgb_u8.shape[1], proxy_srgb_u8.shape[0]))
        return np.clip(np.round(mask * 255.0), 0, 255).astype(np.uint8)
    except Exception:
        return None


def generate_masks(
    input_path: Path | str,
    masks_dir: Path | str,
    feather_px: float = 4.0,
) -> dict[str, MaskDescriptor]:
    """Generate proxy-resolution (<=1024px) feathered masks with air-gapped ONNX fallback."""
    import numpy as np
    from PIL import Image

    from peas.engine.color import linear_to_srgb

    out_dir = Path(masks_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    linear = load_linear_float32(input_path)
    proxy_lin = _downscale_proxy(linear, max_edge=PROXY_MAX_EDGE)
    proxy_srgb = np.clip(np.round(linear_to_srgb(proxy_lin) * 255.0), 0, 255).astype(np.uint8)
    proxy_h, proxy_w = proxy_srgb.shape[:2]

    raw_masks = _color_range_masks(proxy_srgb)
    backend: Literal["onnx", "color_range"] = "color_range"

    onnx_model = _find_local_onnx_model() if has_extra("ai-mask") else None
    if onnx_model is not None:
        onnx_subj = _onnx_subject_mask(proxy_srgb, onnx_model)
        if onnx_subj is not None:
            raw_masks["subject"] = onnx_subj
            backend = "onnx"

    descriptors: dict[str, MaskDescriptor] = {}
    for label, raw_mask in raw_masks.items():
        feathered = _feather_mask(raw_mask, feather_px=feather_px)
        mask_id = str(label)
        mask_png = out_dir / f"{mask_id}.png"
        Image.fromarray(feathered, mode="L").save(mask_png, format="PNG")

        area_pct = float(np.mean(feathered > 127) * 100.0)
        desc = MaskDescriptor(
            mask_id=mask_id,
            label=label,
            mask_path=str(mask_png),
            proxy_width=proxy_w,
            proxy_height=proxy_h,
            feather_px=feather_px,
            area_pct=round(area_pct, 4),
            backend=backend,
        )
        save_model(desc, out_dir / f"{mask_id}.json")
        descriptors[mask_id] = desc

    return descriptors
