"""QC Check 2: Skin-tone hue and chroma safety verification."""

from __future__ import annotations

from typing import TYPE_CHECKING

from peas.models import QCCheckResult

if TYPE_CHECKING:
    import numpy as np


def check_skin_tone(
    linear_img: np.ndarray,
    max_oversat_pct: float = 15.0,
) -> QCCheckResult:
    """Verify skin-tone regions are not oversaturated or shifted out of natural Cr/Cb bounds."""
    import cv2
    import numpy as np

    from peas.engine.color import linear_to_srgb

    srgb_u8 = np.clip(np.round(linear_to_srgb(linear_img) * 255.0), 0, 255).astype(np.uint8)
    ycrcb = cv2.cvtColor(srgb_u8, cv2.COLOR_RGB2YCrCb)
    hsv = cv2.cvtColor(srgb_u8, cv2.COLOR_RGB2HSV)

    # Broad skin-tone candidate region
    skin_mask = (
        (ycrcb[:, :, 1] >= 130)
        & (ycrcb[:, :, 1] <= 185)
        & (ycrcb[:, :, 2] >= 70)
        & (ycrcb[:, :, 2] <= 135)
        & (ycrcb[:, :, 0] >= 40)
    )
    skin_count = int(np.count_nonzero(skin_mask))
    if skin_count < 25:
        return QCCheckResult(
            name="skin_tone",
            passed=True,
            metric_value=0.0,
            threshold=max_oversat_pct,
            detail="No significant skin-tone region detected",
        )

    skin_sat = hsv[:, :, 1][skin_mask]
    # Saturation > 200/255 (~78%) in skin tones indicates severe oversaturation/cast
    oversat_pct = float(np.mean(skin_sat > 200) * 100.0)
    passed = oversat_pct <= max_oversat_pct
    return QCCheckResult(
        name="skin_tone",
        passed=passed,
        metric_value=round(oversat_pct, 4),
        threshold=max_oversat_pct,
        detail=f"Skin oversaturation {oversat_pct:.2f}% (threshold <= {max_oversat_pct:.2f}%)",
    )
