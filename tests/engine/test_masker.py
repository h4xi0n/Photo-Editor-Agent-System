"""Test #9: Proxy <=1024px masking and air-gapped ONNX -> color_range fallback."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from peas.engine.masker import generate_masks


def test_masker_downscales_to_proxy_and_falls_back_offline(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Empty PEAS_MODEL_DIR guarantees no local .onnx weights
    empty_models = tmp_path / "models"
    empty_models.mkdir()
    monkeypatch.setenv("PEAS_MODEL_DIR", str(empty_models))

    # Create 2048x1024 input image with blue sky top and warm skin-like center
    img = np.zeros((1024, 2048, 3), dtype=np.uint8)
    img[:400, :, :] = [80, 140, 230]  # sky
    img[400:800, 700:1300, :] = [210, 160, 130]  # skin/subject
    src = tmp_path / "wide.png"
    Image.fromarray(img, mode="RGB").save(src, format="PNG")

    masks_dir = tmp_path / "masks"
    descriptors = generate_masks(src, masks_dir, feather_px=4.0)

    assert "subject" in descriptors
    assert "skin" in descriptors
    subj = descriptors["subject"]
    assert max(subj.proxy_width, subj.proxy_height) <= 1024
    assert subj.proxy_width == 1024
    assert subj.proxy_height == 512
    assert subj.backend == "color_range"
    assert Path(subj.mask_path).exists()
