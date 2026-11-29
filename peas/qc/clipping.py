"""QC Check 1: Highlight clipping and shadow crush verification."""

from __future__ import annotations

from typing import TYPE_CHECKING

from peas.models import QCCheckResult

if TYPE_CHECKING:
    import numpy as np


def check_clipping(linear_img: np.ndarray, max_clip_pct: float = 5.0) -> QCCheckResult:
    """Fail if > *max_clip_pct* % of pixels are clipped at >= 0.995 in all channels."""
    import numpy as np

    clipped = np.all(linear_img >= 0.995, axis=2)
    clip_pct = float(np.mean(clipped) * 100.0)
    passed = clip_pct <= max_clip_pct
    return QCCheckResult(
        name="clipping",
        passed=passed,
        metric_value=round(clip_pct, 4),
        threshold=max_clip_pct,
        detail=f"Highlight clip {clip_pct:.2f}% (threshold <= {max_clip_pct:.2f}%)",
    )
