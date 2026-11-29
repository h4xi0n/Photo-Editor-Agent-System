"""QC Check 3: Sharpening halo / edge overshoot verification."""

from __future__ import annotations

from typing import TYPE_CHECKING

from peas.models import QCCheckResult

if TYPE_CHECKING:
    import numpy as np


def check_sharpness_halo(
    linear_img: np.ndarray,
    max_halo_ratio: float = 0.35,
) -> QCCheckResult:
    """Measure 99.5th-percentile high-frequency edge overshoot via Gaussian residual."""
    import cv2
    import numpy as np

    luma = (
        0.2126 * linear_img[:, :, 0]
        + 0.7152 * linear_img[:, :, 1]
        + 0.0722 * linear_img[:, :, 2]
    ).astype(np.float32)

    blurred = cv2.GaussianBlur(luma, (5, 5), sigmaX=1.2)
    overshoot = np.abs(luma - blurred)
    p99_overshoot = float(np.percentile(overshoot, 99.5))
    passed = p99_overshoot <= max_halo_ratio
    return QCCheckResult(
        name="sharpness_halo",
        passed=passed,
        metric_value=round(p99_overshoot, 4),
        threshold=max_halo_ratio,
        detail=f"Edge overshoot P99.5={p99_overshoot:.4f} (threshold <= {max_halo_ratio:.4f})",
    )
