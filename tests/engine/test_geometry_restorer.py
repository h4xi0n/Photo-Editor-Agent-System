"""Test #10: Geometry horizon/aspect crops and float32 restorer numeric stability."""

from __future__ import annotations

import numpy as np

from peas.engine.geometry import apply_crop_box, compute_aspect_crop, straighten_horizon
from peas.engine.restorer import apply_restoration
from peas.models import RestorationSpec


def test_geometry_and_restorer_stability() -> None:
    img = np.random.default_rng(7).uniform(0.05, 0.9, size=(200, 300, 3)).astype(np.float32)

    rotated = straighten_horizon(img, 2.5)
    assert rotated.shape == img.shape
    assert rotated.dtype == np.float32

    for aspect, (aw, ah) in [("4:5", (4, 5)), ("9:16", (9, 16)), ("16:9", (16, 9)), ("1:1", (1, 1))]:
        box = compute_aspect_crop(img, aspect)
        cropped = apply_crop_box(img, box)
        actual_ratio = cropped.shape[1] / float(cropped.shape[0])
        assert abs(actual_ratio - (aw / float(ah))) < 0.03

    restored = apply_restoration(
        img,
        RestorationSpec(denoise_luma=0.5, denoise_chroma=0.6, ca_fix=True),
    )
    assert restored.dtype == np.float32
    assert np.all(np.isfinite(restored))
